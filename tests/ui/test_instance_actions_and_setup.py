from types import SimpleNamespace
from unittest.mock import patch
from PySide6.QtWidgets import QWidget, QMessageBox
from launcher_app.ui.command_setup_controller import CommandSetupController
from launcher_app.ui.instance_actions_controller import InstanceActionsController


def test_install_after_bridge_check_keeps_original_directory(qtbot,tmp_path):
    parent=QWidget();qtbot.addWidget(parent)
    current=[str(tmp_path/'old')];jobs=[]
    controller=CommandSetupController(parent=parent,game_dir_for=lambda _:current[0],submit=jobs.append,show_status=lambda _:None,clear_status=lambda:None)
    instance=controller._capture({'id':'one','loader':'fabric','base':'1.20.1'})
    current[0]=str(tmp_path/'new')
    with patch('launcher_app.ui.command_setup_controller.action_question',return_value=QMessageBox.StandardButton.Yes):
        controller._on_bridge_status_ready(instance,{'status':'not_installed','info':{'version':'1'}})
    assert jobs[0].__self__.game_dir==str(tmp_path/'old')


def test_vanilla_rcon_notice_uses_widget_parent(qtbot,tmp_path):
    parent=QWidget();qtbot.addWidget(parent)
    controller=CommandSetupController(parent=parent,game_dir_for=lambda _:str(tmp_path),submit=lambda _:None,show_status=lambda _:None,clear_status=lambda:None)
    with patch('launcher_app.instances.game_command.read_rcon_config',return_value=None),patch('launcher_app.instances.game_command.has_lan_server_properties',return_value=False),patch('launcher_app.ui.command_setup_controller.inline_notice') as notice:
        controller._one_click_rcon_for({'id':'one','loader':None,'base':'1.20.1'})
    assert notice.call_args.args[0] is parent


def actions(parent,service,*,busy=False,settings=None,refresh=None,select=None):
    return InstanceActionsController(parent=parent,service_factory=lambda:service,busy_any=lambda:busy,busy_instance=lambda _:busy,settings=lambda:settings or {},save_last_played=lambda _:None,refresh=refresh or (lambda:None),select=select or (lambda _:None),reload_versions=lambda:None,show_status=lambda _:None,log_feedback=lambda _:None)


def test_clear_busy_never_deletes(qtbot):
    from unittest.mock import Mock
    parent=QWidget();qtbot.addWidget(parent);service=Mock()
    with patch('launcher_app.ui.instance_actions_controller.inline_notice'),patch('launcher_app.ui.instance_actions_controller.action_question') as question:
        actions(parent,service,busy=True).clear()
    service.clear_all.assert_not_called();question.assert_not_called()


def test_rename_updates_last_played_and_selection(qtbot):
    parent=QWidget();qtbot.addWidget(parent);settings={'last_played_instance':'old'};selected=[]
    service=SimpleNamespace(rename=lambda old,name:name.strip())
    with patch('launcher_app.ui.instance_actions_controller.ask_text',return_value=(' new ',True)):
        actions(parent,service,settings=settings,select=selected.append).rename({'id':'old'})
    assert settings['last_played_instance']=='new'
    assert selected==['new']


def test_delete_failure_is_reported_without_success_or_refresh(qtbot):
    from unittest.mock import Mock
    parent=QWidget();qtbot.addWidget(parent)
    service=Mock();service.delete.side_effect=PermissionError('locked')
    refresh=Mock();controller=actions(parent,service,refresh=refresh)
    controller.show_status=Mock()
    with patch('launcher_app.ui.instance_actions_controller.action_question',return_value=QMessageBox.StandardButton.Yes),patch('launcher_app.ui.instance_actions_controller.task_warning') as warning:
        controller.delete({'id':'one'})
    warning.assert_called_once()
    controller.show_status.assert_not_called();refresh.assert_not_called()


