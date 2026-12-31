# -*- coding: utf-8 -*-
"""
本地推理模块原型(规划 §7.1 优先项:grammar 约束解码)。

核心思路:
  1. 用 llama.cpp server(b10590 自带二进制,AMCL/runtime/llama-cpp)加载本地模型
  2. GBNF grammar 从工具 schema **自动生成**:name 枚举合法工具名,
     arguments 按每个工具的 parameters(required 字段必填)约束 —— "结构上必对"
  3. 输出必然是可解析 JSON,模型只能"选工具 + 填参数",格式错误从根上消灭

用法:
  from launcher_app.ai.local_ai import GrammarToolEngine
  engine = GrammarToolEngine()
  engine.start()                      # 启动 llama-server(懒加载,用完可 stop)
  call = engine.tool_call("给 neoforge-21.1.248 装 钠")   # -> {"name": ..., "arguments": ...}
  engine.stop()

当前原型用原生 /completion 端点 + GBNF(不走 OpenAI 兼容层,因为 LM Studio
端点对推理模型不生效 grammar,见 .tmp/probe 结论)。

【路由/工具链路:内置本地模型 vs Ollama/LM Studio】(见 assistant._local_enabled):
  - 内置本地模型(ai_local_mode='builtin'):走【本模块】的 GBNF grammar 单轮工具调用
    (GrammarToolEngine.tool_call)——模型只能"选 1 个工具 + 填参数",结构必对;
    执行后由 assistant._synthesize_tool_reply 转人话(单轮,不做多轮)。
  - Ollama / LM Studio(ai_local_mode='ollama'/'lmstudio'):**不走**本模块 grammar,
    由 assistant 的 OpenAI 兼容路径 chat_with_tools 承担——原生多轮 function-calling,
    模型自己啭人话(能力更强,受 CLOUD_ONLY_TOOLS 之外的全量工具)。
  简言之:grammar 链路=内置 0.8B 专用(省资源/结构必对);OpenAI 兼容链路=Ollama/LM
  Studio 与云端共用(多轮/强)。两者的工具可见性也不同:grammar 侧排除 CLOUD_ONLY_TOOLS
  (create_plugin/resolve_mod_concept),避免小模型做不了的复杂工具误导它。
"""
import atexit
import json
import os
import subprocess
import sys
import threading
import time

import requests

from paths import runtime_llama_dir  # noqa: E402

# ---- llama-server 子进程登记 + 退出兜底回收 ----
# 问题:Windows 未设 SO_EXCLUSIVEADDRUSE,同端口可重复绑定 → 双份 llama-server(请求随机分发);
# 且启动器异常退出时子进程成孤儿。这里集中登记所有 Popen,atexit 强制回收(不管走哪条退出路径)。
_TRACKED_PROCS: list = []
_START_LOCK = threading.Lock()   # 串行化「探活+启动」,防止两个 engine 实例并发绑同端口


def _reap_tracked() -> None:
    """退出兜底:terminate/kill 所有登记的 llama-server 子进程,避免孤儿。"""
    for proc in list(_TRACKED_PROCS):
        try:
            if proc is not None and proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except Exception:
                    proc.kill()
        except Exception:
            pass
    _TRACKED_PROCS.clear()


atexit.register(_reap_tracked)


def _port_in_use(port: int) -> bool:
    """判断本机端口是否有服务在监听(用于「已有 llama-server 就别重复起」)。"""
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.4)
        return s.connect_ex(("127.0.0.1", port)) == 0

LLAMA_DIR = runtime_llama_dir()
# 平台相关:Windows 下 llama 可执行带 .exe 后缀,mac/Linux 不带(否则找不到)
_LLAMA_EXE_SUFFIX = ".exe" if sys.platform.startswith("win") else ""
SERVER_EXE = os.path.join(LLAMA_DIR, "llama-server" + _LLAMA_EXE_SUFFIX)
# 自动下载只锚定这个版本；升级需要显式修改此版本号与 fetch_llamacpp 的 SHA256 表。
PINNED_RUNTIME_VERSION = "b10590"

# 推理后端(见 ai_local_gpu 设置):auto / cpu / vulkan。
# CPU 与 Vulkan 是两个不同的 llama-server 二进制(分目录共存),按设置/探测选一个。
GPU_BACKENDS = ("auto", "cpu", "vulkan")


def _vulkan_server_exe() -> str:
    """Vulkan 版 llama-server 路径(AMCL/runtime/llama-cpp-vulkan)。"""
    from paths import runtime_llama_vulkan_dir
    return os.path.join(runtime_llama_vulkan_dir(), "llama-server" + _LLAMA_EXE_SUFFIX)


def _vulkan_supported() -> bool:
    """当前平台是否有官方 Vulkan 资产(win-x64 / linux-x64 / linux-arm64;mac 走 Metal)。"""
    if sys.platform.startswith("darwin"):
        return False
    if sys.platform.startswith("win"):
        return sys.maxsize > 2 ** 32 and _machine_is_x64()
    # linux:x64 或 arm64 均有官方 Vulkan 资产
    return True


def _machine_is_x64() -> bool:
    m = __import__("platform").machine().lower()
    return m in ("x86_64", "amd64", "x64")


def resolve_server_exe(backend: str = "auto") -> tuple[str, str]:
    """按设置/探测选 llama-server 二进制。返回 (可执行路径, 实际后端名 'cpu'/'vulkan')。
    - vulkan:显式要求 Vulkan;无 Vulkan 资产/未下载则回退 cpu(不报错)。
    - auto:优先 Vulkan(已下载且平台支持),否则 cpu。
    - cpu:强制 CPU。
    只在【已有二进制】时才选 Vulkan——不在此处触发下载(fetch 是显式操作)。"""
    backend = (backend or "auto").strip().lower()
    if backend not in GPU_BACKENDS:
        backend = "auto"
    vk = _vulkan_server_exe()
    vk_ready = _vulkan_supported() and os.path.isfile(vk)
    if backend == "vulkan" and vk_ready:
        return vk, "vulkan"
    if backend == "auto" and vk_ready:
        return vk, "vulkan"
    return SERVER_EXE, "cpu"


def runtime_available(backend: str | None = None) -> bool:
    """当前选择的 llama-server 运行时是否已经安装（不触发下载）。"""
    chosen = backend if backend is not None else gpu_backend_from_settings()
    exe, _ = resolve_server_exe(chosen)
    return os.path.isfile(exe)


