# -*- coding: utf-8 -*-
"""
Mod 依赖网络：Qt Quick Canvas 绘制节点和边，保留力导向布局、拖拽平移与滚轮缩放。

数据来自 mod_deps.build_graph()（离线解析 jar 元数据），图页既可嵌入任务场景，
也可作为非模态独立窗口使用；布局与筛选逻辑不依赖具体宿主。
"""
import math

from PySide6.QtCore import QObject, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF

import launcher_app.resources.mod_deps as md


# 节点/边配色
_NODE_COL = {"normal": QColor("#4A90D9"), "disabled": QColor("#9AA0A6"),
             "optional": QColor("#737B86"), "missing": QColor("#E05B5B")}
_EDGE_COL = {
    md.REQUIRED: (QColor("#6E8FBF"), Qt.PenStyle.SolidLine),
    md.OPTIONAL: (QColor("#9AA0A6"), Qt.PenStyle.DashLine),
    md.INCOMPATIBLE: (QColor("#E05B5B"), Qt.PenStyle.DashLine),
}
_ARROW_LEN = 10.0
_PAD = 86.0


def _node_label_lines(text: str, font: QFont, max_text_width: float = 184.0) -> list[str]:
    """把较长 Mod 名按字符宽度拆为最多两行，保留 tooltip 作为极长名称兜底。"""
    text = text or "(未命名 Mod)"
    fm = QFontMetricsF(font)
    if fm.horizontalAdvance(text) <= max_text_width:
        return [text]
    lines, current = [], ""
    for char in text:
        candidate = current + char
        if current and fm.horizontalAdvance(candidate) > max_text_width:
            lines.append(current)
            current = char
            if len(lines) == 1:
                continue
            break
        current = candidate
    if len(lines) < 2 and current:
        lines.append(current)
    # 两行仍放不下时，第二行省略；完整名称始终可通过 tooltip 查看。
    consumed = sum(len(line) for line in lines)
    if consumed < len(text):
        lines[-1] = fm.elidedText(text[len(lines[0]):], Qt.TextElideMode.ElideRight, max_text_width)
    return lines[:2]


def _node_size(node: md.ModNode, font: QFont) -> tuple[float, float]:
    fm = QFontMetricsF(font)
    lines = _node_label_lines(node.name, font)
    width = max(76.0, max(fm.horizontalAdvance(line) for line in lines) + 18.0)
    return min(width, 202.0), max(28.0, len(lines) * math.ceil(fm.height()) + 10.0)


def _fit_positions_to_scene(pos: dict, sizes: dict) -> tuple[dict, float, float]:
    """按实际布局范围扩展场景并平移到正坐标，避免把外圈节点硬挤到边界。"""
    if not pos:
        return {}, 900.0, 620.0
    min_x = min(x - sizes.get(nid, (90.0, 30.0))[0] / 2 for nid, (x, _y) in pos.items())
    max_x = max(x + sizes.get(nid, (90.0, 30.0))[0] / 2 for nid, (x, _y) in pos.items())
    min_y = min(y - sizes.get(nid, (90.0, 30.0))[1] / 2 for nid, (_x, y) in pos.items())
    max_y = max(y + sizes.get(nid, (90.0, 30.0))[1] / 2 for nid, (_x, y) in pos.items())
    shifted = {nid: (x - min_x + _PAD, y - min_y + _PAD) for nid, (x, y) in pos.items()}
    return shifted, max(900.0, max_x - min_x + 2 * _PAD), max(620.0, max_y - min_y + 2 * _PAD)


def _has_overlaps(pos: dict, nodes: list, sizes: dict) -> bool:
    for i, a in enumerate(nodes):
        for b in nodes[i + 1:]:
            aw, ah = sizes.get(a, (90.0, 30.0)); bw, bh = sizes.get(b, (90.0, 30.0))
            if abs(pos[a][0] - pos[b][0]) < (aw + bw) / 2 + 8 and \
               abs(pos[a][1] - pos[b][1]) < (ah + bh) / 2 + 8:
                return True
    return False


