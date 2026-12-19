"""Qt Quick forms for editable server details."""
import re

from launcher_app.core.i18n import t
from launcher_app.servers import server_jvm as jvm
from launcher_app.servers import server_jvm_io as jvm_io
from launcher_app.servers import server_players as players


def player_page_properties():
    kinds = ('whitelist', 'ops', 'banned-players', 'banned-ips')
    groups = [dict(key=k, label=t(players.label_for(k)), file=players.filename_for(k)) for k in kinds]
    return dict(groups=groups, labels=dict(
        hint=t('管理白名单、OP 与封禁。服务端运行中或文件格式错误时无法写入。'),
        name=t('玩家名'), ip=t('IP 地址'), refresh=t('刷新'), add=t('添加'), remove=t('移除')))


def setup_player_page(form, directory):
    """Bind player list editing to an existing ServerPlayers.qml root."""
    kinds = ('whitelist', 'ops', 'banned-players', 'banned-ips')

    def refresh(kind, message=''):
        entries, error = players.read_entries(directory, kind)
        rows = []
        for entry in entries or []:
            name = players.entry_name(entry)
            detail = f"Lv{entry.get('level', '?')}" if kind == 'ops' else entry.get('reason', '')
            rows.append(dict(name=name, label=f'{name}  {detail}'.rstrip()))
        form.setProperty('entries', rows)
        count = t('共 {v0} 条。').format(v0=len(rows))
        running = players.server_running(directory)
        form.setProperty('writable', not error and not running)
        notice = error or (t('服务端正在运行，请先停止服务端。') if running else '')
        form.setProperty('status', '⛔ ' + notice if notice else ' '.join(filter(None, (message, count))))

    def change(kind, name, adding):
        entries, error = players.read_entries(directory, kind)
        if error:
            refresh(kind)
            return
        try:
            updated = (players.add_entry(entries, kind, name=name) if adding
                       else players.remove_entry(entries, name))
            result = players.apply_entries(directory, kind, updated)
        except ValueError as exc:
            refresh(kind, f'⛔ {exc}')
            return
        if adding and result['ok']:
            form.added.emit()
        refresh(kind, ('✅ ' if result['ok'] else '⛔ ') + result['message'])

    form.load.connect(refresh)
    form.change.connect(change)
    refresh(kinds[0])
    return form


def player_page(directory):
    from launcher_app.ui.workspace.quick_surface import QuickSurface
    page = QuickSurface('ServerPlayers.qml', player_page_properties())
    setup_player_page(page.rootObject(), directory)
    return page


def runtime_page_properties(directory, report):
    info = jvm_io.current_settings(directory)
    facts = [
        ('加载器', f"{report.get('loader', 'unknown')} {report.get('loaderVersion') or ''}".strip()),
        ('Minecraft', report.get('minecraftVersion') or t('未确认')),
        ('需要 Java', report.get('requiredJava') or t('未记录')),
        ('启动入口', (report.get('verification') or {}).get('entry') or t('未静态验证')),
        ('EULA', t('已接受') if report.get('eulaAccepted') else t('未接受（首次启动需确认）')),
    ]
    return dict(
        facts='\n'.join(f'{t(key)}：{value}' for key, value in facts),
        maximum=jvm_io.parse_gb(info['max']) or 4, minimum=jvm_io.parse_gb(info['min']) or 0,
        extras=' '.join(info['extras']), choices=[dict(label=n, flag=f) for n, f in jvm.GC_CHOICES],
        warning=(t('⚠ 文件里已有启动器不接受的参数，保存会被拒绝，请先手工处理：')
                 + '、'.join(info['unsupported'])) if info['unsupported'] else '',
        status=t('⛔ 服务端正在运行，请先停止服务端。') if jvm_io.server_running(directory) else t('✅ 可以保存。'),
        labels=dict(hint=t('配置保存到 user_jvm_args.txt，修改前会自动备份。'),
                    max=t('最大内存') + ' (GB)', min=t('初始内存') + ' (GB, 0 = ' + t('不设置') + ')',
                    extra=t('额外 JVM 参数'), example=t('例如 -XX:+UseZGC（只支持内存与常用 GC 开关）'),
                    save=t('保存运行配置'), open=t('打开服务端目录')))


def setup_runtime_page(form, directory):
    """Bind runtime JVM editing to an existing ServerRuntime.qml root."""
    def choose_gc(flag):
        args = [arg for arg in jvm.tokenize(form.property('extras'))
                if not re.fullmatch(r'-XX:[+-]Use\w*GC', arg)]
        form.setProperty('extras', ' '.join([*args, flag]))

    def save():
        result = jvm_io.apply_update(directory, max_gb=form.property('maximum'),
                                     min_gb=form.property('minimum') or None,
                                     extras=jvm.tokenize(form.property('extras')), replace_extras=True)
        form.setProperty('status', ('✅ ' if result['ok'] else '⛔ ') + result['message'])

    def open_folder():
        from os_platform.openpath import open_path
        open_path(directory)

    form.chooseGc.connect(choose_gc)
    form.save.connect(save)
    form.openFolder.connect(open_folder)
    return form


def runtime_page(directory, report):
    from launcher_app.ui.workspace.quick_surface import QuickSurface
    page = QuickSurface('ServerRuntime.qml', runtime_page_properties(directory, report))
    setup_runtime_page(page.rootObject(), directory)
    return page
