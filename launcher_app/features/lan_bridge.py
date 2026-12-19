# -*- coding: utf-8 -*-
'本体联机功能：EasyTier 与 Terracotta。按用户操作准备组件并启动联机。'
from launcher_app.core.i18n import t
import os
import shutil
import subprocess
import threading
import time
import base64

FEATURE_ID = "lan_bridge"
FEATURE_NAME = "联机"
FEATURE_DESCRIPTION = "按需准备陶瓦和 EasyTier；可用陶瓦大厅编号或虚拟局域网跨启动器联机。"
FEATURE_VERSION = "0.5.0"
FEATURE_API_VERSION = 1

_configured_core = ""
_process = None
_elevated_pid = None
_process_lock = threading.Lock()
_download_lock = threading.Lock()
_session = None
_terracotta_path = ""
_terracotta_port = None
_terracotta_process = None
_terracotta_lock = threading.RLock()
_terracotta_download_lock = threading.Lock()
_install_state = {'terracotta': '', 'easytier': ''}

# Additional nodes are passed to Terracotta's embedded EasyTier via its IPC.
TERRACOTTA_PUBLIC_NODES = (
    'tcp://us01.225284.xyz:11010',
    'tcp://dreamlife.indevs.in:11010',
)


def _save_join_address_to_selected_instance(page, address):
    """Store a guest endpoint in the active Minecraft instance server list."""
    from launcher_app.instances.minecraft_servers import add_server
    window = page.window()
    while window is not None and not hasattr(window, 'home_panel'):
        window = window.parentWidget()
    if window is None:
        return '选择一个游戏实例后，可把地址加入它的多人游戏列表。'
    home = getattr(window, 'home_panel', None)
    inst = getattr(page, '_terracotta_instance', None)
    if inst is None:
        inst = home.current_instance() if home is not None else None
    if not inst or not inst.get('id'):
        return '选择一个游戏实例后，可把地址加入它的多人游戏列表。'
    game_dir = inst.get('game_dir') or window.game_dir_for(inst['id'])
    added = add_server(game_dir, 'Terracotta 大厅', address)
    return ('已加入当前实例的多人游戏列表；若游戏已打开，请重新进入多人游戏页面。'
            if added else '当前实例的多人游戏列表已有此地址。')


def _terracotta_request(route, params=None):
    global _terracotta_port
    import json
    import urllib.parse
    import urllib.request
    with _terracotta_lock:
        port = _terracotta_port
    if not isinstance(port, int) or not 1 <= port <= 65535:
        raise RuntimeError('Terracotta 尚未连接')
    query = '?' + urllib.parse.urlencode(params, doseq=True) if params else ''
    url = f'http://127.0.0.1:{port}/state/{route}{query}'
    try:
        with urllib.request.urlopen(url, timeout=4) as response:
            body = response.read(256 * 1024 + 1)
            if len(body) > 256 * 1024:
                raise ValueError('Terracotta 状态数据过大')
            return json.loads(body) if route == '' else None
    except urllib.error.URLError as error:
        reason = error.reason
        if isinstance(reason, ConnectionRefusedError) or getattr(reason, 'winerror', None) == 10061:
            with _terracotta_lock:
                if _terracotta_port == port:
                    _terracotta_port = None
            code = _terracotta_process.poll() if _terracotta_process is not None else None
            suffix = f'（进程退出码 {code}）' if code is not None else ''
            raise RuntimeError(f'本机陶瓦接口已关闭{suffix}。请查看陶瓦启动日志；这不是房主游戏端口拒绝连接。') from error
        raise


