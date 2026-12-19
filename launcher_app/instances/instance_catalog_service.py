# -*- coding: utf-8 -*-
"""实例目录扫描、旧基础版本整理与实例记录维护。"""
from __future__ import annotations

import datetime
import json
import os
import shutil
from collections.abc import Callable

from launcher_app.instances.instances import scan_instances
from launcher_app.instances.instance_metadata import HORIZON_EDITION


def fingerprint(root):
    """快速判断实例目录是否变化，忽略启动器生成的目录清单。"""
    rows = []
    versions = os.path.join(root, 'versions')
    try:
        with os.scandir(versions) as entries:
            for entry in entries:
                if entry.name.startswith('_') or not entry.is_dir():
                    continue
                for path in (os.path.join(entry.path, entry.name + '.json'),
                             os.path.join(entry.path, 'amcl_instance.json'),
                             os.path.join(versions, '_imports', entry.name + '.json')):
                    try:
                        stat = os.stat(path)
                        rows.append((path, stat.st_mtime_ns, stat.st_size))
                    except OSError:
                        rows.append((path, None, None))
    except OSError:
        pass
    return (os.path.normcase(os.path.abspath(root)), tuple(sorted(rows)))


class InstanceCatalogService:
    def __init__(self, game_root: Callable[[], str], game_dir_for: Callable[[str], str]):
        self._game_root = game_root
        self._game_dir_for = game_dir_for

    @property
    def game_root(self) -> str:
        return self._game_root()

    def refresh(self) -> list[dict]:
        instances = scan_instances(self.game_root)
        if self._move_base_versions(instances):
            instances = scan_instances(self.game_root)
        bases_in_use = {item["base"] for item in instances if item["loader"]}
        return [
            item for item in instances
            if not (
                item["loader"] is None
                and item.get('edition') != HORIZON_EDITION
                and item["id"] in bases_in_use
                and not os.path.isdir(os.path.join(self._game_dir_for(item["id"]), "saves"))
            )
        ]

    def tidy_base_versions(self) -> None:
        try:
            instances = scan_instances(self.game_root)
        except Exception:
            return
        self._move_base_versions(instances)

    def _move_base_versions(self, instances: list[dict]) -> bool:
        moved = False
        bases_in_use = {item["base"] for item in instances if item["loader"]}
        repository = os.path.join(self.game_root, "versions", "_versions")
        for item in instances:
            if (item.get('edition') == HORIZON_EDITION or item['loader'] is not None
                    or item['id'] not in bases_in_use):
                continue
            instance_dir = os.path.join(self.game_root, "versions", item["id"])
            expected = {item["id"] + ".json", item["id"] + ".jar"}
            try:
                if set(os.listdir(instance_dir)) != expected:
                    continue
            except OSError:
                continue
            destination = os.path.join(repository, item["id"])
            try:
                if not os.path.isdir(destination) and os.path.isdir(instance_dir):
                    os.makedirs(repository, exist_ok=True)
                    shutil.move(instance_dir, destination)
                    moved = True
            except OSError:
                pass
        return moved

    def write_record(self, instances: list[dict]) -> None:
        versions_dir = os.path.join(self.game_root, "versions")
        path = os.path.join(versions_dir, "实例记录.json")
        old_notes = {}
        old = {}
        try:
            with open(path, encoding="utf-8") as file:
                old = json.load(file)
            for item in old.get("instances", []):
                if isinstance(item, dict) and item.get("id") and item.get("note"):
                    old_notes[item["id"]] = item["note"]
        except (OSError, ValueError, TypeError):
            pass

        data = {
            "note": "实例记录(启动器自动生成,可手动编辑补充说明;每实例的 note 会保留)",
            "updated": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "instances": [
                {
                    "id": item["id"],
                    "loader": "Horizon" if item.get('edition') == HORIZON_EDITION else item.get('loader') or "原版",
                    "base": item.get("base", ""),
                    "note": old_notes.get(item["id"], ""),
                }
                for item in instances
            ],
        }
        # Rewriting the catalog itself emits directoryChanged on Windows.
        # Do not turn every refresh into another refresh indefinitely.
        if isinstance(old, dict) and old.get('instances') == data['instances'] and old.get('note') == data['note']:
            return
        try:
            os.makedirs(versions_dir, exist_ok=True)
            with open(path, "w", encoding="utf-8") as file:
                json.dump(data, file, ensure_ascii=False, indent=2)
        except OSError:
            pass

        try:
            old_path = os.path.join(versions_dir, "打小抄.txt")
            if os.path.exists(old_path):
                os.remove(old_path)
        except OSError:
            pass