def gpu_backend_from_settings() -> str:
    """从启动器设置读 ai_local_gpu(auto/cpu/vulkan);读不到返回 'auto'。"""
    try:
        from settings import load_settings
        v = (load_settings().get("ai_local_gpu") or "auto").strip().lower()
        return v if v in GPU_BACKENDS else "auto"
    except Exception:
        return "auto"


def reasoning_effort_from_settings() -> str:
    """从启动器设置读 ai_reasoning_effort(none..xhigh);读不到返回 'medium'。"""
    try:
        from settings import load_settings
        v = (load_settings().get("ai_reasoning_effort") or "medium").strip().lower()
        return v if v in LOCAL_EFFORT_LEVELS else "medium"
    except Exception:
        return "medium"


def _gpu_flags(backend: str) -> list[str]:
    """按后端返回 llama-server 的 GPU offload 参数。
    - vulkan:-ngl 99 把所有层都卸载到 GPU(Vulkan 后端无 GPU 时自动回退 CPU 层,安全)。
    - cpu:纯 CPU,不加 -ngl。"""
    if backend == "vulkan":
        return ["-ngl", "99"]
    return []


def _ensure_llama_runtime(gpu: str | None = None, progress_callback=None, *, manual: bool = False):
    """确保固定版本的 llama.cpp 运行时已安装。

    旧的整包构建若仍内置运行时，首次运行时复制到 AMCL/runtime/llama-cpp；
    2.0 起主 exe 不再内置：设置开启自动下载（或用户手动点「下载模型」）时，
    从固定 release 下载当前锚定的 PINNED_RUNTIME_VERSION，并校验 SHA256。
    """
    exe, _ = resolve_server_exe(gpu if gpu is not None else gpu_backend_from_settings())
    if os.path.isfile(exe):
        return
    meipass = getattr(sys, "_MEIPASS", "")
    src = os.path.join(meipass, "runtime", "llama-cpp") if meipass else ""
    if src and os.path.isdir(src):
        try:
            import shutil
            os.makedirs(LLAMA_DIR, exist_ok=True)
            for name in os.listdir(src):
                s = os.path.join(src, name)
                if os.path.isfile(s):
                    shutil.copy2(s, os.path.join(LLAMA_DIR, name))
        except OSError:
            pass
    exe, _ = resolve_server_exe(gpu if gpu is not None else gpu_backend_from_settings())
    if os.path.isfile(exe):
        return
    if not manual:
        try:
            from settings import load_settings
            auto = bool(load_settings().get("ai_local_auto_download", True))
        except Exception:
            auto = True
        if not auto:
            return
    chosen = (gpu if gpu is not None else gpu_backend_from_settings()) or "auto"
    variant = "vulkan" if chosen.strip().lower() == "vulkan" and _vulkan_supported() else "cpu"
    try:
        from tools.fetch_llamacpp import ensure_runtime
        ensure_runtime(version=PINNED_RUNTIME_VERSION, variant=variant,
                       progress_callback=progress_callback)
    except Exception as error:
        raise RuntimeError(
            f"未安装本地 AI 运行时，自动下载失败：{type(error).__name__}: {error}。"
            "可手动下载并解压 AgentMinecraftLauncher-Windows-LocalAI-Runtime.zip 到启动器所在目录。"
        ) from error


def ensure_runtime_installed(gpu: str | None = None, progress_callback=None, *, manual: bool = False) -> bool:
    """供下载入口调用：安装固定版本运行时并返回是否可用。"""
    _ensure_llama_runtime(gpu, progress_callback, manual=manual)
    return runtime_available(gpu)

# 默认模型:xLAM 微调版 Q4_K_M(§8.1 拍板)
DEFAULT_MODEL_ID = "qwen3.5-0.8b-xlam-q4km"

# ---- 翻译(W1:Mod 描述英→中,复用 chat 通道)----
# MC 标准译名术语表(内置 30-50 条,随用随加):注入翻译 system prompt 强制标准译名;
# 命中术语的文本置信度标记为高(mod_translate 会复用本表做置信度判断)。
MC_GLOSSARY = {
    # 维度 / 世界
    "nether": "下界", "the nether": "下界", "end": "末地", "the end": "末地",
    "overworld": "主世界", "dimension": "维度", "biome": "生物群系",
    "structure": "结构", "world generation": "世界生成",
    # 生物 / 刷怪
    "mob spawner": "刷怪笼", "spawner": "刷怪笼", "mob": "生物", "villager": "村民",
    "ender dragon": "末影龙", "wither": "凋灵", "zombie": "僵尸", "skeleton": "骷髅",
    "creeper": "苦力怕", "enderman": "末影人",
    # 附魔 / 装备
    "enchant": "附魔", "enchanting": "附魔", "mending": "经验修补", "sharpness": "锋利",
    "unbreaking": "耐久", "protection": "保护", "fire aspect": "火焰附加",
    "knockback": "击退", "looting": "抢夺", "fortune": "时运", "efficiency": "效率",
    "silk touch": "精准采集", "respiration": "水下呼吸", "aqua affinity": "水下速掘",
    "feather falling": "摔落缓冲", "thorns": "荆棘", "depth strider": "深海探索者",
    "frost walker": "冰霜行者", "soul speed": "灵魂疾行",
    # 物品 / 材料
    "ingot": "锭", "ore": "矿石", "gem": "宝石", "dust": "粉", "plate": "板",
    "gear": "齿轮", "circuit": "电路板", "alloy": "合金", "bucket": "桶",
    "sword": "剑", "pickaxe": "镐", "axe": "斧", "shovel": "锹", "hoe": "锄",
    "bow": "弓", "armor": "盔甲", "helmet": "头盔", "chestplate": "胸甲",
    "leggings": "护腿", "boots": "靴子",
    # 玩法 / 机制
    "crafting": "合成", "craft": "合成", "smelting": "冶炼", "smelt": "冶炼",
    "mining": "挖掘", "farming": "农业", "farm": "农业", "automation": "自动化",
    "storage": "存储", "energy": "能量", "power": "能量", "generator": "发电机",
    "cable": "线缆", "pipe": "管道", "machine": "机器", "multiblock": "多方块",
    "recipe": "配方", "ore generation": "矿石生成",
    # Mod 类型 / 常用
    "mod": "模组", "modpack": "整合包", "shader": "光影", "resource pack": "资源包",
    "datapack": "数据包", "client side": "客户端", "server side": "服务端",
    "performance": "性能", "optimization": "优化", "fps": "帧率",
    "lightweight": "轻量", "compatibility": "兼容性", "configurable": "可配置",
    "configuration": "配置", "guide": "指南", "overlay": "覆盖层", "widget": "组件",
}