def terracotta_connect(path):
    """Use Terracotta's documented HMCL IPC mode, including its existing-instance path."""
    import json
    import tempfile
    path = os.path.abspath(os.path.expanduser(str(path or '').strip()))
    if not os.path.isfile(path):
        raise ValueError('请先选择 Terracotta 官方程序')
    global _terracotta_port, _terracotta_process
    with _terracotta_lock:
        if _terracotta_port:
            try:
                _terracotta_request('')
                return
            except Exception:
                _terracotta_port = None
        with tempfile.TemporaryDirectory(prefix='amcl-terracotta-') as temporary:
            port_file = os.path.join(temporary, 'port.json')
            flags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            startup_log = os.path.join(os.path.dirname(path), 'amcl-terracotta-startup.log')
            with open(startup_log, 'ab') as output:
                # Official Windows 0.4.2 delegates --hmcl to --hmcl2 and exits.
                # Start that documented-in-source server entry directly so its
                # actual lifetime and exit code remain observable by AMCL.
                mode = '--hmcl2' if os.name == 'nt' else '--hmcl'
                process = subprocess.Popen([path, mode, port_file],
                                           stdout=output, stderr=subprocess.STDOUT,
                                           cwd=os.path.dirname(path), creationflags=flags)
            deadline = time.monotonic() + 12
            while time.monotonic() < deadline:
                if os.path.isfile(port_file):
                    with open(port_file, 'r', encoding='utf-8') as stream:
                        port = json.load(stream).get('port')
                    if not isinstance(port, int) or not 1 <= port <= 65535:
                        raise ValueError('Terracotta 返回了无效的本地端口')
                    _terracotta_port = port
                    _terracotta_process = process if process.poll() is None else None
                    _terracotta_request('')
                    return
                if process.poll() is not None and os.name != 'nt':
                    break
                time.sleep(0.1)
        raise RuntimeError(f'Terracotta 未能启动（退出码 {process.poll()}）；启动日志：{startup_log}')


def terracotta_state():
    return _terracotta_request('')


def terracotta_host(player='', public_nodes=None, *, room=None):
    params = {'public_nodes': list(TERRACOTTA_PUBLIC_NODES if public_nodes is None else public_nodes)}
    if player:
        params['player'] = player
    if room is not None:
        from launcher_app.online.room_bookmarks import validate_room
        params['room'] = validate_room(room)
    _terracotta_request('scanning', params)


def terracotta_join(room, player='', public_nodes=None):
    from launcher_app.online.room_bookmarks import validate_room
    room = validate_room(room)
    _terracotta_request('guesting', {'room': room, 'public_nodes': list(TERRACOTTA_PUBLIC_NODES if public_nodes is None else public_nodes), **({'player': player} if player else {})})


def terracotta_leave():
    _terracotta_request('ide')


def download_terracotta(destination, report=lambda message: None):
    global _terracotta_path
    _terracotta_download_lock.acquire()
    try:
        if _terracotta_path and os.path.isfile(_terracotta_path):
            return _terracotta_path
        _terracotta_path = _download_terracotta(destination, report)
        return _terracotta_path
    finally:
        _terracotta_download_lock.release()


