pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts

// Compact notification row: flat translucent row, gold header and hairline divider.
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
    implicitHeight: col.implicitHeight + 14
    radius: 5
    color: rowHover.hovered ? "#14f5bf56" : "transparent"
    Behavior on color { ColorAnimation { duration: 140 } }

    HoverHandler { id: rowHover }

    // Hairline separator at the bottom of each row
    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: 4
        anchors.rightMargin: 4
        height: 1
        color: "#243f3324"
    }

    ColumnLayout {
        id: col
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.leftMargin: 9
        anchors.rightMargin: 3
        anchors.topMargin: 7
        spacing: 2

        RowLayout {
            Layout.fillWidth: true
            spacing: 4

            Rectangle {
                Layout.preferredWidth: 4
                Layout.preferredHeight: 4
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
                font.pixelSize: 8
                font.bold: true
                font.letterSpacing: 0.5
            }
            Rectangle {
                visible: card.dismissible
                Layout.preferredWidth: 18
                Layout.preferredHeight: 18
                radius: 4
                color: dismissMouse.containsMouse ? "#40d46a5f" : "transparent"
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
            lineHeight: 1.15
        }
    }
}
