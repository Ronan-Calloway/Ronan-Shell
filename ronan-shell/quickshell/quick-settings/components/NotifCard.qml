pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts

// Golden Glass notification row: app icon, image preview, actions, inline reply.
Rectangle {
    id: card

    property int notifId: -1
    property string app: ""
    property string summary: ""
    property string body: ""
    property string iconPath: ""
    property string imagePath: ""
    property bool hasReply: false
    property string actionsJson: ""
    property string fontFamily: "JetBrainsMono Nerd Font Mono"
    property color cAccent: "#e9c170"
    property color cAccentHi: "#ffe5a3"
    property color cArcane: "#c8955a"
    property color cText: "#f3efe2"
    property color cSub: "#cbbd9f"
    property color cDanger: "#ef7480"
    property bool dismissible: notifId >= 0

    readonly property var parsedActions: {
        try {
            const list = JSON.parse(actionsJson || "[]")
            return Array.isArray(list) ? list : []
        } catch (e) {
            return []
        }
    }

    signal dismissed()
    signal replied(string text)
    signal actionClicked(string key)

    function sendReply(text) {
        const trimmed = String(text || "").trim()
        if (trimmed.length === 0)
            return
        card.replied(trimmed)
    }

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

    // Hairline separator at the bottom of each row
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
        spacing: 3

        RowLayout {
            Layout.fillWidth: true
            spacing: 5

            // App icon (or small diamond fallback when no icon is available)
            Rectangle {
                visible: card.iconPath.length > 0
                Layout.preferredWidth: 18
                Layout.preferredHeight: 18
                Layout.alignment: Qt.AlignVCenter
                radius: 5
                color: "#1b160e"
                border.width: 1
                border.color: "#334f3e28"
                Image {
                    anchors.fill: parent
                    anchors.margins: 2
                    source: card.iconPath.length > 0 ? ("file://" + card.iconPath) : ""
                    fillMode: Image.PreserveAspectFit
                    asynchronous: true
                    smooth: true
                    cache: false
                }
            }
            Rectangle {
                visible: card.iconPath.length === 0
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

        // Image preview (screenshots / clipboard images / image notifications)
        Rectangle {
            visible: card.imagePath.length > 0
            Layout.fillWidth: true
            Layout.preferredHeight: card.imagePath.length > 0 ? 104 : 0
            Layout.topMargin: 2
            radius: 6
            clip: true
            color: "#110e09"
            border.width: 1
            border.color: "#2e4a3a25"
            Image {
                anchors.fill: parent
                source: card.imagePath.length > 0 ? ("file://" + card.imagePath) : ""
                fillMode: Image.PreserveAspectCrop
                asynchronous: true
                smooth: true
                mipmap: true
                cache: false
            }
        }

        // Action buttons
        RowLayout {
            visible: card.parsedActions.length > 0
            Layout.fillWidth: true
            Layout.topMargin: 1
            spacing: 5

            Repeater {
                model: card.parsedActions
                delegate: Rectangle {
                    id: actionBtn
                    required property var modelData
                    Layout.preferredWidth: actionLabel.implicitWidth + 16
                    Layout.preferredHeight: 20
                    radius: 5
                    color: actionMouse.containsMouse ? "#24e9c170" : "#1b160e"
                    border.width: 1
                    border.color: actionMouse.containsMouse ? "#99e9c170" : "#334f3e28"
                    Behavior on color { ColorAnimation { duration: 120 } }
                    Behavior on border.color { ColorAnimation { duration: 120 } }
                    Text {
                        id: actionLabel
                        anchors.centerIn: parent
                        text: String(actionBtn.modelData.label || actionBtn.modelData.key || "Action")
                        color: actionMouse.containsMouse ? card.cAccentHi : card.cText
                        font.family: card.fontFamily
                        font.pixelSize: 8
                        font.bold: true
                    }
                    MouseArea {
                        id: actionMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: card.actionClicked(String(actionBtn.modelData.key || ""))
                    }
                }
            }
            Item { Layout.fillWidth: true }
        }

        // Inline reply row for chat notifications
        RowLayout {
            visible: card.hasReply
            Layout.fillWidth: true
            Layout.topMargin: 2
            spacing: 5

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 26
                radius: 7
                color: "#14100a"
                border.width: 1
                border.color: replyInput.activeFocus ? "#99e9c170" : "#334f3e28"
                Behavior on border.color { ColorAnimation { duration: 130 } }

                TextInput {
                    id: replyInput
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.leftMargin: 8
                    anchors.rightMargin: 8
                    verticalAlignment: TextInput.AlignVCenter
                    color: card.cText
                    selectionColor: "#66e9c170"
                    selectedTextColor: "#14100a"
                    font.family: card.fontFamily
                    font.pixelSize: 9
                    clip: true
                    selectByMouse: true
                    activeFocusOnPress: true
                    onAccepted: {
                        card.sendReply(text)
                        text = ""
                    }
                }
                Text {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.leftMargin: 8
                    visible: replyInput.text.length === 0 && !replyInput.activeFocus
                    text: "Reply…"
                    color: card.cSub
                    opacity: 0.65
                    font.family: card.fontFamily
                    font.pixelSize: 9
                    elide: Text.ElideRight
                }
            }
            Rectangle {
                Layout.preferredWidth: 28
                Layout.preferredHeight: 26
                radius: 7
                color: sendMouse.containsMouse ? card.cAccentHi : card.cAccent
                scale: sendMouse.pressed ? 0.92 : 1.0
                Behavior on scale { NumberAnimation { duration: 120 } }
                Text {
                    anchors.centerIn: parent
                    text: "󰒊"
                    color: "#100d08"
                    font.family: card.fontFamily
                    font.pixelSize: 12
                }
                MouseArea {
                    id: sendMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        card.sendReply(replyInput.text)
                        replyInput.text = ""
                    }
                }
            }
        }
    }
}