def _download_terracotta(destination, report):
    """Install the unmodified official binary from a verified GitHub release asset."""
    import hashlib
    import json
    import platform
    import re
    import tarfile
    import tempfile
    import urllib.request
    import uuid

    system = {'Windows': 'windows', 'Linux': 'linux'}.get(platform.system())
    machine = {'amd64': 'x86_64', 'x86_64': 'x86_64',
               'arm64': 'arm64', 'aarch64': 'arm64'}.get(platform.machine().lower())
    if not system or not machine:
        raise ValueError('此平台暂不支持自动下载；请从官方发布页下载并选择程序。')

    def request(url):
        return urllib.request.urlopen(urllib.request.Request(
            url, headers={'User-Agent': 'AMCL-Terracotta',
                          'Accept': 'application/vnd.github+json'}), timeout=30)

    report('正在读取 Terracotta 官方发布信息…')
    with request('https://api.github.com/repos/burningtnt/Terracotta/releases/latest') as response:
        raw = response.read(4 * 1024 * 1024 + 1)
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError('发布信息大小异常。')
    release = json.loads(raw)
    version = str(release.get('tag_name') or '').removeprefix('v')
    if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+(?:[-.][A-Za-z0-9]+)*', version):
        raise ValueError('官方发布版本号无法识别。')
    name = f'terracotta-{version}-{system}-{machine}-pkg.tar.gz'
    asset = next((item for item in release.get('assets', []) if item.get('name') == name), None)
    if asset is None:
        raise ValueError('官方发布中没有匹配本机的程序包。')
    url = str(asset.get('browser_download_url') or '')
    digest = str(asset.get('digest') or '')
    expected_url = f'https://github.com/burningtnt/Terracotta/releases/download/{release["tag_name"]}/{name}'
    if url != expected_url or not re.fullmatch(r'sha256:[a-fA-F0-9]{64}', digest):
        raise ValueError('官方发布信息缺少可验证的下载地址或 SHA-256。')
    if not isinstance(asset.get('size'), int) or not 0 < asset['size'] <= 100 * 1024 * 1024:
        raise ValueError('程序包大小异常。')

    os.makedirs(destination, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.terracotta-download-', dir=destination) as stage:
        archive_path = os.path.join(stage, 'package.tar.gz')
        calculated = hashlib.sha256()
        done = 0
        with request(url) as response, open(archive_path, 'wb') as output:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                done += len(chunk)
                if done > 100 * 1024 * 1024:
                    raise ValueError('下载包过大，已停止。')
                output.write(chunk)
                calculated.update(chunk)
                report(f'正在下载 Terracotta… {done // (1024 * 1024)} MB')
        if done != asset['size'] or calculated.hexdigest() != digest.split(':', 1)[1].lower():
            raise ValueError('Terracotta 下载不完整或 SHA-256 校验失败。')
        report('校验通过，正在提取程序…')
        executable = 'terracotta.exe' if system == 'windows' else 'terracotta'
        versioned_executable = f'terracotta-{version}-{system}-{machine}' + ('.exe' if system == 'windows' else '')
        with tarfile.open(archive_path, 'r:gz') as archive:
            matches = [member for member in archive.getmembers()
                       if member.isfile() and member.name.replace('\\', '/').rsplit('/', 1)[-1].lower()
                       in (executable, versioned_executable)]
            if len(matches) != 1 or matches[0].size > 100 * 1024 * 1024:
                raise ValueError('程序包中未找到唯一的 Terracotta 可执行文件。')
            source = archive.extractfile(matches[0])
            if source is None:
                raise ValueError('无法读取 Terracotta 可执行文件。')
            staged_binary = os.path.join(stage, executable)
            with source, open(staged_binary, 'wb') as output:
                shutil.copyfileobj(source, output)
            # 官方 Windows 包携带 VC 运行库，必须与 EXE 放在同一目录。
            libraries = []
            if system == 'windows':
                binary_dir = matches[0].name.replace('\\', '/').rpartition('/')[0]
                for member in archive.getmembers():
                    parent, _, filename = member.name.replace('\\', '/').rpartition('/')
                    if (not member.isfile() or parent != binary_dir
                            or not re.fullmatch(r'[A-Za-z0-9_.-]+\.dll', filename, re.IGNORECASE)):
                        continue
                    if not 0 < member.size <= 100 * 1024 * 1024:
                        raise ValueError('程序包中的运行库大小异常。')
                    if filename.lower() in {name.lower() for name in libraries}:
                        raise ValueError('程序包包含重名运行库。')
                    library = archive.extractfile(member)
                    if library is None:
                        raise ValueError('无法读取 Terracotta 运行库。')
                    with library, open(os.path.join(stage, filename), 'wb') as output:
                        shutil.copyfileobj(library, output)
                    libraries.append(filename)
        if system != 'windows':
            os.chmod(staged_binary, 0o755)
        final = os.path.join(destination, f'{version}-{system}-{machine}-{uuid.uuid4().hex[:8]}')
        os.mkdir(final)
        final_binary = os.path.join(final, executable)
        os.replace(staged_binary, final_binary)
        for filename in libraries:
            os.replace(os.path.join(stage, filename), os.path.join(final, filename))
        return final_binary


def _parse_virtual_ip(output):
    """Read only the labelled local Virtual IP row, never public/peer addresses."""
    import re
    import ipaddress
    for line in output.splitlines():
        match = re.search(r'\bVirtual IP\s*[|│]\s*([0-9.]+(?:/\d+)?)', line)
        if match:
            try:
                ip = ipaddress.IPv4Interface(match[1]).ip
                if not ip.is_unspecified and not ip.is_loopback and not ip.is_multicast:
                    return str(ip)
            except ValueError:
                pass
    return ''


def read_virtual_ip(session=None):
    session = session or _session
    if session is None:
        return {'token': None, 'ip': '', 'message': '尚未启动房间'}
    if not _is_running():
        return {'token': session['token'], 'ip': '', 'message': 'EasyTier 已退出'}
    if not os.path.isfile(session['cli']):
        return {'token': session['token'], 'ip': '', 'message': '缺少同目录 easytier-cli，请自动下载完整程序包'}
    ok, output = _run([session['cli'], '--rpc-portal', session['rpc'], 'node', 'info'], timeout=3)
    ip = _parse_virtual_ip(output) if ok else ''
    return {'token': session['token'], 'ip': ip,
            'message': ('本机虚拟 IP 已就绪；尚未验证与好友连通' if ip else
                        '暂未获得虚拟 IP，请检查虚拟网卡或管理员授权' if ok else
                        '暂时无法查询本机状态，将自动重试；请确认 CLI 与核心版本一致')}


def _parse_network_devices(output):
    """Parse CLI JSON, not the truncated human-readable table."""
    import json
    rows = json.loads(output)
    if not isinstance(rows, list):
        raise ValueError('Unexpected peer list')
    devices = []
    for row in rows:
        if not isinstance(row, dict) or not {'hostname', 'cost'}.issubset(row):
            raise ValueError('Unexpected peer row')
        cost = str(row['cost'])
        kind = {'local': '本机', 'p2p': '直连', 'direct': '直连'}.get(cost.lower())
        if kind is None:
            kind = '中转' if cost.lower().startswith('relay') else cost or '未知'
        devices.append((str(row['hostname']) or '未命名设备',
                        str(row.get('ipv4') or row.get('cidr') or '未分配'),
                        kind, str(row.get('lat_ms') or '—')))
    return devices


def read_network_devices(session=None):
    session = session or _session
    result = {'token': session['token'] if session else None, 'devices': []}
    if session is None or not _is_running():
        return dict(result, connected=False, message='房间未运行')
    if not os.path.isfile(session['cli']):
        return dict(result, message='缺少 easytier-cli，请自动下载完整程序包')
    ok, output = _run([session['cli'], '--rpc-portal', session['rpc'],
                       '-o', 'json', 'peer', 'list'], timeout=3)
    if not ok:
        return dict(result, message='设备列表暂时没读到，可以点“立即刷新”再试试。')
    try:
        devices = _parse_network_devices(output)
    except (ValueError, TypeError):
        return dict(result, message='无法识别设备列表，请确认 CLI 与核心版本一致。')
    return dict(result, devices=devices, connected=any(row[2] in ('直连', '中转') for row in devices), message=(
        f'已更新 · {len(devices)} 个设备（含本机，如已就绪）' if devices else '查询成功，暂未发现设备'))


def _select_download_asset(release, system, machine):
    """Only official core ZIPs, never GUI installers or executables from arbitrary URLs."""
    import re
    os_name = {'Windows': 'windows', 'Linux': 'linux', 'Darwin': 'macos'}.get(system)
    arch = {'amd64': 'x86_64', 'x86_64': 'x86_64', 'arm64': 'aarch64', 'aarch64': 'aarch64'}.get(machine.lower())
    if system == 'Windows':
        arch = 'arm64' if arch == 'aarch64' else 'i686' if machine.lower() in {'x86', 'i386', 'i686'} else arch
    if not os_name or not arch:
        raise ValueError('暂不支持此系统自动下载，请手动选择程序。')
    for asset in release.get('assets', []):
        name = asset.get('name', '')
        if re.fullmatch(r'easytier-' + os_name + '-' + arch + r'-v[0-9][A-Za-z0-9._-]*\.zip', name):
            url = asset.get('browser_download_url', '')
            digest = asset.get('digest', '') or ''
            if not url.startswith('https://github.com/EasyTier/EasyTier/releases/download/'):
                raise ValueError('下载地址不是 EasyTier 官方发布地址。')
            if not re.fullmatch(r'sha256:[a-fA-F0-9]{64}', digest):
                raise ValueError('官方发布信息缺少 SHA-256，已停止自动下载；可前往官方页面核对后手动安装。')
            return asset
    raise ValueError('官方发布中没有匹配此系统的核心程序，请手动选择。')


def _extract_core(archive_path, destination, executable):
    import zipfile
    import stat
    from pathlib import PurePosixPath
    with zipfile.ZipFile(archive_path) as archive:
        members = archive.infolist()
        if len(members) > 3000 or sum(m.file_size for m in members) > 600 * 1024 * 1024:
            raise ValueError('压缩包展开大小异常，已停止。')
        for member in members:
            path = PurePosixPath(member.filename.replace('\\', '/'))
            if path.is_absolute() or '..' in path.parts or ':' in str(path) or stat.S_ISLNK(member.external_attr >> 16):
                raise ValueError('压缩包含不安全路径，已停止。')
        archive.extractall(destination)
    matches = []
    for root, dirs, files in os.walk(destination):
        if executable in files:
            matches.append(os.path.join(root, executable))
    if len(matches) != 1:
        raise ValueError('下载包中未找到唯一的 EasyTier 核心程序。')
    if os.name != 'nt':
        os.chmod(matches[0], 0o755)
        cli = os.path.join(os.path.dirname(matches[0]), 'easytier-cli')
        if os.path.isfile(cli):
            os.chmod(cli, 0o755)
    return matches[0]


def download_core(destination, report=lambda message: None):
    import hashlib
    import json
    import platform
    import tempfile
    import urllib.request
    global _configured_core
    _download_lock.acquire()
    try:
        if _configured_core and os.path.isfile(_configured_core):
            return _configured_core
        def request(url):
            return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'AMCL-EasyTier', 'Accept': 'application/vnd.github+json'}), timeout=30)
        report('正在读取 EasyTier 官方发布信息…')
        with request('https://api.github.com/repos/EasyTier/EasyTier/releases/latest') as response:
            raw = response.read(4 * 1024 * 1024 + 1)
            if len(raw) > 4 * 1024 * 1024:
                raise ValueError('发布信息大小异常。')
            release = json.loads(raw)
        asset = _select_download_asset(release, platform.system(), platform.machine())
        os.makedirs(destination, exist_ok=True)
        # TemporaryDirectory only cleans this invocation's private staging folder.
        with tempfile.TemporaryDirectory(prefix='.download-', dir=destination) as stage:
            archive_path = os.path.join(stage, 'core.zip')
            digest = hashlib.sha256()
            done = 0
            with request(asset['browser_download_url']) as response, open(archive_path, 'wb') as output:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    done += len(chunk)
                    if done > 250 * 1024 * 1024:
                        raise ValueError('下载包过大，已停止。')
                    output.write(chunk)
                    digest.update(chunk)
                    report(f'正在下载 EasyTier… {done // (1024 * 1024)} MB')
            if digest.hexdigest() != asset['digest'].split(':', 1)[1].lower():
                raise ValueError('SHA-256 校验失败，请重试下载。')
            if asset.get('size') and done != asset['size']:
                raise ValueError('下载不完整，请重试。')
            report('校验通过，正在解压…')
            unpacked = os.path.join(stage, 'unpacked')
            os.mkdir(unpacked)
            core = _extract_core(archive_path, unpacked, 'easytier-core.exe' if platform.system() == 'Windows' else 'easytier-core')
            relative = os.path.relpath(core, unpacked)
            # A unique directory preserves existing/custom installations and running binaries.
            import uuid
            final = os.path.join(destination, asset['name'][:-4] + '-' + uuid.uuid4().hex[:8])
            os.rename(unpacked, final)
            _configured_core = os.path.join(final, relative)
            return _configured_core
    finally:
        _download_lock.release()
