# -*- coding: utf-8 -*-
"""chat_view 数据模型单测：结构化消息，不再依赖 HTML 字符串。"""
import unittest

from PySide6.QtTest import QSignalSpy

from launcher_app.ai.chat_view import (ChatEntry, ChatMessageModel, ai_summary,
                       coerce_entries, is_long_ai, message_row,
                       parse_markdown_tables, table_segment, table_to_text,
                       text_segments)


class ChatEntryTests(unittest.TestCase):
    def test_round_trip_dict(self):
        entry = ChatEntry(kind="table", title="清单",
                          columns=["mod", "描述"], rows=[["create", "机械动力"]])
        again = ChatEntry.from_any(entry.to_dict())
        self.assertEqual(again.kind, "table")
        self.assertEqual(again.columns, ["mod", "描述"])
        self.assertEqual(again.rows, [["create", "机械动力"]])

    def test_legacy_tuple_is_still_readable(self):
        legacy = [("user", "你好"), ("ai", "在的"),
                  ("tool", 3, "list_mods", {"instance": "x"}, "ok")]
        entries = coerce_entries(legacy)
        self.assertEqual([e.kind for e in entries], ["user", "ai", "tool"])
        self.assertEqual(entries[2].tool_id, 3)
        self.assertEqual(entries[2].args, {"instance": "x"})

    def test_dict_entries_are_readable(self):
        entries = coerce_entries([{"kind": "system", "text": "启动"},
                                  {"kind": "tool", "id": 1, "name": "t",
                                   "args": {}, "result": "r"}])
        self.assertEqual([e.kind for e in entries], ["system", "tool"])

    def test_unknown_entries_are_dropped_not_crashing(self):
        self.assertEqual(coerce_entries([None, (), ("bogus",), 7]), [])

    def test_plain_text_for_tool_and_table(self):
        tool = ChatEntry(kind="tool", name="list_mods", result="a.jar")
        self.assertIn("a.jar", tool.plain_text)
        table = ChatEntry(kind="table", columns=["a"], rows=[["1"]])
        self.assertIn("a", table.plain_text)


class TableTests(unittest.TestCase):
    def test_table_segment_has_native_cells(self):
        table = table_segment("建议", ["mod", "描述"],
                              [["client.jar", "仅客户端"]])
        self.assertEqual(table["kind"], "table")
        self.assertEqual(table["columnCount"], 2)
        self.assertEqual(len(table["cells"]), 4)
        self.assertTrue(table["cells"][0]["header"])
        self.assertTrue(table["cells"][2]["alternate"])

    def test_empty_table_has_no_cells(self):
        self.assertEqual(table_segment("", [], [])["cells"], [])

    def test_cells_remain_plain_text(self):
        table = table_segment("", ["<b>"], [["<script>"]])
        self.assertEqual(table["cells"][0]["text"], "<b>")
        self.assertEqual(table["cells"][1]["text"], "<script>")

    def test_table_to_text(self):
        text = table_to_text("标题", ["mod", "描述"], [["a", "甲"]])
        self.assertIn("标题", text)
        self.assertIn("mod | 描述", text)
        self.assertIn("a | 甲", text)


class MessageRowTests(unittest.TestCase):
    def test_user_system_and_amcl_roles(self):
        user = message_row(ChatEntry(kind="user", text="你好"), 0)
        system = message_row(ChatEntry(kind="system", text="就绪"), 1)
        amcl = message_row(ChatEntry(kind="amcl", text="任务"), 2)
        self.assertEqual((user["label"], user["text"]), ("你", "你好"))
        self.assertEqual(system["text"], "就绪")
        self.assertEqual((amcl["label"], amcl["text"]), ("AMCL", "任务"))

    def test_tool_three_level_folding(self):
        entry = ChatEntry(kind="tool", tool_id=7, name="list_mods",
                          args={"instance": "x"}, result="R" * 200)
        level0 = message_row(entry, 0, tool_level=lambda _i: 0)
        self.assertEqual(level0["actionText"], "[查看]")
        self.assertNotIn("R" * 10, level0["text"])
        level1 = message_row(entry, 0, tool_level=lambda _i: 1)
        self.assertEqual(level1["actionText"], "[完整结果]")
        self.assertIn("…", level1["text"])
        level2 = message_row(entry, 0, tool_level=lambda _i: 2)
        self.assertEqual(level2["actionText"], "[收起]")
        self.assertIn("R" * 10, level2["plainText"])
        self.assertEqual(level2["action"], "tool:7")

    def test_long_ai_collapses_only_when_flagged(self):
        long_text = "\n".join(f"行{i}" for i in range(5))
        entry = ChatEntry(kind="ai", text=long_text)
        collapsed = message_row(entry, 2, expanded_ai={2})
        self.assertEqual(collapsed["actionText"], "[展开]")
        self.assertEqual(collapsed["action"], "ai:2")
        self.assertNotIn("行4", collapsed["plainText"])
        expanded = message_row(entry, 2, expanded_ai=set())
        self.assertEqual(expanded["actionText"], "[收起]")
        self.assertIn("行4", expanded["plainText"])

    def test_short_ai_has_no_toggle(self):
        row = message_row(ChatEntry(kind="ai", text="好的"), 0)
        self.assertEqual(row["action"], "")
        self.assertEqual(row["segments"], [{"kind": "text", "text": "好的"}])

    def test_markup_is_literal_plain_text_not_html(self):
        row = message_row(ChatEntry(kind="user", text="<img src=x onerror=y>"), 0)
        self.assertEqual(row["text"], "<img src=x onerror=y>")
        self.assertNotIn("&lt;", row["text"])

    def test_table_entry_uses_table_segment(self):
        row = message_row(ChatEntry(kind="table", title="清单",
                                    columns=["mod", "描述"],
                                    rows=[["a", "A"]]), 0)
        self.assertEqual(row["segments"][0]["kind"], "table")
        self.assertIn("清单", row["plainText"])

    def test_tool_level_none_from_dict_get_is_tolerated(self):
        entry = ChatEntry(kind="tool", tool_id=99, name="list_mods", result="ok")
        row = message_row(entry, 0, tool_level={}.get)
        self.assertEqual(row["actionText"], "[查看]")

    def test_tool_level_invalid_value_does_not_crash(self):
        entry = ChatEntry(kind="tool", tool_id=1, name="t", result="r")
        row = message_row(entry, 0, tool_level={1: "strange"}.get)
        self.assertEqual(row["actionText"], "[查看]")