def test_clear_partial_failure_never_claims_all_removed(qtbot):
    from unittest.mock import Mock
    from launcher_app.instances.instance_actions import ClearInstancesResult
    parent=QWidget();qtbot.addWidget(parent)
    service=Mock();service.clear_all.return_value=ClearInstancesResult(('good',),(('locked','in use'),))
    controller=actions(parent,service);controller.show_status=Mock()
    with patch('launcher_app.ui.instance_actions_controller.action_question',return_value=QMessageBox.StandardButton.Yes),patch('launcher_app.ui.instance_actions_controller.task_warning') as warning:
        controller.clear()
    assert 'locked' in warning.call_args.args[2]
    controller.show_status.assert_not_called()


def test_cancel_rename_does_not_change_files(qtbot):
    from unittest.mock import Mock
    parent=QWidget();qtbot.addWidget(parent);service=Mock()
    with patch('launcher_app.ui.instance_actions_controller.ask_text',return_value=('new',False)):
        actions(parent,service).rename({'id':'one'})
    service.rename.assert_not_called()


def test_shared_home_asks_inline_before_deleting_instance(qtbot):
    from unittest.mock import Mock
    parent=QWidget();qtbot.addWidget(parent)
    service=Mock()
    parent._confirm_instance_action=Mock(return_value=True)
    with patch('launcher_app.ui.instance_actions_controller.action_question') as question:
        actions(parent,service).delete({'id':'one'})
    service.delete.assert_not_called();question.assert_not_called()
    parent._confirm_instance_action.assert_called_once_with('delete', {'id':'one'})
    with patch('launcher_app.ui.instance_actions_controller.action_question') as question:
        actions(parent,service).clear()
    service.clear_all.assert_not_called();question.assert_not_called()
    parent._confirm_instance_action.assert_called_with('clear')


def test_shared_home_confirmed_action_deletes_without_dialog(qtbot):
    from unittest.mock import Mock
    from launcher_app.instances.instance_actions import ClearInstancesResult
    parent=QWidget();qtbot.addWidget(parent)
    service=Mock()
    service.clear_all.return_value=ClearInstancesResult((), ())
    with patch('launcher_app.ui.instance_actions_controller.action_question') as question:
        actions(parent,service).delete({'id':'one'}, confirm=False)
        actions(parent,service).clear(confirm=False)
    service.delete.assert_called_once_with('one');service.clear_all.assert_called_once()
    question.assert_not_called()


def test_library_inline_instance_confirm_flow():
    from unittest.mock import Mock
    from launcher_app.ui.workspace.library import LibraryActions

    class Probe(LibraryActions):
        pass

    root=Mock();controller=Mock()
    probe=Probe();probe.home_panel=SimpleNamespace(_root=root)
    probe._instance_actions=lambda: controller
    assert probe._confirm_instance_action('delete', {'id':'one'}) is True
    props=dict(call.args for call in root.setProperty.call_args_list)
    assert props['instanceConfirmPending'] is True
    assert 'one' in props['instanceConfirmPrompt']
    probe._confirm_pending_instance_action()
    controller.delete.assert_called_once_with({'id':'one'}, confirm=False)
    assert probe._confirm_instance_action('clear') is True
    probe._confirm_pending_instance_action()
    controller.clear.assert_called_once_with(confirm=False)


def test_server_force_stop_uses_inline_confirm(qtbot):
    from unittest.mock import Mock
    from launcher_app.servers.server_center import ServerCenterController
    parent=QWidget();qtbot.addWidget(parent)
    parent._confirm_server_force_stop=Mock(return_value=True)

    class Probe(ServerCenterController):
        pass

    probe=Probe();probe.host=parent
    probe.selected=lambda: {'id':'one','name':'One','path':'E:/srv'}
    probe._poll_session=lambda:None;probe._run=lambda *a,**k:None;probe._finish_repair=lambda *a,**k:None
    with patch('launcher_app.servers.server_center.managed_status',return_value={'running':True,'pid':42,'sessionId':'s'}), \
         patch('launcher_app.servers.server_center.action_question') as question:
        probe.force_stop()
    parent._confirm_server_force_stop.assert_called_once()
    question.assert_not_called()


