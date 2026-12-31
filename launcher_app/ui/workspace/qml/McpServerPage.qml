import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

// Same ScrollView surface, palette and card background as SettingsPage so the
// page matches the opacity of other settings sections. No required properties,
// because inline plugin loaders create this page via Qt.createQmlObject.
ScrollView {
    id: page
    objectName: "mcpSettingsPage"
    property var colors
    property int port: 8766
    property string address
    property string message
    property alias clients: clientsField.text
    signal startRequested()
    signal stopRequested()
    signal portEdited(int value)

    readonly property var _c: {
        if (page.colors !== undefined && page.colors !== null)
            return page.colors
        var item = page.parent
        while (item !== null && item !== undefined) {
            if (item.colors !== undefined && item.colors !== null)
                return item.colors
            item = item.parent
        }
        return ({
            text: "#1f2430", muted: "#5b6472", bg1: "#ffffff", panel_bg: "#f4f6fa",
            accent: "#3B8EEA", accent_bg: "#3B8EEA", btn_disabled_text: "#9aa0a6", btn_disabled_bg: "#eceff3"
        })
    }

    LayoutMirroring.enabled: _c.rtl === true
    LayoutMirroring.childrenInherit: true
    contentWidth: availableWidth
    contentHeight: form.implicitHeight
    padding: 16

    palette.windowText: _c.text
    palette.text: _c.text
    palette.buttonText: _c.text
    palette.window: _c.bg1
    palette.button: _c.bg1
    palette.base: _c.bg1
    palette.highlight: _c.accent_bg

    background: Rectangle {
        color: page._c.panel_bg
        radius: 12
    }

    ColumnLayout {
        id: form
        width: page.availableWidth
        spacing: 12

        Label {
            Layout.fillWidth: true
            text: "MCP Server"
            color: page._c.text
            font.bold: true
            font.pixelSize: 20
        }
        Label {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            color: page._c.muted
            text: "启动后可从本机的 MCP 客户端连接启动器。服务仅绑定 127.0.0.1。"
        }
        RowLayout {
            spacing: 10
            Label { text: "端口"; color: page._c.text }
            AppSpinBox {
                from: 1024; to: 65535; editable: true; value: page.port
                palette.base: page._c.bg1
                palette.text: page._c.text
                onValueModified: { page.port = value; page.portEdited(value) }
            }
            Item { Layout.fillWidth: true }
        }
        RowLayout {
            spacing: 8
            ActionButton { colors: page._c; text: "启动 MCP Server"; onClicked: page.startRequested() }
            ActionButton { colors: page._c; text: "停止"; onClicked: page.stopRequested() }
        }
        Label { Layout.fillWidth: true; wrapMode: Text.Wrap; color: page._c.text; text: page.message }
        AppTextField {
            Layout.fillWidth: true; readOnly: true; selectByMouse: true
            palette.base: page._c.bg1
            palette.text: page._c.text
            placeholderText: "连接地址（启动后显示）"; text: page.address
        }
        Label { Layout.fillWidth: true; color: page._c.text; font.bold: true; text: "外部 MCP 客户端" }
        Label {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            color: page._c.muted
            text: "各条目用分号分隔。HTTP 填 URL，本地 stdio 填 名字>=命令。"
        }
        AppTextField {
            id: clientsField
            Layout.fillWidth: true
            selectByMouse: true
            palette.base: page._c.bg1
            palette.text: page._c.text
        }
    }
}
