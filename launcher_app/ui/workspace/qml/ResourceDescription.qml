import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

Item {
    id: page
    ResourceBackdrop { surface: page; colors: page.colors; visible: page.showBackdrop }
    required property var colors
    property bool showBackdrop: true
    required property var labels
    property string original
    property string translation
    property string note
    property bool caution
    property bool translateVisible
    property bool translateEnabled: true
    property string translateText
    property bool compatVisible
    property string summary
    property string details
    property bool expandable
    property bool expanded
    signal translate()
    property string title
    property string meta
    property string compatRange
    property string rangeTip
    property string links
    property string emptyText
    property bool loaded: false
    property alias scrollPosition: scroll.contentY
    readonly property real maxScroll: Math.max(0, scroll.contentHeight - scroll.height)
    signal openLink(string url)
    function reset(message) {
        title = ""; meta = ""; compatRange = ""; rangeTip = ""; links = ""
        loaded = false; emptyText = message; scroll.contentY = 0
    }
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    component Heading: Label {
        Layout.fillWidth: true; color: page.colors.text
        font.bold: true; wrapMode: Text.Wrap; textFormat: Text.PlainText
    }
    component CopyText: TextEdit {
        Layout.fillWidth: true
        readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap
        textFormat: TextEdit.PlainText; color: page.colors.text
    }
    Flickable {
        id: scroll
        anchors.fill: parent; clip: true
        contentWidth: width; contentHeight: column.implicitHeight
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar {}
        ColumnLayout {
        id: column; width: Math.max(1, scroll.width - 12); spacing: 6
        Heading { text: page.title; visible: !!text }
        CopyText { text: page.meta; visible: !!text; color: page.colors.muted }
        CopyText {
            text: page.compatRange; visible: !!text
            HoverHandler { id: hover }
            AppToolTip {
                visible: hover.hovered && !!page.rangeTip
                text: page.rangeTip
            }
        }
        ColumnLayout {
            visible: page.loaded; Layout.fillWidth: true
        Heading { visible: page.translation.length > 0; text: page.labels.original }
        CopyText { visible: text.length > 0; text: page.original }
        Heading { visible: page.translation.length > 0; text: page.labels.translation }
        CopyText { visible: text.length > 0; text: page.translation }
        Label {
            Layout.fillWidth: true; visible: text.length > 0; text: page.note
            color: page.caution ? page.colors.text : page.colors.muted
            textFormat: Text.PlainText; wrapMode: Text.Wrap
        }
        ActionButton {
            visible: page.translateVisible; enabled: page.translateEnabled
            colors: page.colors; text: page.translateText; onClicked: page.translate()
        }
        Heading { visible: page.compatVisible; text: page.labels.compat }
        CopyText { visible: page.compatVisible; text: page.summary }
        CopyText { visible: page.compatVisible && page.expanded && page.expandable; text: page.details }
        ActionButton {
            visible: page.compatVisible && page.expandable; colors: page.colors
            text: page.expanded ? page.labels.less : page.labels.more
            onClicked: page.expanded = !page.expanded
        }
        }
        Label {
            Layout.fillWidth: true; visible: !!text; wrapMode: Text.Wrap
            text: page.links; textFormat: Text.RichText; linkColor: page.colors.accent
            onLinkActivated: link => page.openLink(link)
        }
        CopyText { text: page.emptyText; visible: !!text; color: page.colors.muted }
        }
    }
}
