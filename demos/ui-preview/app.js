/* ═══════════════════════════════════════════════════════════════════
   AMCL 界面重设计预览 · app.js
   ───────────────────────────────────────────────────────────────────
   改动指南（容易更改）：
     ① §A CONFIG —— 全局可调参数（主题 / 动效 / 名称…），改这里
     ② §B DEMO   —— 演示数据（实例 / Mod / 资源卡…），改这里换内容
     ③ 其余按 §1~§8 分区，和 index.html / app.css 的区块编号对应
     ④ 建议系统的数据存在 localStorage（KEY 见 §A），可导出 Markdown
   ═══════════════════════════════════════════════════════════════════ */

/* ═══ §A 可调配置 CONFIG ═══════════════════════════════════════════ */
const CONFIG = {
  theme: 'dark',            // 'dark' | 'light' | 'system'
  accent: '#5B8DEF',        // 主题色（= --accent）
  radius: 12,               // 基准圆角（= --r-md）
  speed: 1,                 // 动效倍率：0.5 慢动作 / 1 正常 / 1.5 疾速
  animations: true,         // 动效开关
  wallpaper: false,         // 壁纸模式（面板透底）
  sugKey: 'amcl-ui-preview-suggestions',   // 建议的 localStorage 键
};

/* ═══ §B 演示数据 DEMO（换成你自己的内容，界面会自动跟着变） ═══════ */
const DEMO = {
  instances: [
    { name: '联机生存 · Fabric', mc: '1.20.1', loader: 'Fabric 0.15.11', mem: '4 GB', last: '今天 13:20', color: '#5B8DEF', letter: '联' },
    { name: '机械动力空岛', mc: '1.19.2', loader: 'Forge 43.3.0', mem: '6 GB', last: '昨天 21:40', color: '#E5813B', letter: '机' },
    { name: '原版 1.21.1', mc: '1.21.1', loader: 'Vanilla', mem: '2 GB', last: '3 天前', color: '#4CAF50', letter: '原' },
    { name: '群峦传说 · 整合包', mc: '1.20.1', loader: 'NeoForge 47.1', mem: '8 GB', last: '上周', color: '#9C5BEF', letter: '群' },
  ],
  mods: [
    { name: 'Sodium 钠', desc: '渲染优化，帧数翻倍', ver: '0.5.11', on: true },
    { name: 'Iris Shaders', desc: '光影加载器，配合钠使用', ver: '1.7.2', on: true },
    { name: 'JEI', desc: '物品与合成查询', ver: '15.3.0', on: true },
    { name: 'FerriteCore', desc: '降低内存占用', ver: '6.0.1', on: true },
    { name: 'Xaero 小地图', desc: '小地图与路径点', ver: '24.0.0', on: false },
    { name: 'Create 机械动力', desc: '动力机械与自动化', ver: '0.5.1f', on: true },
  ],
  packs: [
    { name: '群峦传说', author: 'TeamTerra', desc: '硬核地形与生存挑战的重装整合包', dl: '12.4 万', color: '#9C5BEF', letter: '群' },
    { name: '空岛工厂', author: 'SkyTeam', desc: '从一个箱子开始，造出整条工业线', dl: '8.9 万', color: '#E5813B', letter: '空' },
    { name: '养老生存包', author: 'LazyCraft', desc: '优化拉满的轻量休闲整合包', dl: '21.7 万', color: '#4CAF50', letter: '养' },
    { name: '魔法纪元', author: 'ArcaneLab', desc: '法术、魔导书与地下城冒险', dl: '6.2 万', color: '#3B8EEA', letter: '魔' },
  ],
  // 资源浏览器：分类 key → 卡片列表
  resources: {
    modpacks: [
      { name: '群峦传说', author: 'TeamTerra', desc: '硬核地形与生存挑战的重装整合包', dl: '12.4 万', color: '#9C5BEF', letter: '群' },
      { name: '空岛工厂', author: 'SkyTeam', desc: '从一个箱子开始，造出整条工业线', dl: '8.9 万', color: '#E5813B', letter: '空' },
      { name: '养老生存包', author: 'LazyCraft', desc: '优化拉满的轻量休闲整合包', dl: '21.7 万', color: '#4CAF50', letter: '养' },
    ],
    mods: [
      { name: 'Sodium 钠', author: 'jellysquid3', desc: '渲染优化，帧数翻倍，装机必备', dl: '356 万', color: '#5B8DEF', letter: '钠' },
      { name: 'Iris 光影', author: 'coderbot', desc: '光影加载器，与钠配合默契', dl: '198 万', color: '#7B5BEF', letter: '光' },
      { name: 'JEI', author: 'mezz', desc: '物品与合成查询，老朋友了', dl: '512 万', color: '#E5813B', letter: 'J' },
      { name: 'Create 机械动力', author: 'simibubi', desc: '动力机械与自动化，创造党的快乐源泉', dl: '224 万', color: '#4CAF50', letter: '创' },
      { name: 'Xaero 小地图', author: 'xaero96', desc: '小地图、路径点与世界地图', dl: '287 万', color: '#E53935', letter: 'X' },
      { name: 'FerriteCore', author: 'malte0811', desc: '降低内存占用，整合包救星', dl: '145 万', color: '#3B8EEA', letter: 'F' },
    ],
    shaders: [
      { name: 'BSL 光影', author: 'capttatsu', desc: '明亮华丽，拍照党最爱', dl: '89 万', color: '#E5813B', letter: 'B' },
      { name: 'Complementary', author: 'EminGT', desc: '画质与性能平衡得很好的光影', dl: '76 万', color: '#9C5BEF', letter: 'C' },
      { name: 'MakeUp Ultra Fast', author: 'Xonk', desc: '轻量光影，低配也能跑', dl: '41 万', color: '#4CAF50', letter: 'M' },
    ],
    datapacks: [
      { name: '更多地形', author: 'TerraTeam', desc: '新增生物群系与地下结构', dl: '12 万', color: '#4CAF50', letter: '地' },
      { name: '原版增强', author: 'VanillaPlus', desc: '保留原版味的细节补强', dl: '8.4 万', color: '#5B8DEF', letter: '原' },
    ],
    resourcepacks: [
      { name: '极简风 16x', author: 'SimplePack', desc: '干净清爽的低分辨率材质', dl: '33 万', color: '#3B8EEA', letter: '简' },
      { name: '写实光影材质', author: 'RealCraft', desc: '配光影使用效果拔群', dl: '15 万', color: '#E5813B', letter: '写' },
    ],
  },
};