# 取自 EasyTier 官方 README 的共享节点示例；后续可扩展为用户自建节点。
_shared_peer = "tcp://public.easytier.cn:11010"


def _find_core() -> str:
    if _configured_core and os.path.isfile(_configured_core):
        return _configured_core
    for name in ("easytier-core", "easytier-core.exe"):
        found = shutil.which(name)
        if found:
            return found
    for path in (
        "C:/Program Files/EasyTier/easytier-core.exe",
        "C:/EasyTier/easytier-core.exe",
        os.path.expanduser("~/.local/bin/easytier-core"),
    ):
        if os.path.isfile(path):
            return path
    return ""


def detect(kind: str = "easytier") -> dict:
    """检测支持的 CLI；ZeroTier 保留为检测项，组网入口当前只实现 EasyTier。"""
    kind = (kind or "easytier").lower()
    if kind == "easytier":
        path = _find_core()
    elif kind == "zerotier":
        path = shutil.which("zerotier-cli") or shutil.which("zerotier-cli.bat") or ""
    else:
        path = ""
    return {"installed": bool(path), "path": path}


def _run(command, timeout=10):
    try:
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        result = subprocess.run(command, capture_output=True, text=True, timeout=timeout,
                                creationflags=flags)
        return result.returncode == 0, (result.stdout or result.stderr or "").strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)


