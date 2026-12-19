"""CurseForge exact-file lookup for installed Minecraft mods."""
import hashlib
import struct
from datetime import datetime
import requests

from launcher_app.resources import curseforge as cf


def fingerprint(path):
    # CurseForge uses MurmurHash2 with seed 1 on bytes excluding ASCII whitespace.
    multiplier, mask = 0x5bd1e995, 0xffffffff
    with path.open('rb') as stream:
        length = sum(len(chunk.translate(None, b' \t\r\n')) for chunk in
                     iter(lambda: stream.read(1024 * 1024), b''))
        stream.seek(0)
        value = 1 ^ length
        tail = b''
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            data = tail + chunk.translate(None, b' \t\r\n')
            stop = len(data) & ~3
            for (word,) in struct.iter_unpack('<I', memoryview(data)[:stop]):
                word = word * multiplier & mask
                word = (word ^ (word >> 24)) * multiplier & mask
                value = (value * multiplier & mask) ^ word
            tail = data[stop:]
        if tail:
            value = (value ^ int.from_bytes(tail, 'little')) * multiplier & mask
        value = (value ^ (value >> 13)) * multiplier & mask
        return value ^ (value >> 15)


def exact_files(history, names):
    if not names or not cf.configured():
        return {}
    values = {name: fingerprint(history.path(name)) for name in names}
    by_hash = {}
    numbers = list(set(values.values()))
    for start in range(0, len(numbers), 100):
        response = requests.post(cf.BASE + '/fingerprints/432',
                                 json={'fingerprints': numbers[start:start + 100]},
                                 headers=cf._headers(), timeout=25, allow_redirects=False)
        response.raise_for_status()
        for match in response.json()['data']['exactMatches']:
            file = match['file']
            for h in file.get('hashes', []):
                if h['algo'] == 1:
                    by_hash[file['fileFingerprint'], h['value'].lower()] = file
    matches = {}
    for name, value in values.items():
        with history.path(name).open('rb') as stream:
            key = value, hashlib.file_digest(stream, 'sha1').hexdigest()
        if key in by_hash:
            matches[name] = by_hash[key]
    return matches


def latest_file(old, minecraft, loader):
    loaders = {'forge': 1, 'fabric': 4, 'quilt': 5, 'neoforge': 6, 'liteloader': 3}
    if loader not in loaders or old.get('parentProjectFileId'):
        return None
    params = dict(gameVersion=minecraft, modLoaderType=loaders[loader], pageSize=50, index=0)
    latest = None
    while True:
        batch = cf._get(f"/mods/{int(old['modId'])}/files", params) or []
        for file in batch:
            tags = {str(v).lower() for v in file['gameVersions']}
            if (minecraft.lower() in tags and loader in tags and file.get('releaseType') in (1, 2)
                    and file.get('isAvailable') and not file.get('parentProjectFileId')
                    and not file.get('isServerPack') and file['fileName'].lower().endswith('.jar')):
                if latest is None or datetime.fromisoformat(file['fileDate']) > datetime.fromisoformat(latest['fileDate']):
                    latest = file
        if len(batch) < params['pageSize']:
            break
        params['index'] += len(batch)
    if latest and datetime.fromisoformat(latest['fileDate']) <= datetime.fromisoformat(old['fileDate']):
        return old
    return latest
