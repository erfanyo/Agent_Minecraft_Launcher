import unittest

from PySide6.QtWidgets import QApplication

import launcher_app.resources.mod_deps as md
from launcher_app.resources.mod_graph import ModDependencyGraphDialog


class ModGraphFilterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_optional_dependencies_are_hidden_by_default(self):
        graph = md.ModGraph()
        graph.add_node(md.ModNode('main', name='Main'))
        graph.ensure_missing('required-lib')
        graph.ensure_optional('optional-addon')
        graph.add_node(md.ModNode('conflict-mod', name='Installed Conflict'))
        graph.add_edge('main', 'required-lib', md.REQUIRED)
        graph.add_edge('main', 'optional-addon', md.OPTIONAL)
        graph.add_edge('main', 'conflict-mod', md.INCOMPATIBLE)

        dialog = ModDependencyGraphDialog('demo', graph)
        self.addCleanup(dialog.close)
        self.assertFalse(dialog.root.property("optional"))
        self.assertNotIn("optional-addon", dialog.visible)
        self.assertIn("required-lib", dialog.visible)
        self.assertIn("2 条依赖关系", dialog.root.property("summary"))
        dialog.root.setProperty("optional", True)
        self.assertIn("optional-addon", dialog.visible)
        self.assertIn("3 条依赖关系", dialog.root.property("summary"))

    def test_installed_optional_target_remains_visible(self):
        graph = md.ModGraph()
        graph.add_node(md.ModNode('main', name='Main'))
        graph.add_node(md.ModNode('installed-addon', name='Installed Addon'))
        graph.add_edge('main', 'installed-addon', md.OPTIONAL)

        dialog = ModDependencyGraphDialog('demo', graph)
        self.addCleanup(dialog.close)
        self.assertTrue('installed-addon' in dialog.visible)
        self.assertFalse(dialog.root.property("edges"))


if __name__ == '__main__':
    unittest.main()
