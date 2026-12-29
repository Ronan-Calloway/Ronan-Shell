import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: grp
    property string title: ""
    property color cardColor: "#1d1a16"
    property color borderColor: "#524738"
    property color titleColor: "#c4bba8"
    property string fontFamily: "Departure Mono"
    property int cardRadius: 16
    property int cardPadding: 0
    default property alias content: innerCol.data

    Layout.fillWidth: true
    spacing: 8

    Text {
        visible: grp.title.length > 0
        text: grp.title.toUpperCase()
        color: grp.titleColor
        font.family: grp.fontFamily
        font.pixelSize: 10
        font.weight: Font.Bold
        font.letterSpacing: 1.4
        Layout.leftMargin: 4
    }

    Rectangle {
        Layout.fillWidth: true
        implicitHeight: innerCol.implicitHeight + grp.cardPadding * 2
        radius: grp.cardRadius
        color: grp.cardColor
        border.width: 1
        border.color: grp.borderColor
        clip: true

        Behavior on color { ColorAnimation { duration: 220 } }
        Behavior on border.color { ColorAnimation { duration: 220 } }

        ColumnLayout {
            id: innerCol
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: grp.cardPadding
            spacing: 0
        }
    }
}
