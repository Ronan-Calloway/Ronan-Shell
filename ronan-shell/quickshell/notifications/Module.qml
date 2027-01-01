// Ronan Shell Native Notification Toasts (Quickshell / QtQuick)
// Replaces ronan-notify.py with native NotificationServer toasts, actions, and inline reply.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell
import Quickshell.Wayland
import Quickshell.Widgets

Scope {
    id: root

    required property var themeService
    required property var notificationService

    property bool anyReplyFocused: false

    PanelWindow {
        id: notifWin
        visible: notificationService.toasts.length > 0
        WlrLayershell.namespace: "ronan-notifications"
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.keyboardFocus: root.anyReplyFocused ? WlrKeyboardFocus.OnDemand : WlrKeyboardFocus.None
        exclusiveZone: 0
        color: "transparent"

        anchors {
            top: true
            right: true
        }
        margins {
            top: themeService.barEnabled && themeService.barPosition === "top" ? (themeService.barHeight + 10) : 14
            right: 14
        }

        implicitWidth: 368
        implicitHeight: Math.min(680, toastCol.implicitHeight + 12)

        ColumnLayout {
            id: toastCol
            anchors.top: parent.top
            anchors.left: parent.left
            anchors.right: parent.right
            spacing: 10

            Repeater {
                model: notificationService.toasts
                delegate: Rectangle {
                    id: card
                    readonly property var rec: modelData
                    readonly property bool isCritical: rec.urgency === "critical"

                    Layout.fillWidth: true
                    implicitHeight: cardInner.implicitHeight + 24
                    radius: 16
                    color: isCritical
                        ? themeService.withAlpha(themeService.mixColor(themeService.bgDeep, themeService.red, 0.22), 0.94)
                        : themeService.withAlpha(themeService.bgDeep, 0.92)
                    border.width: 1
                    border.color: isCritical
                        ? themeService.withAlpha(themeService.red, 0.78)
                        : themeService.withAlpha(themeService.accent, 0.36)

                    // Subtle top glass rim highlight
                    Rectangle {
                        anchors.top: parent.top
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.margins: 1
                        height: 1
                        radius: 16
                        color: Qt.rgba(1, 1, 1, 0.14)
                    }

                    HoverHandler {
                        onHoveredChanged: notificationService.setToastHovered(rec.id, hovered)
                    }

                    ColumnLayout {
                        id: cardInner
                        anchors.fill: parent
                        anchors.margins: 12
                        spacing: 8

                        // Header row: App pill + time + close
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8

                            Rectangle {
                                radius: 99
                                color: isCritical
                                    ? themeService.withAlpha(themeService.red, 0.22)
                                    : themeService.withAlpha(themeService.accent, 0.18)
                                implicitWidth: appPillLbl.implicitWidth + 14
                                implicitHeight: 20

                                Text {
                                    id: appPillLbl
                                    anchors.centerIn: parent
                                    text: rec.app || "Notification"
                                    color: isCritical ? themeService.red : themeService.accent
                                    font.family: themeService.fontMono
                                    font.pixelSize: 10
                                    font.weight: Font.Bold
                                }
                            }

                            Item { Layout.fillWidth: true }

                            Text {
                                text: rec.time || ""
                                color: themeService.muted
                                font.family: themeService.fontMono
                                font.pixelSize: 10
                            }

                            Rectangle {
                                width: 20; height: 20; radius: 10
                                color: closeMa.containsMouse ? themeService.withAlpha(themeService.text, 0.14) : "transparent"
                                Text {
                                    anchors.centerIn: parent
                                    text: "✕"
                                    color: closeMa.containsMouse ? themeService.textBright : themeService.muted
                                    font.pixelSize: 10
                                }
                                MouseArea {
                                    id: closeMa
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: notificationService.dismissToast(rec.id)
                                }
                            }
                        }

                        // Body row: Icon / Image + Summary + Body
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 10

                            readonly property string imgSrc: {
                                if (rec.image && rec.image.length > 0) return rec.image
                                if (rec.appIcon && rec.appIcon.length > 0) {
                                    if (rec.appIcon.indexOf("/") === 0) return "file://" + rec.appIcon
                                    if (rec.appIcon.indexOf("file://") === 0) return rec.appIcon
                                    return Quickshell.iconPath(rec.appIcon, true) || ""
                                }
                                return ""
                            }

                            ClippingRectangle {
                                visible: parent.imgSrc.length > 0
                                Layout.alignment: Qt.AlignTop
                                width: 42; height: 42; radius: 10
                                color: themeService.bgCard
                                Image {
                                    anchors.fill: parent
                                    source: parent.parent.imgSrc
                                    fillMode: Image.PreserveAspectCrop
                                    smooth: true
                                    mipmap: true
                                }
                            }

                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 3

                                Text {
                                    Layout.fillWidth: true
                                    text: rec.summary || ""
                                    visible: text.length > 0
                                    color: themeService.textBright
                                    font.family: themeService.fontSans
                                    font.pixelSize: 12
                                    font.weight: Font.Bold
                                    wrapMode: Text.Wrap
                                    maximumLineCount: 2
                                    elide: Text.ElideRight
                                }

                                Text {
                                    Layout.fillWidth: true
                                    text: rec.body || ""
                                    visible: text.length > 0
                                    color: themeService.subtextHi
                                    font.family: themeService.fontSans
                                    font.pixelSize: 11
                                    wrapMode: Text.Wrap
                                    maximumLineCount: 4
                                    elide: Text.ElideRight
                                }
                            }
                        }

                        // Action buttons
                        Flow {
                            visible: (rec.actions || []).length > 0
                            Layout.fillWidth: true
                            spacing: 6
                            Repeater {
                                model: rec.actions || []
                                delegate: Rectangle {
                                    radius: 8
                                    height: 24
                                    width: actLbl.implicitWidth + 16
                                    color: actMa.containsMouse
                                        ? themeService.accent
                                        : themeService.withAlpha(themeService.bgCard, 0.90)
                                    border.width: 1
                                    border.color: themeService.withAlpha(themeService.accent, 0.35)

                                    Text {
                                        id: actLbl
                                        anchors.centerIn: parent
                                        text: modelData.label
                                        color: actMa.containsMouse ? themeService.onAccent : themeService.text
                                        font.family: themeService.fontMono
                                        font.pixelSize: 10
                                        font.weight: Font.DemiBold
                                    }
                                    MouseArea {
                                        id: actMa
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: notificationService.invokeAction(rec.id, modelData.id)
                                    }
                                }
                            }
                        }

                        // Inline reply input (when app supports it)
                        RowLayout {
                            visible: Boolean(rec.hasInlineReply)
                            Layout.fillWidth: true
                            spacing: 6

                            TextField {
                                id: replyInput
                                Layout.fillWidth: true
                                implicitHeight: 28
                                placeholderText: rec.replyPlaceholder || "Reply..."
                                color: themeService.text
                                placeholderTextColor: themeService.muted
                                font.family: themeService.fontSans
                                font.pixelSize: 11
                                background: Rectangle {
                                    radius: 8
                                    color: themeService.withAlpha(themeService.bgCard, 0.9)
                                    border.width: 1
                                    border.color: replyInput.activeFocus ? themeService.accent : themeService.withAlpha(themeService.text, 0.14)
                                }
                                onActiveFocusChanged: root.anyReplyFocused = activeFocus
                                onAccepted: {
                                    notificationService.sendReply(rec.id, text)
                                    text = ""
                                }
                            }
                            Rectangle {
                                width: 54; height: 28; radius: 8
                                color: themeService.accent
                                Text {
                                    anchors.centerIn: parent
                                    text: "Send"
                                    color: themeService.onAccent
                                    font.family: themeService.fontMono; font.pixelSize: 10; font.weight: Font.Bold
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: {
                                        notificationService.sendReply(rec.id, replyInput.text)
                                        replyInput.text = ""
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