def _build_translate_system(glossary: dict, target_lang: str = "zh",
                            target_name: str = "简体中文") -> str:
    """翻译用 system prompt:把中文文本译成目标语言,用 <translation>...</translation> 定界。
    target_lang='zh'(默认)仍保留 MC 标准译名术语表(英→中);其他语言为"中文→X"床译。
    少样本示例约束模型只吐译文不罗嗦。"""
    if target_lang in ("zh", ""):
        lines = ["你是一个 Minecraft 中文翻译助手。把用户给的英文文本翻译成简体中文。",
                 "规则:",
                 "1. 只输出 <translation> 与 </translation> 之间的译文,不要任何解释、思考、清单或额外内容。",
                 "2. 以下 Minecraft 标准译名必须使用(命中时用标准译名,不要直译):"]
        lines += [f"   {en} → {cn}" for en, cn in glossary.items()]
        lines += ["3. 文本本身就是中文时,原样放进标签。",
                  "4. 长文本保持段落结构,译文通顺自然。",
                  "示例:",
                  "输入:This mod adds new ores to the Nether.",
                  "输出:<translation>这个模组为下界添加了新矿石。</translation>",
                  "输入:Enchant your tools with mending and silk touch.",
                  "输出:<translation>用经验修补和精准采集附魔你的工具。</translation>"]
    else:
        lines = [f"你是一个专业的翻译助手。把用户给的【简体中文】文本翻译成【{target_name}】。",
                 "规则:",
                 "1. 只输出 <translation> 与 </translation> 之间的译文,不要任何解释、思考、清单或额外内容。",
                 "2. 译文要通顺自然、地道,符合该语言习惯;UI/按钮/短句要简洁。",
                 "3. Minecraft 术语(下界/末地/村民/附魔/整合包等)用该语言的通行译法,不要生硬直译。",
                 "4. 长文本保持段落结构;短文本(按钮/标签)直接给词,不加句号。",
                 f"5. 目标语言:{target_name}(语言代码 {target_lang})。",
                 "示例(仅示意格式,译文用该语言):",
                 "输入:启动游戏",
                 "输出:<translation>Launch Game</translation>" if target_lang == "en"
                 else "输入:下载\n输出:<translation>(该语言的译文)</translation>"]
    return "\n".join(lines)

def schemas_from_assistant_tools() -> dict:
    """从 assistant.TOOLS(单一来源)提取本地 grammar 用的工具 schema。
    这样以后加工具只需改 assistant.py 一处,grammar 自动跟着变。
    返回 {工具名: {"properties": {k: 类型}, "required": [...]}}"""
    try:
        import launcher_app.ai.assistant as assistant
        # 本地模型(0.8B)只配跑"简单、参数结构直白"的工具;需要大模型语义联想/复杂数组参数的
        # 云端专用工具(如 resolve_mod_concept 的 candidates 数组)对本地没意义,反而浪费轮次/误导,
        # 故从本地 grammar 中排除。
        out = {}
        for t in assistant.TOOLS:
            fn = t["function"]
            if fn["name"] in CLOUD_ONLY_TOOLS:
                continue
            params = fn.get("parameters", {})
            props = params.get("properties", {})
            out[fn["name"]] = {
                "properties": {k: (v.get("type", "string") if isinstance(v, dict) else "string")
                               for k, v in props.items()},
                "required": list(params.get("required", [])),
            }
        if out:
            return out
    except Exception:
        pass
    # fallback:assistant 不可用时用内置清单
    return TOOL_SCHEMAS_FALLBACK


# 云端专用/本地不接的工具(需大模型语义联想或复杂数组参数,0.8B 填不好):
# resolve_mod_concept 的 candidates 是开放数组,本地 grammar 也难以约束。
# create_plugin 要写完整 Python 插件源码,0.8B 几乎必写错 → 强烈不建议内置本地模型用,
# 故从本地 grammar/描述/挂载中一并排除(本地想生成插件请切云端)。
CLOUD_ONLY_TOOLS = {"resolve_mod_concept", "create_plugin"}


def tool_descriptions() -> dict:
    """从 assistant.TOOLS 的 description 自动生成 {工具名: 描述}——单一来源,永不落后。
    本地 0.8B 小模型注意力有限,描述取首句(到第一个句号/换行)并截断,避免长描述稀释。
    assistant 不可用时回退到内置 TOOL_DESCRIPTIONS_FALLBACK。"""
    try:
        import launcher_app.ai.assistant as assistant
        out = {}
        for t in assistant.TOOLS:
            fn = t["function"]
            name = fn["name"]
            if name in CLOUD_ONLY_TOOLS:
                continue
            out[name] = _short_desc(fn.get("description", ""))
        if out:
            return out
    except Exception:
        pass
    return TOOL_DESCRIPTIONS_FALLBACK


def _short_desc(desc: str, limit: int = 60) -> str:
    """取描述首句(到第一个 。/./;/\n)并限长,适合 0.8B 模型的 system prompt。"""
    d = (desc or "").strip()
    for sep in ("。", ".", ";", "；", "\n"):
        i = d.find(sep)
        if i > 0:
            d = d[:i]
            break
    d = d.strip()
    return d if len(d) <= limit else d[:limit - 1] + "…"


def select_tools_for_text(text: str, schemas: dict | None = None) -> dict:
    """按请求意图给本地模型按需挂载工具(与云端 mount_tools_for 同思路):
    通用工具 + 命中关键词的组。返回 {工具名: schema} 子集,缩小 grammar 与 system prompt,
    避免 0.8B 被 40+ 工具淹没导致选错。宁可多挂不可漏挂。"""
    try:
        import launcher_app.ai.assistant as assistant
        wanted = assistant.tools_for_text(text)
        matched_any = bool(assistant.groups_for_text(text))
    except Exception:
        wanted = list(TOOL_SCHEMAS_FALLBACK)
        matched_any = True
    schemas = schemas or schemas_from_assistant_tools()
    names = [n for n in wanted if n in schemas and n not in CLOUD_ONLY_TOOLS]
    # 兜底:一个组都没命中(如纯寒暄/极短句)→ 至少保留常用查询,保证能干活
    if not matched_any:
        for n in ("list_instances", "search_mods", "get_settings", "get_recipe_path",
                  "read_instance_log", "read_crash_report", "install_mod", "launch_game"):
            if n in schemas and n not in names:
                names.append(n)
    return {n: schemas[n] for n in names}