def test_library_inline_server_force_stop_confirm_flow():
    from unittest.mock import Mock
    from launcher_app.ui.workspace.library import LibraryActions

    class Probe(LibraryActions):
        pass

    root=Mock();server=Mock();probe=Probe()
    probe.home_panel=SimpleNamespace(_root=root,server_center=server)
    assert probe._confirm_server_force_stop({'name':'One'},{'pid':42}) is True
    props=dict(call.args for call in root.setProperty.call_args_list)
    assert props['serverConfirmPending'] is True
    assert 'One' in props['serverConfirmPrompt'] and '42' in props['serverConfirmPrompt']
    probe._confirm_pending_server_force_stop()
    server.force_stop.assert_called_once_with(confirmed=True)


def test_library_inline_server_runtime_confirm_flow():
    from unittest.mock import Mock
    from launcher_app.ui.workspace.library import LibraryActions

    class Probe(LibraryActions):
        pass

    root=Mock();action=Mock();probe=Probe();probe.home_panel=SimpleNamespace(_root=root)
    assert probe._confirm_server_runtime_action('导出确认',action) is True
    props=dict(call.args for call in root.setProperty.call_args_list)
    assert props['serverConfirmPending'] is True
    assert props['serverConfirmPrompt']=='导出确认'
    assert props['serverConfirmLabel']
    probe._confirm_pending_server_force_stop()
    action.assert_called_once()


def test_server_runtime_actions_use_inline_confirm(qtbot):
    from unittest.mock import Mock, patch
    from launcher_app.servers.server_center import ServerCenterController
    parent=QWidget();qtbot.addWidget(parent)
    asked=[];parent._confirm_server_runtime_action=lambda prompt,action: (asked.append((prompt,action)) or True)

    class Probe(ServerCenterController):
        pass

    p=Probe();p.host=parent
    server={'id':'s1','name':'S1','path':'E:/s','report':{'loader':'fabric','minecraftVersion':'1.20.1','loaderVersion':'0.15'}}
    p.selected=lambda: server
    p.is_running=lambda s: False
    with patch('launcher_app.servers.server_center.task_question') as question:
        p.export_runtime()
    question.assert_not_called();assert len(asked)==1
    asked.clear()
    with patch('launcher_app.servers.server_center.task_question') as question, \
         patch('launcher_app.servers.server_install.inferred_runtime_identity',return_value={'loader':'fabric','minecraftVersion':'1.20.1','loaderVersion':'0.15'}), \
         patch('launcher_app.servers.server_install.installer_source',return_value='src'):
        p.install_runtime()
    question.assert_not_called();assert len(asked)==1 and 'MC 1.20.1' in asked[0][0]


def test_library_server_runtime_prompt_flow():
    from unittest.mock import Mock
    from launcher_app.ui.workspace.library import LibraryActions

    class Probe(LibraryActions):
        pass

    root=Mock();probe=Probe();probe.home_panel=SimpleNamespace(_root=root)
    got=[]
    assert probe._prompt_server_runtime_text('MC 版本：','',got.append) is True
    props=dict(call.args for call in root.setProperty.call_args_list)
    assert props['serverPromptTextPending'] is True and props['serverPrompt']=='MC 版本：'
    probe._confirm_server_runtime_text(' 1.20.1 ')
    assert got==['1.20.1']
    got.clear();root.setProperty.reset_mock()
    assert probe._prompt_server_runtime_choice('选加载器',['forge','fabric'],got.append) is True
    props=dict(call.args for call in root.setProperty.call_args_list)
    assert props['serverPromptChoicePending'] is True
    assert props['serverChoices'][0]['key']=='forge'
    probe._confirm_server_runtime_choice('forge')
    assert got==['forge']
    got.clear()
    probe._prompt_server_runtime_choice('选加载器',['forge','fabric'],got.append)
    probe._confirm_server_runtime_choice('')
    assert got==[None]


