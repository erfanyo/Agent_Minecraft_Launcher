"""Physical-memory scale: used fill plus independent heap/history markers."""
from launcher_app.core.i18n import t
from PySide6.QtCore import QTimer
import math
from launcher_app.runtime.memory_policy import snapshot, automatic_budget, history_peak, enabled_mod_count, GIB
from launcher_app.runtime.memory_policy import process_usage


def memory_segments(total, available, model, game, budget):
    used = max(0, total - available)
    model = min(used, max(0, model or 0))
    game = min(used - model, max(0, game or 0))
    system = used - model - game
    planned = max(game, budget)
    return system, model, planned, max(0, total-system-model-planned)


def budget_stats(allocation, history_dir=None):
    legend = [t("系统及其他应用"), t("本地模型"), t("MC 预算")]
    segments = (0, 0, 0, 0)
    state = snapshot()
    requested = int(allocation or 0)
    peak = history_peak(history_dir) if history_dir else 0
    mods = enabled_mod_count(history_dir) if history_dir else 0
    if requested > 0:
        amount, basis = requested, t('手动设置的堆上限')
    else:
        total, available = state if state else (None, None)
        budget = automatic_budget(total, available, peak, mods)
        amount, basis = budget['gb'], budget['basis']
        if total is None or available is None:
            basis = t('无法读取系统内存，保守分配')
        elif peak:
            basis = t('按历史峰值 {peak} GB 留出余量').format(peak=f'{peak / GIB:.1f}')
        else:
            basis = t('暂无历史，按 {mods} 个 Mod 估算（每 25 个 Mod 约 1 GB）').format(mods=mods)
        if budget.get('aggressive'):
            basis += t('；内存紧张的大整合包模式，保留物理内存 7%')
    try:
        model, game = process_usage(history_dir)
    except Exception:
        model, game = None, None
    if state:
        total, available = state
        segments = memory_segments(total, available, model, game, amount*GIB)
        system, local, planned, remaining = segments
        legend = [f"{name} {used/GIB:.1f} GB" for name, used in zip(legend, segments)]
        text = t('预计剩余 {remaining} GB / 总计 {total} GB').format(remaining=f'{remaining/GIB:.1f}', total=f'{total/GIB:.1f}')
        excess = sum(segments[:3]) - total
        if excess > 0:
            text += '\n' + t('预算超出物理内存 {excess} GB（条形已截断）').format(excess=f'{excess/GIB:.1f}')
    else:
        text = t('暂时无法读取系统内存')
    text += '\n' + t('MC 堆上限 {amount} GB').format(amount=amount) + (t('（自动估算，启动时重新计算）') if requested == 0 else t('（手动）'))
    text += f'\n{basis}'
    if history_dir:
        text += '\n' + (t('实例历史采样峰值 {peak} GB').format(peak=f'{peak/GIB:.1f}') if peak else t('实例历史峰值：暂无记录，启动游戏后采样'))
    hint = (t('MC 段为分配预算与当前实测占用的较大值，不是已预留内存；堆外开销仍需留余量。\n本地模型仅统计启动器启动的模型进程，不含显存；外部模型归入其他应用。\n琥珀色区域已扣除单独统计的模型与游戏进程，RSS 分类是近似值。'))
    if model is None or game is None:
        text += '\n' + t('部分进程占用暂未读到，未识别部分保留在系统及其他应用中。')
    if state and amount * GIB + GIB > state[1]:
        text += '\n' + t('内存有点紧，建议先关闭不用的软件；分配上限不代表一定能运行。')
    fractions = [size / state[0] for size in segments[:3]] if state and state[0] else [0, 0, 0]
    return {"title": t("内存预算"), "legend": legend, "fractions": fractions,
            "amount": amount, "description": text, "hint": hint}




def __getattr__(name):
    if name != 'MemoryMeter':
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.quick_surface import QuickSurface

    class MemoryMeter(QuickSurface):
        def __init__(self, allocation, history_dir=None, parent=None):
            self.allocation = allocation
            self.history_dir = history_dir
            stats = budget_stats(allocation(), history_dir)
            super().__init__("MemoryBudget.qml", {"stats": stats}, parent)
            self.amount = stats["amount"]
            root = self.rootObject()
            def resize_meter():
                self.setFixedHeight(math.ceil(root.implicitHeight()))
            root.implicitHeightChanged.connect(resize_meter)
            resize_meter()
            self.timer = QTimer(self, interval=2000)
            self.timer.timeout.connect(lambda: self.refresh() if self.isVisible() else None)
            self.timer.start()

        def refresh(self):
            stats = budget_stats(self.allocation(), self.history_dir)
            self.amount = stats["amount"]
            self.rootObject().setProperty("stats", stats)
    globals()['MemoryMeter'] = MemoryMeter
    return MemoryMeter
