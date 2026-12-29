import QtQuick
import QtQuick.Layouts

Item {
    id: row
    property string title: ""
    property string description: ""
    property bool isLast: false
    property color textColor: "#f5f1e6"
    property color descColor: "#b8ae9c"
    property color dividerColor: "#26ffffff"
    property string fontTitle: "Adwaita Sans, Noto Sans"
    property string fontMono: "Departure Mono"
    property int horizontalPadding: 16
    property int verticalPadding: 12
    property bool stacked: false
    default property alias control: ctrlSlot.data

    Layout.fillWidth: true
    implicitHeight: grid.implicitHeight + row.verticalPadding * 2

    GridLayout {
        id: grid
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        anchors.leftMargin: row.horizontalPadding
        anchors.rightMargin: row.horizontalPadding
        columns: row.stacked ? 1 : 2
        columnSpacing: 14
        rowSpacing: 8

        ColumnLayout {
            Layout.fillWidth: true
            Layout.minimumWidth: 150
            spacing: 2

            Text {
                text: row.title
                color: row.textColor
                font.family: row.fontTitle
                font.pixelSize: 13
                font.weight: Font.Medium
                elide: Text.ElideRight
                Layout.fillWidth: true
            }

            Text {
                visible: row.description.length > 0
                text: row.description
                color: row.descColor
                font.family: row.fontTitle
                font.pixelSize: 11
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
                opacity: 0.85
            }
        }

        RowLayout {
            id: ctrlSlot
            Layout.alignment: row.stacked ? (Qt.AlignLeft | Qt.AlignVCenter) : (Qt.AlignRight | Qt.AlignVCenter)
            Layout.fillWidth: row.stacked
            spacing: 8
        }
    }

    Rectangle {
        visible: !row.isLast
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: row.horizontalPadding
        anchors.rightMargin: row.horizontalPadding
        height: 1
        color: row.dividerColor
    }
}