class MarkdownTableTests(unittest.TestCase):
    SAMPLE = ("建议停用以下 Mod：\n"
              "| Mod | 描述 |\n"
              "| --- | --- |\n"
              "| [机械动力] create.jar | 机械动力,工业向核心 |\n"
              "| client.jar | 纯客户端,服务端会崩 |\n"
              "\n以上仅供参考。")

    def test_parse_finds_table_with_title(self):
        tables = parse_markdown_tables(self.SAMPLE)
        self.assertEqual(len(tables), 1)
        title, columns, rows = tables[0]
        self.assertEqual(columns, ["Mod", "描述"])
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0][0], "[机械动力] create.jar")
        self.assertEqual(title, "建议停用以下 Mod：")

    def test_text_outside_table_is_preserved(self):
        segments = text_segments(self.SAMPLE)
        self.assertEqual([part["kind"] for part in segments],
                         ["text", "table", "text"])
        self.assertIn("建议停用以下 Mod", segments[0]["text"])
        self.assertIn("以上仅供参考", segments[2]["text"])

    def test_rows_are_structured_not_repeated_as_markdown(self):
        table = text_segments(self.SAMPLE)[1]
        self.assertEqual(len(table["rows"]), 2)
        self.assertIn("纯客户端", table["cells"][-1]["text"])

    def test_ragged_row_is_padded(self):
        text = "| A | B |\n| --- | --- |\n| only-one |\n"
        tables = parse_markdown_tables(text)
        self.assertEqual(tables[0][2], [["only-one", ""]])

    def test_separator_without_dashes_is_not_a_table(self):
        self.assertEqual(parse_markdown_tables("| A | B |\n| x | y |\n"), [])

    def test_plain_text_without_table_stays_one_segment(self):
        segments = text_segments("没有表格 <b>粗体</b>")
        self.assertEqual(segments, [{"kind": "text", "text": "没有表格 <b>粗体</b>"}])

    def test_tool_full_result_contains_native_table(self):
        entry = ChatEntry(kind="tool", tool_id=1, name="suggest", result=self.SAMPLE)
        row = message_row(entry, 0, tool_level=lambda _i: 2)
        self.assertIn("table", [part["kind"] for part in row["segments"]])

    def test_tool_preview_stays_compact(self):
        entry = ChatEntry(kind="tool", tool_id=1, name="t", result=self.SAMPLE)
        row = message_row(entry, 0, tool_level=lambda _i: 1)
        self.assertEqual(row["segments"], [])
        self.assertEqual(row["actionText"], "[完整结果]")


class ModelTests(unittest.TestCase):
    def test_unchanged_rows_do_not_emit_or_reset(self):
        model = ChatMessageModel()
        entries = [ChatEntry("user", "问"), ChatEntry("ai", "答")]
        self.assertTrue(model.replace(entries))
        changed = QSignalSpy(model.dataChanged)
        self.assertFalse(model.replace(entries))
        self.assertEqual(changed.count(), 0)
        self.assertEqual(model.rowCount(), 2)

    def test_streaming_updates_only_changed_row(self):
        model = ChatMessageModel()
        model.replace([ChatEntry("user", "问"), ChatEntry("ai", "答")])
        changed = QSignalSpy(model.dataChanged)
        model.replace([ChatEntry("user", "问"), ChatEntry("ai", "回答继续")])
        self.assertEqual(changed.count(), 1)
        self.assertEqual(changed.at(0)[0].row(), 1)
        self.assertIn("回答继续", model.plainText)

    def test_append_and_remove_keep_row_roles(self):
        model = ChatMessageModel()
        model.replace([ChatEntry("user", "问"), ChatEntry("ai", "答")])
        role = model._first_role + model._keys.index("kind")
        self.assertEqual(model.data(model.index(1), role), "ai")
        model.replace([ChatEntry("user", "问")])
        self.assertEqual(model.rowCount(), 1)


class HelperTests(unittest.TestCase):
    def test_is_long_ai(self):
        self.assertTrue(is_long_ai("a\nb"))
        self.assertTrue(is_long_ai("x" * 200))
        self.assertFalse(is_long_ai("短"))
        self.assertFalse(is_long_ai(""))

    def test_ai_summary_truncates_first_line(self):
        self.assertEqual(ai_summary("第一行\n第二行"), "第一行")
        self.assertTrue(ai_summary("字" * 200).endswith("…"))


if __name__ == "__main__":
    unittest.main()
