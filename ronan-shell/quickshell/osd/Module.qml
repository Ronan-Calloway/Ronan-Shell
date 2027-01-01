// Ronan Shell Native Volume & Brightness OSD Pill (Quickshell / QtQuick)
// Replaces osd.py — auto-reacts to PipeWire audio changes & accepts IPC for brightness/volume keys.

import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Io
import Quickshell.Wayland

Scope {
    id: root

    required property var themeService
    required property var systemService

    property bool shown: false
    property string osdKind: "volume"   // "volume" | "brightness"
    property int osdPct: 0
    property bool osdMuted: false
    property bool readyForAuto: false

    Timer {
        id: bootGraceTimer
        interval: 1500
        running: true
        repeat: false
        onTriggered: root.readyForAuto = true
    }

    Timer {
        id: hideTimer
        interval: 1550
        repeat: false
        onTriggered: root.shown = false
    }

    function showVolume(pct, muted) {
        root.osdKind = "volume"
        root.osdPct = Math.max(0, Math.min(200, Math.round(Number(pct) || 0)))
        root.osdMuted = Boolean(muted)
        root.shown = true
        hideTimer.restart()
    }

    function showBrightness(pct) {
        root.osdKind = "brightness"
        root.osdPct = Math.max(0, Math.min(100, Math.round(Number(pct) || 0)))
        root.osdMuted = false
        root.shown = true
        hideTimer.restart()
    }

    // Auto-show on live PipeWire volume/mute changes
    Connections {
        target: systemService
        function onVolumePctChanged() {
            if (root.readyForAuto) root.showVolume(systemService.volumePct, systemService.volumeMuted)
        }
        function onVolumeMutedChanged() {
            if (root.readyForAuto) root.showVolume(systemService.volumePct, systemService.volumeMuted)
        }
    }

    IpcHandler {
        target: "osd"
        function showVolume(pct: int, muted: bool): void { root.showVolume(pct, muted) }
        function showBrightness(pct: int): void { root.showBrightness(pct) }
        function hide(): void { root.shown = false }
        function isOpen(): bool { return root.shown }
    }

    readonly property string iconGlyph: {
        if (osdKind === "brightness") {
            return osdPct >= 70 ? "󰃠" : (osdPct >= 35 ? "󰃟" : "󰃞")
        }
        if (osdMuted || osdPct <= 0) return "󰝟"
        if (osdPct >= 66) return "󰕾"
        if (osdPct >= 30) return "󰖀"
        return "󰕿"
    }

    PanelWindow {
        id: osdWin
        visible: root.shown || pill.opacity > 0.01
        WlrLayershell.namespace: "ronan-osd"
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
        exclusiveZone: 0
        color: "transparent"

        anchors {
            bottom: true
        }
        margins {
            bottom: 84
        }
        implicitWidth: 274
        implicitHeight: 48

        Rectangle {
            id: pill
            anchors.centerIn: parent
            width: 266
            height: 44
            radius: 22
            color: themeService.withAlpha(themeService.bgDeep, 0.90)
            border.width: 1
            border.color: root.osdMuted
                ? themeService.withAlpha(themeService.muted, 0.35)
                : themeService.withAlpha(themeService.accent, 0.42)

            opacity: root.shown ? 1.0 : 0.0
            scale: root.shown ? 1.0 : 0.94
            Behavior on opacity { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }
            Behavior on scale { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 16
                anchors.rightMargin: 16
                spacing: 12

                Text {
                    text: root.iconGlyph
                    color: root.osdMuted ? themeService.muted
                        : (root.osdKind === "brightness" ? themeService.tertiary : themeService.accent)
                    font.family: themeService.fontMono
                    font.pixelSize: 18
                    Layout.preferredWidth: 22
                    horizontalAlignment: Text.AlignHCenter
                }

                // Track + fill bar
                Rectangle {
                    Layout.fillWidth: true
                    height: 9
                    radius: 5
                    color: themeService.withAlpha(themeService.bgCard, 0.92)
                    border.width: 1
                    border.color: themeService.withAlpha(themeService.text, 0.10)
                    clip: true

                    Rectangle {
                        height: parent.height
                        radius: parent.radius
                        width: Math.max(0, Math.min(parent.width, parent.width * (Math.min(100, root.osdPct) / 100.0)))
                        color: root.osdMuted ? themeService.dim
                            : (root.osdPct > 100 ? themeService.red
                            : (root.osdKind === "brightness" ? themeService.tertiary : themeService.accent))
                        Behavior on width { NumberAnimation { duration: 85; easing.type: Easing.OutCubic } }
                    }
                }

                Text {
                    text: root.osdMuted ? "Mute" : (root.osdPct + "%")
                    color: root.osdMuted ? themeService.muted : themeService.textBright
                    font.family: themeService.fontMono
                    font.pixelSize: 11
                    font.weight: Font.Bold
                    Layout.preferredWidth: 40
                    horizontalAlignment: Text.AlignRight
                }
            }
        }
    }
}

