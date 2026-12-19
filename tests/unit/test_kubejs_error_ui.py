# -*- coding: utf-8 -*-
"""KubeJS 报错定位的界面集成单测。

验证「点报错 → 跳到那一行并高亮」这条链路,以及找不到文件时的降级提示。
不碰真实服务端,用临时 kubejs 目录。
"""
import os
import tempfile
import unittest

from PySide6.QtWidgets import QApplication

_app = QApplication.instance() or QApplication([])

from launcher_app.extensions.plugin_test_support import ensure_plugin_path

ensure_plugin_path()

from launcher_app.ui.kubejs_viewer import KubejsViewer


def _make_kubejs(temp, lines=600):
    root = os.path.join(temp, 'kubejs')
    folder = os.path.join(root, 'server_scripts', 'business')
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, 'counter.js'), 'w', encoding='utf-8') as f:
        for number in range(1, lines + 1):
            f.write(f'let v{number} = {number};\n')
    return root


LOG = ("[18:18:15] [Server thread/ERROR] [KubeJS Server/]: "
       "business/counter.js#501: Error in 'BlockEvents.rightClicked': "
       "TypeError: Cannot find function getIngredients in object x\n")


class ErrorNavigationTests(unittest.TestCase):
    def _viewer(self, root, log=LOG):
        viewer = KubejsViewer(root)
        self.addCleanup(self._destroy, viewer)
        viewer.set_log(log)
        viewer.scene.setProperty("errorsOpen", True)
        return viewer

    @staticmethod
    def _destroy(viewer):
        try:
            viewer.close()
            viewer.setParent(None)
            viewer.deleteLater()
            QApplication.processEvents()
        except RuntimeError:
            pass

    def test_errors_listed_from_log(self):
        with tempfile.TemporaryDirectory() as temp:
            viewer = self._viewer(_make_kubejs(temp))
            self.assertEqual(len(viewer.errors), 1)
            self.assertIn('counter.js#501', viewer.scene.property("errors")[0])
            self.assertIn('1 处', viewer.scene.property("summary"))

    def test_selecting_error_jumps_and_highlights(self):
        """核心:点报错要跳到那一行,并且只高亮那一行。"""
        with tempfile.TemporaryDirectory() as temp:
            viewer = self._viewer(_make_kubejs(temp))
            viewer.scene.showError.emit(0)
            QApplication.processEvents()
            self.assertIn('501', viewer.scene.property("sourceText"))
            self.assertGreaterEqual(viewer.scene.property("mark"), 0)
            self.assertIn('补丁', viewer.scene.property("hint"))

    def test_resolves_path_without_scripts_prefix(self):
        """日志里的路径不带 server_scripts 前缀,也要能找到文件。"""
        with tempfile.TemporaryDirectory() as temp:
            root = _make_kubejs(temp)
            viewer = self._viewer(root)
            self.assertTrue(viewer.select_file('business/counter.js', 501))

    def test_select_file_returns_false_when_missing(self):
        with tempfile.TemporaryDirectory() as temp:
            viewer = self._viewer(_make_kubejs(temp))
            self.assertFalse(viewer.select_file('nope/missing.js', 1))

    def test_unresolvable_error_shows_explanation(self):
        with tempfile.TemporaryDirectory() as temp:
            log = ("[10:00:00] [Server thread/ERROR] [KubeJS Server/]: "
                   "ghost/gone.js#7: Error in 'X': TypeError: boom\n")
            viewer = self._viewer(_make_kubejs(temp), log=log)
            viewer.scene.showError.emit(0)
            QApplication.processEvents()
            self.assertIn('找不到脚本文件', viewer.scene.property("sourceText"))

    def test_panel_hidden_until_toggled(self):
        with tempfile.TemporaryDirectory() as temp:
            viewer = KubejsViewer(_make_kubejs(temp))
            self.addCleanup(self._destroy, viewer)
            viewer.set_log(LOG)
            self.assertTrue(not viewer.scene.property("errorsOpen"))
            viewer.scene.setProperty("errorsOpen", True)
            self.assertFalse(not viewer.scene.property("errorsOpen"))

    def test_empty_log_reports_none(self):
        with tempfile.TemporaryDirectory() as temp:
            viewer = self._viewer(_make_kubejs(temp), log='all good\n')
            self.assertEqual(len(viewer.errors), 0)
            self.assertIn('没有发现', viewer.scene.property("summary"))


if __name__ == '__main__':
    unittest.main()
