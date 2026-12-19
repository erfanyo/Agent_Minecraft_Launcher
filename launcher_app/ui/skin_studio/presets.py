"""Read built-in Minecraft skins from a local client or the official client archive."""
from functools import lru_cache
import hashlib
from pathlib import Path
import zlib
from zipfile import BadZipFile, ZipFile

import requests
from PySide6.QtGui import QImage

from .layout import normalize
from .preset_index import CLIENT_URL, TEXTURES


NAMES = ("Steve", "Alex", "Ari", "Efe", "Kai", "Makena", "Noor", "Sunny", "Zuri")


def default_for_uuid(uid):
    # Java UUID.hashCode followed by DefaultPlayerSkin's Math.floorMod.
    value = 0
    for offset in range(0, 32, 8):
        value ^= int(uid[offset:offset + 8], 16)
    if value >= 1 << 31:
        value -= 1 << 32
    index = value % 18
    return load(sorted(NAMES)[index % 9], index < 9)


@lru_cache(maxsize=18)
def _remote_png(name, variant):
    start, length, digest = TEXTURES[name, variant]
    end = start + length - 1
    with requests.get(CLIENT_URL, headers={"Range": f"bytes={start}-{end}", "Accept-Encoding": "identity"},
                      stream=True, timeout=15) as response:
        response.raise_for_status()
        if response.status_code != 206 or response.headers.get("Content-Range") != f"bytes {start}-{end}/23028853":
            raise ValueError("预设下载失败，请稍后重试")
        compressed = response.raw.read(length + 1)
    if len(compressed) != length:
        raise ValueError("预设下载不完整")
    data = zlib.decompress(compressed, -15)
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("预设皮肤校验失败")
    return data


def load(name, slim):
    import paths
    variant = "slim" if slim else "wide"
    entry = f"assets/minecraft/textures/entity/player/{variant}/{name.lower()}.png"
    for game in dict.fromkeys((paths.GAME_DIR, paths.DEFAULT_GAME_DIR)):
        versions = Path(game, "versions")
        jars = sorted(versions.glob("*/*.jar"), key=lambda p: p.stem != "1.20.1")
        for jar in jars:
            if jar.stem != jar.parent.name:
                continue
            try:
                with ZipFile(jar) as archive:
                    if archive.getinfo(entry).file_size > 262144:
                        continue
                    image = normalize(QImage.fromData(archive.read(entry), "PNG"))
                return image, slim
            except (OSError, KeyError, BadZipFile, ValueError):
                continue
    return normalize(QImage.fromData(_remote_png(name, variant), "PNG")), slim
