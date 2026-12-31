import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
    id: page
    required property var colors
    required property var labels
    required property string kind
    property var rows: []
    property var worlds: []
    property string world
    property var selected: []
    property int anchorIndex: -1
    property bool searching
    property bool busy
    property var hits: []
    signal search(string term)
    signal downloadHit(int index)
    property string status
    property bool confirmDeletePending: false
    property string confirmDeleteText: ""
    property bool graphVisible
    property Item createdModGraph
    signal action(string key, var names)
    signal confirmDelete()
    signal dropped(var urls)
    signal worldPicked(string name)
    function createModGraph(properties: var) {
        if (!createdModGraph)
            createdModGraph = modGraphPage.createObject(graphHost, properties)
    }
    function filenameAt(px, py) {
        let pt = list.contentItem.mapFromItem(page, px, py)
        let i = list.indexAt(pt.x, pt.y)
        return i >= 0 ? rows[i].file : ""
    }
    function locate(name) {
        let i = rows.findIndex(r => r.file === name)
        if (i < 0) return false
        selected = [name]; list.positionViewAtIndex(i, ListView.Contain); return true
    }
    function pick(i, mods) {
        if ((mods & Qt.ShiftModifier) && anchorIndex >= 0)
            selected = rows.slice(Math.min(i,anchorIndex), Math.max(i,anchorIndex)+1).map(r=>r.file)
        else {
            let name = rows[i].file
            selected = mods & Qt.ControlModifier ? (selected.includes(name) ? selected.filter(n=>n!==name) : selected.concat([name])) : [name]
            anchorIndex = i
        }
    }
    radius: 12; color: colors.panel_bg
    LayoutMirroring.enabled: colors.rtl; LayoutMirroring.childrenInherit: true
    ColumnLayout {
        objectName: "resourceListPage"
        visible: !page.graphVisible
        anchors.fill: parent; anchors.margins: 12
        AppComboBox {
            Layout.fillWidth: true; visible: page.kind === "datapack"; model: page.worlds
            currentIndex: page.worlds.indexOf(page.world); Accessible.name: page.labels.world
            onActivated: page.worldPicked(currentText)
        }
        RowLayout {
            visible: page.searching; Layout.fillWidth: true
            AppTextField { id: query; Layout.fillWidth: true; placeholderText: page.labels.download; onAccepted: if (!page.busy && text.trim()) page.search(text.trim()) }
            ActionButton { colors: page.colors; text: page.labels.search; enabled: !page.busy && !!query.text.trim(); onClicked: page.search(query.text.trim()) }
        }
        RowLayout {
            visible: page.searching && page.hits.length > 0; Layout.fillWidth: true
            AppComboBox { id: results; Layout.fillWidth: true; model: page.hits; textRole: "title" }
            ActionButton { colors: page.colors; text: page.labels.download; enabled: !page.busy && results.currentIndex >= 0; onClicked: page.downloadHit(results.currentIndex) }
        }
        ListView {
            id: list; Layout.fillWidth: true; Layout.fillHeight: true; clip: true; model: page.rows
            currentIndex: -1
            activeFocusOnTab: true
            keyNavigationEnabled: false
            readonly property bool arrowTarget: true
            readonly property bool arrowGrid: true
            function moveArrow(key: int): bool {
                if (!count || (key !== Qt.Key_Up && key !== Qt.Key_Down)) return false
                const next = currentIndex < 0 ? 0 : currentIndex + (key === Qt.Key_Up ? -1 : 1)
                if (next < 0 || next >= count) return false
                currentIndex = next
                page.pick(next, 0)
                positionViewAtIndex(next, ListView.Contain)
                return true
            }
            ScrollBar.vertical: ScrollBar {}
            delegate: Rectangle {
                required property var modelData
                required property int index
                id: card; width: list.width; height: 60; radius: 8
                color: page.selected.includes(modelData.file) ? page.colors.accent_bg
                       : hover.hovered ? page.colors.bg1 : "transparent"
                MouseArea { anchors.fill: parent; onClicked: mouse => { list.currentIndex = card.index; page.pick(card.index, mouse.modifiers) } }
                RowLayout {
                    anchors.fill: parent; anchors.margins: 6
                    Image { visible: source.toString() !== ""; source: card.modelData.icon || ""; sourceSize.width: 42; sourceSize.height: 42; Layout.preferredWidth: 42; fillMode: Image.PreserveAspectFit }
                    ColumnLayout {
                        Layout.fillWidth: true
                        Text { Layout.fillWidth: true; text: card.modelData.title; color: card.modelData.disabled ? page.colors.muted : page.colors.text; elide: Text.ElideRight; textFormat: Text.PlainText }
                        Text { Layout.fillWidth: true; text: card.modelData.detail; color: page.colors.muted; elide: Text.ElideRight; textFormat: Text.PlainText }
                    }
                    Repeater {
                        model: card.modelData.editable ? [card.modelData.disabled ? "enable":"disable","update","delete"] : []
                        ToolButton {
                            id: cardAction
                            required property string modelData
                            text: ({"enable":"▶","disable":"⊖","update":"↑","delete":"×"})[modelData]
                            palette.buttonText: page.colors.text; Accessible.name: page.labels[modelData]
                            AppToolTip {
                                visible: parent.hovered
                                text: page.labels[parent.modelData]
                            }
                            implicitWidth: 34
                            implicitHeight: 34
                            hoverEnabled: true
                            contentItem: Item {
                                Text {
                                    anchors.centerIn: parent
                                    visible: cardAction.modelData !== "disable"
                                    text: cardAction.text
                                    color: page.colors.text
                                    font.pixelSize: 18
                                }
                                Canvas {
                                    anchors.centerIn: parent
                                    width: 18; height: 18
                                    visible: cardAction.modelData === "disable"
                                    property color ink: page.colors.text
                                    onInkChanged: requestPaint()
                                    onPaint: {
                                        const ctx = getContext("2d")
                                        ctx.clearRect(0, 0, width, height)
                                        ctx.strokeStyle = ink
                                        ctx.lineWidth = 1.8
                                        ctx.beginPath()
                                        ctx.arc(width / 2, height / 2, 6.5, 0, Math.PI * 2)
                                        ctx.moveTo(3, height / 2)
                                        ctx.lineTo(width - 3, height / 2)
                                        ctx.stroke()
                                    }
                                }
                            }
                            background: Rectangle {
                                radius: 7
                                color: cardAction.down ? page.colors.accent_bg_pressed
                                       : cardAction.hovered ? Qt.alpha(page.colors.accent, 0.11) : "transparent"
                                border.width: cardAction.visualFocus ? 2 : 0
                                border.color: page.colors.accent
                            }
                            onClicked: page.action(modelData,[card.modelData.file])
                        }
                    }
                }
                HoverHandler { id: hover }
                AppToolTip {
                    visible: hover.hovered && hover.point.position.x < card.width - 126
                    text: card.modelData.tip || card.modelData.file
                }
            }
            Keys.onPressed: event => {
                if (event.key === Qt.Key_Up || event.key === Qt.Key_Down)
                    event.accepted = moveArrow(event.key)
                else if (event.key === Qt.Key_Space && currentIndex >= 0)
                    page.pick(currentIndex, event.modifiers)
            }
        }
        Flow {
            Layout.fillWidth: true; Layout.preferredHeight: implicitHeight; spacing: 4
            Repeater {
                model: page.kind === "mods" ? ["all","batch","history","graph","folder","refresh"] : ["download","history","folder","refresh"]
                ActionButton {
                    required property string modelData
                    colors: page.colors; text: page.labels[modelData]
                    onClicked: if (modelData === "batch") { if (batch.opened) batch.close(); else batch.open() } else if (modelData === "download") { page.searching = !page.searching; if (page.searching) query.forceActiveFocus() } else page.action(modelData,[])
                    AppMenu {
                        id: batch
                        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
                        Repeater { model: ["enable","disable","delete"]; AppMenuItem { required property string modelData; text: page.labels[modelData]; onTriggered: page.action(modelData,page.selected) } }
                    }
                }
            }
        }
        InlineConfirm {
            objectName: "resourceDeleteConfirm"
            visible: page.confirmDeletePending
            colors: page.colors
            prompt: page.confirmDeleteText
            confirmText: page.labels.delete
            cancelText: page.labels.cancel
            confirmObjectName: "resourceDeleteConfirmYes"
            cancelObjectName: "resourceDeleteConfirmCancel"
            onConfirmed: {
                page.confirmDeletePending = false
                page.confirmDelete()
            }
            onCancelled: page.confirmDeletePending = false
        }
        Text { Layout.fillWidth: true; text: page.status || page.labels.hint; color: page.colors.muted; wrapMode: Text.Wrap; textFormat: Text.PlainText }
    }
    Item {
        id: graphHost
        objectName: "modGraphHost"
        anchors.fill: parent
        visible: page.graphVisible
        clip: true
    }
    Component {
        id: modGraphPage
        ModGraph {
            anchors.fill: parent
            colors: page.colors
            embedded: true
            onBack: page.graphVisible = false
        }
    }
    DropArea {
        anchors.fill: parent
        enabled: !page.graphVisible
        onDropped: drop => { if(drop.hasUrls) page.dropped(drop.urls.map(u=>u.toString())) }
    }
}
