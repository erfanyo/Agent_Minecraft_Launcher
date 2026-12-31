"""Load the same page descriptors that shipped plugins register with the launcher."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from launcher_app.extensions import plugin_manager as pm
from launcher_app.features import mcp_server
from plugins import craftloom


def test_external_plugin_widget_factory_uses_legacy_window(monkeypatch):
    def register(api):
        api.register_tool("demo", "demo", {"type": "object"}, lambda args: "")
        api.register_main_tab("legacy", lambda: None)

    module = SimpleNamespace(PLUGIN_API_VERSION=1, register=register)
    monkeypatch.setattr(pm, "_load_plugin_module", lambda path: module)
    try:
        assert pm.load_plugin("legacy", "unused", set(), {"third_party_plugins_enabled": True})
        from launcher_app.extensions.qml_page import LegacyWidgetPage
        label, build = pm.MAIN_TABS[-1]
        assert label == "legacy"
        assert isinstance(build.__self__, LegacyWidgetPage)
    finally:
        pm.MAIN_TABS[:] = [(l, b) for l, b in pm.MAIN_TABS if l != "legacy"]
        pm.TOOLS.pop("legacy__demo", None)
        pm.TOOL_POLICIES.pop("legacy__demo", None)


@pytest.mark.parametrize("module", [craftloom, mcp_server])
def test_shipped_qml_page_loads(qtbot, module):
    from launcher_app.ui.workspace.workspace_shell import WorkspaceShell
    from pytestqt.qtbot import _add_widget
    api = Mock()
    api.qml_page = pm.PluginAPI.qml_page
    api.get_config.side_effect = lambda key, default: default
    module.register(api)
    shell = WorkspaceShell()
    _add_widget(qtbot._request.node, shell)
    shell.show()
    qtbot.wait(50)
    if module is craftloom:
        descriptor = api.register_instance_section.call_args.args[1]
        item = shell.create_inline_page(descriptor.source, name="craftloom-test")
        descriptor.setup(item, SimpleNamespace(instance_id="sample"))
        assert item.property("instanceName") == "sample"
    else:
        descriptor, = api.register_settings_page.call_args.args
        item = shell.create_inline_page(descriptor.source, name="mcp-test")
        descriptor.setup(item)
        assert item.property("port") == 8766
    assert not shell.errors()