# ================= 模拟悟:两阶段工具调用(用 token 换准确率) =================
# 0.8B 单阶段「41 选 1」容易被长描述/无关工具抢注意力(如 list_mods 被挤掉→误调 create_plugin)。
# 两阶段把一次跳跃拆成两次小跳:L1 从「组」里选(6~11 选 1)→ L2 组内选工具+填参(几选 1)。
# effort(思考强度)控制深度:L1=单阶段(快)/ L2=两阶段(准)/ L3=两阶段+自检(最稳)。

# effort 等级 → 本地模拟悟深度。与 Codex 的 reasoning_effort 对齐(云端是思考程度,本地是模拟悟程度)。
LOCAL_EFFORT_LEVELS = ("none", "minimal", "low", "medium", "high", "xhigh")
# effort → 本地阶段数:1=单阶段 / 2=两阶段 / 3=两阶段+自检
EFFORT_TO_STAGE = {
    "none": 1, "minimal": 1, "low": 2,
    "medium": 2, "high": 3, "xhigh": 3,
}


def stage_for_effort(effort: str) -> int:
    """把 reasoning_effort 映射到本地模拟悟阶段数(1/2/3)。未知值按 medium=2。"""
    return EFFORT_TO_STAGE.get((effort or "medium").strip().lower(), 2)


def _group_schemas(group_tools: list[str], schemas: dict) -> dict:
    """取某组内、且本地可用(非 CLOUD_ONLY)的工具 schema 子集。"""
    return {n: schemas[n] for n in group_tools
            if n in schemas and n not in CLOUD_ONLY_TOOLS}


def pick_group(text: str, context: str = "", engine=None) -> str | None:
    """L1:让模型从「工具组」里选一个(候选只有 6~11 个,比 41 个好选)。
    grammar 约束输出 {"group": "..."};失败/超时返回 None(上层回退单阶段)。"""
    try:
        import launcher_app.ai.assistant as assistant
        tool_groups = assistant.TOOL_GROUPS
    except Exception:
        return None
    # 只保留本地真有工具的组(排除空组/纯云端组)
    candidates = [g for g, tools in tool_groups.items()
                  if _group_schemas(tools, schemas_from_assistant_tools())]
    # 关键词预筛:请求只命中少数组时,不把无关组摆给 0.8B 选
    # (它容易凭泛化的「装」选到 mod,导致「装个光影」跑去 install_mod)。
    try:
        matched = [g for g in assistant.groups_for_text(text) if g in candidates]
    except Exception:
        matched = []
    labels = getattr(assistant, "TOOL_GROUP_LABELS", {})
    if matched:
        candidates = matched
    if not candidates:
        return None
    schema = {"pick_group": {
        "properties": {"group": "string"},
        "required": ["group"]}}
    # group 值域用候选组名;grammar 只约束结构,语义靠 system prompt
    gbnf = ('root ::= "{" ws "\\"name\\"" ws ":" ws "\\"pick_group\\"" ws "," ws '
            '"\\"arguments\\"" ws ":" ws "{" ws "\\"group\\"" ws ":" ws '
            + " | ".join(f'"\\"{g}\\""' for g in candidates) + ' ws "}" ws "}"')
    system = ("你是启动器的工具路由助手。根据用户请求,选出最相关的一组工具。"
              "只输出 JSON:{\"name\": \"pick_group\", \"arguments\": {\"group\": \"<组名>\"}}。\n"
              "可选组(组名 = 说明;光影/资源包/材质包属于 resources):\n"
              + "\n".join(f"- {g} = {labels.get(g, '')}" for g in candidates))
    try:
        call = engine._raw_tool_call(text, context=context, system=system, gbnf=gbnf)
        g = ((call or {}).get("arguments") or {}).get("group", "")
        return g if g in candidates else None
    except Exception:
        return None


def two_stage_tool_call(user_text: str, timeout: int = 120, context: str = "",
                        engine=None, effort: str = "medium") -> dict:
    """模拟悟两阶段工具调用。返回 {"name", "arguments"}(与 tool_call 同形)。
    effort 控制深度(见 stage_for_effort):
      stage 1(快):单阶段,直接 select_tools_for_text 挂载后一次调用。
      stage 2(准):L1 选组 → L2 组内选工具+填参。
      stage 3(稳):stage 2 + 自检(缺必填/异常 → 再试一次 L2)。
    任何一步失败 → 回退单阶段,保证不断链。"""
    schemas = schemas_from_assistant_tools()
    stages = stage_for_effort(effort)
    if stages <= 1:
        # 单阶段(快):沿用原 tool_call 的按需挂载
        return engine.tool_call(user_text, timeout=timeout, context=context,
                                mounted=select_tools_for_text(user_text, schemas))
    # ---- 两阶段:L1 选组 ----
    group = pick_group(user_text, context=context, engine=engine)
    if not group:
        # L1 失败 → 回退单阶段
        return engine.tool_call(user_text, timeout=timeout, context=context,
                                mounted=select_tools_for_text(user_text, schemas))
    try:
        import launcher_app.ai.assistant as assistant
        group_tools = assistant.TOOL_GROUPS.get(group, [])
    except Exception:
        group_tools = []
    sub = _group_schemas(group_tools, schemas)
    # 组内至少带上通用查询,避免组太空没法干活
    extras = ["list_instances", "get_settings", "ask_user"]
    if group == "resources":
        # 光影要先确认实例是否已装加载器(Forge=Oculus / Fabric=Iris),故补 list_mods
        extras.append("list_mods")
    for n in extras:
        if n in schemas and n not in sub:
            sub[n] = schemas[n]
    if not sub:
        return engine.tool_call(user_text, timeout=timeout, context=context,
                                mounted=select_tools_for_text(user_text, schemas))
    # ---- L2:组内选工具+填参 ----
    def _l2():
        return engine.tool_call(user_text, timeout=timeout, context=context, mounted=sub)

    call = _l2()
    if stages < 3:
        return call
    # ---- L3:自检(缺必填参数 → 再试一次 L2)----
    name = (call or {}).get("name", "")
    args = (call or {}).get("arguments", {}) or {}
    meta = sub.get(name, {})
    required = meta.get("required", [])
    missing = [k for k in required if not str(args.get(k, "")).strip()]
    if missing:
        try:
            retry = _l2()
            rname = (retry or {}).get("name", "")
            rargs = (retry or {}).get("arguments", {}) or {}
            rmeta = sub.get(rname, {})
            rmissing = [k for k in rmeta.get("required", [])
                        if not str(rargs.get(k, "")).strip()]
            if len(rmissing) < len(missing):
                return retry   # 重试补齐更多必填项 → 用新的
        except Exception:
            pass
    return call