def test_server_install_runtime_prompts_inline(qtbot):
    from unittest.mock import Mock, patch
    from launcher_app.servers.server_center import ServerCenterController
    parent=QWidget();qtbot.addWidget(parent)
    prompts=[];confirmed=[]
    parent._prompt_server_runtime_text=lambda prompt,default,callback: (prompts.append(('text',prompt,callback)) or True)
    parent._prompt_server_runtime_choice=lambda prompt,options,callback: (prompts.append(('choice',prompt,options,callback)) or True)
    parent._confirm_server_runtime_action=lambda prompt,action: (confirmed.append(prompt) or True)

    class Probe(ServerCenterController):
        pass

    p=Probe();p.host=parent
    server={'id':'s','name':'S','path':'E:/s','report':{}}
    p.selected=lambda: server
    p.is_running=lambda s: False
    report={'loader':'unknown','minecraftVersion':'','loaderVersion':''}
    with patch('launcher_app.servers.server_install.inferred_runtime_identity',return_value=report), \
         patch('launcher_app.servers.server_install.installer_source',return_value='src'), \
         patch('launcher_app.servers.server_center.task_question') as question, \
         patch('launcher_app.servers.server_center.ask_text') as ask, \
         patch('launcher_app.servers.server_center.choose_item') as choose:
        p.install_runtime()
        ask.assert_not_called();choose.assert_not_called()
        assert [x[0] for x in prompts]==['choice']
        prompts[0][3]('fabric')
        assert [x[0] for x in prompts]==['choice','text']
        prompts[1][2]('1.20.1')
        assert [x[0] for x in prompts]==['choice','text','text']
        prompts[2][2]('0.15')
        assert len(confirmed)==1 and 'MC 1.20.1' in confirmed[0]
        question.assert_not_called()


def test_server_cleanup_and_restore_use_inline_confirm(qtbot):
    from unittest.mock import patch
    from launcher_app.servers.server_center import ServerCenterController
    parent=QWidget();qtbot.addWidget(parent)
    asked=[]
    parent._confirm_server_runtime_action=lambda prompt,action,label=None: (asked.append((prompt,label)) or True)

    class Probe(ServerCenterController):
        pass

    p=Probe();p.host=parent
    p.selected=lambda: {'id':'s','path':'E:/s','name':'S'}
    p._last_repair={'id':'s','disabled':['a.jar']}
    p.is_running=lambda s: False
    with patch('launcher_app.servers.server_center.task_question') as question:
        p.restore_repair_mods()
    question.assert_not_called();assert asked and asked[-1][1]=='恢复 Mod'
    with patch('launcher_app.servers.server_center.task_question') as question:
        p.offer_test_instance_cleanup({'id':'s','packagePath':'E:/s'})
    question.assert_not_called();assert asked[-1][1]=='删除测试实例'


def test_server_launch_uses_inline_confirm(qtbot):
    from pathlib import Path
    from unittest.mock import patch
    from launcher_app.servers.server_center import ServerCenterController
    parent=QWidget();qtbot.addWidget(parent)
    prompts=[]
    def show(prompt,on_confirm,on_cancel=None,**kw):
        prompts.append((prompt,on_confirm,on_cancel,kw));return True
    parent._prompt_system_confirm=show

    class Probe(ServerCenterController):
        pass

    p=Probe();p.host=parent
    p._finish_repair=lambda *a,**k:None
    p._run=lambda *a,**k:None
    server={'id':'s','name':'S','path':str(Path('.').resolve()),'report':{'minecraftVersion':'1.20.1'}}
    plan={'entry':'server.jar','arguments':[],'minecraftVersion':'1.20.1','requiredJava':17}
    with patch('launcher_app.servers.server_center.task_question') as question:
        p._confirm_launch(server,Path('.').resolve(),plan,17,(17,None))
    question.assert_not_called();assert len(prompts)==1
    assert 'server.jar' in prompts[0][0]
    assert p._awaiting_launch_confirmation is True
    prompts[0][2]()
    assert p._awaiting_launch_confirmation is False


def test_folder_instance_import_uses_inline_confirm():
    from types import SimpleNamespace
    from launcher_app.resources.folder_instance_import import start_import
    seen={}
    window=SimpleNamespace()
    window._prompt_system_confirm=lambda prompt,proceed,on_cancel=None,**kw: (seen.update(prompt=prompt,proceed=proceed) or True)
    window._folder_import_task=None
    start_import(window,['E:/versions/demo'])
    assert 'E:/versions/demo' in seen['prompt']
    assert callable(seen['proceed'])


