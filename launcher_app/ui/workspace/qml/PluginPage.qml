import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Item {
    id: page
    objectName: "pluginSettingsPage"
    required property var colors
    required property string name
    required property string accessibleName
    property bool enabledPlugin: false
    signal toggle(bool enabled)

    ColumnLayout {
        anchors.fill: parent
        spacing: 8
        PluginToggle {
            Layout.fillWidth: true
            Layout.preferredHeight: 44
            colors: page.colors
            name: page.name
            accessibleName: page.accessibleName
            enabledPlugin: page.enabledPlugin
            onToggle: enabled => page.toggle(enabled)
        }
        Item {
            id: contentHost
            Layout.fillWidth: true
            Layout.fillHeight: true
        }
    }
    function mountInline(source) {
        const item = Qt.createQmlObject(source, contentHost, "plugin-settings.qml")
        if (item) item.anchors.fill = contentHost
        return item
    }
    function mountComponent(urlString, props) {
        const component = Qt.createComponent(urlString)
        if (component.status === Component.Error) {
            console.warn("插件设置页加载失败:", urlString, component.errorString())
            return null
        }
        const item = component.createObject(contentHost, props || {})
        if (!item) return null
        item.anchors.fill = contentHost
        if (item.colors !== undefined) {
            try { item.colors = page.colors } catch (error) {}
        }
        return item
    }
    onColorsChanged: {
        if (!contentHost.children.length) return
        const item = contentHost.children[0]
        try {
            if (item.colors !== undefined) item.colors = page.colors
        } catch (error) {
            // Plugin pages may not opt into the shared palette property.
        }
    }
}
