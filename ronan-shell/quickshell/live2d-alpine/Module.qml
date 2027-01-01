// Ronan Shell — Live2D-Style Alpine Mechanic Wallpaper Module
// Auto-activates on 12-alpine-mechanic-8K.png when appearance.live2d_alpine is ON.
// Pure Wayland (no sudo / no /dev/input): receives cursor coordinates and ear drag
// from the shared host pointerBus (forwarded by VectorHud at z:-10) with standalone fallback.
//
// Features:
//   - Rock-solid static 1:1 framing (zero mouse parallax wobble, zero body breathing shift)
//   - Crisp artist-plate blink (eye_closed_plate.png, no half-closed state, no smile/expressions)
//   - Floating animated eyebrows dipping smoothly on blink
//   - Gaze tracking following cursor
//   - Idle ear twitch + mouse-draggable ears (springs back cleanly, zero reactions)
//   - Wind-driven scarf cloth + 3D rear/front alpine snow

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

    FileView {
        id: wpFile
        path: root.currentWpFile
        watchChanges: true
        blockLoading: true
        printErrors: false
        onFileChanged: reload()
    }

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
        if (!raw || raw.length === 0) return false
        try {
            const obj = JSON.parse(raw)
            if (obj && obj.appearance && obj.appearance.live2d_alpine !== undefined) {
                return Boolean(obj.appearance.live2d_alpine)
            }
        } catch (e) {}
        return false
    }

    readonly property bool isActive: root.featureEnabled && root.settingEnabled && root.wallpaperMatches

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

    // Smooth ambient & blink state (zero expressions / zero reactions!)
    property real simTime: 0.0
    property real gazeX: 0.0
    property real gazeY: 0.0
    property real windGust: 0.0
    property real earLeftBend: 0.0
    property real earRightBend: 0.0
    property real blinkAnimL: 0.0
    property real blinkAnimR: 0.0

    // Ear drag springs (no mood/blush/popup reaction when pulled)
    property string activeEar: ""
    property real dragStartRigX: 0.0
    property real dragStartRigY: 0.0
    property real earLPull: 0.0; property real earLPullVel: 0.0; property real earLPullTarget: 0.0
    property real earRPull: 0.0; property real earRPullVel: 0.0; property real earRPullTarget: 0.0

    Behavior on gazeX { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }
    Behavior on gazeY { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }

    readonly property real browLOffY: 10.0 * root.blinkAnimL
    readonly property real browROffY: 9.0 * root.blinkAnimR

    function screenToRigX(sx) { return (win.s > 0) ? (sx - win.offX) / win.s : -1 }
    function screenToRigY(sy) { return (win.s > 0) ? (sy - win.offY) / win.s : -1 }
    function clampPull(v, lim) { return Math.max(-lim, Math.min(lim, v)) }

    function hitTestEar(rx, ry) {
        const hb = root.rig.hitboxes
        if (!hb) return ""
        if (hb.ear_left && rx >= hb.ear_left.x && rx <= hb.ear_left.x + hb.ear_left.w && ry >= hb.ear_left.y && ry <= hb.ear_left.y + hb.ear_left.h) {
            return "ear_left"
        }
        if (hb.ear_right && rx >= hb.ear_right.x && rx <= hb.ear_right.x + hb.ear_right.w && ry >= hb.ear_right.y && ry <= hb.ear_right.y + hb.ear_right.h) {
            return "ear_right"
        }
        return ""
    }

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
        function onDesktopMousePressedChanged() {
            const bus = root.pointerBus
            if (!bus || !root.isActive) return
            if (bus.desktopMousePressed) {
                const rx = root.screenToRigX(bus.desktopPressX)
                const ry = root.screenToRigY(bus.desktopPressY)
                root.activeEar = root.hitTestEar(rx, ry)
                root.dragStartRigX = rx
                root.dragStartRigY = ry
            } else {
                root.activeEar = ""
                root.earLPullTarget = 0.0
                root.earRPullTarget = 0.0
            }
        }
        function onDesktopMouseXChanged() { root._handleBusMove() }
        function onDesktopMouseYChanged() { root._handleBusMove() }
        function onDesktopMouseActiveChanged() {
            if (!root.pointerBus || !root.pointerBus.desktopMouseActive) {
                root.gazeX = 0.0
                root.gazeY = 0.0
            }
        }
    }

    function _handleBusMove() {
        const bus = root.pointerBus
        if (!bus || !root.isActive || !bus.desktopMouseActive) return
        root.updateGazeFromPoint(bus.desktopMouseX, bus.desktopMouseY)
        if (bus.desktopMousePressed && root.activeEar.length > 0) {
            const dx = root.screenToRigX(bus.desktopMouseX) - root.dragStartRigX
            const dy = root.screenToRigY(bus.desktopMouseY) - root.dragStartRigY
            if (root.activeEar === "ear_left") {
                root.earLPullTarget = root.clampPull(dx * 0.012 + dy * 0.008, 1.8)
            } else if (root.activeEar === "ear_right") {
                root.earRPullTarget = root.clampPull(-dx * 0.012 + dy * 0.010, 1.8)
            }
        }
    }

    // Crisp direct blink (45ms close -> 95ms full closed hold -> 55ms open)
    property int _pendingBlinks: 0
    function triggerBlink(isDouble) {
        root._pendingBlinks = isDouble ? 1 : 0
        blinkAnim.restart()
    }

    SequentialAnimation {
        id: blinkAnim
        ParallelAnimation {
            NumberAnimation { target: root; property: "blinkAnimL"; to: 1.0; duration: 45; easing.type: Easing.InCubic }
            NumberAnimation { target: root; property: "blinkAnimR"; to: 1.0; duration: 45; easing.type: Easing.InCubic }
        }
        PauseAnimation { duration: 95 }
        ParallelAnimation {
            NumberAnimation { target: root; property: "blinkAnimL"; to: 0.0; duration: 55; easing.type: Easing.OutCubic }
            NumberAnimation { target: root; property: "blinkAnimR"; to: 0.0; duration: 55; easing.type: Easing.OutCubic }
        }
        onFinished: {
            if (root._pendingBlinks > 0) {
                root._pendingBlinks -= 1
                doubleBlinkGap.restart()
            }
        }
    }
    Timer {
        id: doubleBlinkGap
        interval: 115
        repeat: false
        onTriggered: blinkAnim.restart()
    }
    Timer {
        running: root.isActive
        repeat: false
        interval: 3500 + Math.random() * 4500
        onTriggered: {
            if (!blinkAnim.running) {
                root.triggerBlink(Math.random() < 0.24)
            }
            interval = 3500 + Math.random() * 4500
            restart()
        }
    }

    // Snappy organic ear twitch curves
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

    IpcHandler {
        target: "live2d-alpine"
        function status(): string {
            return JSON.stringify({
                active: root.isActive,
                featureEnabled: root.featureEnabled,
                settingEnabled: root.settingEnabled,
                wallpaperMatches: root.wallpaperMatches,
                blinkL: Number(root.blinkAnimL.toFixed(3)),
                blinkR: Number(root.blinkAnimR.toFixed(3)),
                browLOffY: Number(root.browLOffY.toFixed(2)),
                earLPull: Number(root.earLPull.toFixed(3)),
                earRPull: Number(root.earRPull.toFixed(3)),
                gazeX: Number(root.gazeX.toFixed(3)),
                gazeY: Number(root.gazeY.toFixed(3)),
                gust: Number(root.windGust.toFixed(3)),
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
        function blink(): void { root.triggerBlink(false) }
        function twitchLeft(): void { twitchLeftAnim.restart() }
        function twitchRight(): void { twitchRightAnim.restart() }
    }

    readonly property real gustTarget: {
        const g1 = Math.sin(simTime * 0.43) * 0.5 + 0.5
        const g2 = Math.sin(simTime * 0.97 + 1.8) * 0.5 + 0.5
        const raw = g1 * g2
        return Math.max(0.0, Math.min(1.0, (raw - 0.12) / 0.72))
    }

    function stepSpring(pos, vel, tgt, k, damp, dt) {
        const acc = (tgt - pos) * k - vel * damp
        const nv = vel + acc * dt
        return [pos + nv * dt, nv]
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

            const hdt = dt * 0.5
            for (let s = 0; s < 2; s++) {
                let r = root.stepSpring(root.earLPull, root.earLPullVel, root.earLPullTarget, 125.0, 10.5, hdt)
                root.earLPull = r[0]; root.earLPullVel = r[1]
                r = root.stepSpring(root.earRPull, root.earRPullVel, root.earRPullTarget, 125.0, 10.5, hdt)
                root.earRPull = r[0]; root.earRPullVel = r[1]
            }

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
        WlrLayershell.layer: WlrLayer.Background
        WlrLayershell.exclusionMode: ExclusionMode.Ignore
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.None

        readonly property real rigW: 1920
        readonly property real rigH: 1200
        readonly property real s: Math.max(width / rigW, height / rigH)
        readonly property real offX: (width - rigW * s) * 0.5
        readonly property real offY: (height - rigH * s) * 0.5

        MouseArea {
            anchors.fill: parent
            hoverEnabled: true
            acceptedButtons: Qt.NoButton
            onPositionChanged: (m) => root.updateGazeFromPoint(m.x, m.y)
            onExited: { root.gazeX = 0; root.gazeY = 0 }
        }

        // LAYER 1: Rock-solid static backdrop (clean main asset)
        Image {
            x: win.offX
            y: win.offY
            width: win.rigW * win.s
            height: win.rigH * win.s
            source: Qt.resolvedUrl("assets/bg_clean.png")
            smooth: true
            mipmap: true
        }

        // LAYER 2: Rear 3D alpine snow falling behind character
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

        // LAYER 3: Clean main articulated character rig
        Item {
            id: charRig
            x: win.offX
            y: win.offY
            width: win.rigW * win.s
            height: win.rigH * win.s

            // scarf_left (wind-driven main shader)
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

            // scarf_right (wind-driven main shader)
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

            // ear_left (idle twitch + mouse drag spring, no reaction)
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
                property real uPull: root.earLPull
                fragmentShader: Qt.resolvedUrl("shaders/ear_twitch.frag.qsb")
            }

            // ear_right (idle twitch + mouse drag spring, no reaction)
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
                property real uPull: root.earRPull
                fragmentShader: Qt.resolvedUrl("shaders/ear_twitch.frag.qsb")
            }

            // Spotless character body (static tail, pouch, hands & hair intact)
            Image {
                anchors.fill: parent
                source: Qt.resolvedUrl("assets/char_body.png")
                smooth: true
                mipmap: true
            }

            // Gaze-tracking eyes + crisp direct blink + floating eyebrows
            Item {
                id: eyeBox
                x: 840 * win.s
                y: 390 * win.s
                width: 230 * win.s
                height: 110 * win.s
                readonly property real es: width / 920.0

                Item {
                    id: lMask
                    anchors.fill: parent
                    visible: false
                    layer.enabled: true
                    Image { anchors.fill: parent; source: Qt.resolvedUrl("assets/eyes/left_mask.png"); smooth: true }
                }
                Item {
                    anchors.fill: parent
                    layer.enabled: true
                    layer.effect: MultiEffect { maskEnabled: true; maskSource: lMask; maskThresholdMin: 0.02; maskSpreadAtMin: 0.04 }
                    Image { anchors.fill: parent; source: Qt.resolvedUrl("assets/eyes/left_sclera.png"); smooth: true }
                    Image { x: root.gazeX * 26 * eyeBox.es; y: root.gazeY * 15 * eyeBox.es; width: parent.width; height: parent.height; source: Qt.resolvedUrl("assets/eyes/left_iris.png"); smooth: true }
                }

                Item {
                    id: rMask
                    anchors.fill: parent
                    visible: false
                    layer.enabled: true
                    Image { anchors.fill: parent; source: Qt.resolvedUrl("assets/eyes/right_mask.png"); smooth: true }
                }
                Item {
                    anchors.fill: parent
                    layer.enabled: true
                    layer.effect: MultiEffect { maskEnabled: true; maskSource: rMask; maskThresholdMin: 0.02; maskSpreadAtMin: 0.04 }
                    Image { anchors.fill: parent; source: Qt.resolvedUrl("assets/eyes/right_sclera.png"); smooth: true }
                    Image { x: root.gazeX * 21 * eyeBox.es; y: root.gazeY * 13 * eyeBox.es; width: parent.width; height: parent.height; source: Qt.resolvedUrl("assets/eyes/right_iris.png"); smooth: true }
                }

                Image { anchors.fill: parent; source: Qt.resolvedUrl("assets/eyes/eyes_frame.png"); smooth: true }

                // Crisp artist-plate direct blink shader (blink-only, zero smile/expressions)
                ShaderEffect {
                    anchors.fill: parent
                    property variant source: Image { source: Qt.resolvedUrl("assets/eyes/eye_lid_map.png"); visible: false; smooth: true }
                    property variant closedTex: Image { source: Qt.resolvedUrl("assets/eyes/eye_closed_plate.png"); visible: false; smooth: true }
                    property real uBlinkLeft: root.blinkAnimL
                    property real uBlinkRight: root.blinkAnimR
                    fragmentShader: Qt.resolvedUrl("shaders/eye_blink.frag.qsb")
                }

                // Floating eyebrows dipping naturally during blink
                Image {
                    anchors.fill: parent
                    visible: Math.abs(root.browLOffY) > 0.25 || Math.abs(root.browROffY) > 0.25
                    source: Qt.resolvedUrl("assets/eyes/brow_bg_patch.png")
                    smooth: true
                }
                Image {
                    x: 0
                    y: root.browLOffY * eyeBox.es
                    width: parent.width
                    height: parent.height
                    source: Qt.resolvedUrl("assets/eyes/brow_left.png")
                    smooth: true
                }
                Image {
                    x: 0
                    y: root.browROffY * eyeBox.es
                    width: parent.width
                    height: parent.height
                    source: Qt.resolvedUrl("assets/eyes/brow_right.png")
                    smooth: true
                }
            }
        }

        // LAYER 4: Outer-edge foreground snow bokeh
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
