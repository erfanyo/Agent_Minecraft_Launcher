import hashlib
import io
import zipfile

import pytest

from launcher_app.instances.resource_history import ResourceHistory
from launcher_app.resources import installed_updates as updates


def test_undo_survives_restart_and_refuses_external_edits(tmp_path):
    root = tmp_path / 'versions' / 'test'
    source = root / 'mods' / 'hello.jar'
    source.parent.mkdir(parents=True)
    source.write_bytes(b'old')
    history = ResourceHistory(root)
    history.apply('disable', {'mods/hello.jar.disabled': source, 'mods/hello.jar': None})
    disabled = source.with_suffix('.jar.disabled')
    assert disabled.read_bytes() == b'old' and not source.exists()
    reopened = ResourceHistory(root)
    entry = reopened.records()[0][0]
    disabled.write_bytes(b'changed elsewhere')
    with pytest.raises(ValueError, match='文件已变更'):
        reopened.undo(entry)
    disabled.write_bytes(b'old')
    reopened.undo(entry)
    assert source.read_bytes() == b'old' and not disabled.exists()
    reopened.apply('delete', {'mods/hello.jar': None})
    reopened.clear()
    assert not source.exists() and not reopened.records()


@pytest.mark.parametrize("channel", ["release", "beta"])
def test_batch_update_disabled_file_and_undo(tmp_path, monkeypatch, channel):
    root = tmp_path / 'versions' / 'test'
    mods = root / 'mods'
    mods.mkdir(parents=True)
    path = mods / 'old.jar.disabled'
    path.write_bytes(b'original')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as jar:
        jar.writestr('fabric.mod.json', '{}')
    installed = hashlib.sha512(path.read_bytes()).hexdigest()
    artifact = dict(filename='new.jar', url='https://cdn.modrinth.com/new.jar',
                    hashes={'sha512': hashlib.sha512(buf.getvalue()).hexdigest()})
    old = dict(id='v1', project_id='p', date_published='2025-01-01', files=[dict(hashes={'sha512': installed})])
    new = dict(old, id='v2', date_published='2025-02-01', version_type=channel,
               game_versions=['1.20.1'], loaders=['fabric'], files=[artifact])
    monkeypatch.setattr(updates, '_versions', lambda route, hashes, **filters:
                        {installed: new} if channel in filters.get('version_types', []) else {installed: old})
    from pathlib import Path
    monkeypatch.setattr(updates, 'download_with_mirror', lambda url, dest, **kw: Path(dest).write_bytes(buf.getvalue()))
    result = updates.update_resources(root, ['mods/old.jar.disabled'], '1.20.1', 'fabric', lambda _: None)
    assert '已更新 1' in result and not path.exists()
    assert (mods / 'new.jar.disabled').read_bytes() == buf.getvalue()
    history = ResourceHistory(root)
    history.undo(history.records()[0][0])
    assert path.read_bytes() == b'original'
    assert not (mods / 'new.jar.disabled').exists()
    artifact['hashes']['sha512'] = 'f' * 128
    with pytest.raises(ValueError, match='校验'):
        updates.update_resources(root, ['mods/old.jar.disabled'], '1.20.1', 'fabric', lambda _: None)
    assert path.read_bytes() == b'original' and len(history.records()) == 2

def test_rollback_to_older_change_can_itself_be_undone(tmp_path):
    root = tmp_path / 'versions' / 'test'
    history = ResourceHistory(root)
    src = tmp_path / 'example.jar'
    src.write_bytes(b'v1')
    history.apply('import', {'mods/a.jar': src})
    initial = history.records()[0][0]
    src.write_bytes(b'v2')
    history.apply('update', {'mods/a.jar': src})
    history.undo(initial)
    assert not history.path('mods/a.jar').exists()
    history.undo(history.records()[0][0])
    assert history.path('mods/a.jar').read_bytes() == b'v2'


def test_interrupted_commit_is_recoverable_without_clearing_history(tmp_path):
    from launcher_app.instances.instance_metadata import atomic_json
    root = tmp_path / 'versions' / 'test'
    history = ResourceHistory(root)
    file = tmp_path / 'source.jar'
    file.write_bytes(b'contents')
    history.apply('install', {'mods/a.jar': file, 'mods/b.jar': file})
    entry, record = history.records()[0]
    record['pending'] = True
    atomic_json(entry, record)
    history.path('mods/b.jar').unlink()
    with pytest.raises(ValueError, match='回滚'):
        history.clear()
    with pytest.raises(ValueError, match='中断'):
        history.apply('delete', {'mods/a.jar': None})
    history.undo(entry)
    assert not history.path('mods/a.jar').exists() and not history.records()

def test_curseforge_picks_newer_beta_before_alpha(monkeypatch):
    from launcher_app.resources import installed_curseforge as provider
    old = dict(id=1, modId=42, fileDate='2025-01-01', fileName='example.jar',
               gameVersions=['1.20.1', 'Forge'], releaseType=1, isAvailable=True)
    beta = dict(old, id=2, releaseType=2, fileDate='2025-02-01')
    alpha = dict(old, id=3, releaseType=3, fileDate='2025-03-01')
    monkeypatch.setattr(provider.cf, '_get', lambda *_: [alpha, old, beta])
    assert provider.latest_file(old, '1.20.1', 'forge') == beta
    newer_release = dict(old, id=4, fileDate='2025-04-01')
    assert provider.latest_file(newer_release, '1.20.1', 'forge') == newer_release
