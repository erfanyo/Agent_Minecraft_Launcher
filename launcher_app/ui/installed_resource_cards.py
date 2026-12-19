"""Compact installed-resource cards; local metadata only, no network requests."""
import json
import os
import re
import zipfile
from functools import lru_cache

def environment_label(data):
    if not data.get('formats'):
        return ''
    return {'client': '仅客户端', 'server': '仅服务端',
            'both': '双端可加载', 'unknown': '适用端未知'}.get(data.get('environment'), '适用端未知')


def _version(value):
    if not re.fullmatch(r"\d+(?:\.\d+)*", value):
        return None
    parts = tuple(map(int, value.split('.')))
    return parts + (0,) * max(0, 4 - len(parts))


def incompatible_version(current, rule):
    """Only prove simple numeric exact/Maven intervals; unknown syntax is not a warning."""
    value = _version(current)
    rule = str(rule).strip()
    if value is None:
        return False
    exact = _version(rule)
    if exact is not None:
        return value != exact
    if rule.startswith('[') and rule.endswith(']') and ',' not in rule:
        exact = _version(rule[1:-1])
        return exact is not None and value != exact
    match = re.fullmatch(r"([\[(])([\d.]*),\s*([\d.]*)([\])])", rule)
    if not match:
        return False
    left, low, high, right = match.groups()
    lo, hi = _version(low), _version(high)
    return bool((lo is not None and (value < lo or (value == lo and left == '(')))
                or (hi is not None and (value > hi or (value == hi and right == ')'))))


@lru_cache(maxsize=64)
def _loaded_mod_ids(log_path, mtime, size):
    """Return Mod IDs confirmed in the latest completed resource reload."""
    try:
        with open(log_path, 'rb') as file:
            file.seek(max(0, size - 4 * 1024 * 1024))
            text = file.read().decode('utf-8', errors='replace').lower()
    except OSError:
        return frozenset()
    ids = set(re.findall(r'\bmod/([a-z0-9_.-]+)', text))
    # NeoForge's loaded-Mod list uses: Display Name version (mod_id)
    ids.update(re.findall(r'^\s+.+\s\(([a-z0-9_.-]+)\)\s*$', text, re.MULTILINE))
    return frozenset(ids)


def loaded_mod_evidence(mods_directory):
    log_path = os.path.join(os.path.dirname(mods_directory), 'logs', 'latest.log')
    try:
        stat = os.stat(log_path)
    except OSError:
        return frozenset(), 0
    return _loaded_mod_ids(log_path, stat.st_mtime_ns, stat.st_size), stat.st_mtime_ns


@lru_cache(maxsize=512)
def read_card(path, mtime, size):
    result = {"id": "", "name": os.path.basename(path), "description": "", "image": b"", "formats": [], "mc": "", "environment": "unknown"}
    try:
        with zipfile.ZipFile(path) as archive:
            def read(name, limit=512_000):
                info = archive.getinfo(name)
                if info.file_size > limit:
                    raise ValueError('metadata too large')
                return archive.read(info)
            names = set(archive.namelist())
            icon = 'pack.png'
            if 'fabric.mod.json' in names:
                data = json.loads(read('fabric.mod.json'))
                result.update(id=str(data.get('id') or ''),
                              name=str(data.get('name') or data.get('id') or result['name']),
                              description=str(data.get('description') or ''),
                              mc=str(data.get('depends', {}).get('minecraft', '')))
                result['formats'].append('fabric')
                result['environment'] = {'client': 'client', 'server': 'server', '*': 'both'}.get(
                    data.get('environment', '*'), 'unknown')
                icon = data.get('icon', '')
                if isinstance(icon, dict):
                    icon = next(iter(icon.values()), '')
            for filename, loader in [('META-INF/mods.toml', 'forge'), ('META-INF/neoforge.mods.toml', 'neoforge')]:
                if filename not in names:
                    continue
                import tomllib
                data = tomllib.loads(read(filename).decode('utf-8'))
                result['formats'].append(loader)
                result['environment'] = 'unknown'
                mods = data.get('mods') or [{}]
                mod = mods[0]
                result.update(id=str(mod.get('modId') or result['id']),
                              name=str(mod.get('displayName') or result['name']),
                              description=str(mod.get('description') or ''))
                icon = mod.get('logoFile') or data.get('logoFile') or icon
                for dep in data.get('dependencies', {}).get(mod.get('modId'), []):
                    if dep.get('modId') == 'minecraft':
                        result['mc'] = str(dep.get('versionRange') or '')
            if 'mcmod.info' in names and not result['formats']:
                data = json.loads(read('mcmod.info'))
                mods = data if isinstance(data, list) else data.get('modList', [])
                if mods:
                    mod = mods[0]
                    result.update(id=str(mod.get('modid') or mod.get('modId') or ''),
                                  name=str(mod.get('name') or result['name']),
                                  description=str(mod.get('description') or ''))
                    icon = mod.get('logoFile') or icon
                    result['formats'].append('forge')
            if isinstance(icon, str) and icon.lstrip('/') in names:
                result['image'] = read(icon.lstrip('/'), 1_000_000)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, zipfile.BadZipFile):
        pass
    return result


def warning(data, loader, minecraft, loaded_successfully=False):
    if loaded_successfully:
        return ''
    formats = data.get('formats', [])
    loader = str(loader or 'vanilla').lower()
    # Forge/NeoForge cross-loading and Quilt compatibility are not inferred here.
    if (loader == 'forge' and formats == ['fabric']) or (loader == 'fabric' and formats and 'fabric' not in formats):
        return '与当前加载器不兼容：需要 ' + '/'.join(formats)
    if loader == 'vanilla' and formats:
        return '当前是原版实例：需要 Mod 加载器'
    if len(formats) == 1 and incompatible_version(str(minecraft), data.get('mc', '')):
        return 'Mod 内部声明的版本范围不含当前版本：' + data['mc']
    return ''
