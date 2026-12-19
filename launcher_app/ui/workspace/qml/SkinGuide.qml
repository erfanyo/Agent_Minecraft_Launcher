import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: guide
    required property var colors
    required property var steps
    required property var labels
    property int step: 0
    signal dismissed()
    function restart() {
        step = 0
        nextButton.forceActiveFocus()
    }
    radius: 9
    color: colors.panel_bg
    border.color: colors.panel_border
    implicitHeight: content.implicitHeight + 16

    component GuideButton: Button {
        palette.button: guide.colors.btn_bg
        palette.buttonText: guide.colors.text
        Keys.onReturnPressed: clicked()
    }
    GridLayout {
        id: content
        x: 10; y: 8
        width: parent.width - 20
        columns: width < 520 ? 1 : 2
        Label {
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            text: (guide.step + 1) + "/" + guide.steps.length + "  " + guide.steps[guide.step]
            wrapMode: Text.Wrap
            color: guide.colors.text
        }
        RowLayout {
            GuideButton {
                objectName: "previous"
                text: guide.labels.previous
                enabled: guide.step > 0
                onClicked: --guide.step
            }
            GuideButton {
                id: nextButton
                objectName: "next"
                text: guide.step === guide.steps.length - 1 ? guide.labels.finish : guide.labels.next
                onClicked: {
                    if (guide.step + 1 === guide.steps.length) guide.dismissed()
                    else ++guide.step
                }
            }
            GuideButton {
                objectName: "skip"
                text: guide.labels.skip
                onClicked: guide.dismissed()
            }
        }
    }
}
