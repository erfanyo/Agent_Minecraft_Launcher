import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ColumnLayout {
    id: page
    ResourceBackdrop { surface: page; colors: page.colors }
    required property var colors
    required property var labels
    property int step: 0
    property bool busy: false
    signal navigate(int row)
    LayoutMirroring.enabled: colors.rtl
    LayoutMirroring.childrenInherit: true
    SplitView {
        Layout.fillWidth: true; Layout.fillHeight: true
        handle: Rectangle {
            implicitWidth: 6; color: "transparent"
            Rectangle { anchors.centerIn: parent; width: 2; height: 42; color: page.colors.btn_border }
        }
        Navigation {
            objectName: "steps"; vertical: true; colors: page.colors
            entries: page.labels.steps; active: page.step; enabled: !page.busy
            SplitView.preferredWidth: 168; SplitView.minimumWidth: 108; SplitView.maximumWidth: 310
            onChosen: row => page.navigate(row)
            Component.onCompleted: enterMenu()
        }
        StackLayout {
            SplitView.fillWidth: true; currentIndex: page.step
            onCurrentIndexChanged: if (page.colors.motion) arrival.restart()
            NumberAnimation { id: arrival; target: parent; property: "opacity"; from: 0.65; to: 1; duration: 140 }
            InstallVersions { objectName: "version_tree"; colors: page.colors; labels: page.labels.versions }
            InstallLoader { objectName: "loader_panel"; colors: page.colors; labels: page.labels.loader }
            InstallModOptions { objectName: "shader"; colors: page.colors; caption: page.labels.shader }
            InstallModOptions { objectName: "opt"; colors: page.colors; caption: page.labels.opt }
            HorizonBuilds { objectName: "horizon"; colors: page.colors; labels: page.labels.horizon; enabled: !page.busy }
        }
    }
    RowLayout {
        Layout.fillWidth: true
        InstanceDownloadStatus {
            objectName: "footer"; Layout.fillWidth: true
            colors: page.colors; status: page.labels.initial; importLabel: page.labels.importPack
        }
        ActionButton {
            objectName: "start_instance_download"; primary: true; enabled: !page.busy
            colors: page.colors; text: page.labels.start
        }
    }
}
