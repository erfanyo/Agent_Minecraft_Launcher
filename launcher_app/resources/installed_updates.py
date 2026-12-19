"""Stage compatible Modrinth releases before committing instance resource edits."""
from datetime import datetime
import hashlib
from pathlib import Path
import re
import tempfile
from urllib.parse import urlsplit
import zipfile

import requests
from launcher_app.core.safe_paths import safe_component
from launcher_app.instances.resource_history import ResourceHistory
from launcher_app.resources.downloader import download_with_mirror
from launcher_app.resources.modrinth import BASE
from launcher_app.resources import curseforge, installed_curseforge


def _versions(route, hashes, **filters):
    found = {}
    for start in range(0, len(hashes), 100):
        reply = requests.post(BASE + route, json=dict(algorithm='sha512',
                              hashes=hashes[start:start + 100], **filters),
                              headers={'User-Agent': 'erfanyo/Agent_Minecraft_Launcher'}, timeout=25)
        reply.raise_for_status()
        found.update(reply.json())
    return found


def _primary(version):
    files = version.get('files') or []
    return next((f for f in files if f.get('primary')), files[0] if files else {})


def update_resources(instance, relative_names, minecraft, loader, report):
    if not minecraft or not loader:
        raise ValueError('实例缺少游戏版本或加载器信息')
    history = ResourceHistory(instance)
    inputs = {}
    for name in relative_names:
        with history.path(name).open('rb') as stream:
            sha512 = hashlib.sha512()
            sha256 = hashlib.sha256()
            for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                sha512.update(chunk)
                sha256.update(chunk)
        inputs[name] = sha512.hexdigest(), sha256.hexdigest()
    hashes = list({v[0] for v in inputs.values()})
    report('正在按文件校验值检查兼容版本…')
    current = _versions('/version_files', hashes)
    loader = loader.lower()
    version_types = ['release', 'beta'] if all(name.startswith('mods/') for name in inputs) else ['release']
    if loader == 'shader':
        # Require compatibility with each shader engine the installed pack supported.
        latest = {}
        for key, version in current.items():
            engines = set(version.get('loaders', [])) & {'iris', 'optifine', 'canvas', 'vanilla'}
            if engines:
                hit = _versions('/version_files/update', [key], game_versions=[minecraft],
                                loaders=sorted(engines), version_types=version_types).get(key)
                if hit and engines.issubset(hit['loaders']):
                    latest[key] = hit
    else:
        latest = _versions('/version_files/update', hashes, game_versions=[minecraft],
                           loaders=[loader], version_types=version_types)
    unmatched = [name for name, (key, _) in inputs.items() if name.startswith('mods/') and key not in current]
    cf_files = installed_curseforge.exact_files(history, unmatched)
    files, expected = {}, {}
    def register(name, filename, before, stage):
        suffix = '.disabled' if name.lower().endswith('.disabled') else ''
        dest = Path(name).with_name(filename + suffix).as_posix()
        if dest != name:
            if history.path(dest).exists() or any(Path(key) == Path(dest) for key in files):
                raise ValueError(f'同名资源已存在：{dest}')
            expected[dest] = None
            files[name] = None
        expected[name] = before
        files[dest] = stage

    updated = unchanged = 0
    skipped = []
    with tempfile.TemporaryDirectory() as tmp:
        for name, (identifier, before) in inputs.items():
            if name in cf_files:
                old_cf = cf_files[name]
                new_cf = installed_curseforge.latest_file(old_cf, minecraft, loader)
                if not new_cf:
                    skipped.append(name)
                    continue
                if new_cf['id'] == old_cf['id']:
                    unchanged += 1
                    continue
                project = curseforge._get(f"/mods/{int(old_cf['modId'])}")
                if project.get('classId') != 6 or project.get('allowModDistribution') is False:
                    skipped.append(name)
                    continue
                stage_dir = Path(tmp) / f'cf-{updated}'
                stage_dir.mkdir()
                report(f"下载并校验 {new_cf['fileName']}")
                filename = curseforge.download_pack_file(dict(projectID=old_cf['modId'], fileID=new_cf['id']),
                    new_cf, project, instance, target_dir=str(stage_dir))
                stage = stage_dir / filename
                if not zipfile.is_zipfile(stage):
                    raise ValueError(f'文件校验失败：{filename}')
                register(name, filename, before, stage)
                updated += 1
                continue
            old, new = current.get(identifier), latest.get(identifier)
            if not old or not new or not old.get('project_id') or old['project_id'] != new.get('project_id'):
                skipped.append(name)
                continue
            if old['id'] == new['id'] or datetime.fromisoformat(new['date_published']) <= datetime.fromisoformat(old['date_published']):
                unchanged += 1
                continue
            if (_primary(old).get('hashes', {}).get('sha512') != identifier or
                    minecraft not in new['game_versions'] or (loader != 'shader' and loader not in new['loaders'])
                    or new['version_type'] not in version_types):
                skipped.append(name)
                continue
            artifact = _primary(new)
            filename = safe_component(artifact['filename'])
            ext = '.jar' if name.startswith('mods/') else '.zip'
            url = urlsplit(artifact['url'])
            checksum = artifact.get('hashes', {}).get('sha512', '')
            if (not filename.lower().endswith(ext) or url.scheme != 'https' or
                    url.hostname != 'cdn.modrinth.com' or not re.fullmatch('[0-9a-f]{128}', checksum)):
                skipped.append(name)
                continue
            report(f'下载并校验 {filename}')
            stage = Path(tmp) / str(updated)
            download_with_mirror(artifact['url'], str(stage), sha1=artifact['hashes'].get('sha1'))
            with stage.open('rb') as stream:
                if hashlib.file_digest(stream, 'sha512').hexdigest() != checksum or not zipfile.is_zipfile(stage):
                    raise ValueError(f'文件校验失败：{filename}')
            register(name, filename, before, stage)
            updated += 1
        if files:
            history.apply(f'更新 {updated} 个资源', files, expected)
    summary = f'已更新 {updated} 个，已是当前或更新版本 {unchanged} 个，未匹配 {len(skipped)} 个。'
    if skipped:
        summary += '\n' + '\n'.join(skipped)
    return summary