def _is_admin() -> bool:
    if os.name != "nt":
        return True
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _ps_quote(value: str) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def _run_elevated(file_path: str, arguments: list[str]) -> int | None:
    """经 UAC 启动程序，并返回子进程 PID；用户拒绝 UAC 时返回 None。"""
    ps_args = ", ".join(_ps_quote(arg) for arg in arguments)
    script = (
        f"$p = Start-Process -FilePath {_ps_quote(file_path)} "
        f"-ArgumentList @({ps_args}) -Verb RunAs -WindowStyle Hidden -PassThru; $p.Id"
    )
    encoded = base64.b64encode(script.encode("utf-16le")).decode("ascii")
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
            capture_output=True, text=True, timeout=20,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        return int((result.stdout or "").strip()) if result.returncode == 0 else None
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def _elevated_stop(pid: int) -> bool:
    script = (
        "$p = Start-Process -FilePath 'taskkill.exe' "
        f"-ArgumentList @('/PID', '{int(pid)}', '/T', '/F') "
        "-Verb RunAs -WindowStyle Hidden -Wait -PassThru; exit $p.ExitCode"
    )
    encoded = base64.b64encode(script.encode("utf-16le")).decode("ascii")
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
            timeout=20, creationflags=subprocess.CREATE_NO_WINDOW,
        )
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _elevated_process_exists(pid: int | None) -> bool:
    if not pid or os.name != "nt":
        return False
    try:
        result = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
            capture_output=True, text=True, timeout=5,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        return result.returncode == 0 and f'"{pid}"' in (result.stdout or "")
    except (OSError, subprocess.TimeoutExpired):
        return False