def test_server_repair_item_uses_inline_confirm(qtbot):
    from unittest.mock import patch
    from launcher_app.servers.server_center import ServerCenterController
    parent=QWidget();qtbot.addWidget(parent)
    seen=[]
    parent._prompt_system_confirm=lambda prompt,on_confirm,on_cancel=None,**kw: (seen.append((prompt,on_confirm,on_cancel,kw)) or True)

    class Probe(ServerCenterController):
        pass

    p=Probe();p.host=parent
    p._repair={'id':'s','attempted':set(),'disabled':[],'auto_exclude':False}
    row={'name':'Mod','file':'a.jar','reason':'client only','evidence':''}
    with patch('launcher_app.servers.repair_policy.client_only_candidates',return_value=[row]), \
         patch('launcher_app.servers.server_center.task_question') as question:
        p._offer_repair({'id':'s'}, {'notes':[],'suggestions':[]})
    question.assert_not_called();assert len(seen)==1
    assert 'a.jar' in seen[0][0]
    assert seen[0][3].get('confirm_label')=='停用并重试'


def test_command_setup_uses_inline_confirm(qtbot):
    from unittest.mock import Mock
    parent=QWidget();qtbot.addWidget(parent)
    asked=[];parent._confirm_command_setup=lambda prompt,action: (asked.append((prompt,action)) or True)
    controller=CommandSetupController(parent=parent,game_dir_for=lambda _:'E:/g',submit=Mock(),show_status=lambda _:None,clear_status=lambda:None)
    inst={'id':'one','base':'1.20.1','loader':'fabric'}
    action=Mock()
    with patch('launcher_app.ui.command_setup_controller.action_question') as question:
        controller._confirm_setup(inst,'测试提示',action)
    question.assert_not_called()
    assert len(asked)==1
    prompt,callback=asked[0]
    assert 'one' in prompt and '测试提示' in prompt
    action.assert_not_called()
    callback()
    action.assert_called_once()


def test_command_setup_falls_back_to_dialog_without_home(qtbot):
    from unittest.mock import Mock
    parent=QWidget();qtbot.addWidget(parent)
    controller=CommandSetupController(parent=parent,game_dir_for=lambda _:'E:/g',submit=Mock(),show_status=lambda _:None,clear_status=lambda:None)
    inst={'id':'one','base':'1.20.1','loader':'fabric'}
    action=Mock()
    with patch('launcher_app.ui.command_setup_controller.action_question',return_value=QMessageBox.StandardButton.No) as question:
        controller._confirm_setup(inst,'测试提示',action)
        question.assert_called_once()
        action.assert_not_called()
        question.return_value=QMessageBox.StandardButton.Yes
        controller._confirm_setup(inst,'测试提示',action)
        action.assert_called_once()


def test_library_inline_command_setup_confirm_flow():
    from unittest.mock import Mock
    from launcher_app.ui.workspace.library import LibraryActions

    class Probe(LibraryActions):
        pass

    root=Mock();probe=Probe();probe.home_panel=SimpleNamespace(_root=root)
    action=Mock()
    assert probe._confirm_command_setup('setup prompt',action) is True
    props=dict(call.args for call in root.setProperty.call_args_list)
    assert props['setupConfirmPending'] is True
    assert props['setupConfirmPrompt']=='setup prompt'
    probe._confirm_pending_command_setup()
    action.assert_called_once()


def test_instance_maintenance_uses_inline_confirm(qtbot):
    from unittest.mock import Mock, patch
    from launcher_app.ui import maintenance_ui
    owner=Mock();owner.inst_id='trial';owner.game_dir='E:/g';owner.inst_dir='E:/g/versions/trial'
    owner._maintenance_task=None
    asked=[]
    owner._show_maintenance_confirm=lambda prompt,action: (asked.append((prompt,action)) or True)
    with patch('launcher_app.ui.maintenance_ui.action_question') as question, \
         patch('launcher_app.instances.instance_maintenance.imported',return_value=False):
        maintenance_ui.run(owner,'repair_core')
    question.assert_not_called()
    assert len(asked)==1
    prompt,callback=asked[0]
    assert 'trial' in prompt and '维护' in prompt
    with patch('launcher_app.ui.maintenance_ui.BackgroundTask') as task_cls, \
         patch('launcher_app.instances.instance_maintenance.imported',return_value=False):
        maintenance_ui.run(owner,'repair_core',_confirmed=True)
    task_cls.assert_called_once()
    task_cls.return_value.start.assert_called_once()