# 工具 schema 的最小形态:name + 参数 key/required。
# 正式来源:assistant.TOOLS(见 schemas_from_assistant_tools);
# 下面这份是 assistant 不可用时的 fallback(内容与 assistant.TOOLS 同步维护)。
TOOL_SCHEMAS_FALLBACK = {
    "list_instances": {"properties": {}, "required": []},
    "search_mods": {"properties": {"query": "string", "game_version": "string", "loader": "string"},
                    "required": ["query"]},
    "list_mods": {"properties": {"instance": "string"}, "required": ["instance"]},
    "read_instance_log": {"properties": {"instance": "string"}, "required": ["instance"]},
    "read_crash_report": {"properties": {"instance": "string"}, "required": ["instance"]},
    "get_settings": {"properties": {}, "required": []},
    "install_instance": {"properties": {"version": "string", "loader": "string",
                                        "loader_version": "string", "shader": "boolean",
                                        "optimize": "boolean"},
                         "required": ["version"]},
    "ask_user": {"properties": {"question": "string", "options": "array"},
                 "required": ["question"]},
    "launch_game": {"properties": {"instance": "string"}, "required": ["instance"]},
    "install_mod": {"properties": {"slug": "string", "instance": "string", "version": "string"},
                    "required": ["slug", "instance"]},
    "install_mods": {"properties": {"slugs": "array", "instance": "string"},
                     "required": ["slugs", "instance"]},
    "backup_instance": {"properties": {"instance": "string"}, "required": ["instance"]},
    "set_setting": {"properties": {"key": "string", "value": "string"},
                    "required": ["key", "value"]},
    "send_game_command": {"properties": {"instance": "string", "command": "string"},
                          "required": ["instance", "command"]},
    "get_command_guide": {"properties": {"mc_version": "string"}, "required": ["mc_version"]},
    "get_key_bindings": {"properties": {"instance": "string", "query": "string"},
                         "required": ["instance", "query"]},
    "get_recipe_path": {"properties": {"item": "string", "count": "integer",
                                       "instance": "string", "brief": "boolean",
                                       "recipe_index": "integer"},
                        "required": ["item"]},
    "compare_items": {"properties": {"attribute": "string", "top_n": "integer"},
                      "required": ["attribute"]},
    "search_resource_packs": {"properties": {"query": "string", "game_version": "string", "loader": "string"},
                              "required": ["query"]},
    "search_shaders": {"properties": {"query": "string", "game_version": "string", "loader": "string"},
                       "required": ["query"]},
    "list_resource_packs": {"properties": {"instance": "string"}, "required": ["instance"]},
    "list_shaders": {"properties": {"instance": "string"}, "required": ["instance"]},
    "install_resource_pack": {"properties": {"slug_or_url": "string", "instance": "string",
                                             "game_version": "string", "loader": "string"},
                              "required": ["slug_or_url", "instance"]},
    "install_shader": {"properties": {"slug_or_url": "string", "instance": "string",
                                      "game_version": "string", "loader": "string"},
                       "required": ["slug_or_url", "instance"]},
}

# 工具描述 fallback(给模型看的语义信息)。正式来源:tool_descriptions() 从
# assistant.TOOLS 的 description 自动生成(单一来源,永不落后);assistant 不可用时用这份。
# 注意:这份手写清单刻意只覆盖"最常用"的一批,保证降级时本地模型至少能干活;
# 不要再用它当唯一来源(会落后于 assistant.TOOLS 的迭代)。
TOOL_DESCRIPTIONS_FALLBACK = {
    "list_instances": "列出已安装的实例及其加载器/基础版本。用户问'有哪些实例/装了哪些游戏/看看实例'时用它",
    "search_mods": "搜索 Mod(支持中文名),参数 query 如 sodium 或 钠;可按游戏版本/加载器过滤。注意:只是搜索,不是安装",
    "list_mods": "列出某实例已安装的 Mod 文件。用户问'XX 装了哪些mod/有什么mod'时用它",
    "read_instance_log": "读取某实例最近的游戏日志(诊断报错/崩溃用)。用户说'看日志/看报错'时用它",
    "read_crash_report": "读取某实例最新的崩溃报告(诊断崩溃用)。用户说'崩溃了/闪退/看崩溃报告'时用它",
    "get_settings": "查看启动器当前设置(内存/用户名等)",
    "install_instance": "下载/创建【新】游戏实例(写操作)。version 如 1.21.1,loader 如 fabric/forge/neoforge。"
                        "注意:这是创建新实例,不是启动已有实例!用户说'建一个/下载一个/创建实例'时用它",
    "ask_user": "重要!当用户指令有歧义、缺少关键信息、或需要用户选择时调用:向用户弹出选择框,question 是你要问的话,options 是候选选项列表。"
                "规则:拿不准用户想要什么时【必须】用这个,不要擅自猜测!例如用户说'帮我推荐mod/该装哪些'但没说具体装什么时,用这个问用户",
    "launch_game": "启动【已存在】的实例游戏(写操作)。用户说'启动XX/打开游戏/开始玩/进游戏'时用它。"
                   "注意:只启动,不创建!实例不存在时改用 install_instance 或先查 list_instances",
    "install_mod": "给某实例安装单个 Mod(写操作),slug 是 mod 的英文名如 sodium。用户明确说要装某个具体 mod 时用它",
    "install_mods": "批量给某实例安装多个 Mod(写操作),slugs 是 mod 名列表如 [sodium, lithium]。"
                    "用户说'装A和B/装这几个mod'时用它一次装完,别逐个调 install_mod",
    "backup_instance": "备份某实例(写操作)。用户说'备份XX/怕坏档'时用它",
    "set_setting": "修改启动器设置(写操作),key 如 memory_gb / username,value 是新值。用户说'改成XX/设置XX'时用它",
    "send_game_command": "向运行中的游戏发送指令,command 如 summon zombie 或 weather rain。"
                         "用户说'发指令/执行命令/summon/生成僵尸/改天气'时用它",
    "get_command_guide": "按游戏版本查指令指南,mc_version 如 1.21.1。用户问'XX指令怎么写/指令大全'时用它",
    "get_key_bindings": "查询按键绑定,query 是按键或功能词如 空格/space/前进/攻击",
    "get_recipe_path": "查询物品合成配方,支持中文名,item 如 终极感应供应器/铁锭。用户问'怎么合成/要多少材料/怎么做'时用它",
    "compare_items": "比较物品参数(武器伤害/护甲/护甲韧性/攻速/挖掘等级),attribute 必须用中文(如 武器伤害/护甲/攻速),"
                     "不要用英文 damage/armor!用户问'哪个伤害最高/谁护甲最厚/哪个最强'时用它",
    "search_resource_packs": "搜索资源包/材质包(如 写实材质/faithful/32x)。用户想换材质/下皮肤包/下资源包时用它",
    "search_shaders": "搜索光影包(如 complementary/BSL/光影)。用户想加光影时用它",
    "list_resource_packs": "列出某实例已下载的资源包/材质包",
    "list_shaders": "列出某实例已下载的光影包",
    "install_resource_pack": "下载并安装资源包/材质包到指定实例的 resourcepacks/ 目录(写操作)",
    "install_shader": "下载并安装光影包到指定实例的 shaderpacks/ 目录(写操作)",
}


