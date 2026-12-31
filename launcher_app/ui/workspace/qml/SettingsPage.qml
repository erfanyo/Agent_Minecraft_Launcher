import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ScrollView {
    id: page
    required property var colors
    default property alias sections: form.data
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    contentWidth: availableWidth
    contentHeight: form.implicitHeight
    padding: 16
    palette.windowText: colors.text
    palette.text: colors.text
    palette.buttonText: colors.text
    palette.window: colors.bg1
    palette.button: colors.bg1
    palette.base: colors.bg1
    palette.highlight: colors.accent_bg
    background: Rectangle { color: page.colors.panel_bg; radius: 12 }
    function closeFloatingPopups(object) {
        if (!object) return
        if (object.popup && object.popup.opened) object.popup.close()
        if (object.opened === true && typeof object.close === "function") object.close()
        const entries = object.data !== undefined ? object.data : (object.children || [])
        for (let i = 0; i < entries.length; ++i) closeFloatingPopups(entries[i])
    }
    // Popup.Window siblings do not move with the ScrollView content. Close
    // settings dropdowns/menus as soon as the underlying page scrolls.
    Connections {
        target: page.contentItem
        function onContentYChanged() { page.closeFloatingPopups(page.contentItem) }
    }
    component PreferenceSwitch: Switch {
        id: control
        readonly property bool arrowTarget: true
        Keys.onReturnPressed: event => { if (!event.isAutoRepeat) click() }
        Keys.onEnterPressed: event => { if (!event.isAutoRepeat) click() }
        required property var colors
        Layout.fillWidth: true
        spacing: 10
        indicator: Rectangle {
            implicitWidth: 40; implicitHeight: 22
            x: control.mirrored ? control.width - width - control.rightPadding : control.leftPadding
            anchors.verticalCenter: parent.verticalCenter
            radius: height / 2
            color: control.checked ? control.colors.accent_bg : control.colors.bg1
            border.color: control.visualFocus || control.checked ? control.colors.accent : control.colors.muted
            border.width: control.visualFocus ? 2 : 1
            Behavior on color { ColorAnimation { duration: control.colors && control.colors.motion === false ? 0 : 150; easing.type: Easing.OutCubic } }
            Rectangle {
                width: 14; height: width; radius: width / 2
                x: 4 + (parent.width - width - 8) * control.visualPosition
                anchors.verticalCenter: parent.verticalCenter
                color: control.checked ? "white" : control.colors.muted
                Behavior on x { NumberAnimation { duration: control.colors && control.colors.motion === false ? 0 : 170; easing.type: Easing.OutCubic } }
                Behavior on color { ColorAnimation { duration: control.colors && control.colors.motion === false ? 0 : 150 } }
            }
        }
        contentItem: Text {
            leftPadding: control.mirrored ? 0 : control.indicator.width + control.spacing
            rightPadding: control.mirrored ? control.indicator.width + control.spacing : 0
            text: control.text
            color: control.colors.text
            wrapMode: Text.Wrap
            verticalAlignment: Text.AlignVCenter
        }
    }
    ColumnLayout {
        id: form
        width: page.availableWidth
        spacing: 12
    }
}
