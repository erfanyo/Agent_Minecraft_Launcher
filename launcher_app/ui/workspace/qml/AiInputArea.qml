import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: group
    required property var colors
    required property var labels
    property bool skinEditor: false
    property alias asking: question.visible
    readonly property int extraHeight: (skinEditor ? skinTools.implicitHeight + spacing : 0)
                                       + (asking ? question.implicitHeight + spacing : 0)
    spacing: 6
    AiTools {
        id: skinTools
        objectName: "skinTools"
        embedded: true
        visible: group.skinEditor
        Layout.fillWidth: true
        colors: group.colors
        actions: [{key: "skin", text: group.labels.applySkin, tip: group.labels.skinTip}]
    }
    AiQuestion {
        id: question
        objectName: "question"
        visible: false
        Layout.fillWidth: true
        Layout.preferredHeight: implicitHeight
        colors: group.colors
        labels: group.labels
    }
    AiComposer {
        objectName: "composer"
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.minimumHeight: 100
        colors: group.colors
        labels: group.labels
    }
}
