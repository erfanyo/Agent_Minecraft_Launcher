# -*- coding: utf-8 -*-
"""
UI 路由解析器(引导式教程的"定位器"):把逻辑route解析成真实控件对象。

**为什么**:引导式教程要"指着真实 UI 每一步引导"。教程数据只写逻辑路由(如
`[("maintab","我的版本"), ("btn","启动游戏")]`),由这里运行时解析成具体控件;
UI 改了只需改 route 或注册表,不用改教程内容。

route 段格式 (类型, key):
- ("maintab", "我的版本"|"下载新资源"|"设置")  切换主标签页
- ("btn", 按钮文本)                            在父控件里找文本匹配/objectName 的按钮
- ("widgetname", "someName")                    按 objectName 找子孙控件
- ("sub", 索引)                                 取某个 child 控件(高级,少用)
"""
import os

from PySide6.QtCore import QObject


def _object_name(obj):
    if obj is None:
        return ""
    getter = getattr(obj, "objectName", None)
    if callable(getter):
        try:
            return str(getter() or "")
        except Exception:
            return ""
    root_obj = getattr(obj, "rootObject", None)
    if callable(root_obj):
        try:
            return _object_name(root_obj())
        except Exception:
            return ""
    return ""


def _visual_root(root, _depth=0):
    if root is None or _depth > 4:
        return None
    if hasattr(root, "childItems"):
        return root
    for attr in ("rootObject", "contentItem"):
        getter = getattr(root, attr, None)
        if callable(getter):
            try:
                item = getter()
                if item is not None and hasattr(item, "childItems"):
                    return item
            except Exception:
                pass
    for attr in ("_root", "_item", "_qml_root"):
        item = getattr(root, attr, None)
        if item is not None and hasattr(item, "childItems"):
            return item
    for attr in ("page", "root", "_page"):
        sub = getattr(root, attr, None)
        if sub is not None and sub is not root and not isinstance(sub, str):
            item = _visual_root(sub, _depth + 1)
            if item is not None:
                return item
    return None


def _iter_items(root):
    """Yield QML visual-tree items plus QObject descendants without duplicates."""
    seen = set()

    def _walk(item):
        if item is None or id(item) in seen:
            return
        seen.add(id(item))
        yield item
        try:
            children = item.childItems()
        except Exception:
            children = []
        for child in children or []:
            if child is not None:
                yield from _walk(child)

    vis = _visual_root(root)
    if vis is not None:
        yield from _walk(vis)
    qobj = root if isinstance(root, QObject) else vis
    if qobj is not None:
        try:
            found = qobj.findChildren(QObject)
        except Exception:
            found = []
        for child in found or []:
            if child is not None and id(child) not in seen:
                seen.add(id(child))
                yield child


def _to_target_item(obj):
    """Return a visual item for focus mapping when given a PageHandle/controller."""
    if obj is None:
        return None
    if hasattr(obj, "guide_rect"):
        return obj
    if hasattr(obj, "mapTo") or hasattr(obj, "mapToItem"):
        return obj
    ball = getattr(obj, "ball", None)
    if ball is not None and hasattr(ball, "mapToItem"):
        return ball
    item = _visual_root(obj)
    return item if item is not None else obj


def _to_window(obj):
    if obj is None:
        return None
    getter = getattr(obj, "window", None)
    if callable(getter):
        try:
            win = getter()
            if win is not None:
                return win
        except Exception:
            pass
    vis = _visual_root(obj)
    if vis is not None and hasattr(vis, "window"):
        try:
            return vis.window()
        except Exception:
            pass
    host = getattr(obj, "host", None) or getattr(obj, "_host", None)
    if host is not None and host is not obj and hasattr(host, "window"):
        return host.window()
    return None


def _iter_bfs(root_item):
    queue = [root_item]
    seen = set()
    while queue:
        item = queue.pop(0)
        if item is None or id(item) in seen:
            continue
        seen.add(id(item))
        yield item
        try:
            children = item.childItems()
        except Exception:
            children = []
        for child in children or []:
            if child is not None:
                queue.append(child)


def _search_items(root):
    vis = _visual_root(root)
    if vis is not None:
        yield from _iter_bfs(vis)
    qobj = root if isinstance(root, QObject) else None
    if qobj is not None:
        for child in qobj.findChildren(QObject):
            if child is not None:
                yield child


def _find_button(root, label: str, fallback=None):
    """在 root(必要时扩大到主窗口)里找文本/objectName 匹配的按钮。"""
    label = (label or "").strip()
    scopes = [root]
    if fallback is not None and fallback is not root:
        scopes.append(fallback)
    for scope in scopes:
        for b in _search_items(scope):
            name = _object_name(b).strip()
            reader = getattr(b, "text", None)
            if callable(reader):
                try:
                    txt = (reader() or "").strip()
                except TypeError:
                    txt = ""
            else:
                prop = b.property("text") if hasattr(b, "property") else None
                txt = prop.strip() if isinstance(prop, str) else ""
            if txt == label or name == label or (label and txt and label in txt):
                return _to_target_item(b)
    return None


def _find_by_objectname(root, name: str, fallback=None):
    if _object_name(root) == name:
        return root
    scopes = [root]
    if fallback is not None and fallback is not root:
        scopes.append(fallback)
    for scope in scopes:
        for w in _search_items(scope):
            if _object_name(w) == name:
                return _to_target_item(w)
    return None


