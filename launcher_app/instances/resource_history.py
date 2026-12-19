"""Per-instance undo log for resource files managed by the launcher."""
from contextlib import contextmanager
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import time
import uuid

from PySide6.QtCore import QLockFile
from launcher_app.core.safe_paths import safe_child, safe_component
from launcher_app.instances.instance_metadata import atomic_json
from launcher_app.instances.instance_maintenance import assert_stopped


def digest(path):
    if not path.exists():
        return None
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


class ResourceHistory:
    def __init__(self, instance):
        self.instance = Path(instance).absolute()
        self.store = self.instance.parent.parent / '.amcl-resource-history' / self.instance.name

    def path(self, relative):
        parts = Path(relative).parts
        if not ((len(parts) == 2 and parts[0] in ('mods', 'shaderpacks', 'resourcepacks')) or
                (len(parts) == 4 and parts[0] == 'saves' and parts[2] == 'datapacks')):
            raise ValueError('资源路径超出管理范围')
        for part in parts:
            safe_component(part)
        path = self.instance.joinpath(*parts)
        if path.resolve() != path or Path(safe_child(self.instance, '/'.join(parts))) != path:
            raise ValueError('不支持通过链接修改资源')
        return path

    @contextmanager
    def locked(self):
        if self.store.resolve() != self.store:
            raise ValueError('历史目录包含链接')
        self.store.mkdir(parents=True, exist_ok=True)
        lock = QLockFile(str(self.store / 'write.lock'))
        if not lock.tryLock(0):
            raise RuntimeError('正在处理另一项资源改动，请稍后重试')
        try:
            yield
        finally:
            lock.unlock()

    def records(self):
        return [(p, json.loads(p.read_text(encoding='utf-8')))
                for p in sorted(self.store.glob('change-*.json'), reverse=True)]

    def blob(self, value):
        if not re.fullmatch('[0-9a-f]{64}', value):
            raise ValueError('历史文件校验值无效')
        return Path(safe_child(self.store, 'objects/' + value))

    def save_blob(self, source):
        value = digest(source)
        if value is not None:
            dest = self.blob(value)
            if not dest.exists():
                self.copy(source, dest, value)
        return value

    @staticmethod
    def copy(source, dest, expected):
        dest.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as stream:
            temp = Path(stream.name)
        try:
            shutil.copy2(source, temp)
            if digest(temp) != expected:
                raise ValueError('资源在操作期间发生变化')
            os.replace(temp, dest)
        finally:
            temp.unlink(missing_ok=True)

    def apply(self, label, files, expected=None):
        """files maps relative paths to desired source files or None for deletion."""
        with self.locked():
            self._apply_locked(label, files, expected)

    def _apply_locked(self, label, files, expected):
        assert_stopped(self.instance)
        history = self.records()
        if history and history[0][1].get('pending'):
            raise ValueError('上次改动被中断，请先从改动记录回滚')
        changes = {}
        for name, source in files.items():
            path = self.path(name)
            before = self.save_blob(path)
            if expected and name in expected and expected[name] != before:
                raise ValueError(f'文件已变更或目标重名：{name}')
            if source is not None and not Path(source).is_file():
                raise ValueError(f'缺少来源文件：{source}')
            after = self.save_blob(Path(source)) if source is not None else None
            if before != after:
                changes[name] = [before, after]
        if not changes:
            return
        record = dict(label=label, time=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                      changes=changes, pending=True)
        entry = self.store / f'change-{time.time_ns()}-{uuid.uuid4().hex}.json'
        atomic_json(entry, record)
        try:
            self.restore_files(changes, 1)
        except Exception:
            self.restore_files(changes, 0)
            entry.unlink()
            raise
        record['pending'] = False
        atomic_json(entry, record)

    def restore_files(self, changes, side):
        for name, versions in changes.items():
            current = digest(self.path(name))
            if current not in versions:
                raise ValueError(f'文件已在启动器外修改，已停止：{name}')
        for name, versions in changes.items():
            path = self.path(name)
            value = versions[side]
            if digest(path) == value:
                continue
            if value is None:
                path.unlink()
            else:
                self.copy(self.blob(value), path, value)

    def undo(self, entry):
        """Return managed files to their state immediately before the selected edit."""
        with self.locked():
            assert_stopped(self.instance)
            records = self.records()
            if entry not in [path for path, _ in records]:
                raise ValueError('记录已变化，请重新打开')
            latest, record = records[0]
            if record['pending']:
                if entry != latest:
                    raise ValueError('请先恢复最近一次中断的改动')
                self.restore_files(record['changes'], 0)
                latest.unlink()
                return
            expected, target = {}, {}
            for path, record in records:
                for name, (before, after) in record['changes'].items():
                    if name in target and target[name] != after:
                        raise ValueError(f'历史中含有外部改动，不能跨过该记录：{name}')
                    expected.setdefault(name, after)
                    target[name] = before
                if path == entry:
                    break
            files = {name: self.blob(value) if value else None for name, value in target.items()}
            self._apply_locked('回滚至 ' + record['time'], files, expected)

    def clear(self):
        with self.locked():
            records = self.records()
            if any(r['pending'] for _, r in records):
                raise ValueError('有未完成的改动，请先回滚')
            for entry, _ in records:
                entry.unlink()
            objects = self.store / 'objects'
            if objects.exists():
                shutil.rmtree(objects)