/* ═══ §0 小工具 ═══════════════════════════════════════════════════ */
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

function toast(text, type = '') {
  const box = $('#toasts');
  const el = document.createElement('div');
  el.className = `toast ${type}`;
  el.innerHTML = `${text}<span class="bar"></span>`;
  box.appendChild(el);
  setTimeout(() => {
    el.classList.add('out');
    setTimeout(() => el.remove(), 260);
  }, 2600);
}

async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch (_) {
    // file:// 下 clipboard API 可能不可用，退回复制框
    const ta = document.createElement('textarea');
    ta.value = text;
    document.body.appendChild(ta);
    ta.select();
    let ok = false;
    try { ok = document.execCommand('copy'); } catch (_) { /* 就这样吧 */ }
    ta.remove();
    return ok;
  }
}

/* data-tip → 原生 tooltip（预览够用） */
function initTips() {
  $$('[data-tip]').forEach((el) => { if (!el.title) el.title = el.dataset.tip; });
}

/* ═══ §1 主题 / 令牌应用（联动 app.css 的 :root） ═══════════════════ */
function applyTheme() {
  const mode = CONFIG.theme;
  const dark = mode === 'dark' ||
    (mode === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches);
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
  const icon = $('#themeIcon');
  if (icon) icon.setAttribute('href', dark ? '#i-moon' : '#i-sun');
  // 同步设置页 chips
  $$('#themeChips .chip').forEach((c) =>
    c.classList.toggle('active', c.dataset.themeSet === CONFIG.theme));
}

function applyTokens() {
  const rs = document.documentElement.style;
  rs.setProperty('--accent', CONFIG.accent);
  // 由主题色派生的几个槽，保持跟 ui_tokens 的关系
  rs.setProperty('--accent-bg', mixWithBlack(CONFIG.accent, 0.18));
  rs.setProperty('--accent-soft', hexToRgba(CONFIG.accent, 0.16));
  rs.setProperty('--accent-softer', hexToRgba(CONFIG.accent, 0.10));
  rs.setProperty('--r-md', CONFIG.radius + 'px');
  rs.setProperty('--speed', CONFIG.speed);
  document.body.classList.toggle('no-anim', !CONFIG.animations);
  document.body.classList.toggle('wallpaper', CONFIG.wallpaper);
}