def _is_running() -> bool:
    global _elevated_pid
    if _process is not None and _process.poll() is None:
        return True
    if _elevated_process_exists(_elevated_pid):
        return True
    _elevated_pid = None
    return False


def easytier_status() -> dict:
    item = detect("easytier")
    with _process_lock:
        running = _is_running()
    return {**item, "running": running}


def setup_easytier(room_name: str, secret: str) -> dict:
    """启动 EasyTier 核心进程；成功只代表本机进程已运行，不承诺已与好友连通。"""
    global _process, _elevated_pid, _session
    room_name, secret = str(room_name or "").strip(), str(secret or "").strip()
    if not room_name or not secret:
        return {"ok": False, "error": "房间名和密钥不能为空"}
    if any(char.isspace() for char in room_name + secret):
        return {"ok": False, "error": "房间名和密钥不能含空白字符"}
    core = _find_core()
    if not core:
        return {"ok": False, "error": "未找到 easytier-core；请在联机 → EasyTier 中选择它的程序文件"}
    ok, _ = _run([core, "--version"])
    if not ok:
        return {"ok": False, "error": "easytier-core 无法执行"}
    with _process_lock:
        if _is_running():
            return {"ok": False, "error": "EasyTier 已在运行，请先停止当前房间"}
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        # 不使用 --no-tun：Minecraft 的直接连接需要可路由到虚拟 IP 的系统网卡。
        import socket
        import uuid
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', 0))
            rpc = f'127.0.0.1:{probe.getsockname()[1]}'
        _session = None
        arguments = ["--network-name", room_name, "--network-secret", secret,
                     "--dhcp", "true", "--rpc-portal", rpc, "-p", _shared_peer]
        if os.name == "nt" and not _is_admin():
            _elevated_pid = _run_elevated(core, arguments)
            _process = None
            if not _elevated_pid:
                return {"ok": False, "error": "未获得管理员授权；创建虚拟网卡需要在 UAC 弹窗中确认"}
        else:
            _process = subprocess.Popen(
                [core, *arguments], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=flags,
            )
            _elevated_pid = None
    time.sleep(0.35)
    if not _is_running():
        return {"ok": False, "error": "EasyTier 启动后立即退出；请检查管理员权限、虚拟网卡和程序版本"}
    _session = {'token': uuid.uuid4().hex, 'rpc': rpc,
                'cli': os.path.join(os.path.dirname(core), 'easytier-cli.exe' if os.name == 'nt' else 'easytier-cli')}
    return {
        "ok": True,
        "room_key": f"{room_name} / {secret}",
        "virtual_ip": "正在查询本机虚拟 IP…",
        "note": f"本机 EasyTier 已启动，使用共享节点 {_shared_peer}",
    }


