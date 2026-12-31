# -*- coding: utf-8 -*-
"""对话流的数据模型与 Qt Quick 宿主。

Python 只负责把归档/工具结果整理成结构化消息；正文由 ``AiChatHistory.qml``
的原生 ``ListView`` 和 delegate 绘制，不再拼接或注入 HTML。

- ``ChatEntry``         一次展示的数据，兼容旧归档的元组格式。
- ``message_row``       纯函数：消息 + 展开状态 → QML 角色数据。
- ``ChatMessageModel``  增量更新的列表模型，流式回答只刷新变化的行。
- ``ChatView``          Qt Quick 对话视图，连接聊天、任务和归档页面。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Iterable

from PySide6.QtCore import (QAbstractListModel, QByteArray, QModelIndex, Property,
                            QObject, Qt, Signal)

from launcher_app.core.i18n import t


# ---------------- 数据模型 ----------------
@dataclass
class ChatEntry:
    """对话流里的一条展示条目。

    ``kind`` 决定 delegate 分支。``to_dict`` / ``from_any`` 用于会话归档，
    并兼容旧归档里的裸元组格式。
    """

    kind: str
    text: str = ""
    # kind == "tool"
    tool_id: int = 0
    name: str = ""
    args: dict = field(default_factory=dict)
    result: str = ""
    # kind == "table"
    title: str = ""
    columns: list = field(default_factory=list)
    rows: list = field(default_factory=list)

    def to_dict(self) -> dict:
        data: dict[str, Any] = {"kind": self.kind}
        if self.kind == "tool":
            data.update(id=self.tool_id, name=self.name, args=self.args,
                        result=self.result)
        elif self.kind == "table":
            data.update(title=self.title, columns=list(self.columns),
                        rows=[list(r) for r in self.rows])
        else:
            data["text"] = self.text
        return data

    @classmethod
    def from_any(cls, value) -> "ChatEntry | None":
        """接受 ChatEntry / dict / 旧元组，无法识别时返回 None。"""
        if isinstance(value, cls):
            return value
        if isinstance(value, dict):
            kind = value.get("kind")
            if kind == "tool":
                return cls(kind="tool", tool_id=int(value.get("id") or 0),
                           name=str(value.get("name") or ""),
                           args=value.get("args") or {},
                           result=str(value.get("result") or ""))
            if kind == "table":
                return cls(kind="table", title=str(value.get("title") or ""),
                           columns=list(value.get("columns") or []),
                           rows=[list(r) for r in (value.get("rows") or [])])
            if kind in ("system", "user", "ai", "amcl"):
                return cls(kind=kind, text=str(value.get("text") or ""))
            return None
        if isinstance(value, tuple) and value:
            kind = value[0]
            if kind in ("system", "user", "ai", "amcl") and len(value) >= 2:
                return cls(kind=kind, text=str(value[1]))
            if kind == "tool" and len(value) >= 5:
                return cls(kind="tool", tool_id=int(value[1]), name=str(value[2]),
                           args=value[3] or {}, result=str(value[4]))
        return None

    @property
    def plain_text(self) -> str:
        """该条目的纯文本形态，用于存档标题、日志和查询。"""
        if self.kind == "tool":
            return f"[工具 {self.name}] {self.result}"
        if self.kind == "table":
            return table_to_text(self.title, self.columns, self.rows)
        return self.text


def coerce_entries(values: Iterable) -> list[ChatEntry]:
    """把混合来源（旧元组/新数据类/dict）统一成 ChatEntry 列表。"""
    out = []
    for value in values or []:
        entry = ChatEntry.from_any(value)
        if entry is not None:
            out.append(entry)
    return out


# ---------------- 纯文本与表格 ----------------
def is_long_ai(text: str) -> bool:
    """答案是否值得折叠：多行，或单行超过一定长度。"""
    stripped = (text or "").strip()
    if not stripped:
        return False
    if "\n" in stripped:
        return True
    return len(stripped) > 130


def ai_summary(text: str, width: int = 90) -> str:
    """长回答的折叠摘要：取第一行，超宽截断加省略号。"""
    first = (text or "").strip().split("\n", 1)[0].strip()
    if len(first) > width:
        return first[:width - 1].rstrip() + "…"
    return first


def table_to_text(title: str, columns: list, rows: list) -> str:
    """同一份表格数据的纯文本形态，交给模型、日志和全选复制使用。"""
    columns = [str(c) for c in (columns or [])]
    rows = [list(r) for r in (rows or [])]
    lines = []
    if title:
        lines.append(title)
    if columns:
        lines.append(" | ".join(columns))
        lines.append("-+-".join("-" * len(c) for c in columns))
    for row in rows:
        lines.append(" | ".join(str(c) for c in row))
    return "\n".join(lines)


def _split_md_row(line: str) -> list:
    """拆一行 ``| a | b |``，丢弃首尾竖线产生的空单元格。"""
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _is_md_separator(line: str) -> bool:
    """判定 ``|---|---|`` 这种分隔行。"""
    stripped = line.strip()
    if not stripped.startswith("|"):
        return False
    body = stripped.strip("|").strip()
    if not body or "-" not in body:
        return False
    return all(set(cell.strip()) <= set("-: ") and "-" in cell
               for cell in body.split("|"))


def parse_markdown_tables(text: str) -> list:
    """从文本里提取 Markdown 表格 → [(title, columns, rows), ...]。

    模型侧继续使用规整纯文本；QML 收到结构化行列后用原生网格绘制。
    识别失败时返回空列表，正文仍按纯文本完整展示。
    """
    lines = (text or "").split("\n")
    found = []
    index = 0
    while index < len(lines) - 1:
        header, separator = lines[index], lines[index + 1]
        if "|" not in header or not _is_md_separator(separator):
            index += 1
            continue
        columns = _split_md_row(header)
        if not columns:
            index += 1
            continue
        body = []
        cursor = index + 2
        while cursor < len(lines) and "|" in lines[cursor] and lines[cursor].strip():
            cells = _split_md_row(lines[cursor])
            if len(cells) < len(columns):
                cells += [""] * (len(columns) - len(cells))
            body.append(cells[:len(columns)])
            cursor += 1
        title = ""
        if index > 0:
            previous = lines[index - 1].strip()
            if previous and "|" not in previous:
                title = previous
        found.append((title, columns, body))
        index = cursor
    return found


def table_segment(title: str, columns: list, rows: list) -> dict:
    """生成原生表格 delegate 使用的行列与扁平单元格。"""
    columns = [str(c) for c in (columns or [])]
    rows = [list(r) for r in (rows or [])]
    if not columns and not rows:
        return {"kind": "table", "title": "", "columnCount": 0,
                "columns": [], "rows": [], "cells": []}
    if not columns:
        columns = [f"列{i + 1}" for i in range(len(rows[0]) if rows else 0)]
    cells = [{"text": column, "header": True, "alternate": False}
             for column in columns]
    for index, row in enumerate(rows):
        padded = list(row) + [""] * max(0, len(columns) - len(row))
        for value in padded[:len(columns)]:
            cells.append({"text": str(value), "header": False,
                          "alternate": index % 2 == 0})
    return {"kind": "table", "title": str(title or ""),
            "columnCount": len(columns), "columns": columns, "rows": rows,
            "cells": cells}


def text_segments(text: str) -> list[dict]:
    """把普通文本和内嵌 Markdown 表格拆成 QML 原生 segment。"""
    text = str(text or "")
    lines = text.split("\n")
    tables = parse_markdown_tables(text)
    if not tables:
        return [{"kind": "text", "text": text}] if text else []

    spans = []
    consumed = set()
    for title, columns, rows in tables:
        for start in range(len(lines) - 1):
            if start in consumed or "|" not in lines[start]:
                continue
            if _split_md_row(lines[start]) != columns:
                continue
            if not _is_md_separator(lines[start + 1]):
                continue
            end = start + 2 + len(rows)
            spans.append((start, end, title, columns, rows))
            consumed.update(range(start, min(end, len(lines))))
            break

    segments = []
    position = 0
    for start, end, title, columns, rows in sorted(spans):
        body = "\n".join(lines[position:start]).strip("\n")
        if body.strip():
            segments.append({"kind": "text", "text": body})
        segments.append(table_segment(title, columns, rows))
        position = end
    tail = "\n".join(lines[position:]).strip("\n")
    if tail.strip():
        segments.append({"kind": "text", "text": tail})
    return segments


def _segments_text(segments: list[dict]) -> str:
    parts = []
    for segment in segments:
        if segment["kind"] == "table":
            value = table_to_text(segment["title"], segment["columns"], segment["rows"])
        else:
            value = segment["text"]
        if value:
            parts.append(value)
    return "\n".join(parts)


def _tool_level(level_of: Callable[[int], int] | None, tool_id: int) -> int:
    try:
        level = (level_of or (lambda _tid: 0))(tool_id)
        return max(0, int(level or 0))
    except (TypeError, ValueError):
        return 0


def message_row(entry: ChatEntry, index: int, *,
                tool_level: Callable[[int], int] | None = None,
                expanded_ai: set | None = None) -> dict:
    """把一条消息转换成 QML 角色；返回值不包含 HTML。"""
    row = {"kind": entry.kind, "entryIndex": index, "label": "", "text": "",
           "segments": [], "action": "", "actionText": "", "plainText": ""}

    if entry.kind == "system":
        row.update(text=entry.text, plainText=entry.text)
        return row
    if entry.kind == "user":
        row.update(label="你", text=entry.text, plainText=entry.text)
        return row
    if entry.kind == "amcl":
        row.update(label="AMCL", text=entry.text, plainText=entry.text)
        return row
    if entry.kind == "ai":
        long = is_long_ai(entry.text)
        collapsed = long and index in (expanded_ai or set())
        segments = [] if collapsed else text_segments(entry.text)
        text = ai_summary(entry.text) if collapsed else ""
        row.update(label="AI", text=text, segments=segments,
                   action=f"ai:{index}" if long else "",
                   actionText=("[展开]" if collapsed else "[收起]") if long else "",
                   plainText=(text + ("…" if collapsed and text else ""))
                             if collapsed else _segments_text(segments))
        return row
    if entry.kind == "tool":
        level = _tool_level(tool_level, entry.tool_id)
        args_text = ", ".join(f"{k}={v}" for k, v in (entry.args or {}).items())[:60]
        args_text = args_text or "(无参数)"
        full = (entry.result or "").strip()
        header = f"🔧 工具 {entry.name}"
        segments = []
        if level >= 2:
            header += f"({args_text})\n  →"
            segments = text_segments(full)
            action_text = "[收起]"
        elif level == 1:
            preview = (full[:60].replace("\n", " ") + "…") if len(full) > 60 else full
            header += f"({args_text})\n  → {preview}"
            action_text = "[完整结果]"
        else:
            action_text = "[查看]"
        row.update(text=header, segments=segments, action=f"tool:{entry.tool_id}",
                   actionText=action_text,
                   plainText="\n".join(part for part in
                                       (header, _segments_text(segments)) if part))
        return row
    if entry.kind == "table":
        segment = table_segment(entry.title, entry.columns, entry.rows)
        segments = [segment] if segment["cells"] else []
        row.update(segments=segments, plainText=_segments_text(segments))
        return row
    return row


# ---------------- 原生列表模型 ----------------
class ChatMessageModel(QAbstractListModel):
    """把结构化消息暴露给 QML，并保留未变化行的 delegate 状态。"""

    plainTextChanged = Signal()
    _keys = ("kind", "entryIndex", "label", "text", "segments", "action",
             "actionText", "plainText")
    _first_role = int(Qt.ItemDataRole.UserRole) + 1
    _role_names = dict(enumerate((QByteArray(key.encode("utf-8")) for key in _keys),
                                 start=_first_role))
    _role_keys = dict(enumerate(_keys, start=_first_role))

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows: list[dict] = []

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._rows)

    def roleNames(self):
        return self._role_names

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self._rows):
            return None
        key = self._role_keys.get(role)
        return self._rows[index.row()].get(key) if key else None

    @Property(str, notify=plainTextChanged)
    def plainText(self):
        return "\n".join(row["plainText"] for row in self._rows if row["plainText"])

    def replace(self, entries: Iterable[ChatEntry], *,
                tool_level: Callable[[int], int] | None = None,
                expanded_ai: set | None = None) -> bool:
        rows = [message_row(entry, index, tool_level=tool_level,
                            expanded_ai=expanded_ai)
                for index, entry in enumerate(entries)]
        if rows == self._rows:
            return False

        old_plain = self.plainText
        common = min(len(self._rows), len(rows))
        for index in range(common):
            if self._rows[index] == rows[index]:
                continue
            self._rows[index] = rows[index]
            model_index = self.index(index, 0)
            self.dataChanged.emit(model_index, model_index)

        if len(self._rows) > len(rows):
            first = len(rows)
            self.beginRemoveRows(QModelIndex(), first, len(self._rows) - 1)
            del self._rows[first:]
            self.endRemoveRows()
        elif len(rows) > len(self._rows):
            first = len(self._rows)
            self.beginInsertRows(QModelIndex(), first, len(rows) - 1)
            self._rows.extend(rows[first:])
            self.endInsertRows()

        if self.plainText != old_plain:
            self.plainTextChanged.emit()
        return True


# ---------------- 显示部件 ----------------
def _transcript_properties(messages, window_chrome):
    from launcher_app.ai.assistant_ui import composer_labels, screenshot_labels
    from launcher_app.ai.quick_settings import properties as connection_properties
    from launcher_app.extensions.skill_manager import skill_panel_labels

    return {
            "transcriptModel": messages,
            "windowChrome": window_chrome,
            "windowLabels": {key: "" for key in (
                "chat", "archive", "tasks", "mode", "skills", "skillsTip",
                "pin", "unpin", "attach", "close")},
            "composerLabels": composer_labels(),
            "skillsLabels": skill_panel_labels(),
            "connectionLabels": connection_properties({})["labels"],
            "screenshotLabels": screenshot_labels(),
            "archiveLabels": {
                "hint": t("把当前对话存成会话,或从归档快速恢复(恢复后可继续提问,含工具过程)。"),
                "save": t("💾 存档当前"), "restore": t("↩ 恢复选中"), "remove": t("删 除"),
                "entries": t("条"), "empty": t("还没有归档会话。"),
            },
            "labels": {
                "pin": t("拖出图钉"), "pinTip": t("拖到对象上固定；也可以点一下，再点击目标。Esc 取消。"),
                "pinDetail": t("内容"), "pinHint": t("固定的内容会随消息发给当前模型。"),
                "skills": t("技能与可选功能…"), "skillsTip": t("管理 AI 技能、运行辅助和实验性工作流"),
                "welcome": t("你想让我们在 AMCL 中构建什么？"),
                "hint": t("可以从安装 Mod、整理实例或分析崩溃开始。"),
                "records": t("操作记录"), "undoSetting": t("撤销设置"),
                "copy": t("复制"), "all": t("全选"), "quote": t("引用并添加注释…"),
            },
        }


class ChatViewController:
    """Conversation model/controller methods shared by the floating and scene hosts."""

    def set_entries(self, entries: Iterable[ChatEntry], *,
                    tool_level: Callable[[int], int] | None = None,
                    expanded_ai: set | None = None) -> None:
        entries = coerce_entries(entries)
        try:
            self.messages.replace(entries, tool_level=tool_level,
                                  expanded_ai=expanded_ai)
        except Exception as exc:
            # 单条异常数据不应带走整个对话；仍以原生纯文本 delegate 降级。
            import sys
            print(f"[chat_view] 消息整理失败，降级为纯文本: {exc}", file=sys.stderr)
            fallback = [ChatEntry(kind="system", text=entry.plain_text)
                        for entry in entries]
            self.messages.replace(fallback)


class ChatScene(ChatViewController, QObject):
    """Conversation controller bound to an AiTranscript.qml root in another scene."""

    def __init__(self, host, root, messages, window_chrome=False):
        super().__init__(host)
        self._root = root
        self.messages = messages
        messages.setParent(self)
        self.form = root.findChild(QObject, "transcript")
        self.tools = root.findChild(QObject, "transcriptTools")

    def rootObject(self):
        return self._root

    def setFocus(self):
        self._root.forceActiveFocus()

    def hasFocus(self):
        method = getattr(self._root, "hasActiveFocus", None)
        if callable(method):
            return bool(method())
        return bool(self._root.property("activeFocus"))

    def isVisible(self):
        return bool(self._root.property("visible"))

    def quickWindow(self):
        window = getattr(self._root, "window", None)
        return window() if callable(window) else None

    def create_log_page(self, maximum_lines=20000):
        tasks = getattr(self, "tasks", None)
        return tasks.create_log(maximum_lines) if tasks is not None else None


def __getattr__(name):
    # The QQuickWidget ChatView is only needed by legacy callers/tests.
    if name != "ChatView":
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from launcher_app.ui.workspace.shared_wallpaper import SharedWallpaperSurface

    class ChatView(ChatViewController, SharedWallpaperSurface):
        """Shared, selectable conversation history for floating and focused editors."""

        def __init__(self, parent=None, *, window_chrome=False):
            messages = ChatMessageModel()
            super().__init__("AiTranscript.qml",
                             _transcript_properties(messages, window_chrome), parent)
            self.messages = messages
            messages.setParent(self)
            self.form = self.rootObject().findChild(QObject, "transcript")
            self.tools = self.rootObject().findChild(QObject, "transcriptTools")

        def hasFocus(self):
            # QQuickView hosts don't expose QWidget's hasFocus(); mirror ChatScene
            # by reporting whether the QML scene currently holds active focus.
            root = self.rootObject()
            method = getattr(root, "hasActiveFocus", None)
            if callable(method):
                return bool(method())
            return bool(root.property("activeFocus"))
    globals()["ChatView"] = ChatView
    return ChatView