def _separate_overlaps(pos: dict, nodes: list, sizes: dict, width: float, height: float) -> None:
    """布局收敛后的局部矩形避让，不改变网络整体的力导向结构。"""
    for _ in range(260):
        moved = False
        delta = {nid: [0.0, 0.0] for nid in nodes}
        for i, a in enumerate(nodes):
            for j in range(i + 1, len(nodes)):
                b = nodes[j]
                aw, ah = sizes.get(a, (90.0, 30.0)); bw, bh = sizes.get(b, (90.0, 30.0))
                dx, dy = pos[a][0] - pos[b][0], pos[a][1] - pos[b][1]
                ox = (aw + bw) / 2 + 10.0 - abs(dx)
                oy = (ah + bh) / 2 + 10.0 - abs(dy)
                if ox <= 0 or oy <= 0:
                    continue
                moved = True
                # 沿原有连心线微调，不按固定横纵轴塞成方格。
                distance = math.hypot(dx, dy)
                if distance < 0.01:
                    angle = (i * 0.618 + j * 1.732) % (2 * math.pi)
                    ux, uy = math.cos(angle), math.sin(angle)
                else:
                    ux, uy = dx / distance, dy / distance
                push = min(max(ox, oy) / 2 + 0.35, 12.0)
                delta[a][0] += ux * push; delta[a][1] += uy * push
                delta[b][0] -= ux * push; delta[b][1] -= uy * push
        for nid in nodes:
            pos[nid][0] += delta[nid][0]
            pos[nid][1] += delta[nid][1]
        if not moved:
            break
    # 极密组件仍有少量碰撞时整体等比松开，而不是退化成方格；边的相对关系保留。
    for _ in range(8):
        if not _has_overlaps(pos, nodes, sizes):
            break
        cx = sum(pos[n][0] for n in nodes) / max(len(nodes), 1)
        cy = sum(pos[n][1] for n in nodes) / max(len(nodes), 1)
        for nid in nodes:
            pos[nid][0] = cx + (pos[nid][0] - cx) * 1.13
            pos[nid][1] = cy + (pos[nid][1] - cy) * 1.13


def _force_layout(nodes: list, edges: list, width: float, height: float,
                  sizes: dict | None = None, iterations: int = 150) -> dict:
    """轻量力导向布局(Fruchterman-Reingold 简化):返回 {mod_id: (x, y)}。
    初始按圆周分布(确定性),迭代松弛后回缩到边界。少数节点也稳定。"""
    n = len(nodes)
    if n == 0:
        return {}
    if n == 1:
        return {nodes[0]: (width / 2, height / 2)}
    cx, cy = width / 2, height / 2
    r = min(width, height) * 0.4
    pos = {}
    for i, nid in enumerate(nodes):
        ang = 2 * math.pi * i / n
        pos[nid] = [cx + r * math.cos(ang), cy + r * math.sin(ang)]
    sizes = sizes or {}
    k = math.sqrt(width * height / n) * 0.92  # 理想边长
    temperature = k * 0.18
    for _ in range(iterations):
        disp = {nid: [0.0, 0.0] for nid in nodes}
        # 斥力
        for i in range(n):
            a = nodes[i]
            for j in range(i + 1, n):
                b = nodes[j]
                dx, dy = pos[a][0] - pos[b][0], pos[a][1] - pos[b][1]
                # 节点不是点：把标签矩形的半宽/半高也算进最小间距。
                aw, ah = sizes.get(a, (90.0, 30.0)); bw, bh = sizes.get(b, (90.0, 30.0))
                need_x, need_y = (aw + bw) / 2 + 16.0, (ah + bh) / 2 + 14.0
                if abs(dx) < need_x and abs(dy) < need_y:
                    # 已重叠时沿更容易分开的轴额外推开，专门解决边缘节点相压。
                    if need_x - abs(dx) < need_y - abs(dy):
                        ux, uy = (1.0 if dx >= 0 else -1.0), 0.0
                    else:
                        ux, uy = 0.0, (1.0 if dy >= 0 else -1.0)
                    push = min(k * 0.42, 70.0)
                    disp[a][0] += ux * push; disp[a][1] += uy * push
                    disp[b][0] -= ux * push; disp[b][1] -= uy * push
                d = max(math.hypot(dx, dy), math.hypot(need_x, need_y) * 0.52, 0.01)
                f = k * k / d
                raw_d = math.hypot(dx, dy) or 0.01
                ux, uy = dx / raw_d, dy / raw_d
                disp[a][0] += ux * f; disp[a][1] += uy * f
                disp[b][0] -= ux * f; disp[b][1] -= uy * f
        # 引力(沿边)
        for (sa, sb) in edges:
            dx, dy = pos[sa][0] - pos[sb][0], pos[sa][1] - pos[sb][1]
            d = math.hypot(dx, dy) or 0.01
            f = d * d / k
            ux, uy = dx / d, dy / d
            disp[sa][0] -= ux * f; disp[sa][1] -= uy * f
            disp[sb][0] += ux * f; disp[sb][1] += uy * f
        # 应用 + 逐步冷却：早期先拉开，后期收敛，不会无限向外发散。
        for nid in nodes:
            # 轻微向心力，避免所有外围节点长期撞在硬边界上排成一堵墙。
            disp[nid][0] += (cx - pos[nid][0]) * 0.08
            disp[nid][1] += (cy - pos[nid][1]) * 0.08
            dx, dy = disp[nid]
            d = math.hypot(dx, dy) or 0.01
            step = min(d, temperature)
            pos[nid][0] += dx / d * step
            pos[nid][1] += dy / d * step
        temperature *= 0.94
    _separate_overlaps(pos, nodes, sizes, width, height)
    return {nid: (pos[nid][0], pos[nid][1]) for nid in nodes}