def _auto_switch_container(target, top):
    """确保目标控件可见:沿 parent 链把所有 QStackedWidget 切到「包含目标(或其祖先)」的页。

    不依赖容器有 switch_to 方法(如 DownloadTab 只有 menu+stack,没有 switch_to):
    目标是某 QStackedWidget 的页面(或页面内后代)时,就把该 stack 切到那一页,
    这样引导遮罩能框到**真正显示**的控件,而不是首页/错误页/隐藏页。"""
    if target is None:
        return
    # 收集 target → top 的祖先链
    chain = []
    w = target
    while w is not None and w is not top:
        chain.append(w)
        w = getattr(w, "parentWidget", lambda: None)() if hasattr(w, "parentWidget") else None
    if w is not None:
        chain.append(w)   # top 本身
    # 对链上每个 QStackedWidget:把包含下一个节点(或其祖先)的页设为当前页
    for i, cur_w in enumerate(chain):
        parent = chain[i + 1] if i + 1 < len(chain) else None
        if parent is None or not all(callable(getattr(parent, name, None))
                                     for name in ("count", "widget", "currentIndex", "setCurrentIndex")):
            continue
        for j in range(parent.count()):
            page = parent.widget(j)
            if page is cur_w or _is_descendant(cur_w, page):
                if parent.currentIndex() != j:
                    switched = False
                    # 优先走容器自身的 switch_to(保持左菜单高亮 / 触发 maybe_auto_load 等副作用)
                    container = parent.parentWidget()
                    if container is not None and hasattr(container, "switch_to"):
                        try:
                            container.switch_to(j)
                            switched = True
                        except Exception:
                            pass
                    # 其次:容器只有 menu(如 DownloadTab 的 QListWidget → _switch_panel),用它同步高亮
                    if not switched and container is not None:
                        menu = getattr(container, "menu", None)
                        if menu is not None and hasattr(menu, "setCurrentRow"):
                            try:
                                menu.setCurrentRow(j)
                                switched = True
                            except Exception:
                                pass
                    if not switched:
                        parent.setCurrentIndex(j)
                break


def _is_descendant(widget, ancestor):
    """widget 是否是 ancestor 的后代(沿 parent 链上溯)。"""
    w = getattr(widget, "parentWidget", lambda: None)() if widget else None
    while w is not None:
        if w is ancestor:
            return True
        w = getattr(w, "parentWidget", lambda: None)() if hasattr(w, "parentWidget") else None
    return False


def resolve(main_window, route):
    """按 route 逐级解析到目标控件。返回 (target_widget, top_widget) 或 (None, None)。
    top_widget = 目标控件所在的最顶层窗口/容器(引导遮罩挂它上面)。

    解析完若目标在某个「左菜单+右面板」容器(如 ResourceCenter / CenterShell)内部,
    会自动把该容器的右侧堆叠页切到目标所在页,保证目标控件是**可见**的
    (否则引导遮罩会框在首页/错误的页上)。"""
    cur = main_window
    for seg in route:
        if not isinstance(seg, (list, tuple)) or len(seg) != 2:
            continue
        typ, key = seg[0], seg[1]
        if typ == "status_ball":
            cur = main_window.dl_indicator
        elif typ == "workspace_nav":
            cur = main_window.main_tabs.navigation
        elif typ == "maintab":
            tabs = getattr(main_window, "main_tabs", None)
            if tabs is None:
                return None, None
            idx = -1
            for i in range(tabs.count()):
                if tabs.tabText(i) == key:
                    idx = i
                    break
            if idx < 0:
                # 也允许按 widget 的 objectName 匹配
                for i in range(tabs.count()):
                    if _object_name(tabs.widget(i)) == key:
                        idx = i
                        break
            if idx < 0:
                from launcher_app.core.i18n import t
                if key == t("SETTINGS") and hasattr(main_window, "settings_center"):
                    main_window.open_settings()
                    cur = main_window.settings_center
                    cur.shell.switch_by_label(t("SYSTEM"))
                    continue
                return None, None
            if hasattr(tabs, "navigate"):
                tabs.navigate(idx)
            else:
                tabs.setCurrentIndex(idx)
            cur = tabs.widget(idx)
        elif typ == "btn":
            cur = _find_button(cur, key, fallback=main_window)
            if cur is None:
                return None, None
        elif typ == "widgetname":
            cur = _find_by_objectname(cur, key, fallback=main_window)
            if cur is None:
                return None, None
        elif typ == "rcswitch":
            # 切当前控件(如 ResourceCenter)内部堆叠页,再取其当前页作为下一步目标
            if hasattr(cur, "switch_to"):
                cur.switch_to(int(key))
            cur = cur.stack.currentWidget() if hasattr(cur, "stack") else cur
            # Shared-scene centers may return a legacy QWidget page handle.
            cur = getattr(cur, "widget", cur)
            controller = getattr(cur, "_controller", None)
            if controller is not None:
                cur = controller
        else:
            return None, None
    # 目标控件所在的最顶层窗口(引导遮罩挂它上面)
    top = _to_window(cur)
    # 自动把「左菜单+右面板」容器的内部堆叠页,切到目标控件所在页(让目标可见)
    try:
        _auto_switch_container(cur, top)
    except Exception:
        pass
    return _to_target_item(cur), top