def build_gbnf(schemas: dict) -> str:
    """从工具 schema 生成 GBNF grammar:
    root 是每个工具一个分支:name 字面量 + 对应 arguments 结构绑定,
    模型选 name=xxx 时 arguments 只能走该工具的字段约束 —— "结构上必对,字段按工具齐全"。
    """
    lines = [
        # 每个工具一个完整分支:name 字面量 与 该工具 argsN 绑定
        "root ::= " + " | ".join(f"tool{i}" for i in range(len(schemas))),
        'object ::= "{" ws (pair (ws "," ws pair)*)? ws "}"',
        'pair ::= "\\"" key "\\"" ws ":" ws value',
        'key ::= [a-zA-Z_]+',
        'value ::= string | number | boolean | "null" | object | array',
        'string ::= "\\"" ([^"\\\\] | "\\\\" .)* "\\""',
        'number ::= "-"? [0-9]+ ("." [0-9]+)?',
        'boolean ::= "true" | "false"',
        'array ::= "[" ws (value (ws "," ws value)*)? ws "]"',
        'ws ::= [ \\t\\n]*',
    ]
    for i, (name, meta) in enumerate(schemas.items()):
        # 分支:{"name": "<工具名>", "arguments": <argsN>}
        lines.append(f'tool{i} ::= "{{" ws "\\"name\\"" ws ":" ws "\\"{name}\\""'
                     f' ws "," ws "\\"arguments\\"" ws ":" ws args{i} ws "}}"')
        props = meta.get("properties", {})
        required = meta.get("required", [])
        opt_keys = [k for k in props if k not in required]
        if not props:
            lines.append(f"args{i} ::= object")
            continue
        # 必填:key:value 用逗号连接,固定顺序
        req_pairs = [f'"\\"{k}\\"" ws ":" ws {_type_rule(props[k])}' for k in required]
        core = " ws \",\" ws ".join(req_pairs)
        # 可选:每个整体 (ws "," ws "key" ws ":" ws value)? 包裹
        for k in opt_keys:
            core += f' (ws "," ws "\\"{k}\\"" ws ":" ws {_type_rule(props[k])})?'
        lines.append(f"args{i} ::= " + '"{" ws ' + core + ' ws "}"')
    return "\n".join(lines)


def _type_rule(t: str) -> str:
    return {"string": "string", "integer": "number", "number": "number",
            "boolean": "boolean", "array": "array"}.get(t, "string")


def _extract_translation(raw: str) -> str:
    """从 <translation>...</translation> 定界里取译文;标签缺失/为空时回退:
    取最后一段非空文本(模型啰嗦时译文通常在末尾),仍空则原样返回。"""
    raw = (raw or "").strip()
    start = raw.find("<translation>")
    if start >= 0:
        start += len("<translation>")
        end = raw.find("</translation>", start)
        if end >= 0:
            inside = raw[start:end].strip()
            if inside:
                return inside
    # 回退:去掉疑似思考/分析段,取最后一段;并清掉可能残留的开标签
    parts = [p.strip() for p in raw.splitlines() if p.strip()]
    if parts:
        out = parts[-1]
        if out.startswith("<translation>"):
            out = out[len("<translation>"):].strip()
        return out
    return raw


