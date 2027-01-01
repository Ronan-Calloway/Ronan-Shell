// Ronan Shell — Ambient Alpine Snowfall Overlay
// Lightweight GPU-accelerated particle pool (96 Image sprites, ~30 FPS, <1% CPU).
// Uses crisp white + subtle cool-alpine-rim sprites so flakes pop cleanly over both
// bright sunrise clouds and dark mountains while keeping the center character clear.

import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland

Scope {
    id: root

    readonly property string homeDir: Quickshell.env("HOME") || ""
    readonly property string settingsFilePath: homeDir + "/.config/ronan-shell/shell-settings.json"
    readonly property int maxFlakes: 96

    property bool suppressed: false
    // Runtime IPC overrides (null/empty = follow shell-settings.json)
    property var ipcEnabledOverride: null
    property string ipcIntensityOverride: ""

    FileView {
        id: settingsFile
        path: root.settingsFilePath
        watchChanges: true
        blockLoading: true
        printErrors: false
        onFileChanged: reload()
    }

    readonly property var parsedSettings: {
        const raw = settingsFile.text()
        if (!raw || raw.length === 0) return ({})
        try {
            const obj = JSON.parse(raw)
            return (obj && typeof obj === "object") ? obj : ({})
        } catch (e) { return ({}) }
    }

    readonly property bool settingEnabled: {
        const s = root.parsedSettings && root.parsedSettings.appearance
        return (s && s.snow_fx !== undefined) ? Boolean(s.snow_fx) : false
    }

    readonly property string settingIntensity: {
        const s = root.parsedSettings && root.parsedSettings.appearance
        const v = (s && typeof s.snow_intensity === "string") ? s.snow_intensity : "balanced"
        return (v === "subtle" || v === "balanced" || v === "flurry") ? v : "balanced"
    }

    readonly property bool avoidCenter: {
        const s = root.parsedSettings && root.parsedSettings.appearance
        return (s && s.snow_avoid_center !== undefined) ? Boolean(s.snow_avoid_center) : true
    }

    readonly property bool isActive: !root.suppressed && ((root.ipcEnabledOverride !== null) ? Boolean(root.ipcEnabledOverride) : root.settingEnabled)
    readonly property string activeIntensity: {
        const v = root.ipcIntensityOverride
        if (v === "subtle" || v === "balanced" || v === "flurry") return v
        return root.settingIntensity
    }

    readonly property int activeCount: {
        if (root.activeIntensity === "flurry") return 96
        if (root.activeIntensity === "subtle") return 36
        return 60
    }

    IpcHandler {
        target: "snow-fx"
        function status(): string {
            return JSON.stringify({
                active: root.isActive,
                intensity: root.activeIntensity,
                activeCount: root.activeCount,
                avoidCenter: root.avoidCenter,
                screenW: win.width,
                screenH: win.height
            })
        }
        function setEnabled(on: bool): void {
            root.ipcEnabledOverride = on
        }
        function setIntensity(level: string): void {
            if (level === "subtle" || level === "balanced" || level === "flurry") {
                root.ipcIntensityOverride = level
            } else if (level === "") {
                root.ipcIntensityOverride = ""
            }
        }
        function reload(): void {
            root.ipcEnabledOverride = null
            root.ipcIntensityOverride = ""
            settingsFile.reload()
        }
    }

    // Deterministic seeded PRNG so distribution is rich & reproducible
    function _hash(n) {
        const s = Math.sin(n * 12.9898 + 78.233) * 43758.5453123
        return s - Math.floor(s)
    }

    function _smoothstep(edge0, edge1, x) {
        const t = Math.max(0.0, Math.min(1.0, (x - edge0) / (edge1 - edge0)))
        return t * t * (3.0 - 2.0 * t)
    }

    PanelWindow {
        id: win
        visible: root.isActive
        screen: Quickshell.screens.length > 0 ? Quickshell.screens[0] : null
        anchors { top: true; bottom: true; left: true; right: true }
        color: "transparent"
        exclusiveZone: 0
        mask: Region {}
        WlrLayershell.namespace: "ronan-qs-snow-fx"
        WlrLayershell.layer: WlrLayer.Background
        WlrLayershell.exclusionMode: ExclusionMode.Ignore
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.None

        // Shared simulation clock (seconds) driven by one lightweight 30 FPS Timer
        property real simTime: 0.0
        property real lastMs: 0.0

        Timer {
            id: animTimer
            interval: 33
            repeat: true
            running: root.isActive && win.width > 0 && win.height > 0
            onRunningChanged: {
                if (running) win.lastMs = Date.now()
            }
            onTriggered: {
                const now = Date.now()
                let dt = (win.lastMs > 0) ? (now - win.lastMs) / 1000.0 : 0.033
                win.lastMs = now
                if (dt <= 0 || dt > 0.25) dt = 0.033
                win.simTime += dt

                const w = win.width
                const h = win.height
                const cnt = root.activeCount
                for (let i = 0; i < cnt; i++) {
                    const item = flakeRepeater.itemAt(i)
                    if (!item) continue
                    item.step(dt, w, h, win.simTime)
                }
            }
        }

        Item {
            anchors.fill: parent

            Repeater {
                id: flakeRepeater
                model: root.maxFlakes

                delegate: Image {
                    id: flake
                    required property int index

                    // Modulo bucket distribution so every intensity (36/60/96) gets a rich mix:
                    // 0,1,2,3 (40%) = far alpine mist (flake_soft.png)
                    // 4,5,6,7 (40%) = mid-ground snow (even = rotating flake_crystal.png, odd = flake_soft.png)
                    // 8,9     (20%) = outer-edge foreground bokeh (flake_bokeh.png)
                    readonly property int bucket: index % 10
                    readonly property int layerKind: (bucket < 4) ? 0 : ((bucket < 8) ? 1 : 2)
                    readonly property bool isCrystal: layerKind === 1 && (index % 2 === 0)

                    readonly property real r1: root._hash(index * 7 + 1)
                    readonly property real r2: root._hash(index * 7 + 2)
                    readonly property real r3: root._hash(index * 7 + 3)
                    readonly property real r4: root._hash(index * 7 + 4)
                    readonly property real r5: root._hash(index * 7 + 5)

                    readonly property real flakeSize: {
                        if (layerKind === 0) return 8.0 + r1 * 5.0        // 8..13 px
                        if (layerKind === 1) return 13.0 + r1 * 9.0       // 13..22 px
                        return 24.0 + r1 * 14.0                           // 24..38 px
                    }
                    readonly property real fallSpeed: {
                        if (layerKind === 0) return 22.0 + r2 * 12.0      // 22..34 px/s
                        if (layerKind === 1) return 34.0 + r2 * 20.0      // 34..54 px/s
                        return 52.0 + r2 * 22.0                           // 52..74 px/s
                    }
                    readonly property real baseOpacity: {
                        if (layerKind === 0) return 0.62 + r3 * 0.22      // 0.62..0.84
                        if (layerKind === 1) return 0.78 + r3 * 0.18      // 0.78..0.96
                        return 0.45 + r3 * 0.23                           // 0.45..0.68
                    }
                    readonly property real swayAmp: (layerKind === 0) ? (8.0 + r4 * 10.0) : ((layerKind === 1) ? (14.0 + r4 * 14.0) : (12.0 + r4 * 14.0))
                    readonly property real swayFreq: 0.42 + r5 * 0.58
                    readonly property real swayPhase: r1 * 6.283185
                    readonly property real breezeDrift: (layerKind === 0) ? 4.5 : ((layerKind === 1) ? (8.0 + r5 * 6.0) : 7.0)
                    readonly property real spinSpeed: isCrystal ? ((index % 4 === 0 ? 1 : -1) * (12.0 + r4 * 16.0)) : 0.0
                    readonly property real spinOffset: r2 * 360.0

                    // Logical flake center coordinates (0..W, 0..H)
                    property real fx: 0.0
                    property real fy: 0.0
                    property bool initialized: false
                    property real respawnSeed: index * 13.7 + 3.1

                    source: {
                        if (layerKind === 2) return Qt.resolvedUrl("assets/flake_bokeh.png")
                        if (isCrystal) return Qt.resolvedUrl("assets/flake_crystal.png")
                        return Qt.resolvedUrl("assets/flake_soft.png")
                    }
                    sourceSize.width: 64
                    sourceSize.height: 64
                    width: flakeSize
                    height: flakeSize
                    smooth: true
                    mipmap: true
                    transformOrigin: Item.Center
                    visible: index < root.activeCount && win.width > 0 && win.height > 0 && opacity > 0.005

                    function pickSpawnX(w) {
                        respawnSeed += 1.6180339
                        const u = root._hash(respawnSeed)
                        const side = root._hash(respawnSeed + 41.3)
                        if (layerKind === 2) {
                            // Outer-edge foreground bokeh strictly on far left (0..24%) or far right (76..100%)
                            return (side < 0.5) ? (u * 0.24 * w) : ((0.76 + u * 0.24) * w)
                        }
                        if (root.avoidCenter && root._hash(respawnSeed + 19.7) < 0.78) {
                            // Strong left (0..34%) / right (66..100%) framing around the center character
                            return (side < 0.5) ? (u * 0.34 * w) : ((0.66 + u * 0.34) * w)
                        }
                        return u * w
                    }

                    function ensureInit(w, h) {
                        if (initialized || w <= 0 || h <= 0) return
                        fx = pickSpawnX(w)
                        fy = root._hash(index * 17.3 + 5.9) * h
                        initialized = true
                        syncTransform(w, h, win.simTime)
                    }

                    function syncTransform(w, h, t) {
                        const swayX = Math.sin(t * swayFreq + swayPhase) * swayAmp
                        const drawX = fx + swayX
                        const drawY = fy

                        x = drawX - width * 0.5
                        y = drawY - height * 0.5
                        if (isCrystal) {
                            rotation = spinOffset + t * spinSpeed
                        }

                        // Subtle top/bottom fade so flakes enter/exit smoothly
                        const topFade = root._smoothstep(0.0, h * 0.035, drawY)
                        const botFade = 1.0 - root._smoothstep(h * 0.93, h, drawY)
                        let edgeMult = topFade * botFade

                        // Focused elliptical safe-zone keeping character face, goggles, eyes & scarf crisp
                        if (root.avoidCenter) {
                            const cx = 0.50 * w
                            const cy = 0.47 * h
                            const rx = 0.17 * w
                            const ry = 0.30 * h
                            const d = Math.hypot((drawX - cx) / rx, (drawY - cy) / ry)
                            const centerMult = (d <= 0.90) ? 0.0 : ((d >= 1.42) ? 1.0 : root._smoothstep(0.90, 1.42, d))
                            edgeMult *= centerMult
                        }

                        opacity = baseOpacity * edgeMult
                    }

                    function step(dt, w, h, t) {
                        if (!initialized) {
                            ensureInit(w, h)
                            return
                        }
                        fy += fallSpeed * dt
                        fx += breezeDrift * dt

                        if (layerKind === 2) {
                            if (fx > 0.26 * w && fx < 0.74 * w) {
                                fx = pickSpawnX(w)
                            } else if (fx > w + 40) {
                                fx = pickSpawnX(w)
                            }
                        } else if (fx > w + 40) {
                            fx -= (w + 80)
                        } else if (fx < -40) {
                            fx += (w + 80)
                        }

                        if (fy > h + 40) {
                            fy = -24.0 - root._hash(respawnSeed + t) * 32.0
                            fx = pickSpawnX(w)
                        }
                        syncTransform(w, h, t)
                    }

                    Component.onCompleted: ensureInit(win.width, win.height)
                    Connections {
                        target: win
                        function onWidthChanged() { flake.ensureInit(win.width, win.height) }
                        function onHeightChanged() { flake.ensureInit(win.width, win.height) }
                    }
                }
            }
        }
    }
}
