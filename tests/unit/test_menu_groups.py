# -*- coding: utf-8 -*-
"每实例界面状态单测。"
import json
import os
import tempfile
import unittest

import launcher_app.instances.instance_metadata as meta


class UiStateTests(unittest.TestCase):
    def test_missing_file_returns_default(self):
        with tempfile.TemporaryDirectory() as temp:
            self.assertIsNone(meta.read_ui_state(temp, 'advanced_open'))
            self.assertFalse(meta.read_ui_state(temp, 'advanced_open', False))

    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as temp:
            self.assertTrue(meta.write_ui_state(temp, 'advanced_open', True))
            self.assertTrue(meta.read_ui_state(temp, 'advanced_open'))
            self.assertTrue(meta.write_ui_state(temp, 'advanced_open', False))
            self.assertFalse(meta.read_ui_state(temp, 'advanced_open', True))

    def test_preserves_other_metadata(self):
        """写界面状态不能碰 minecraft_version 等既有键。"""
        with tempfile.TemporaryDirectory() as temp:
            with open(os.path.join(temp, 'amcl_instance.json'), 'w',
                      encoding='utf-8') as f:
                json.dump({'minecraft_version': '1.20.1',
                           'source_type': 'modpack'}, f)
            meta.write_ui_state(temp, 'advanced_open', True)
            data = meta.read_metadata(temp)
            self.assertEqual(data['minecraft_version'], '1.20.1')
            self.assertEqual(data['source_type'], 'modpack')
            self.assertTrue(data[meta.UI_STATE_KEY]['advanced_open'])

    def test_per_instance_isolation(self):
        """工作/生活两套实例各自记状态,互不影响。"""
        with tempfile.TemporaryDirectory() as temp:
            work = os.path.join(temp, 'work')
            life = os.path.join(temp, 'life')
            os.makedirs(work)
            os.makedirs(life)
            meta.write_ui_state(work, 'advanced_open', True)
            meta.write_ui_state(life, 'advanced_open', False)
            self.assertTrue(meta.read_ui_state(work, 'advanced_open'))
            self.assertFalse(meta.read_ui_state(life, 'advanced_open'))

    def test_write_failure_is_not_fatal(self):
        """目录不可写时返回 False,不抛异常(点一下菜单不该崩)。"""
        self.assertFalse(meta.write_ui_state(
            os.path.join(tempfile.gettempdir(), 'no-such-\x00-dir'),
            'advanced_open', True))

    def test_corrupt_metadata_is_tolerated(self):
        with tempfile.TemporaryDirectory() as temp:
            with open(os.path.join(temp, 'amcl_instance.json'), 'w',
                      encoding='utf-8') as f:
                f.write('{not json')
            self.assertIsNone(meta.read_ui_state(temp, 'advanced_open'))
            self.assertTrue(meta.write_ui_state(temp, 'advanced_open', True))


if __name__ == '__main__':
    unittest.main()