class GrammarToolEngine:
    """本地推理引擎原型:管理 llama-server 子进程 + GBNF 约束的工具调用"""

    def __init__(self, model_id: str = DEFAULT_MODEL_ID, port: int = 8090,
                 gbnf: str = None, system_prompt: str = None,
                 schemas: dict = None,
                 external_base: str = None, external_model: str = None,
                 gpu: str = None):
        self.model_id = model_id
        self.port = port
        self.base = f"http://127.0.0.1:{port}"
        # gpu: auto/cpu/vulkan;None = 从设置 ai_local_gpu 读(默认 auto=优先 Vulkan)
        self.gpu = (gpu or gpu_backend_from_settings()).strip().lower()
        # 外部 OpenAI 兼容引擎(如 LM Studio 的 9B):设置里指定 base(如 http://127.0.0.1:1234/v1)+ model 名。
        # 有外部引擎时,chat/translate 走 /v1/chat/completions,不再自拉 8090 llama-server。
        self.external_base = (external_base or "").strip()
        self.external_model = (external_model or "").strip()
        self.schemas = schemas or schemas_from_assistant_tools()
        self.gbnf = gbnf or build_gbnf(self.schemas)
        self.system_prompt = system_prompt or self._default_system()
        self.proc = None
        self.backend = "cpu"   # start() 里按 resolve_server_exe 结果记录实际后端

    @property
    def is_external(self) -> bool:
        """是否用外部 OpenAI 兼容引擎(而非自拉 llama-server)。"""
        return bool(self.external_base and self.external_model)

    # ---- 生命周期(规划 §5:用完即卸)----
    def start(self, model_path: str = None, wait: int = 90):
        with _START_LOCK:
            if self.proc and self.proc.poll() is None:
                return
            # 【端口防重复】8090 已有健康 llama-server 在服务(别的 engine 实例起的)→ 直接复用,
            # 不再 Popen。Windows 未设 SO_EXCLUSIVEADDRUSE,重复绑定会静默变双份(请求随机分发)。
            if self._port_serving():
                return
            if model_path is None:
                import launcher_app.ai.model_registry as model_registry
                model_path = model_registry.local_path(self.model_id)
            _ensure_llama_runtime(self.gpu)
            # 按设置/探测选 CPU 或 Vulkan 版 llama-server(两者是不同二进制,分目录共存)
            server_exe, backend = resolve_server_exe(self.gpu)
            self.backend = backend
            if not os.path.exists(server_exe):
                raise RuntimeError(
                    f"未安装本地 AI 运行时:{server_exe}（请下载并解压 "
                    "AgentMinecraftLauncher-Windows-LocalAI-Runtime.zip 到启动器所在目录）")
            flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            cmd = [server_exe, "-m", model_path, "--port", str(self.port),
                   "-c", "2048", "--no-webui", "-np", "1", "--log-disable"]
            cmd += _gpu_flags(backend)   # vulkan 加 -ngl 99(GPU 全卸载),cpu 不加
            self.proc = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=flags)
            _TRACKED_PROCS.append(self.proc)   # 登记,退出时兜底回收(防孤儿)
            from launcher_app.runtime.memory_policy import register_model_process
            register_model_process(self.proc)
        for _ in range(wait):
            try:
                if requests.get(f"{self.base}/health", timeout=3).status_code == 200:
                    return
            except Exception:
                pass
            time.sleep(1)
        self.stop()
        raise RuntimeError("llama-server 启动超时")

    def _port_serving(self) -> bool:
        """端口已有服务在跑(且是健康 llama-server)→ 视为可复用(不重复绑定)。"""
        if not _port_in_use(self.port):
            return False
        try:
            return requests.get(f"{self.base}/health", timeout=2).status_code == 200
        except Exception:
            return False

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        if self.proc in _TRACKED_PROCS:
            try:
                _TRACKED_PROCS.remove(self.proc)
            except ValueError:
                pass
        self.proc = None

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *a):
        self.stop()

    # ---- 调用 ----
    def _chat_prompt(self, user_text: str, context: str = "", system: str = None) -> str:
        sys_text = system if system is not None else self.system_prompt
        if context:
            sys_text = sys_text + "\n\n" + context
        return ("<|im_start|>system\n" + sys_text + "<|im_end|> \n"
                f"<|im_start|>user\n{user_text}<|im_end|> \n"
                "<|im_start|>assistant\n")

    def chat(self, user_text: str, timeout: int = 120, context: str = "",
             system: str = None, n_predict: int = 256, temperature: float = 0.3) -> str:
        """本地自由对话(无 grammar 约束):寒暄/基础介绍/简单问答/翻译。
        与 tool_call 互补 —— 本地小模型既能"干活"(工具调用)也能"说话"(简单对话)。
        返回回复文本;失败抛异常,上层可落云端(§1.4)。
        system: 覆盖默认助手 system prompt(翻译等专用场景传入);
        n_predict: 最大生成长度(长文本翻译时调大);
        temperature: 采样温度(翻译用更低值更稳定)。"""
        chat_system = system or ("你是 Agent Minecraft Launcher 启动器的 AI 助手,用中文简洁友好地回答。"
                                 "你可以介绍启动器的功能(下载/启动游戏、装 Mod、查配方、发指令、诊断日志等)。"
                                 "回答要简短(3 句话以内),不知道的就直说。")
        if self.is_external:
            return self._openai_chat(chat_system, user_text,
                                     n_predict=n_predict, temperature=temperature,
                                     context=context, timeout=timeout)
        body = {"prompt": self._chat_prompt(user_text, context=context, system=chat_system),
                "n_predict": n_predict, "temperature": temperature,
                "stop": ["<|im_end|>", "</s>"]}
        r = requests.post(f"{self.base}/completion", json=body, timeout=timeout)
        r.raise_for_status()
        content = r.json()["content"].strip()
        # 剥掉思考块(Qwen 推理模型的 <think>...</think> 输出对用户无意义)
        if content.startswith("<think>"):
            end = content.find("</think>")
            if end >= 0:
                content = content[end + len("</think>"):].strip()
        return content

    def _openai_chat(self, system: str, user: str, n_predict: int = 256,
                     temperature: float = 0.3, context: str = "", timeout: int = 120) -> str:
        """外部 OpenAI 兼容引擎(LM Studio 等):POST /v1/chat/completions。
        context 拼进 user 消息(最轻量上下文注入)。max_tokens 给足避免空输出。"""
        messages = [{"role": "system", "content": system}]
        if context:
            messages.append({"role": "system", "content": context})
        messages.append({"role": "user", "content": user})
        url = self.external_base.rstrip("/")
        if not url.endswith("/v1"):
            url = url + "/v1"
        url = url + "/chat/completions"
        # max_tokens 至少 1024:LM Studio 对 qwen3.5-9b 小 max_tokens 会输出空(finish=length)。
        body = {"model": self.external_model, "messages": messages,
                "temperature": temperature,
                "max_tokens": max(n_predict, 1024),
                "stream": False}
        r = requests.post(url, json=body, timeout=timeout)
        r.raise_for_status()
        content = (r.json()["choices"][0]["message"]["content"] or "").strip()
        # LM Studio 偶发返回空(finish=length):重试一次
        if not content:
            import time
            time.sleep(1)
            r = requests.post(url, json=body, timeout=timeout)
            r.raise_for_status()
            content = (r.json()["choices"][0]["message"]["content"] or "").strip()
        # 剥掉思考块(Qwen 推理模型的 <think>...</think> 输出对用户无意义)
        if content.startswith("<think>"):
            end = content.find("</think>")
            if end >= 0:
                content = content[end + len("</think>"):].strip()
        return content

    def translate(self, text: str, timeout: int = 90, context: str = "",
                  glossary: dict = None, n_predict: int = 768,
                  target_lang: str = "zh", target_name: str = "简体中文") -> str:
        """翻译(复用 chat 通道):默认英→中;target_lang 指定目标语言代码(zh/en/fr/es/ru/ar/ja/ko…)。
        模型按约定把译文放在 <translation>...</translation> 之间;解析失败则原样返回模型输出。
        失败抛异常(调用方降级显示原文)。"""
        g = dict(MC_GLOSSARY)
        if glossary:
            g.update(glossary)
        system = _build_translate_system(g, target_lang=target_lang, target_name=target_name)
        raw = self.chat(text, timeout=timeout, context=context,
                        system=system, n_predict=n_predict, temperature=0.1)
        return _extract_translation(raw)

    def tool_call(self, user_text: str, timeout: int = 120, context: str = "",
                  mounted: dict = None) -> dict:
        """让模型输出一次工具调用,grammar 保证可解析。返回 {"name":..,"arguments":..}
        context: 真实启动器上下文(如实例清单/设置),注入 system prompt(规划 §7.3 最轻量 RAG)。
        mounted: 本次按需挂载的 {工具名: schema} 子集(见 select_tools_for_text);
                 给了就用它生成 grammar+system(缩小选择面,提升 0.8B 选对率),否则全量。"""
        # 按需挂载:用子集生成 grammar 与 system(工具少→grammar 分支少→模型不易选错)
        schemas = mounted if mounted else self.schemas
        gbnf = self.gbnf if mounted is None else build_gbnf(schemas)
        system = self.system_prompt if mounted is None else self._default_system(schemas)
        return self._raw_tool_call(user_text, timeout=timeout, context=context,
                                   system=system, gbnf=gbnf)

    def _raw_tool_call(self, user_text: str, timeout: int = 120, context: str = "",
                       system: str = None, gbnf: str = None) -> dict:
        """底层工具调用:给定 system + gbnf,grammar 保证可解析。
        若输出被截断/卡住(必填参数未填完),自动重试:
          1. 把已输出的半截 JSON 作为前缀续写(模型只需补缺失字段,不从头重吐)
          2. 仍失败则报错,上层落云端(§1.4)
        tool_call / pick_group(组路由) / two_stage 都复用本方法。"""
        system = self.system_prompt if system is None else system
        gbnf = self.gbnf if gbnf is None else gbnf
        attempt = 0
        last_content = ""
        while True:
            if attempt == 0:
                prompt = self._chat_prompt(user_text, context=context, system=system)
            else:
                # 续写:把上次半截输出拼进 prompt 末尾(模型接着补完,grammar 从当前位置继续约束)
                prompt = (self._chat_prompt("", context=context, system=system).rstrip() + "\n" +
                          last_content + "\n(继续:请补齐剩余必填参数后结束)")
            body = {"prompt": prompt, "n_predict": 1024,
                    "temperature": 0.0, "stop": ["<|im_end|>", "</s>"],
                    "grammar": gbnf}
            r = requests.post(f"{self.base}/completion", json=body, timeout=timeout)
            r.raise_for_status()
            last_content = r.json()["content"].strip()
            try:
                return json.loads(last_content)
            except json.JSONDecodeError:
                if attempt >= 2:
                    raise ValueError(f"grammar 输出解析失败:{last_content[:200]}")
                attempt += 1
                continue

    def _default_system(self, schemas: dict = None) -> str:
        schemas = self.schemas if schemas is None else schemas
        descs_map = tool_descriptions()
        # 只描述本次挂载的工具(单一来源:描述取自 assistant.TOOLS,永不落后)
        descs = "\n".join(f"- {n}:{descs_map.get(n, n)}" for n in schemas)
        return ("你是 Agent Minecraft 启动器的 AI 助手。需要调用工具时,只输出 JSON:"
                '{"name": 工具名, "arguments": {参数}}。工具清单:\n' + descs +
                "\n参数里需要实例 id 时,从 system 提示的可用实例中选择;"
                "没给出实例信息时,用 list_instances 先查。"
                "选工具规则:查询/看内容(列实例、列 Mod、搜 Mod、查配方、看日志)一律用对应的"
                "【简单查询工具】(list_instances / list_mods / search_mods / get_recipe_path / "
                "read_instance_log 等),不要用别的工具代替。"
                "⚠️【不要生成插件】:严禁用 create_plugin 或自己写代码来回答『列 Mod/查实例』这类"
                "普通查询——那只会坏事;查东西就老老实实调对应查询工具。生成插件是云端大模型的活,"
                "内置本地模型不要碰。"
                "**重要:arguments 必须包含该工具的全部必填参数,一个都不能少;"
                "缺参数会导致调用失败,请确保输出完整后再结束。**")


