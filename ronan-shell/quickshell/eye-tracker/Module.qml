// Ronan Shell — Interactive Eye-Tracking & Blinking Wallpaper Overlay
// Targets: 12-alpine-mechanic-8K.png (auto-hides on any other wallpaper).
// Pure Wayland (no sudo / no /dev/input): tracks cursor whenever pointer hovers
// the desktop layer, smoothly returning to neutral when entering app windows.
//
// Standalone test:
//   /usr/bin/qs -p ~/Ronan-Shell-Workspace/ronan-shell/quickshell/eye-tracker

import QtQuick
import QtQuick.Effects
import Quickshell
import Quickshell.Io
import Quickshell.Wayland

Scope {
    id: root

    property bool featureEnabled: true
    readonly property string homeDir: Quickshell.env("HOME") || ""
    readonly property string currentWpFile: homeDir + "/.config/ronan-shell/current-wallpaper"
    readonly property string targetWpName: "12-alpine-mechanic-8K.png"
    readonly property bool forcePreview: Quickshell.env("RONAN_EYE_FORCE") === "1"

    // Exact crop geometry in 7680x4800 source wallpaper (matches assets/meta.json)
    readonly property real wpW: 7680
    readonly property real wpH: 4800
    readonly property real patchX: 3360
    readonly property real patchY: 1560
    readonly property real patchW: 920
    readonly property real patchH: 440

    // Maximum gaze travel in source 8K patch pixels
    readonly property real maxDxLeft: 24.0
    readonly property real maxDyLeft: 14.0
    readonly property real maxDxRight: 20.0
    readonly property real maxDyRight: 12.0

    // Watch active wallpaper
    FileView {
        id: wpFile
        path: root.currentWpFile
        watchChanges: true
        blockLoading: true
        printErrors: false
        onFileChanged: reload()
    }

    readonly property bool wallpaperMatches: {
        if (root.forcePreview) return true
        const txt = (wpFile.text() || "").trim()
        return txt.indexOf(root.targetWpName) !== -1
    }

    // Normalized gaze direction (-1 .. +1) with smooth damping
    property real targetGazeX: 0.0
    property real targetGazeY: 0.0
    property real gazeX: 0.0
    property real gazeY: 0.0

    Behavior on gazeX { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
    Behavior on gazeY { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }

    // Natural blink progress (0 = open, 1 = closed)
    property real blinkProgress: 0.0

    SequentialAnimation {
        id: blinkAnim
        NumberAnimation { target: root; property: "blinkProgress"; to: 1.0; duration: 65; easing.type: Easing.InQuad }
        PauseAnimation { duration: 40 }
        NumberAnimation { target: root; property: "blinkProgress"; to: 0.0; duration: 95; easing.type: Easing.OutCubic }
    }

    Timer {
        id: blinkTimer
        interval: 4200
        running: root.featureEnabled && root.wallpaperMatches
        repeat: true
        onTriggered: {
            blinkAnim.restart()
            // Randomize natural interval between 3.2s and 6.5s
            interval = 3200 + Math.floor(Math.random() * 3300)
        }
    }

    IpcHandler {
        target: "eye-tracker"
        function setEnabled(on: bool): void { root.featureEnabled = on }
        function blinkNow(): void { blinkAnim.restart() }
        function status(): string {
            return (root.featureEnabled && root.wallpaperMatches) ? "active" : "idle"
        }
    }

    PanelWindow {
        id: win
        visible: root.featureEnabled && root.wallpaperMatches
        screen: Quickshell.screens.length > 0 ? Quickshell.screens[0] : null
        anchors { top: true; bottom: true; left: true; right: true }
        color: "transparent"
        exclusiveZone: 0
        WlrLayershell.namespace: "ronan-qs-eye-tracker"
        WlrLayershell.layer: WlrLayer.Bottom
        WlrLayershell.exclusionMode: ExclusionMode.Ignore
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.None

        // Exact swaybg `-m fill` (PreserveAspectCrop) coordinate transform
        readonly property real wpScale: Math.max(win.width / root.wpW, win.height / root.wpH)
        readonly property real wpOffX: (win.width - root.wpW * wpScale) * 0.5
        readonly property real wpOffY: (win.height - root.wpH * wpScale) * 0.5

        readonly property real eyeCenterScreenX: wpOffX + (root.patchX + root.patchW * 0.48) * wpScale
        readonly property real eyeCenterScreenY: wpOffY + (root.patchY + root.patchH * 0.48) * wpScale

        // Non-blocking full-desktop cursor tracking
        HoverHandler {
            id: hover
            acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
            onPointChanged: {
                if (!hovered) return
                const dx = point.position.x - win.eyeCenterScreenX
                const dy = point.position.y - win.eyeCenterScreenY
                const radiusX = Math.max(180, win.width * 0.42)
                const radiusY = Math.max(140, win.height * 0.42)
                // Soft elliptical clamp so extreme edges keep gaze natural
                let nx = dx / radiusX
                let ny = dy / radiusY
                const mag = Math.hypot(nx, ny)
                if (mag > 1.0) {
                    nx /= mag
                    ny /= mag
                }
                root.targetGazeX = nx
                root.targetGazeY = ny
                root.gazeX = nx
                root.gazeY = ny
            }
            onHoveredChanged: {
                if (!hovered) {
                    root.targetGazeX = 0.0
                    root.targetGazeY = 0.0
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
                Image {
                    visible: root.blinkProgress > 0.01
                    x: 0
                    y: -140.0 * (1.0 - root.blinkProgress) * win.wpScale
                    width: parent.width
                    height: parent.height
                    source: Qt.resolvedUrl("assets/left_lid.png")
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
                Image {
                    visible: root.blinkProgress > 0.01
                    x: 0
                    y: -136.0 * (1.0 - root.blinkProgress) * win.wpScale
                    width: parent.width
                    height: parent.height
                    source: Qt.resolvedUrl("assets/right_lid.png")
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