function hexToRgba(hex, a) {
  const n = parseInt(hex.slice(1), 16);
  return `rgba(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}, ${a})`;
}
function mixWithBlack(hex, ratio) {
  const n = parseInt(hex.slice(1), 16);
  const r = Math.round(((n >> 16) & 255) * (1 - ratio));
  const g = Math.round(((n >> 8) & 255) * (1 - ratio));
  const b = Math.round((n & 255) * (1 - ratio));
  return `rgb(${r}, ${g}, ${b})`;
}

function setTheme(mode) {
  CONFIG.theme = mode;
  applyTheme();
}
function toggleAnim() {
  CONFIG.animations = !CONFIG.animations;
  const sw = $('#animSwitch');
  if (sw) sw.checked = CONFIG.animations;
  applyTokens();
  toast(CONFIG.animations ? '动效已打开' : '动效已关闭，安静了', '');
}

/* ═══ §2 主标签页 + 标题栏导航 ═════════════════════════════════════ */
function movePill() {
  const active = $('.main-tab.active');
  const pill = $('#tabPill');
  if (!active || !pill) return;
  pill.style.width = active.offsetWidth + 'px';
  pill.style.transform = `translateX(${active.offsetLeft}px)`;
}

function switchPage(page) {
  $$('.main-tab').forEach((b) => b.classList.toggle('active', b.dataset.page === page));
  $$('.page').forEach((p) => p.classList.toggle('active', p.id === `page-${page}`));
  movePill();
}

