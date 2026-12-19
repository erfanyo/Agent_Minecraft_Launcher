"""Public Java profile lookup and explicit authenticated PNG upload."""
import base64
import json
import re
from urllib.parse import urlsplit
import requests
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QImage
from .layout import normalize

def lookup(name):
    if not re.fullmatch(r'[a-zA-Z0-9_]{1,16}', name):
        raise ValueError('请输入 Java 版玩家名')
    profile=requests.get(f'https://api.minecraftservices.com/minecraft/profile/lookup/name/{name}',timeout=12)
    profile.raise_for_status()
    return profile_skin(profile.json()['id'])


def profile_skin(uid):
    uid = uid.replace('-', '').lower()
    if not re.fullmatch('[a-fA-F0-9]{32}',uid):
        raise ValueError('玩家资料无效')
    session=requests.get(f'https://sessionserver.mojang.com/session/minecraft/profile/{uid}',timeout=12)
    session.raise_for_status()
    prop=next((v for v in session.json()['properties'] if v['name']=='textures'),None)
    skin=json.loads(base64.b64decode(prop['value']))['textures'].get('SKIN') if prop else None
    if not skin:
        from .presets import default_for_uuid
        return default_for_uuid(uid)
    url=urlsplit(skin['url'])
    if url.hostname!='textures.minecraft.net' or not re.fullmatch('/texture/[a-fA-F0-9]+',url.path):
        raise ValueError('皮肤来源无效')
    with requests.get('https://textures.minecraft.net'+url.path,stream=True,timeout=15,allow_redirects=False) as texture:
        texture.raise_for_status()
        data=texture.raw.read(262145)
    if len(data)>262144:
        raise ValueError('皮肤文件过大')
    return normalize(QImage.fromData(data,'PNG')),skin.get('metadata',{}).get('model')=='slim'

def png_bytes(image):
    buf=QBuffer()
    buf.open(QIODevice.WriteOnly)
    if not image.save(buf,'PNG'):
        raise ValueError('PNG 编码失败')
    return bytes(buf.data())

def upload(token,data,slim):
    response=requests.post('https://api.minecraftservices.com/minecraft/profile/skins',
        headers={'Authorization':'Bearer '+token},data={'variant':'slim' if slim else 'classic'},
        files={'file':('skin.png',data,'image/png')},timeout=25,allow_redirects=False)
    if response.status_code not in (200,204):
        raise ValueError(f'上传失败（HTTP {response.status_code}）。请检查正版登录或稍后再试。')
