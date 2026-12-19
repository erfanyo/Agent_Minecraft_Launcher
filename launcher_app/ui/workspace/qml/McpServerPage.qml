import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

Pane {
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
    padding: 16
    ColumnLayout {
        width: parent.width
        spacing: 12
        Label { text: "MCP Server"; font.bold: true; font.pixelSize: 20 }
        Label {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            text: "启动后可从本机的 MCP 客户端连接启动器。服务仅绑定 127.0.0.1。"
        }
        RowLayout {
            Label { text: "端口" }
            AppSpinBox {
                from: 1024; to: 65535; editable: true; value: page.port
                onValueModified: { page.port = value; page.portEdited(value) }
            }
        }
        RowLayout {
            Button { text: "启动 MCP Server"; onClicked: page.startRequested() }
            Button { text: "停止"; onClicked: page.stopRequested() }
        }
        Label { text: page.message }
        AppTextField {
            Layout.fillWidth: true; readOnly: true; selectByMouse: true
            placeholderText: "连接地址（启动后显示）"; text: page.address
        }
        Label { text: "外部 MCP 客户端"; font.bold: true }
        Label {
            Layout.fillWidth: true; wrapMode: Text.Wrap
            text: "各条目用分号分隔。HTTP 填 URL，本地 stdio 填 名字>=命令。"
        }
        AppTextField { id: clientsField; Layout.fillWidth: true; selectByMouse: true }
    }
}
