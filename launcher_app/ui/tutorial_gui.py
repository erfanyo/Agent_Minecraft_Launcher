# -*- coding: utf-8 -*-
"""
新手教程通用渲染器:读 tutorial_content 里的数据,左边页面列表 + 右边说明正文。

**模块化**:这个渲染器不关心具体界面/按钮,只按数据渲染(位置 / 控件名 / 作用)。
UI 以后怎么改,只要更新 tutorial_content.py 的数据,渲染器这里不用动。
"""
import re

from launcher_app.core.i18n import t
from launcher_app.ui.tutorial_content import get_concepts, get_pages
from launcher_app.ui.workspace.quick_dialog import QuickDialog


def _md(text: str) -> str:
    """轻量 markdown → html:先转义 <>&,再把 **加粗** 转成 <b>,换行转 <br>。"""
    text = (text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    return text.replace("\n", "<br>")


def _concept_html() -> str:
    parts = ["<h2 style='margin:0 0 10px 0;'>&#128218; 基本概念(先看这个)</h2>"]
    for title, body in get_concepts():
        parts.append(
            f"<div style='margin:0 0 12px 0; padding-bottom:8px; "
            f"border-bottom:1px solid #2a3240;'>"
            f"<div style='font-weight:bold; font-size:14px;'>{_md(title)}</div>"
            f"<div style='font-size:13px; line-height:1.6;'>{_md(body)}</div>"
            f"</div>")
    return "".join(parts)


def _page_html(title: str, intro: str, items: list) -> str:
    parts = [f"<h2 style='margin:0 0 6px 0;'>&#128218; {_md(title)}</h2>"]
    if intro:
        parts.append(f"<p style='margin:0 0 12px 0;'>{_md(intro)}</p>")
    for where, label, what in items:
        parts.append(
            f"<div style='margin:0 0 10px 0; padding-bottom:8px; "
            f"border-bottom:1px solid #2a3240;'>"
            f"<div style='font-size:12px;'>{_md(where)}</div>"
            f"<div style='font-weight:bold; font-size:14px;'>{_md(label)}</div>"
            f"<div style='font-size:13px; line-height:1.6;'>{_md(what)}</div>"
            f"</div>")
    return "".join(parts)


class TutorialDialog(QuickDialog):
    def __init__(self, parent=None):
        pages = [dict(title=t("BASICS"), body=_concept_html())]
        for page in get_pages():
            pages.append(dict(title=page["title"], body=_page_html(page["title"], page.get("intro", ""), page["items"])))
        super().__init__(parent, "Tutorial.qml", t("BEGINNER_TUTORIAL"), (780, 640), dict(
            pages=pages, labels=dict(tip=t("READ_ONLY_GUIDE_WHAT_EACH_CONTROL_DOES"), close=t("关闭"))))
