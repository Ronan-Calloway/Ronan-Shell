pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts

// Notification card in the shade.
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
    implicitHeight: col.implicitHeight + 20
    radius: 18
    color: "#e62a2219"
    border.width: 1
    border.color: dismissMouse.containsMouse ? "#552e231a" : "#4a3c2a"

    ColumnLayout {
        id: col
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.margins: 12
        spacing: 3

        RowLayout {
            Layout.fillWidth: true
            spacing: 6
            Text {
                Layout.fillWidth: true
                text: card.app || "Notification"
                elide: Text.ElideRight
                maximumLineCount: 1
                color: card.cAccent
                font.family: card.fontFamily
                font.pixelSize: 11
                font.bold: true
            }
            Rectangle {
                visible: card.dismissible
                Layout.preferredWidth: 22
                Layout.preferredHeight: 22
                radius: 11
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
            font.pixelSize: 12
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
            lineHeight: 1.15
        }
    }
}
