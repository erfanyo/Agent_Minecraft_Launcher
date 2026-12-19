from launcher_app.core.changelog import changelog_rows, parse_changelog_text


def test_changelog_rows_preserve_structure_and_escape_rich_text():
    entries = parse_changelog_text(
        "## [v1.2.0] - 2026-12-05\n"
        "### 界面\n"
        "- 原生 **列表** <安全>\n"
        "- 第二项\n"
        "## [未发布]\n"
        "- 无分组条目\n"
    )
    assert changelog_rows(entries) == [
        {"kind": "version", "text": "v1.2.0", "date": "2026-12-05"},
        {"kind": "group", "text": "界面", "date": ""},
        {"kind": "item", "text": "原生 <b>列表</b> &lt;安全&gt;", "date": ""},
        {"kind": "item", "text": "第二项", "date": ""},
        {"kind": "version", "text": "未发布", "date": ""},
        {"kind": "item", "text": "无分组条目", "date": ""},
    ]


def test_empty_changelog_has_no_native_rows():
    assert changelog_rows(None) == []
    assert changelog_rows([]) == []
