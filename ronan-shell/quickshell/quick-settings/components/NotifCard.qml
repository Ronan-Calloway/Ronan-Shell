pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts

// Runic notification row: flat translucent row with gold header and hairline divider.
Rectangle {
    id: card

    property int notifId: -1
    property string app: ""
    property string summary: ""
    property string body: ""
    property string fontFamily: "JetBrainsMono Nerd Font Mono"
    property color cAccent: "#f5bf56"
    property color cText: "#f3efe2"
    property color cSub: "#c9bda4"
    property color cDanger: "#d46a5f"
    property bool dismissible: notifId >= 0

    signal dismissed()

    width: ListView.view ? ListView.view.width : implicitWidth
    implicitHeight: col.implicitHeight + 24
    radius: 8
    color: rowHover.hovered ? "#14f5bf56" : "transparent"
    Behavior on color { ColorAnimation { duration: 140 } }

    HoverHandler { id: rowHover }

    // Hairline separator at the bottom of each row
    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: 6
        anchors.rightMargin: 6
        height: 1
        color: "#243f3324"
    }

    ColumnLayout {
        id: col
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.leftMargin: 14
        anchors.rightMargin: 10
        anchors.topMargin: 12
        spacing: 4

        RowLayout {
            Layout.fillWidth: true
            spacing: 6

            Rectangle {
                Layout.preferredWidth: 5
                Layout.preferredHeight: 5
                rotation: 45
                Layout.alignment: Qt.AlignVCenter
                color: card.cAccent
                opacity: 0.9
            }
            Text {
                Layout.fillWidth: true
                text: card.app || "Notification"
                elide: Text.ElideRight
                maximumLineCount: 1
                color: card.cAccent
                font.family: card.fontFamily
                font.pixelSize: 10
                font.bold: true
                font.letterSpacing: 0.8
            }
            Rectangle {
                visible: card.dismissible
                Layout.preferredWidth: 22
                Layout.preferredHeight: 22
                radius: 6
                color: dismissMouse.containsMouse ? "#40d46a5f" : "transparent"
                Behavior on color { ColorAnimation { duration: 120 } }
                Text {
                    anchors.centerIn: parent
                    text: "✕"
                    color: dismissMouse.containsMouse ? card.cDanger : card.cSub
                    font.family: card.fontFamily
                    font.pixelSize: 10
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
            font.pixelSize: 13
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
            font.pixelSize: 11
            lineHeight: 1.2
        }
    }
}