def build_launcher_context(game_dir: str = None) -> str:
    """构建启动器真实上下文(规划 §7.3 最轻量 RAG):
    已装实例清单 + 关键设置,注入本地模型的 system prompt,避免模型乱编实例 id。
    无 GUI 依赖,CLI / 测试 / 前端共用。"""
    lines = []
    try:
        from launcher_app.ai.agent_tools import list_instances
        insts = list_instances(game_dir)
        lines.append(f"当前已安装实例:\n{insts}")
    except Exception:
        pass
    try:
        from settings import load_settings
        s = load_settings()
        lines.append(f"启动器设置:游戏名 {s.get('username', 'Player')},"
                     f"内存 {s.get('memory_gb', 4)}G")
    except Exception:
        pass
    return "\n".join(lines)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    # CLI 用法:
    #   python local_ai.py              冒烟:6 条典型指令
    #   python local_ai.py --regress    回归:31 条测试集(§7.4),模型/规则更新后自动跑(3 次平均,注入真实上下文)
    if len(sys.argv) > 1 and sys.argv[1] == "--regress":
        import launcher_app.ai.ai_testset as ai_testset
        runs = 3
        if "--runs" in sys.argv:
            try:
                runs = int(sys.argv[sys.argv.index("--runs") + 1])
            except (IndexError, ValueError):
                pass
        print(f"回归测试:{len(ai_testset.CASES)} 条用例 ×{runs} 次平均(注入真实上下文)…\n")
        with GrammarToolEngine() as eng:
            context = build_launcher_context()
            per = {}
            for _r in range(runs):
                for case in ai_testset.CASES:
                    try:
                        call = eng.tool_call(case["user"], context=context,
                                             mounted=select_tools_for_text(case["user"]))
                        score = ai_testset.evaluate_output(
                            case, call.get("name", ""), call.get("arguments", {}))
                    except Exception as e:
                        score = {"name_ok": 0.0, "args_score": 0.0,
                                 "detail": f"FAIL {type(e).__name__}"}
                    per.setdefault(case["id"], []).append(score)
            name_hits = args_hits = total = 0
            for case in ai_testset.CASES:
                total += 1
                sc = per[case["id"]]
                n_ok = sum(x["name_ok"] for x in sc) / len(sc)
                a_ok = sum(x["args_score"] for x in sc) / len(sc)
                name_hits += n_ok
                args_hits += a_ok
                tag = "✓" if n_ok == 1.0 else "✗"
                print(f"  {tag} {case['id']} 期望={case['expect_tool']} "
                      f"name={n_ok:.2f} args={a_ok:.2f}")
        print(f"\n回归汇总:工具名 {name_hits/total:.1%} 参数 {args_hits/total:.1%} "
              f"综合 {(name_hits+args_hits)/(2*total):.1%}")
        raise SystemExit
    cases = [
        "看看我有哪些实例",
        "给 neoforge-21.1.248 装 钠 和 锂 两个mod",
        "查一下 终极感应供应器 怎么合成",
        "把内存改成 6G",
        "游戏崩了,帮我看看崩溃报告",
        "给 neoforge-21.1.248 发指令 summon zombie",
    ]
    with GrammarToolEngine() as eng:
        for u in cases:
            try:
                call = eng.tool_call(u, mounted=select_tools_for_text(u))
                print(f"{u}\n  -> {json.dumps(call, ensure_ascii=False)}\n")
            except Exception as e:
                print(f"{u}\n  -> FAIL {type(e).__name__}: {str(e)[:150]}\n")
