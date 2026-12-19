"""Quick model discovery remains searchable and bounded with large catalogs."""
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QApplication

from launcher_app.ai.quick_settings import AIQuickSettingsForm

_app = QApplication.instance() or QApplication([])
MAX_VISIBLE = 12


class ComboPopupLimitTests(unittest.TestCase):
    def test_quick_form_combo_limited(self):
        self._form = AIQuickSettingsForm({})
        root = self._form.rootObject()
        root.setProperty("remoteModels", [f"model-{i}" for i in range(300)])
        listing = root.findChild(QObject, "remoteModels")
        self.assertEqual(listing.property("count"), 300)
        self.assertLessEqual(listing.height(), MAX_VISIBLE * 34)

    def test_model_combo_is_searchable(self):
        """Typing a substring and pressing Enter selects the matching model."""
        form = AIQuickSettingsForm({})
        self._form = form
        root = form.rootObject()
        root.setProperty("remoteModels", [f"Qwen/model-{i:03d}" for i in range(300)])
        search = root.findChild(QObject, "modelQuery")
        search.setProperty("text", "model-123")
        search.accepted.emit()
        self.assertEqual(form.values()["ai_model"], "Qwen/model-123")


if __name__ == "__main__":
    unittest.main()
