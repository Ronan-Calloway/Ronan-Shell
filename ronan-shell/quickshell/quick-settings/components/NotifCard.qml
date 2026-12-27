pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts

// Minimalist notification row: soft surface, app icon, image preview, actions, inline reply.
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
    property string labelFont: "Adwaita Sans, Noto Sans"
    property color cAccent: "#f5bf56"
    property color cAccentHi: "#ffe084"
    property color cArcane: "#c9944a"
    property color cText: "#f5f1e6"
    property color cSub: "#c4bba8"
    property color cDanger: "#ef7480"
    property color cInk: "#141210"
    property color cCard: "#2a251e"
    property color cCardHover: "#2e2921"
    property color cBorder: "#3d3327"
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
    implicitHeight: col.implicitHeight + 18
    radius: 12
    color: rowHover.hovered ? card.cCardHover : "transparent"
    Behavior on color { ColorAnimation { duration: 140 } }

    HoverHandler { id: rowHover }

    // Subtle separator at the bottom of each row
    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: 10
        anchors.rightMargin: 6
        height: 1
        color: Qt.rgba(card.cText.r, card.cText.g, card.cText.b, 0.08)
    }

    ColumnLayout {
        id: col
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.leftMargin: 8
        anchors.rightMargin: 6
        anchors.topMargin: 8
        spacing: 4

        RowLayout {
            Layout.fillWidth: true
            spacing: 7

            // App icon (or small round fallback when no icon is available)
            Rectangle {
                visible: card.iconPath.length > 0
                Layout.preferredWidth: 20
                Layout.preferredHeight: 20
                Layout.alignment: Qt.AlignVCenter
                radius: 10
                color: card.cCard
                Image {
                    anchors.fill: parent
                    anchors.margins: 3
                    source: card.iconPath.length > 0 ? ("file://" + card.iconPath) : ""
                    fillMode: Image.PreserveAspectFit
                    asynchronous: true
                    smooth: true
                    cache: false
                }
            }
            Rectangle {
                visible: card.iconPath.length === 0
                Layout.preferredWidth: 8
                Layout.preferredHeight: 8
                radius: 4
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
                font.family: card.labelFont
                font.pixelSize: 11
                font.bold: true
            }
            Rectangle {
                visible: card.dismissible
                Layout.preferredWidth: 20
                Layout.preferredHeight: 20
                radius: 10
                color: dismissMouse.containsMouse ? "#33ef7480" : "transparent"
                Behavior on color { ColorAnimation { duration: 120 } }
                Text {
                    anchors.centerIn: parent
                    text: "✕"
                    color: dismissMouse.containsMouse ? card.cDanger : card.cSub
                    font.family: card.labelFont
                    font.pixelSize: 9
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
            font.family: card.labelFont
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
            font.family: card.labelFont
            font.pixelSize: 10
            lineHeight: 1.15
        }

        // Image preview (screenshots / clipboard images / image notifications)
        Rectangle {
            visible: card.imagePath.length > 0
            Layout.fillWidth: true
            Layout.preferredHeight: card.imagePath.length > 0 ? 108 : 0
            Layout.topMargin: 2
            radius: 10
            clip: true
            color: card.cInk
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
            Layout.topMargin: 2
            spacing: 6

            Repeater {
                model: card.parsedActions
                delegate: Rectangle {
                    id: actionBtn
                    required property var modelData
                    Layout.preferredWidth: actionLabel.implicitWidth + 20
                    Layout.preferredHeight: 24
                    radius: 12
                    color: actionMouse.containsMouse ? card.cCardHover : card.cCard
                    Behavior on color { ColorAnimation { duration: 120 } }
                    Text {
                        id: actionLabel
                        anchors.centerIn: parent
                        text: String(actionBtn.modelData.label || actionBtn.modelData.key || "Action")
                        color: actionMouse.containsMouse ? card.cAccentHi : card.cText
                        font.family: card.labelFont
                        font.pixelSize: 10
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
            spacing: 6

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 28
                radius: 14
                color: card.cCard
                border.width: 1
                border.color: replyInput.activeFocus ? Qt.rgba(card.cAccent.r, card.cAccent.g, card.cAccent.b, 0.60) : card.cBorder
                Behavior on border.color { ColorAnimation { duration: 130 } }

                TextInput {
                    id: replyInput
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.leftMargin: 11
                    anchors.rightMargin: 11
                    verticalAlignment: TextInput.AlignVCenter
                    color: card.cText
                    selectionColor: Qt.rgba(card.cAccent.r, card.cAccent.g, card.cAccent.b, 0.40)
                    selectedTextColor: card.cInk
                    font.family: card.labelFont
                    font.pixelSize: 10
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
                    anchors.leftMargin: 11
                    visible: replyInput.text.length === 0 && !replyInput.activeFocus
                    text: "Reply…"
                    color: card.cSub
                    opacity: 0.65
                    font.family: card.labelFont
                    font.pixelSize: 10
                    elide: Text.ElideRight
                }
            }
            Rectangle {
                Layout.preferredWidth: 28
                Layout.preferredHeight: 28
                radius: 14
                color: sendMouse.containsMouse ? card.cAccentHi : card.cAccent
                scale: sendMouse.pressed ? 0.92 : 1.0
                Behavior on color { ColorAnimation { duration: 120 } }
                Behavior on scale { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
                Text {
                    anchors.centerIn: parent
                    text: "󰒊"
                    color: card.cInk
                    font.family: card.fontFamily
                    font.pixelSize: 13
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
