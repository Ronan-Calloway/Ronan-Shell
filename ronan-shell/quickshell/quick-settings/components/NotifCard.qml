pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts

// Golden Glass notification row: gilded-to-bronze spine, clean modern type hierarchy.
Rectangle {
    id: card

    property int notifId: -1
    property string app: ""
    property string summary: ""
    property string body: ""
    property string fontFamily: "JetBrainsMono Nerd Font Mono"
    property color cAccent: "#e9c170"
    property color cArcane: "#c8955a"
    property color cText: "#f3efe2"
    property color cSub: "#cbbd9f"
    property color cDanger: "#ef7480"
    property bool dismissible: notifId >= 0

    signal dismissed()

    width: ListView.view ? ListView.view.width : implicitWidth
    implicitHeight: col.implicitHeight + 14
    radius: 8
    color: rowHover.hovered ? "#1ce9c170" : "transparent"
    Behavior on color { ColorAnimation { duration: 140 } }

    HoverHandler { id: rowHover }

    // Gilded-to-bronze rune spine
    Rectangle {
        anchors.left: parent.left
        anchors.leftMargin: 2
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.topMargin: 7
        anchors.bottomMargin: 7
        width: 2
        radius: 1
        opacity: rowHover.hovered ? 0.95 : 0.55
        gradient: Gradient {
            orientation: Gradient.Vertical
            GradientStop { position: 0.0; color: card.cAccent }
            GradientStop { position: 0.55; color: card.cArcane }
            GradientStop { position: 1.0; color: "#00c8955a" }
        }
        Behavior on opacity { NumberAnimation { duration: 140 } }
    }

    // Cool hairline separator at the bottom of each row
    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: 8
        anchors.rightMargin: 4
        height: 1
        color: "#244a3a25"
    }

    ColumnLayout {
        id: col
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.leftMargin: 11
        anchors.rightMargin: 3
        anchors.topMargin: 7
        spacing: 2

        RowLayout {
            Layout.fillWidth: true
            spacing: 5

            Rectangle {
                Layout.preferredWidth: 4
                Layout.preferredHeight: 4
                rotation: 45
                Layout.alignment: Qt.AlignVCenter
                color: card.cAccent
                opacity: 0.95
            }
            Text {
                Layout.fillWidth: true
                text: card.app || "Notification"
                elide: Text.ElideRight
                maximumLineCount: 1
                color: card.cAccent
                font.family: card.fontFamily
                font.pixelSize: 8
                font.bold: true
                font.letterSpacing: 0.7
            }
            Rectangle {
                visible: card.dismissible
                Layout.preferredWidth: 18
                Layout.preferredHeight: 18
                radius: 6
                color: dismissMouse.containsMouse ? "#40ef7480" : "transparent"
                border.width: dismissMouse.containsMouse ? 1 : 0
                border.color: "#99ef7480"
                Behavior on color { ColorAnimation { duration: 120 } }
                Text {
                    anchors.centerIn: parent
                    text: "✕"
                    color: dismissMouse.containsMouse ? card.cDanger : card.cSub
                    font.family: card.fontFamily
                    font.pixelSize: 8
                }
                MouseArea {
                    id: dismissMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: card.dismissed()
                }
            }
        }

        Text {
            Layout.fillWidth: true
            visible: card.summary.length > 0
            text: card.summary
            elide: Text.ElideRight
            maximumLineCount: 1
            color: card.cText
            font.family: card.fontFamily
            font.pixelSize: 10
            font.bold: true
        }

        Text {
            Layout.fillWidth: true
            visible: card.body.length > 0
            text: card.body
            elide: Text.ElideRight
            maximumLineCount: 2
            wrapMode: Text.Wrap
            color: card.cSub
            font.family: card.fontFamily
            font.pixelSize: 9
            lineHeight: 1.2
        }
    }
}