class ModDependencyGraphDialog(QObject):
    """Quick graph controller embedded in Mod resources or a standalone window."""
    def __init__(self, inst_id, graph, parent=None, resources=None):
        super().__init__()
        from launcher_app.ui.workspace.quick_surface import QuickSurface
        self._owner_context = parent
        self._resources = resources
        self._standalone = resources is None
        self.instance_directory = ""
        self.graph, self.instance, self.focus = graph, inst_id, ""
        font = QFont()
        font.setPointSize(9)
        sizes = {key: _node_size(node,font) for key,node in graph.nodes.items()}
        pairs = [(e.source,e.target) for e in graph.edges if e.source in sizes and e.target in sizes and e.source != e.target]
        scale = math.sqrt(max(1,len(sizes)))
        pos = _force_layout(list(sizes), pairs, max(1000,int(scale*185)), max(700,int(scale*140)), sizes)
        pos, width, height = _fit_positions_to_scene(pos,sizes)
        self.nodes = {}
        for key,node in graph.nodes.items():
            x,y = pos[key]
            w,h = sizes[key]
            state = "missing" if node.missing else "optional" if node.placeholder else "normal" if node.enabled else "disabled"
            self.nodes[key] = dict(key=key,x=x,y=y,w=w,h=h,lines=_node_label_lines(node.name,font),color=_NODE_COL[state].name())
        self.edges = [e for e in graph.edges if e.source in sizes and e.target in sizes and e.source != e.target]
        properties = {"graphWidth":width,"graphHeight":height}
        if self._standalone:
            self._surface = QuickSurface("ModGraph.qml", properties, None)
            self._surface.setWindowFlag(Qt.WindowType.Window, True)
            self._surface.setWindowTitle("Mod 依赖分析 — " + inst_id)
            self._surface.resize(1180, 760)
            self.root = self._surface.rootObject()
        else:
            self._surface = resources
            self.root = resources.create_mod_graph(properties)
        self.setParent(self._surface)
        self.root.optionalChanged.connect(self.refresh)
        self.root.focusOnlyChanged.connect(self.refresh)
        self.root.find.connect(self.find)
        self.root.pick.connect(self.pick)
        self.refresh()

    def rootObject(self):
        return self.root

    def findChild(self, *args):
        return self.root.findChild(*args)

    def property(self, name):
        return self.instance_directory if name == "instanceDirectory" else self.root.property(name)

    def setProperty(self, name, value):
        if name == "instanceDirectory":
            self.instance_directory = value
            return True
        return self.root.setProperty(name, value)

    def window(self):
        return self._surface.window()

    def parentWidget(self):
        return self._surface.parentWidget()

    def isVisible(self):
        if self._standalone:
            return self._surface.isVisible()
        return self._surface.isVisible() and self._resources.root.property("graphVisible")

    def setVisible(self, visible):
        if self._standalone:
            self._surface.setVisible(visible)
        else:
            self._resources.root.setProperty("graphVisible", bool(visible))

    def show(self):
        self.setVisible(True)

    def hide(self):
        self.setVisible(False)

    def raise_(self):
        self.window().raise_()

    def activateWindow(self):
        self.window().activateWindow()

    def close(self):
        if self._standalone:
            self._surface.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
            self._surface.close()
        else:
            self.hide()

    def refresh(self):
        edges = [e for e in self.edges if self.root.property("optional") or e.type != md.OPTIONAL]
        ends = {e.target for e in edges}
        self.visible = {k for k,n in self.graph.nodes.items() if not n.placeholder or k in ends}
        if self.focus not in self.visible:
            self.focus = ""
        neighbors = {self.focus}
        for e in edges:
            if self.focus in (e.source,e.target):
                neighbors.update((e.source,e.target))
        only = self.root.property("focusOnly")
        rows = []
        for key,node in self.nodes.items():
            if key in self.visible and (not only or not self.focus or key in neighbors):
                rows.append(dict(node,alpha=1 if not self.focus or key in neighbors else .18))
        lines = []
        for e in edges:
            near = not self.focus or self.focus in (e.source,e.target)
            if only and not near:
                continue
            a,b = self.nodes[e.source],self.nodes[e.target]
            lines.append(dict(x=a["x"],y=a["y"],tx=b["x"],ty=b["y"],color=_EDGE_COL[e.type][0].name(),
                              dash=e.type!=md.REQUIRED,alpha=1 if near else .1))
        self.root.setProperty("nodes",rows)
        self.root.setProperty("edges",lines)
        missing = sum(self.graph.nodes[k].missing for k in self.visible)
        self.root.setProperty("summary",f"{self.instance} · {len(rows)} 个节点 · {len(lines)} 条依赖关系 · {missing} 个缺失依赖")

    def pick(self,key):
        self.focus = key if key in self.visible else ""
        self.refresh()
        node = self.graph.nodes.get(self.focus)
        self.root.setProperty("message", f"{node.name} · {node.mod_id} · {node.version} · {node.file}" if node else "")
        if node:
            pt = self.nodes[key]
            self.root.center.emit(pt["x"],pt["y"])

    def find(self,query):
        term = query.strip().casefold()
        if term:
            for key,node in self.graph.nodes.items():
                if key in self.visible and (term in key.casefold() or term in node.name.casefold()):
                    self.pick(key)
                    return
            self.root.setProperty("message","没找到：" + query)


def open_mod_dependency_graph(inst_id, graph, instance_directory, parent=None, resources=None):
    """Show the graph inside an instance's Mod page, with a standalone fallback."""
    import os

    normalized = os.path.normcase(os.path.abspath(instance_directory))
    graphs = getattr(parent, "_mod_dependency_graphs", {}) if parent is not None else {}
    previous = graphs.get(normalized)
    if isinstance(previous, ModDependencyGraphDialog):
        previous.show()
        if resources is None:
            previous.raise_()
            previous.activateWindow()
        return previous

    dialog = ModDependencyGraphDialog(inst_id, graph, parent, resources=resources)
    dialog.setProperty("instanceDirectory", normalized)
    if parent is not None:
        graphs[normalized] = dialog
        parent._mod_dependency_graphs = graphs
        dialog.destroyed.connect(
            lambda *_: graphs.pop(normalized, None) if graphs.get(normalized) is dialog else None)
    dialog.show()
    return dialog