def test_instance_details_maintenance_confirm_row(qtbot, request):
    from PySide6.QtCore import QObject
    from launcher_app.ui.instance_manager import InstanceManagerDialog
    manager=InstanceManagerDialog()
    request.addfinalizer(manager.deleteLater)
    manager.show();qtbot.wait(100)
    root=manager.rootObject()
    confirm=root.findChild(QObject,'instanceMaintenanceConfirm')
    assert confirm is not None and not confirm.property('visible')
    root.setProperty('confirmText','确认实例维护');root.setProperty('confirmPending',True)
    qtbot.wait(50)
    assert confirm.property('visible')
    seen=[]
    root.confirmAction.connect(lambda: seen.append(True))
    root.findChild(QObject,'instanceMaintenanceConfirmYes').clicked.emit()
    qtbot.wait(50)
    assert seen==[True] and root.property('confirmPending') is False


def test_rename_uses_inline_input_in_shared_home(qtbot):
    from unittest.mock import Mock
    parent=QWidget();qtbot.addWidget(parent)
    asked=[];parent._request_instance_rename=lambda inst,prompt: (asked.append((inst,prompt)) or True)
    service=Mock()
    with patch('launcher_app.ui.instance_actions_controller.ask_text') as ask:
        actions(parent,service).rename({'id':'old','name':'Old'})
    ask.assert_not_called();service.rename.assert_not_called()
    assert len(asked)==1 and asked[0][0]['id']=='old'


def test_library_inline_rename_confirm_flow():
    from unittest.mock import Mock
    from launcher_app.ui.workspace.library import LibraryActions

    class Probe(LibraryActions):
        pass

    root=Mock();controller=Mock();probe=Probe();probe.home_panel=SimpleNamespace(_root=root)
    probe._instance_actions=lambda: controller
    inst={'id':'old','name':'Old'}
    assert probe._request_instance_rename(inst,'rename prompt') is True
    props=dict(call.args for call in root.setProperty.call_args_list)
    assert props['renamePending'] is True
    assert props['renamePrompt']=='rename prompt'
    assert props['renameValue']=='Old'
    probe._confirm_pending_instance_rename(' new ')
    controller.rename.assert_called_once_with(inst,'new')


def test_library_inline_cloud_link_input_flow():
    from unittest.mock import Mock, patch
    from launcher_app.ui.workspace.library import LibraryActions

    class Probe(LibraryActions):
        pass

    root=Mock();probe=Probe();probe.home_panel=SimpleNamespace(_root=root)
    probe._request_cloud_link_import()
    props=dict(call.args for call in root.setProperty.call_args_list)
    assert props['cloudLinkPending'] is True
    assert props['cloudLinkPrompt']
    with patch('launcher_app.ui.browser_downloads.start_cloud_browser_import') as start:
        probe._confirm_cloud_link_import(' https://pan.example/s/1 ')
    start.assert_called_once_with(probe,'https://pan.example/s/1')


def test_task_actions_pack_import_prompt_flow():
    from unittest.mock import Mock
    from launcher_app.ui.workspace.tasks import TaskActions

    class Probe(TaskActions):
        pass

    root=Mock();probe=Probe();probe.home_panel=SimpleNamespace(_root=root)
    got=[]
    assert probe._prompt_pack_import_text('版本','1.20.1',got.append) is True
    props=dict(call.args for call in root.setProperty.call_args_list)
    assert props['packImportTextPending'] is True and props['packImportTextValue']=='1.20.1'
    probe._confirm_pack_import_text(' 1.20.1 ')
    assert got==['1.20.1']
    got.clear();root.setProperty.reset_mock()
    assert probe._prompt_pack_import_choice('加载器',['(原版)','fabric'],got.append) is True
    props=dict(call.args for call in root.setProperty.call_args_list)
    assert props['packImportChoicePending'] is True
    assert props['packImportChoices'][0]['key']=='(原版)'
    probe._confirm_pack_import_choice('fabric')
    assert got==['fabric']


