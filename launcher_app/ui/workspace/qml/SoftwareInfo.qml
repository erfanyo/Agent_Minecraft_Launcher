import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic

SettingsPage {
    id: page
    required property var cards
    required property var labels
    component Paragraph: Label {
        Layout.fillWidth: true
        color: page.colors.muted
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
    }
    component Heading: Paragraph {
        font.pixelSize: 18
        font.bold: true
        color: page.colors.text
    }
    component Links: Paragraph {
        textFormat: Text.StyledText
        linkColor: page.colors.accent
        onLinkActivated: link => {
            if (link.startsWith("https://")) Qt.openUrlExternally(link)
        }
    }
    Heading { text: "Agent Minecraft Launcher" }
    Paragraph { text: page.labels.version }
    Paragraph { text: page.labels.description }
    Links { text: page.labels.productLinks }
    Heading { text: page.labels.thanks }
    Paragraph { text: page.labels.thanksHint }
    GridLayout {
        Layout.fillWidth: true
        columns: page.availableWidth >= 600 ? 2 : 1
        uniformCellWidths: true
        columnSpacing: 10
        rowSpacing: 10
        Repeater {
            model: page.cards
            delegate: Pane {
                id: card
                required property var modelData
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredWidth: 1
                padding: 12
                background: Rectangle {
                    color: Qt.alpha(page.colors.accent, 0.055)
                    border.color: page.colors.btn_border
                    radius: 9
                }
                contentItem: ColumnLayout {
                    Heading { text: card.modelData.name; font.pixelSize: 15 }
                    Paragraph { text: card.modelData.meta; color: page.colors.text }
                    Paragraph { text: card.modelData.body }
                    Flow {
                        Layout.fillWidth: true
                        spacing: 8
                        Button {
                            flat: true; text: page.labels.project
                            Accessible.name: card.modelData.name + " · " + text
                            onClicked: Qt.openUrlExternally(card.modelData.projectUrl)
                        }
                        Button {
                            flat: true; text: page.labels.license
                            Accessible.name: card.modelData.name + " · " + text
                            onClicked: Qt.openUrlExternally(card.modelData.licenseUrl)
                        }
                    }
                }
            }
        }
    }
    Heading { text: page.labels.services }
    Links { text: page.labels.serviceLinks }
}
