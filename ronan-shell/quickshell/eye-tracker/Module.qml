// Ronan Shell — Interactive Gaze-Only Eye-Tracking Wallpaper Overlay
// Targets: 12-alpine-mechanic-8K.png (auto-hides on any other wallpaper).
// Pure Wayland (no sudo / no /dev/input): receives cursor coordinates from the
// shared host pointerBus (forwarded passively by VectorHud) and falls back to
// its own passive MouseArea when widgets are disabled or running standalone.

import QtQuick
import QtQuick.Effects
import Quickshell
import Quickshell.Io
import Quickshell.Wayland

Scope {
    id: root

    property var pointerBus: null
    property bool featureEnabled: true
    property bool suppressed: false
    readonly property string homeDir: Quickshell.env("HOME") || ""
    readonly property string currentWpFile: homeDir + "/.config/ronan-shell/current-wallpaper"
    readonly property string settingsFilePath: homeDir + "/.config/ronan-shell/shell-settings.json"
    readonly property string targetWpName: "12-alpine-mechanic-8K.png"
    readonly property bool forcePreview: Quickshell.env("RONAN_EYE_FORCE") === "1"

    // Exact crop geometry in 7680x4800 source wallpaper (matches assets/meta.json)
    readonly property real wpW: 7680
    readonly property real wpH: 4800
    readonly property real patchX: 3360
    readonly property real patchY: 1560
    readonly property real patchW: 920
    readonly property real patchH: 440

    // Slightly punchier gaze travel in source 8K patch pixels so motion reads cleanly on 1536x960
    readonly property real maxDxLeft: 30.0
    readonly property real maxDyLeft: 18.0
    readonly property real maxDxRight: 24.0
    readonly property real maxDyRight: 15.0

    // Watch active wallpaper
    FileView {
        id: wpFile
        path: root.currentWpFile
        watchChanges: true
        blockLoading: true
        printErrors: false
        onFileChanged: reload()
    }

    // Watch persistent shell-settings.json for appearance.eye_tracker toggle
    FileView {
        id: settingsFile
        path: root.settingsFilePath
        watchChanges: true
        blockLoading: true
        printErrors: false
        onFileChanged: reload()
    }

    readonly property bool settingEnabled: {
        const raw = settingsFile.text()
        if (!raw || raw.length === 0) return false
        try {
            const obj = JSON.parse(raw)
            if (obj && obj.appearance && obj.appearance.eye_tracker !== undefined) {
                return Boolean(obj.appearance.eye_tracker)
            }
        } catch (e) {}
        return false
    }

    readonly property bool isActive: !root.suppressed && root.featureEnabled && root.settingEnabled && root.wallpaperMatches

    readonly property bool wallpaperMatches: {
        if (root.forcePreview) return true
        const txt = (wpFile.text() || "").trim()
        return txt.indexOf(root.targetWpName) !== -1
    }

    // Normalized gaze direction (-1 .. +1) with responsive smooth damping
    property real gazeX: 0.0
    property real gazeY: 0.0

    Behavior on gazeX { NumberAnimation { duration: 110; easing.type: Easing.OutCubic } }
    Behavior on gazeY { NumberAnimation { duration: 110; easing.type: Easing.OutCubic } }

    function updateGazeFromPoint(px, py) {
        const dx = px - win.eyeCenterScreenX
        const dy = py - win.eyeCenterScreenY
        const radiusX = Math.max(180, win.width * 0.42)
        const radiusY = Math.max(140, win.height * 0.42)
        let nx = dx / radiusX
        let ny = dy / radiusY
        const mag = Math.hypot(nx, ny)
        if (mag > 1.0) {
            nx /= mag
            ny /= mag
        }
        root.gazeX = nx
        root.gazeY = ny
    }

    Connections {
        target: root.pointerBus
        function onDesktopMouseXChanged() {
            if (root.pointerBus && root.pointerBus.desktopMouseActive) {
                root.updateGazeFromPoint(root.pointerBus.desktopMouseX, root.pointerBus.desktopMouseY)
            }
        }
        function onDesktopMouseYChanged() {
            if (root.pointerBus && root.pointerBus.desktopMouseActive) {
                root.updateGazeFromPoint(root.pointerBus.desktopMouseX, root.pointerBus.desktopMouseY)
            }
        }
        function onDesktopMouseActiveChanged() {
            if (!root.pointerBus || !root.pointerBus.desktopMouseActive) {
                root.gazeX = 0.0
                root.gazeY = 0.0
            }
        }
    }

    IpcHandler {
        target: "eye-tracker"
        function setEnabled(on: bool): void { root.featureEnabled = on }
        function look(gx: real, gy: real): void {
            root.gazeX = Math.max(-1.0, Math.min(1.0, gx))
            root.gazeY = Math.max(-1.0, Math.min(1.0, gy))
        }
        function status(): string {
            return root.isActive ? "active" : "idle"
        }
        function debug(): string {
            return JSON.stringify({
                active: root.isActive,
                settingEnabled: root.settingEnabled,
                featureEnabled: root.featureEnabled,
                screenW: win.width,
                screenH: win.height,
                wpScale: Number(win.wpScale.toFixed(4)),
                gazeX: Number(root.gazeX.toFixed(3)),
                gazeY: Number(root.gazeY.toFixed(3)),
                busActive: root.pointerBus ? root.pointerBus.desktopMouseActive : false,
                busX: root.pointerBus ? Math.round(root.pointerBus.desktopMouseX) : -1,
                busY: root.pointerBus ? Math.round(root.pointerBus.desktopMouseY) : -1
            })
        }
    }

    PanelWindow {
        id: win
        visible: root.isActive
        screen: Quickshell.screens.length > 0 ? Quickshell.screens[0] : null
        anchors { top: true; bottom: true; left: true; right: true }
        color: "transparent"
        exclusiveZone: 0
        WlrLayershell.namespace: "ronan-qs-eye-tracker"
        WlrLayershell.layer: WlrLayer.Background
        WlrLayershell.exclusionMode: ExclusionMode.Ignore
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.None

        // Exact swaybg `-m fill` (PreserveAspectCrop) coordinate transform
        readonly property real wpScale: Math.max(win.width / root.wpW, win.height / root.wpH)
        readonly property real wpOffX: (win.width - root.wpW * wpScale) * 0.5
        readonly property real wpOffY: (win.height - root.wpH * wpScale) * 0.5

        readonly property real eyeCenterScreenX: wpOffX + (root.patchX + root.patchW * 0.48) * wpScale
        readonly property real eyeCenterScreenY: wpOffY + (root.patchY + root.patchH * 0.48) * wpScale

        // Fallback passive desktop tracking (used when widgets are disabled or standalone)
        Item {
            anchors.fill: parent
            MouseArea {
                anchors.fill: parent
                hoverEnabled: true
                acceptedButtons: Qt.NoButton
                onPositionChanged: (mouse) => root.updateGazeFromPoint(mouse.x, mouse.y)
                onExited: {
                    root.gazeX = 0.0
                    root.gazeY = 0.0
                }
            }
        }

        // Scaled eye patch container aligned 1:1 over the 8K wallpaper
        Item {
            id: patchBox
            x: win.wpOffX + root.patchX * win.wpScale
            y: win.wpOffY + root.patchY * win.wpScale
            width: root.patchW * win.wpScale
            height: root.patchH * win.wpScale

            // ---- LEFT EYE ----
            Item {
                id: leftMaskSrc
                anchors.fill: parent
                visible: false
                layer.enabled: true
                Image {
                    anchors.fill: parent
                    source: Qt.resolvedUrl("assets/left_mask.png")
                    smooth: true
                }
            }

            Item {
                id: leftEyeLayers
                anchors.fill: parent
                layer.enabled: true
                layer.effect: MultiEffect {
                    maskEnabled: true
                    maskSource: leftMaskSrc
                    maskThresholdMin: 0.02
                    maskSpreadAtMin: 0.04
                }

                Image {
                    anchors.fill: parent
                    source: Qt.resolvedUrl("assets/left_sclera.png")
                    smooth: true
                }
                Image {
                    x: root.gazeX * root.maxDxLeft * win.wpScale
                    y: root.gazeY * root.maxDyLeft * win.wpScale
                    width: parent.width
                    height: parent.height
                    source: Qt.resolvedUrl("assets/left_iris.png")
                    smooth: true
                }
            }

            // ---- RIGHT EYE ----
            Item {
                id: rightMaskSrc
                anchors.fill: parent
                visible: false
                layer.enabled: true
                Image {
                    anchors.fill: parent
                    source: Qt.resolvedUrl("assets/right_mask.png")
                    smooth: true
                }
            }

            Item {
                id: rightEyeLayers
                anchors.fill: parent
                layer.enabled: true
                layer.effect: MultiEffect {
                    maskEnabled: true
                    maskSource: rightMaskSrc
                    maskThresholdMin: 0.02
                    maskSpreadAtMin: 0.04
                }

                Image {
                    anchors.fill: parent
                    source: Qt.resolvedUrl("assets/right_sclera.png")
                    smooth: true
                }
                Image {
                    x: root.gazeX * root.maxDxRight * win.wpScale
                    y: root.gazeY * root.maxDyRight * win.wpScale
                    width: parent.width
                    height: parent.height
                    source: Qt.resolvedUrl("assets/right_iris.png")
                    smooth: true
                }
            }

            // Topmost wallpaper eyelashes, red hair bang, fur & goggles frame (seamless 0px seam)
            Image {
                anchors.fill: parent
                source: Qt.resolvedUrl("assets/eyes_frame.png")
                smooth: true
            }
        }
    }
}