def test_task_actions_import_review_flow():
    from unittest.mock import Mock
    from launcher_app.ui.workspace.tasks import TaskActions

    class Probe(TaskActions):
        pass

    root=Mock();probe=Probe();probe.home_panel=SimpleNamespace(_root=root)
    action=Mock()
    assert probe._prompt_import_review('智能导入审查',action) is True
    props=dict(call.args for call in root.setProperty.call_args_list)
    assert props['importReviewPending'] is True
    assert props['importReviewMessage']=='智能导入审查'
    probe._confirm_import_review()
    action.assert_called_once()


def test_task_actions_smart_source_prompt_flow():
    from unittest.mock import Mock
    from launcher_app.ui.workspace.tasks import TaskActions

    class Probe(TaskActions):
        pass

    root=Mock();probe=Probe();probe.home_panel=SimpleNamespace(_root=root)
    got=[]
    assert probe._prompt_smart_import_source('选择整合包来源。',[('file','选择压缩包'),('folder','选择文件夹')],got.append) is True
    props=dict(call.args for call in root.setProperty.call_args_list)
    assert props['smartSourceChoicePending'] is True
    assert props['smartSourceChoices'][0]=={'key':'file','label':'选择压缩包'}
    probe._confirm_smart_import_source('folder')
    assert got==['folder']


def test_library_system_confirm_flow():
    from unittest.mock import Mock
    from launcher_app.ui.workspace.library import LibraryActions

    class Probe(LibraryActions):
        pass

    root=Mock();probe=Probe();probe.home_panel=SimpleNamespace(_root=root)
    yes=Mock();no=Mock()
    assert probe._prompt_system_confirm('游戏异常退出，要自动重启吗？',yes,no,confirm_label='重启') is True
    props=dict(call.args for call in root.setProperty.call_args_list)
    assert props['systemConfirmPending'] is True
    assert props['systemConfirmConfirmLabel']=='重启'
    assert props['systemConfirmPrompt']=='游戏异常退出，要自动重启吗？'
    probe._confirm_system_confirm(True)
    yes.assert_called_once();no.assert_not_called()
    probe._prompt_system_confirm('再问一次',yes,no)
    probe._confirm_system_confirm(False)
    no.assert_called_once()
    option=Mock()
    probe._prompt_system_confirm('备份这个实例的世界吗？',yes,no,option_text='以后不再提醒',on_option=option)
    props=dict(call.args for call in root.setProperty.call_args_list)
    assert props['systemConfirmOptionText']=='以后不再提醒'
    probe._confirm_system_confirm(True,True)
    option.assert_called_once()
    probe._prompt_system_confirm('杀毒提示',yes,no,confirm_label='关闭',single_action=True)
    props=dict(call.args for call in root.setProperty.call_args_list)
    assert props['systemConfirmSingleAction'] is True


def test_library_system_choice_flow():
    from unittest.mock import Mock
    from launcher_app.ui.workspace.library import LibraryActions

    class Probe(LibraryActions):
        pass

    root=Mock();probe=Probe();probe.home_panel=SimpleNamespace(_root=root)
    got=[]
    assert probe._prompt_system_choice('安装到哪个世界？',[('World 1','World 1'),('World 2','World 2')],got.append) is True
    props=dict(call.args for call in root.setProperty.call_args_list)
    assert props['systemChoicePending'] is True
    assert props['systemChoiceChoices'][0]=={'key':'World 1','label':'World 1'}
    probe._confirm_system_choice('World 2')
    assert got==['World 2']


def test_resource_favorite_delete_uses_inline_confirm(qtbot):
    from unittest.mock import patch
    from launcher_app.ui.resource_center import ResourceCenterController
    parent=QWidget();qtbot.addWidget(parent)
    seen=[]
    parent._prompt_system_confirm=lambda prompt,on_confirm,on_cancel=None,**kw: (seen.append(prompt) or True)

    class Probe(ResourceCenterController):
        pass

    p=Probe();p.host=parent
    p._current_fav_folder=lambda:'Friends'
    p._fav_data={'Friends':{}}
    with patch('launcher_app.ui.resource_center._resource_decision') as decision:
        p._remove_fav_version('slug','1.0')
        p._on_fav_del_folder()
    decision.assert_not_called()
    assert len(seen)==2 and '1.0' in seen[0] and 'Friends' in seen[1]