function initMainTabs() {
  $$('.main-tab').forEach((btn) =>
    btn.addEventListener('click', () => switchPage(btn.dataset.page)));
  movePill();
  window.addEventListener('resize', movePill);

  // 标题栏导航：AI 模式（全屏工作台）/ 联机（独立窗口）/ 设置（换整页）
  $('#navAi').addEventListener('click', () => toggleAi());
  $('#navOnline').addEventListener('click', () => $('#onlineOverlay').classList.remove('hidden'));
  $('#navSettings').addEventListener('click', () => toggleSettings());
  $('#onlineClose').addEventListener('click', () => $('#onlineOverlay').classList.add('hidden'));
  $('#onlineOverlay').addEventListener('click', (e) => {
    if (e.target.id === 'onlineOverlay') $('#onlineOverlay').classList.add('hidden');
  });
  // 窗口按钮是摆设，但反馈不能少
  $('#winClose').addEventListener('click', () =>
    toast('预览里就不关窗啦，改天在真 · AMCL 里见。', 'warn'));
  $$('.win-btn').forEach((b) => {
    if (b.id !== 'winClose') b.addEventListener('click', () =>
      toast('预览窗口不听话，先忍一忍（真窗口才有最小化/最大化）。'));
  });

  $('#themeToggle').addEventListener('click', () =>
    setTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark'));
  $('#animToggle').addEventListener('click', toggleAnim);
}

function toggleSettings(force) {
  const sv = $('#settingsView');
  const show = force !== undefined ? force : sv.classList.contains('hidden');
  sv.classList.toggle('hidden', !show);
  $('#mainView').classList.toggle('hidden', show);
  $('#navSettings').classList.toggle('on', show);
  if (show) movePill();
}

function toggleAi(force) {
  const av = $('#aiView');
  const show = force !== undefined ? force : av.classList.contains('hidden');
  av.classList.toggle('hidden', !show);
  $('#navAi').classList.toggle('on', show);
}

/* ═══ §3 我的实例首页 ═════════════════════════════════════════════ */
let currentInst = 0;

function renderInstances() {
  const list = $('#instList');
  list.innerHTML = '';
  DEMO.instances.forEach((inst, i) => {
    const row = document.createElement('div');
    row.className = 'inst-row' + (i === currentInst ? ' selected' : '');
    row.style.setProperty('--i', i);
    row.innerHTML = `
      <div class="avatar" style="background:linear-gradient(135deg, ${inst.color}, ${mixWithBlack(inst.color, 0.25)})">${inst.letter}</div>
      <div class="inst-info">
        <div class="inst-name">${inst.name}</div>
        <div class="inst-meta"><span>Minecraft ${inst.mc}</span><span>${inst.loader}</span><span>上次：${inst.last}</span></div>
      </div>
      <div class="inst-badges"><span class="badge">${inst.mem}</span></div>
      <button class="row-play" title="启动"><svg class="ic"><use href="#i-play"/></svg></button>`;
    row.addEventListener('click', () => selectInstance(i));
    row.addEventListener('dblclick', () => launchDemo());
    row.querySelector('.row-play').addEventListener('click', (e) => {
      e.stopPropagation();
      selectInstance(i);
      launchDemo();
    });
    list.appendChild(row);
  });
  $('#instTabLabel').textContent = `实例（共${DEMO.instances.length}个）`;
}

function selectInstance(i) {
  currentInst = i;
  const inst = DEMO.instances[i];
  $$('.inst-row').forEach((r, idx) => r.classList.toggle('selected', idx === i));
  $('#curInstName').textContent = inst.name;
  $('#curInstMeta').textContent = `Minecraft ${inst.mc} · ${inst.loader} · ${inst.mem}`;
  // 详情页跟着当前选择走（和真实界面一致）
  $('#detailsTitle').textContent = inst.name;
  $('#detailsMeta').textContent = `Minecraft ${inst.mc} · ${inst.loader} · 上次游玩：${inst.last}`;
  $('#detailsAvatar').textContent = inst.letter;
  $('#detailsAvatar').style.background = `linear-gradient(140deg, ${inst.color}, ${mixWithBlack(inst.color, 0.25)})`;
}

function launchDemo() {
  const btn = $('#launchBtn');
  if (btn.dataset.state === 'launching') return;
  btn.dataset.state = 'launching';
  $('#launchText').textContent = '正在启动…';
  const bar = $('#launchProgress');
  bar.style.width = '0';
  requestAnimationFrame(() => { bar.style.width = '100%'; });
  $('#runStatus').textContent = '启动中…';
  setTimeout(() => {
    btn.dataset.state = 'done';
    $('#launchText').textContent = '已启动';
    $('#runStatus').textContent = '运行中 · ' + DEMO.instances[currentInst].name;
    $('.run-pill').classList.add('running');
    toast('预览演示：真实界面这里就进游戏了。', 'ok');
    setTimeout(() => {
      btn.dataset.state = 'idle';
      $('#launchText').textContent = '启动游戏';
      bar.style.width = '0';
      $('.run-pill').classList.remove('running');
      $('#runStatus').textContent = '未运行实例';
    }, 2600);
  }, 1900);
}

function initHome() {
  renderInstances();
  selectInstance(0);

  $('#launchBtn').addEventListener('click', launchDemo);
  $('#detailsLaunchBtn').addEventListener('click', launchDemo);
  $('#aiLaunchBtn').addEventListener('click', () => {
    toast('从 AI 模式启动游戏（预览演示）。', 'ok');
    launchDemo();
  });
  $('#instCard').addEventListener('click', () => switchPage('details'));
  $('#detailsBtn').addEventListener('click', () => switchPage('details'));

  // 首页右列：实例 / 服务端 子标签
  $$('#homeSubTabs .sub-tab').forEach((btn) => btn.addEventListener('click', () => {
    $$('#homeSubTabs .sub-tab').forEach((b) => b.classList.toggle('active', b === btn));
    $$('#sub-instances, #sub-servers').forEach((p) =>
      p.classList.toggle('active', p.id === `sub-${btn.dataset.sub}`));
    // 服务端模式下启动按钮换色提示（真实界面里它会变身）
    const isSrv = btn.dataset.sub === 'servers';
    $('#launchText').textContent = isSrv ? '启动服务端' : '启动游戏';
  }));

  // 下拉菜单（点外面关闭）
  $$('[data-menu]').forEach((btn) => btn.addEventListener('click', (e) => {
    e.stopPropagation();
    const dd = btn.closest('.dropdown');
    const wasOpen = dd.classList.contains('open');
    $$('.dropdown.open').forEach((d) => d.classList.remove('open'));
    dd.classList.toggle('open', !wasOpen);
  }));
  document.addEventListener('click', () => $$('.dropdown.open').forEach((d) => d.classList.remove('open')));
  $$('.menu-item').forEach((mi) => mi.addEventListener('click', () =>
    toast(`「${mi.textContent.trim()}」——预览演示，真实界面会继续下一步。`)));

  $('#switchLoginBtn').addEventListener('click', () =>
    toast('登录方式：离线 / 微软正版（设备码登录）。预览先不动真的。'));
  $('#skinBtn').addEventListener('click', () =>
    toast('正版皮肤在 Minecraft 官网改，启动器只负责跳过去。'));
  $('#loginSettingsBtn').addEventListener('click', () => toggleSettings(true));
  $('#removeDirBtn').addEventListener('click', () =>
    toast('移除路径只取消登记，游戏文件和存档会保留。', 'warn'));
  $('#addServerBtn').addEventListener('click', () =>
    toast('添加服务端：选择文件夹后自动识别启动入口。'));
  $('#launchMore').addEventListener('click', (e) => {
    e.stopPropagation();
    toast('服务端高级操作：强制结束 / 补全运行库 / 导出运行包…');
  });
  $('#gameDirSelect').addEventListener('change', (e) => {
    if (e.target.value.startsWith('＋')) toast('添加新路径：弹目录选择器。');
    else toast('已切换存储路径（预览演示），实例列表会跟着刷新。');
  });
}

/* ═══ §4 实例详情页 ═══════════════════════════════════════════════ */
function initDetails() {
  $$('#detailsTabs .sub-tab').forEach((btn) => btn.addEventListener('click', () => {
    $$('#detailsTabs .sub-tab').forEach((b) => b.classList.toggle('active', b === btn));
    $$('#dtab-overview, #dtab-mods, #dtab-config, #dtab-logs').forEach((p) =>
      p.classList.toggle('active', p.id === `dtab-${btn.dataset.dtab}`));
  }));

  const list = $('#modList');
  DEMO.mods.forEach((mod, i) => {
    const row = document.createElement('div');
    row.className = 'mod-row';
    row.style.setProperty('--i', i);
    row.innerHTML = `
      <div class="grow"><b>${mod.name}</b><span class="mod-desc">${mod.desc}</span></div>
      <span class="badge">${mod.ver}</span>
      <label class="switch"><input type="checkbox" ${mod.on ? 'checked' : ''}><span></span></label>`;
    row.querySelector('input').addEventListener('change', (e) =>
      toast(`${mod.name} 已${e.target.checked ? '启用' : '停用'}（预览演示，重启生效）`));
    list.appendChild(row);
  });
}

/* ═══ §5 下载新资源（左菜单 + 分类浏览器） ═════════════════════════ */
const RES_TITLE = {
  modpacks: '整合包', mods: 'Mod', shaders: '光影', datapacks: '数据包', resourcepacks: '资源包',
};
let curResCat = 'mods';

function resCard(item, i) {
  return `
    <div class="res-card" style="--i:${i}">
      <div class="res-card-head">
        <div class="res-icon" style="--rc:${item.color}">${item.letter}</div>
        <div><div class="res-title">${item.name}</div><div class="res-author">by ${item.author}</div></div>
      </div>
      <div class="res-desc">${item.desc}</div>
      <div class="res-foot">
        <span class="res-dl-count"><svg class="ic" style="width:14px;height:14px"><use href="#i-download"/></svg>${item.dl}</span>
        <div class="grow"></div>
        <button class="dl-btn" data-name="${item.name}">下载<span class="dl-progress"></span></button>
      </div>
    </div>`;
}

function renderResGrid(cat, keyword = '') {
  curResCat = cat;
  const items = (DEMO.resources[cat] || []).filter((it) =>
    !keyword || it.name.toLowerCase().includes(keyword.toLowerCase()) ||
    it.desc.toLowerCase().includes(keyword.toLowerCase()));
  const grid = $('#resGrid');
  grid.innerHTML = items.map(resCard).join('');
  $('#resEmpty').classList.toggle('hidden', items.length > 0);
  $('#resEmptyWord').textContent = keyword;
  // 下载按钮：进度 → 已装
  $$('#resGrid .dl-btn').forEach((btn) => btn.addEventListener('click', () => {
    if (btn.dataset.state) return;
    btn.dataset.state = 'loading';
    btn.firstChild.textContent = '下载中';
    const bar = btn.querySelector('.dl-progress');
    requestAnimationFrame(() => { bar.style.width = '100%'; });
    setTimeout(() => {
      btn.dataset.state = 'done';
      btn.firstChild.textContent = '已装';
      toast(`「${btn.dataset.name}」下载完成，已加入当前实例（预览演示）。`, 'ok');
    }, 1200);
  }));
}

function initResources() {
  // 首页热门整合包
  $('#homePackGrid').innerHTML = DEMO.packs.map(resCard).join('');
  $$('#homePackGrid .dl-btn').forEach((btn) => btn.addEventListener('click', () => {
    toast(`「${btn.dataset.name}」会下载后自动导入成新实例（预览演示）。`, 'ok');
    btn.textContent = '已加入';
    btn.dataset.state = 'done';
  }));

  // 左菜单切换（含标题栏/首页跳转过来的）
  const goto = (key) => {
    const btn = $(`#resMenu [data-res="${key}"]`);
    if (btn) btn.click();
  };
  $$('#resMenu .menu-btn').forEach((btn) => btn.addEventListener('click', () => {
    $$('#resMenu .menu-btn').forEach((b) => b.classList.toggle('active', b === btn));
    const key = btn.dataset.res;
    if (['modpacks', 'mods', 'shaders', 'datapacks', 'resourcepacks'].includes(key)) {
      $('#res-browser').classList.add('active');
      $('#res-home').classList.remove('active');
      $('#res-instances').classList.remove('active');
      $('#res-favorites').classList.remove('active');
      $('#res-plugins').classList.remove('active');
      renderResGrid(key, $('#resSearch').value.trim());
    } else {
      $$('.res-page', $('#page-resources')).forEach((p) => p.classList.remove('active'));
      $(`#res-${key}`).classList.add('active');
    }
  }));
  $$('[data-gores]').forEach((b) => b.addEventListener('click', () => goto(b.dataset.gores)));

  // 搜索（输入即过滤）
  $('#resSearch').addEventListener('input', (e) => renderResGrid(curResCat, e.target.value.trim()));

  // 筛选 chips（预览只做选中态）
  $$('#page-resources .chip').forEach((chip) => chip.addEventListener('click', () => {
    const row = chip.parentElement;
    $$('.chip', row).forEach((c) => c.classList.toggle('active', c === chip));
  }));

  // 新建游戏向导：版本 / 加载器 chips
  $$('#res-instances .chip').forEach((chip) => chip.addEventListener('click', () => {
    $$('.chip', chip.parentElement).forEach((c) => c.classList.toggle('active', c === chip));
  }));

  renderResGrid('mods');
}

/* ═══ §6 设置页（含「个性化」—— 真的会改这个预览） ═══════════════ */
function initSettings() {
  $$('#setMenu .menu-btn').forEach((btn) => btn.addEventListener('click', () => {
    $$('#setMenu .menu-btn').forEach((b) => b.classList.toggle('active', b === btn));
    $$('.res-page', $('#settingsView')).forEach((p) =>
      p.classList.toggle('active', p.id === `set-${btn.dataset.set}`));
  }));
  $('#settingsBack').addEventListener('click', () => toggleSettings(false));

  // 内存滑块
  const mem = $('#memRange');
  mem.addEventListener('input', () => { $('#memOut').textContent = mem.value + ' MB'; });

  // 主题
  $$('#themeChips .chip').forEach((chip) => chip.addEventListener('click', () =>
    setTheme(chip.dataset.themeSet)));

  // 主题色
  $$('#accentSwatches .swatch').forEach((sw) => sw.addEventListener('click', () => {
    $$('#accentSwatches .swatch').forEach((s) => s.classList.toggle('active', s === sw));
    CONFIG.accent = sw.dataset.accent;
    applyTokens();
  }));

  // 圆角
  const radius = $('#radiusRange');
  radius.addEventListener('input', () => {
    CONFIG.radius = +radius.value;
    $('#radiusOut').textContent = radius.value + ' px';
    applyTokens();
  });

  // 动效速度
  const speed = $('#speedRange');
  speed.addEventListener('input', () => {
    CONFIG.speed = +speed.value / 100;
    $('#speedOut').textContent = CONFIG.speed.toFixed(1) + '×';
    applyTokens();
  });

  // 动效开关 / 壁纸
  $('#animSwitch').addEventListener('change', (e) => {
    CONFIG.animations = e.target.checked;
    applyTokens();
  });
  $('#wallpaperSwitch').addEventListener('change', (e) => {
    CONFIG.wallpaper = e.target.checked;
    applyTokens();
  });

  $('#aboutSugBtn').addEventListener('click', () => openSugDialog('整个界面'));
}

/* ═══ §7 AI 模式 ═════════════════════════════════════════════════ */
function initAi() {
  $('#aiExitBtn').addEventListener('click', () => toggleAi(false));
  $('#newChatBtn').addEventListener('click', () => toast('已新建会话（预览演示）。'));
  $('#saveChatBtn').addEventListener('click', () => toast('会话已保存，下次接着聊。', 'ok'));

  const send = () => {
    const input = $('#aiInput');
    const text = input.value.trim();
    if (!text) return;
    input.value = '';
    const box = $('#aiMsgs');
    const user = document.createElement('div');
    user.className = 'msg user';
    user.innerHTML = `<div class="msg-who">我</div><div class="msg-bubble">${text}</div>`;
    box.appendChild(user);

    const typing = document.createElement('div');
    typing.className = 'msg bot';
    typing.innerHTML = `<div class="msg-who">助手</div><div class="msg-bubble"><span class="typing"><i></i><i></i><i></i></span></div>`;
    box.appendChild(typing);
    box.scrollTop = box.scrollHeight;

    setTimeout(() => {
      typing.remove();
      const reply = document.createElement('div');
      reply.className = 'msg bot';
      reply.innerHTML = `<div class="msg-who">助手</div><div class="msg-bubble">收到。这是预览稿，所以我先点头记下 —— 真·AMCL 里的助手会真的去查日志、翻 Mod。</div>`;
      box.appendChild(reply);
      box.scrollTop = box.scrollHeight;
    }, 900);
  };
  $('#aiSendBtn').addEventListener('click', send);
  $('#aiInput').addEventListener('keydown', (e) => { if (e.key === 'Enter') send(); });
}

/* ═══ §8 建议系统（点评模式 + 清单 + 导出） ═══════════════════════ */
const SUG = {
  items: [],
  target: '整个界面',
  cat: '布局',
  prio: '中',
  mode: false,
};

function loadSug() {
  try { SUG.items = JSON.parse(localStorage.getItem(CONFIG.sugKey)) || []; }
  catch (_) { SUG.items = []; }
}
function saveSug() {
  try { localStorage.setItem(CONFIG.sugKey, JSON.stringify(SUG.items)); }
  catch (_) { /* 隐私模式下存不了，内存里照样用 */ }
}

function renderSugList() {
  const list = $('#sugList');
  $('#sugCount').textContent = `${SUG.items.length} 条`;
  if (!SUG.items.length) {
    list.innerHTML = `<div class="empty-state"><svg class="ic xl"><use href="#i-bulb"/></svg>
      <p class="empty-title">还没记下建议</p>
      <p class="muted">点右下角「提建议」，鼠标扫到哪个模块，就给哪个模块留言。</p></div>`;
    return;
  }
  list.innerHTML = SUG.items.map((it, i) => `
    <div class="sug-item">
      <div class="sug-item-head">
        <span class="sug-item-target">【${it.target}】</span>
        <span class="tag">${it.cat}</span>
        <span class="small prio-${it.prio}">优先级 ${it.prio}</span>
      </div>
      <div class="sug-item-text">${it.text}</div>
      <div class="sug-item-foot">
        <span class="muted small">${it.time}</span>
        <button class="sug-del" data-del="${i}">删除</button>
      </div>
    </div>`).join('');
  $$('#sugList .sug-del').forEach((btn) => btn.addEventListener('click', () => {
    SUG.items.splice(+btn.dataset.del, 1);
    saveSug();
    renderSugList();
  }));
}

function sugMarkdown() {
  const rows = SUG.items.map((it, i) =>
    `| ${i + 1} | ${it.target} | ${it.cat} | ${it.prio} | ${it.text.replace(/\n/g, ' ')} |`);
  return [
    '# AMCL 界面预览 · 建议清单',
    '',
    `导出时间：${new Date().toLocaleString('zh-CN')}`,
    '',
    '| # | 模块 | 类别 | 优先级 | 建议 |',
    '|---|------|------|--------|------|',
    ...rows,
    '',
    '> 来自 demos/ui-preview 的「提建议」功能。',
  ].join('\n');
}

function toggleSugMode(force) {
  SUG.mode = force !== undefined ? force : !SUG.mode;
  document.body.classList.toggle('suggest-mode', SUG.mode);
  $('#sugFab').querySelector('span').textContent = SUG.mode ? '退出点评' : '提建议';
  if (SUG.mode) toast('点评模式：鼠标扫到哪，点哪提建议（Esc 退出）。');
}

function openSugDialog(target) {
  SUG.target = target;
  $('#sugTargetName').textContent = target;
  $('#sugText').value = '';
  $('#sugDialog').showModal();
}

function initSug() {
  loadSug();
  renderSugList();

  $('#sugFab').addEventListener('click', () => toggleSugMode());

  // 点评模式：跟随鼠标的模块名 + 点击弹建议框（capture 拦住底下按钮的动作）
  const tag = $('#sugHoverTag');
  document.addEventListener('mousemove', (e) => {
    if (!SUG.mode) return;
    const el = e.target.closest?.('[data-sug]');
    if (el && !el.closest('.sug-drawer, .sug-dialog, .sug-fab')) {
      tag.textContent = el.dataset.sug;
      tag.style.left = e.clientX + 'px';
      tag.style.top = e.clientY + 'px';
      tag.classList.remove('hidden');
    } else {
      tag.classList.add('hidden');
    }
  });
  document.addEventListener('click', (e) => {
    if (!SUG.mode) return;
    const el = e.target.closest?.('[data-sug]');
    if (!el || el.closest('.sug-drawer, .sug-dialog, .sug-fab')) return;
    e.preventDefault();
    e.stopPropagation();
    openSugDialog(el.dataset.sug);
  }, true);

  // 弹窗里的分类 / 优先级 chips
  $$('#sugCat .chip').forEach((chip) => chip.addEventListener('click', () => {
    $$('#sugCat .chip').forEach((c) => c.classList.toggle('active', c === chip));
    SUG.cat = chip.dataset.cat;
  }));
  $$('#sugPrio .chip').forEach((chip) => chip.addEventListener('click', () => {
    $$('#sugPrio .chip').forEach((c) => c.classList.toggle('active', c === chip));
    SUG.prio = chip.dataset.prio;
  }));

  // 保存（没写字不让记）
  $('#sugSaveBtn').addEventListener('click', (e) => {
    const text = $('#sugText').value.trim();
    if (!text) {
      e.preventDefault();
      toast('先写点什么再记下来嘛。', 'warn');
      return;
    }
  });
  $('#sugDialog').addEventListener('close', () => {
    if ($('#sugDialog').returnValue !== 'save') return;
    const text = $('#sugText').value.trim();
    if (!text) return;
    SUG.items.unshift({
      target: SUG.target,
      cat: SUG.cat,
      prio: SUG.prio,
      text,
      time: new Date().toLocaleString('zh-CN'),
    });
    saveSug();
    renderSugList();
    toast('建议已记下 —— 导出 Markdown 发给作者吧。', 'ok');
  });

  // 抽屉
  $('#sugDrawerClose').addEventListener('click', () => $('#sugDrawer').classList.add('hidden'));
  $('#sugGeneralBtn').addEventListener('click', () => openSugDialog('整个界面'));
  $('#sugCopyBtn').addEventListener('click', async () => {
    if (!SUG.items.length) return toast('清单是空的，先记几条。', 'warn');
    toast((await copyText(sugMarkdown())) ? 'Markdown 已复制到剪贴板。' : '复制失败，用「下载 .md」试试。', 'ok');
  });
  $('#sugExportBtn').addEventListener('click', () => {
    if (!SUG.items.length) return toast('清单是空的，先记几条。', 'warn');
    const blob = new Blob([sugMarkdown()], { type: 'text/markdown' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'AMCL-界面建议.md';
    a.click();
    URL.revokeObjectURL(a.href);
    toast('已下载 AMCL-界面建议.md', 'ok');
  });
  $('#sugClearBtn').addEventListener('click', () => {
    if (!SUG.items.length) return;
    SUG.items = [];
    saveSug();
    renderSugList();
    toast('清空了。', 'warn');
  });
  // 双击 FAB 打开清单（单击是点评模式）
  $('#sugFab').addEventListener('dblclick', () => $('#sugDrawer').classList.remove('hidden'));
  // 面板里放一个固定入口，避免双击不好发现
  $('#sugFab').addEventListener('contextmenu', (e) => {
    e.preventDefault();
    $('#sugDrawer').classList.remove('hidden');
  });
}

/* ═══ §9 全局：data-toast / 快捷键 ═══════════════════════════════ */
function initGlobal() {
  $$('[data-toast]').forEach((el) => el.addEventListener('click', () => toast(el.dataset.toast)));

  document.addEventListener('keydown', (e) => {
    const typing = ['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName);
    if (e.key === 'Escape') {
      $('#onlineOverlay').classList.add('hidden');
      $('#sugDrawer').classList.add('hidden');
      if (!$('#aiView').classList.contains('hidden')) toggleAi(false);
      if (SUG.mode) toggleSugMode(false);
      return;
    }
    if (!typing && (e.key === 's' || e.key === 'S')) toggleSugMode();
  });
}

/* ═══ 启动 ═══════════════════════════════════════════════════════ */
applyTheme();
applyTokens();
initTips();
initMainTabs();
initHome();
initDetails();
initResources();
initSettings();
initAi();
initSug();
initGlobal();
setTimeout(movePill, 60);

// 第一次来的招呼（localStorage 记过就不烦人）
if (!localStorage.getItem(CONFIG.sugKey + '-seen')) {
  setTimeout(() => {
    toast('右下角「提建议」可以对任何模块留言，按 S 也行。');
    try { localStorage.setItem(CONFIG.sugKey + '-seen', '1'); } catch (_) { /* 随缘 */ }
  }, 900);
}
