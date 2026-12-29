// Ronan Shell — Live2D-Style Alpine Mechanic Wallpaper Module
// Auto-activates on 12-alpine-mechanic-8K.png when appearance.live2d_alpine is ON.
// Pure Wayland (no sudo / no /dev/input): receives cursor coordinates from the
// shared host pointerBus (forwarded passively by VectorHud) with standalone fallback.
// Layers:
//   1. bg_clean.png (2.5D parallax opposite mouse)
//   2. Rear 3D Alpine Snow (behind character!)
//   3. Articulated Character Rig (breathing + 2.5D parallax):
//      - scarf_left.png & scarf_right.png (pinned cloth GLSL shader + wind gusts)
//      - ear_left.png & ear_right.png (snappy asymmetric twitch GLSL shader)
//      - char_body.png (foreground hair tufts, tail tip, hand & cuff intact over pivots)
//      - Gaze-tracking eyes + 3-stage natural blink (open -> half -> closed -> half -> open)
//   4. Outer-edge foreground bokeh snow (in front of everything for true 3D depth)

import QtQuick
import QtQuick.Effects
import Quickshell
import Quickshell.Io
import Quickshell.Wayland

Scope {
    id: root

    property var pointerBus: null
    property bool featureEnabled: true
    readonly property string homeDir: Quickshell.env("HOME") || ""
    readonly property string currentWpFile: homeDir + "/.config/ronan-shell/current-wallpaper"
    readonly property string settingsFilePath: homeDir + "/.config/ronan-shell/shell-settings.json"
    readonly property string targetWpName: "12-alpine-mechanic-8K.png"
    readonly property string assetBase: Qt.resolvedUrl("assets").toString()

    // Watch active wallpaper
    FileView {
        id: wpFile
        path: root.currentWpFile
        watchChanges: true
        blockLoading: true
        printErrors: false
        onFileChanged: reload()
    }

    // Watch persistent shell-settings.json for appearance.live2d_alpine toggle
    FileView {
        id: settingsFile
        path: root.settingsFilePath
        watchChanges: true
        blockLoading: true
        printErrors: false
        onFileChanged: reload()
    }

    readonly property bool wallpaperMatches: {
        const txt = (wpFile.text() || "").trim()
        return txt.indexOf(root.targetWpName) !== -1
    }

    readonly property bool settingEnabled: {
        const raw = settingsFile.text()
        if (!raw || raw.length === 0) return true
        try {
            const obj = JSON.parse(raw)
            if (obj && obj.appearance && obj.appearance.live2d_alpine !== undefined) {
                return Boolean(obj.appearance.live2d_alpine)
            }
        } catch (e) {}
        return true
    }

    readonly property bool isActive: root.featureEnabled && root.settingEnabled && root.wallpaperMatches

    // Load exact rig crop & pin metadata exported by extract_live2d_layers.py
    FileView {
        id: metaFile
        path: Qt.resolvedUrl("assets/rig_meta.json").toString().replace(/^file:\/\//, "")
        blockLoading: true
        printErrors: false
    }

    readonly property var rig: {
        const raw = metaFile.text()
        if (!raw || raw.length === 0) return ({})
        try { return JSON.parse(raw) } catch (e) { return ({}) }
    }

    // Smooth interactive state
    property real simTime: 0.0
    property real gazeX: 0.0
    property real gazeY: 0.0
    property real windGust: 0.0
    property real earLeftBend: 0.0
    property real earRightBend: 0.0
    property int blinkStage: 0      // 0=open, 1=half, 2=closed

    Behavior on gazeX { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }
    Behavior on gazeY { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }

    function updateGazeFromPoint(px, py) {
        if (win.width <= 0 || win.height <= 0) return
        const nx = (px - win.width * 0.5) / Math.max(180, win.width * 0.44)
        const ny = (py - win.height * 0.44) / Math.max(140, win.height * 0.44)
        const mag = Math.hypot(nx, ny)
        if (mag > 1.0) {
            root.gazeX = nx / mag
            root.gazeY = ny / mag
        } else {
            root.gazeX = nx
            root.gazeY = ny
        }
    }

    Connections {
        target: root.pointerBus
        function onDesktopMouseXChanged() {
            if (root.isActive && root.pointerBus && root.pointerBus.desktopMouseActive) {
                root.updateGazeFromPoint(root.pointerBus.desktopMouseX, root.pointerBus.desktopMouseY)
            }
        }
        function onDesktopMouseYChanged() {
            if (root.isActive && root.pointerBus && root.pointerBus.desktopMouseActive) {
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

    function triggerBlink() {
        root._pendingBlinks = 0
        root._opening = false
        blinkSeqTimer.interval = 1
        blinkSeqTimer.start()
    }

    IpcHandler {
        target: "live2d-alpine"
        function status(): string {
            return JSON.stringify({
                active: root.isActive,
                featureEnabled: root.featureEnabled,
                settingEnabled: root.settingEnabled,
                wallpaperMatches: root.wallpaperMatches,
                gazeX: Number(root.gazeX.toFixed(3)),
                gazeY: Number(root.gazeY.toFixed(3)),
                gust: Number(root.windGust.toFixed(3)),
                blinkStage: root.blinkStage,
                busActive: root.pointerBus ? root.pointerBus.desktopMouseActive : false,
                screenW: win.width,
                screenH: win.height
            })
        }
        function setEnabled(on: bool): void { root.featureEnabled = on }
        function reload(): void {
            wpFile.reload()
            settingsFile.reload()
        }
        function blink(): void { root.triggerBlink() }
        function twitchLeft(): void { twitchLeftAnim.restart() }
        function twitchRight(): void { twitchRightAnim.restart() }
    }

    // Non-periodic alpine wind gust simulation (mostly calm, occasional natural gusts)
    readonly property real gustTarget: {
        const g1 = Math.sin(simTime * 0.43) * 0.5 + 0.5
        const g2 = Math.sin(simTime * 0.97 + 1.8) * 0.5 + 0.5
        const raw = g1 * g2
        return Math.max(0.0, Math.min(1.0, (raw - 0.12) / 0.72))
    }

    Timer {
        interval: 33 // ~30 FPS
        running: root.isActive
        repeat: true
        property real lastMs: 0.0
        onRunningChanged: if (running) lastMs = Date.now()
        onTriggered: {
            const now = Date.now()
            let dt = (lastMs > 0) ? (now - lastMs) / 1000.0 : 0.033
            lastMs = now
            if (dt <= 0 || dt > 0.25) dt = 0.033
            root.simTime += dt
            root.windGust += (root.gustTarget - root.windGust) * Math.min(1.0, dt * 1.6)

            // Step 3D snow layers
            const w = win.width
            const h = win.height
            if (w > 0 && h > 0) {
                for (let i = 0; i < rearSnowRep.count; i++) {
                    const f = rearSnowRep.itemAt(i)
                    if (f) f.step(dt, w, h, root.simTime)
                }
                for (let i = 0; i < frontBokehRep.count; i++) {
                    const f = frontBokehRep.itemAt(i)
                    if (f) f.step(dt, w, h, root.simTime)
                }
            }
        }
    }

    // ---- Snappy organic ear twitch curves (6-16s idle -> 70ms flick -> 140ms settle) ----
    SequentialAnimation {
        id: twitchLeftAnim
        NumberAnimation { target: root; property: "earLeftBend"; to: 1.0; duration: 68; easing.type: Easing.OutCubic }
        NumberAnimation { target: root; property: "earLeftBend"; to: -0.22; duration: 75; easing.type: Easing.InOutQuad }
        NumberAnimation { target: root; property: "earLeftBend"; to: 0.0; duration: 115; easing.type: Easing.OutQuad }
    }
    SequentialAnimation {
        id: twitchRightAnim
        NumberAnimation { target: root; property: "earRightBend"; to: -0.95; duration: 70; easing.type: Easing.OutCubic }
        NumberAnimation { target: root; property: "earRightBend"; to: 0.20; duration: 78; easing.type: Easing.InOutQuad }
        NumberAnimation { target: root; property: "earRightBend"; to: 0.0; duration: 115; easing.type: Easing.OutQuad }
    }
    Timer {
        running: root.isActive
        repeat: false
        interval: 6200 + Math.random() * 9800
        onTriggered: {
            if (Math.random() < 0.55) twitchLeftAnim.start()
            else twitchRightAnim.start()
            interval = 6500 + Math.random() * 11000
            restart()
        }
    }

    // ---- 3-stage natural blink (open -> half 38ms -> closed 72ms -> half 44ms -> open) ----
    property int _pendingBlinks: 0
    Timer {
        id: blinkSeqTimer
        repeat: false
        onTriggered: {
            if (root.blinkStage === 0) {
                root.blinkStage = 1
                interval = 38; start()
            } else if (root.blinkStage === 1 && !root._opening) {
                root.blinkStage = 2
                interval = 72; start()
            } else if (root.blinkStage === 2) {
                root._opening = true
                root.blinkStage = 1
                interval = 44; start()
            } else {
                root._opening = false
                root.blinkStage = 0
                if (root._pendingBlinks > 0) {
                    root._pendingBlinks -= 1
                    interval = 120; start()
                }
            }
        }
    }
    property bool _opening: false
    Timer {
        running: root.isActive
        repeat: false
        interval: 3800 + Math.random() * 4400
        onTriggered: {
            root._pendingBlinks = (Math.random() < 0.24) ? 1 : 0
            root._opening = false
            blinkSeqTimer.interval = 1; blinkSeqTimer.start()
            interval = 3600 + Math.random() * 5200
            restart()
        }
    }

    function _hash(n) {
        const s = Math.sin(n * 12.9898 + 78.233) * 43758.5453123
        return s - Math.floor(s)
    }

    PanelWindow {
        id: win
        visible: root.isActive
        screen: Quickshell.screens.length > 0 ? Quickshell.screens[0] : null
        anchors { top: true; bottom: true; left: true; right: true }
        color: "transparent"
        exclusiveZone: 0
        mask: Region {}
        WlrLayershell.namespace: "ronan-qs-live2d-alpine"
        WlrLayershell.layer: WlrLayer.Bottom
        WlrLayershell.exclusionMode: ExclusionMode.Ignore
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.None

        // Exact 1:1 swaybg PreserveAspectCrop scale mapping 1920x1200 rig canvas onto screen
        readonly property real rigW: 1920
        readonly property real rigH: 1200
        readonly property real s: Math.max(width / rigW, height / rigH)
        readonly property real offX: (width - rigW * s) * 0.5
        readonly property real offY: (height - rigH * s) * 0.5

        // Passive mouse tracking fallback when widgets are disabled or running standalone
        MouseArea {
            anchors.fill: parent
            hoverEnabled: true
            acceptedButtons: Qt.NoButton
            onPositionChanged: (m) => root.updateGazeFromPoint(m.x, m.y)
            onExited: { root.gazeX = 0; root.gazeY = 0 }
        }

        // LAYER 1: Rock-solid static backdrop (100% original crisp pixels except behind moving parts)
        Image {
            x: win.offX
            y: win.offY
            width: win.rigW * win.s
            height: win.rigH * win.s
            source: Qt.resolvedUrl("assets/bg_clean.png")
            smooth: true
            mipmap: true
        }

        // LAYER 2: Rear 3D alpine snow falling *behind* the character
        Item {
            anchors.fill: parent
            Repeater {
                id: rearSnowRep
                model: 48
                delegate: Image {
                    id: rf
                    required property int index
                    readonly property real r1: root._hash(index * 7 + 1)
                    readonly property real r2: root._hash(index * 7 + 2)
                    readonly property real r3: root._hash(index * 7 + 3)
                    readonly property real r4: root._hash(index * 7 + 4)
                    readonly property bool isCrystal: index % 3 === 0
                    property real fx: 0
                    property real fy: 0
                    property bool init: false
                    source: isCrystal ? Qt.resolvedUrl("assets/snow/flake_crystal.png") : Qt.resolvedUrl("assets/snow/flake_soft.png")
                    width: isCrystal ? (12 + r1 * 8) : (7 + r1 * 6)
                    height: width
                    opacity: 0.58 + r3 * 0.30
                    smooth: true
                    function step(dt, w, h, t) {
                        if (!init) { fx = r1 * w; fy = r2 * h; init = true }
                        fy += (24 + r2 * 26) * dt
                        fx += (7 + r4 * 8) * dt
                        if (fy > h + 30) { fy = -20; fx = root._hash(t + index * 3.1) * w }
                        if (fx > w + 30) fx -= (w + 60)
                        x = fx + Math.sin(t * (0.45 + r3 * 0.5) + r1 * 6.28) * (10 + r4 * 12) - width * 0.5
                        y = fy - height * 0.5
                        if (isCrystal) rotation = r2 * 360 + t * (index % 2 === 0 ? 16 : -16)
                    }
                }
            }
        }

        // LAYER 3: Articulated Character Rig (locked 1:1 rock-solid; only eyes, ears & scarf move)
        Item {
            id: charRig
            x: win.offX
            y: win.offY
            width: win.rigW * win.s
            height: win.rigH * win.s

            // Helper: scarf_left shader (BEHIND body)
            ShaderEffect {
                visible: Boolean(root.rig.scarf_left)
                x: (root.rig.scarf_left ? root.rig.scarf_left.x : 0) * win.s
                y: (root.rig.scarf_left ? root.rig.scarf_left.y : 0) * win.s
                width: (root.rig.scarf_left ? root.rig.scarf_left.w : 1) * win.s
                height: (root.rig.scarf_left ? root.rig.scarf_left.h : 1) * win.s
                property variant source: Image { source: Qt.resolvedUrl("assets/scarf_left.png"); visible: false; smooth: true }
                property real uTime: root.simTime
                property real uGust: root.windGust
                property real uPinX: root.rig.scarf_left ? root.rig.scarf_left.pinX : 0.85
                property real uPinY: root.rig.scarf_left ? root.rig.scarf_left.pinY : 0.52
                property real uDirX: root.rig.scarf_left ? root.rig.scarf_left.dirX : -1.0
                property real uDirY: root.rig.scarf_left ? root.rig.scarf_left.dirY : 0.0
                property real uSpan: root.rig.scarf_left ? root.rig.scarf_left.span : 1.8
                property real uAmp: 0.085
                property real uAspect: root.rig.scarf_left ? root.rig.scarf_left.aspect : 2.27
                fragmentShader: Qt.resolvedUrl("shaders/scarf_cloth.frag.qsb")
            }

            // scarf_right shader (BEHIND body)
            ShaderEffect {
                visible: Boolean(root.rig.scarf_right)
                x: (root.rig.scarf_right ? root.rig.scarf_right.x : 0) * win.s
                y: (root.rig.scarf_right ? root.rig.scarf_right.y : 0) * win.s
                width: (root.rig.scarf_right ? root.rig.scarf_right.w : 1) * win.s
                height: (root.rig.scarf_right ? root.rig.scarf_right.h : 1) * win.s
                property variant source: Image { source: Qt.resolvedUrl("assets/scarf_right.png"); visible: false; smooth: true }
                property real uTime: root.simTime + 0.55
                property real uGust: root.windGust
                property real uPinX: root.rig.scarf_right ? root.rig.scarf_right.pinX : 0.07
                property real uPinY: root.rig.scarf_right ? root.rig.scarf_right.pinY : 0.11
                property real uDirX: root.rig.scarf_right ? root.rig.scarf_right.dirX : 0.54
                property real uDirY: root.rig.scarf_right ? root.rig.scarf_right.dirY : 0.84
                property real uSpan: root.rig.scarf_right ? root.rig.scarf_right.span : 0.74
                property real uAmp: 0.070
                property real uAspect: root.rig.scarf_right ? root.rig.scarf_right.aspect : 0.60
                fragmentShader: Qt.resolvedUrl("shaders/scarf_cloth.frag.qsb")
            }

            // ear_left shader (BEHIND body hair tuft)
            ShaderEffect {
                visible: Boolean(root.rig.ear_left)
                x: (root.rig.ear_left ? root.rig.ear_left.x : 0) * win.s
                y: (root.rig.ear_left ? root.rig.ear_left.y : 0) * win.s
                width: (root.rig.ear_left ? root.rig.ear_left.w : 1) * win.s
                height: (root.rig.ear_left ? root.rig.ear_left.h : 1) * win.s
                property variant source: Image { source: Qt.resolvedUrl("assets/ear_left.png"); visible: false; smooth: true }
                property real uBend: root.earLeftBend
                property real uPinX: root.rig.ear_left ? root.rig.ear_left.pinX : 0.58
                property real uPinY: root.rig.ear_left ? root.rig.ear_left.pinY : 0.88
                property real uDirX: root.rig.ear_left ? root.rig.ear_left.dirX : 0.12
                property real uDirY: root.rig.ear_left ? root.rig.ear_left.dirY : -0.99
                property real uSpan: root.rig.ear_left ? root.rig.ear_left.span : 0.80
                property real uAspect: root.rig.ear_left ? root.rig.ear_left.aspect : 0.76
                fragmentShader: Qt.resolvedUrl("shaders/ear_twitch.frag.qsb")
            }

            // ear_right shader (BEHIND body bangs)
            ShaderEffect {
                visible: Boolean(root.rig.ear_right)
                x: (root.rig.ear_right ? root.rig.ear_right.x : 0) * win.s
                y: (root.rig.ear_right ? root.rig.ear_right.y : 0) * win.s
                width: (root.rig.ear_right ? root.rig.ear_right.w : 1) * win.s
                height: (root.rig.ear_right ? root.rig.ear_right.h : 1) * win.s
                property variant source: Image { source: Qt.resolvedUrl("assets/ear_right.png"); visible: false; smooth: true }
                property real uBend: root.earRightBend
                property real uPinX: root.rig.ear_right ? root.rig.ear_right.pinX : 0.21
                property real uPinY: root.rig.ear_right ? root.rig.ear_right.pinY : 0.49
                property real uDirX: root.rig.ear_right ? root.rig.ear_right.dirX : 0.95
                property real uDirY: root.rig.ear_right ? root.rig.ear_right.dirY : -0.30
                property real uSpan: root.rig.ear_right ? root.rig.ear_right.span : 0.91
                property real uAspect: root.rig.ear_right ? root.rig.ear_right.aspect : 1.33
                fragmentShader: Qt.resolvedUrl("shaders/ear_twitch.frag.qsb")
            }

            // Character body foreground (occludes pivot bases seamlessly)
            Image {
                anchors.fill: parent
                source: Qt.resolvedUrl("assets/char_body.png")
                smooth: true
                mipmap: true
            }

            // Gaze-tracking eyes + 3-stage natural blink eyelids
            Item {
                id: eyeBox
                x: 840 * win.s
                y: 390 * win.s
                width: 230 * win.s
                height: 110 * win.s

                readonly property real es: width / 920.0

                // Left eye gaze
                Item {
                    id: lMask
                    anchors.fill: parent
                    visible: false
                    layer.enabled: true
                    Image { anchors.fill: parent; source: Qt.resolvedUrl("assets/eyes/left_mask.png"); smooth: true }
                }
                Item {
                    anchors.fill: parent
                    visible: root.blinkStage < 2
                    layer.enabled: true
                    layer.effect: MultiEffect { maskEnabled: true; maskSource: lMask; maskThresholdMin: 0.02; maskSpreadAtMin: 0.04 }
                    Image { anchors.fill: parent; source: Qt.resolvedUrl("assets/eyes/left_sclera.png"); smooth: true }
                    Image { x: root.gazeX * 26 * eyeBox.es; y: root.gazeY * 15 * eyeBox.es; width: parent.width; height: parent.height; source: Qt.resolvedUrl("assets/eyes/left_iris.png"); smooth: true }
                }

                // Right eye gaze
                Item {
                    id: rMask
                    anchors.fill: parent
                    visible: false
                    layer.enabled: true
                    Image { anchors.fill: parent; source: Qt.resolvedUrl("assets/eyes/right_mask.png"); smooth: true }
                }
                Item {
                    anchors.fill: parent
                    visible: root.blinkStage < 2
                    layer.enabled: true
                    layer.effect: MultiEffect { maskEnabled: true; maskSource: rMask; maskThresholdMin: 0.02; maskSpreadAtMin: 0.04 }
                    Image { anchors.fill: parent; source: Qt.resolvedUrl("assets/eyes/right_sclera.png"); smooth: true }
                    Image { x: root.gazeX * 21 * eyeBox.es; y: root.gazeY * 13 * eyeBox.es; width: parent.width; height: parent.height; source: Qt.resolvedUrl("assets/eyes/right_iris.png"); smooth: true }
                }

                Image { anchors.fill: parent; visible: root.blinkStage < 2; source: Qt.resolvedUrl("assets/eyes/eyes_frame.png"); smooth: true }
                Image { anchors.fill: parent; visible: root.blinkStage === 1; source: Qt.resolvedUrl("assets/eyes/eyes_half.png"); smooth: true }
                Image { anchors.fill: parent; visible: root.blinkStage === 2; source: Qt.resolvedUrl("assets/eyes/eyes_closed.png"); smooth: true }
            }
        }

        // LAYER 4: Outer-edge foreground snow bokeh (in front of everything for true 3D depth)
        Item {
            anchors.fill: parent
            Repeater {
                id: frontBokehRep
                model: 14
                delegate: Image {
                    id: fb
                    required property int index
                    readonly property real r1: root._hash(index * 11 + 5)
                    readonly property real r2: root._hash(index * 11 + 6)
                    readonly property real r3: root._hash(index * 11 + 7)
                    property real fx: 0
                    property real fy: 0
                    property bool init: false
                    source: Qt.resolvedUrl("assets/snow/flake_bokeh.png")
                    width: 24 + r1 * 18
                    height: width
                    opacity: 0.40 + r3 * 0.24
                    smooth: true
                    function step(dt, w, h, t) {
                        if (!init) {
                            fx = (index % 2 === 0) ? (r1 * 0.24 * w) : ((0.76 + r1 * 0.24) * w)
                            fy = r2 * h
                            init = true
                        }
                        fy += (52 + r2 * 26) * dt
                        if (fy > h + 40) {
                            fy = -30
                            fx = (index % 2 === 0) ? (root._hash(t + index) * 0.24 * w) : ((0.76 + root._hash(t + index) * 0.24) * w)
                        }
                        x = fx + Math.sin(t * (0.4 + r3 * 0.4) + r1 * 6.28) * 14 - width * 0.5
                        y = fy - height * 0.5
                    }
                }
            }
        }
    }
}