def stop_easytier() -> bool:
    global _process, _elevated_pid, _session
    with _process_lock:
        if _process is not None and _process.poll() is None:
            _process.terminate()
            try:
                _process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                _process.kill()
        if _elevated_pid is not None and not _elevated_stop(_elevated_pid):
            # 由普通启动器拉起的管理员进程，需要再次经 UAC 停止。
            return False
        _process = None
        _elevated_pid = None
        _session = None
    return True




def register(api):
    global _configured_core, _terracotta_path
    _configured_core = str(api.get_config("easytier_core", "") or "")
    _terracotta_path = str(api.get_config("terracotta_binary", "") or "")
    _install_state.update(terracotta='', easytier='')

    def lan_status(args: dict):
        kind = (args or {}).get("kind", "easytier")
        item = detect(kind)
        suffix = "，运行中" if kind == "easytier" and easytier_status()["running"] else ""
        return ("✅ 已装 " if item["installed"] else "❌ 未装 ") + f"{kind}:{item['path'] or '未找到'}{suffix}"

    def lan_setup(args: dict):
        result = setup_easytier((args or {}).get("room_name", "AMCL-room"), (args or {}).get("secret", ""))
        if result.get("ok"):
            # 保留旧 UI 适配器识别的前缀。
            return f"房间已生成并启动:{result['room_key']} 虚拟IP:{result['virtual_ip']}"
        return f"失败:{result.get('error', '')}"

    api.register_tool(
        name="lan_status", description="检测 EasyTier 或 ZeroTier 命令行工具是否已安装。",
        parameters={"type": "object", "properties": {"kind": {"type": "string", "description": "easytier / zerotier"}}},
        handler=lan_status,
    )
    api.register_tool(
        name="lan_setup", description="启动本机 EasyTier 虚拟局域网房间，返回需分享的房间名与密钥。",
        parameters={"type": "object", "properties": {"room_name": {"type": "string"}, "secret": {"type": "string"}}, "required": ["secret"]},
        handler=lan_setup, write=True, confirm=True,
    )

    def build_easytier_page():
        from launcher_app.ui.easytier_page import EasyTierController, easytier_properties
        from launcher_app.ui.quick_center import ScenePage
        return ScenePage("EasyTier.qml", easytier_properties(),
                         lambda scene, host: EasyTierController(api, scene, host))

    def build_terracotta_page():
        from launcher_app.ui.terracotta_page import TerracottaController, terracotta_properties
        from launcher_app.ui.quick_center import ScenePage
        return ScenePage("Terracotta.qml", terracotta_properties(api),
                         lambda scene, host: TerracottaController(api, scene, host))

    if hasattr(api, 'register_center_page'):
        api.register_center_page('online', 'terracotta', '陶瓦联机', build_terracotta_page)
        api.register_center_page('online', 'easytier', 'EasyTier 设置', build_easytier_page)
    # Prepare components only after a user download/start action.
