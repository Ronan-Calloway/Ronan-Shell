// Ronan Shell — Character-Interactive Frameless Vector HUD (100% Transparent)
// Vector leader lines anchor cleanly to the character's silhouette edges without
// covering the face, goggles, wrench, or body. Zero boxes, zero dark scrims.

import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Wayland

Scope {
    id: hud

    required property var rootRef

    readonly property string fHud: "JetBrains Mono"
    readonly property color cInk: "#fffaf5"
    readonly property color cSubInk: Qt.rgba(1.0, 0.98, 0.96, 0.92)
    readonly property color cShadow: Qt.rgba(0.05, 0.05, 0.11, 0.86)
    readonly property color cAccent: rootRef.cAccent
    readonly property color cSecond: rootRef.cBronze
    readonly property color cCyan: rootRef.palColor("aqua", "#68c4d9")

    // Per-theme Vector HUD layout & adaptive light/dark tone config (falls back to Alpine Mechanic defaults)
    readonly property var hudCfg: (rootRef.activeThemeObj && typeof rootRef.activeThemeObj.vector_hud === "object" && rootRef.activeThemeObj.vector_hud) ? rootRef.activeThemeObj.vector_hud : ({})
    readonly property var cfgDate: (hudCfg && hudCfg.date) ? hudCfg.date : ({ x: 236, y: 78, anchor: [614, 224], elbow: [536, 168], endX: 232, tone: "dark" })
    readonly property var cfgCpu:  (hudCfg && hudCfg.cpu)  ? hudCfg.cpu  : ({ x: 262, y: 296, anchor: [566, 418], elbow: [496, 368], endX: 258, tone: "dark" })
    readonly property var cfgRam:  (hudCfg && hudCfg.ram)  ? hudCfg.ram  : ({ x: 160, y: 580, anchor: [478, 608], elbow: [420, 650], endX: 156, tone: "dark" })
    readonly property var cfgMedia: (hudCfg && hudCfg.media) ? hudCfg.media : ({ x: 1162, y: 382, w: 314, anchor: [1096, 424], elbow: [1162, 478], endX: 1476, tone: "dark" })

    function inkFor(tone) {
        return tone === "light" ? "#111520" : hud.cInk
    }
    function subInkFor(tone) {
        return tone === "light" ? Qt.rgba(0.09, 0.11, 0.17, 0.84) : hud.cSubInk
    }
    function shadowFor(tone) {
        return tone === "light" ? Qt.rgba(1.0, 1.0, 1.0, 0.78) : hud.cShadow
    }
    function trackFor(tone) {
        return tone === "light" ? Qt.rgba(0.07, 0.08, 0.13, 0.18) : Qt.rgba(1, 0.98, 0.95, 0.34)
    }
    function accentFor(tone) {
        if (tone === "light" && rootRef.activeThemeObj && typeof rootRef.activeThemeObj.accent_dark === "string" && rootRef.activeThemeObj.accent_dark.length > 0) {
            return rootRef.activeThemeObj.accent_dark
        }
        return hud.cAccent
    }
    function secondFor(tone) {
        return tone === "light" ? rootRef.mixColor(hud.cSecond, "#111520", 0.38) : hud.cSecond
    }
    function cyanFor(tone) {
        return tone === "light" ? rootRef.mixColor(hud.cCyan, "#0b1a24", 0.38) : hud.cCyan
    }
    function rgbaCss(c, a) {
        return `rgba(${Math.round(c.r * 255)}, ${Math.round(c.g * 255)}, ${Math.round(c.b * 255)}, ${a})`
    }

    // Crisp shadowed text directly on transparent wallpaper (zero background box/scrim)
    component HudText: Item {
        property string text: ""
        property color color: hud.cInk
        property color shadowColor: hud.cShadow
        property string fontFamily: hud.fHud
        property real fontSize: 12
        property int fontWeight: Font.Normal
        property real letterSpacing: 0
        property int elideMode: Text.ElideNone
        property int maxWidth: 0
        property int hAlign: Text.AlignLeft

        implicitWidth: maxWidth > 0 ? maxWidth : mainTxt.contentWidth
        implicitHeight: mainTxt.contentHeight

        Text {
            x: 1
            y: 1.5
            width: parent.maxWidth > 0 ? parent.maxWidth : contentWidth
            text: parent.text
            color: parent.shadowColor
            font.family: parent.fontFamily
            font.pixelSize: Math.round(parent.fontSize)
            font.weight: parent.fontWeight
            font.letterSpacing: parent.letterSpacing
            elide: parent.elideMode
            horizontalAlignment: parent.hAlign
        }
        Text {
            id: mainTxt
            width: parent.maxWidth > 0 ? parent.maxWidth : contentWidth
            text: parent.text
            color: parent.color
            font.family: parent.fontFamily
            font.pixelSize: Math.round(parent.fontSize)
            font.weight: parent.fontWeight
            font.letterSpacing: parent.letterSpacing
            elide: parent.elideMode
            horizontalAlignment: parent.hAlign
        }
    }

    // Glowing anchor node dot
    component AnchorNode: Item {
        property color nodeColor: hud.cAccent
        property color shadowColor: hud.cShadow
        property real radius: 3.5
        property bool ring: true
        width: (radius + 6) * 2
        height: (radius + 6) * 2

        Rectangle {
            visible: parent.ring
            anchors.centerIn: parent
            width: (parent.radius + 4.5) * 2
            height: width
            radius: width / 2
            color: "transparent"
            border.width: 1.3
            border.color: rootRef.withAlpha(parent.nodeColor, 0.72)
        }
        Rectangle {
            anchors.centerIn: parent
            anchors.horizontalCenterOffset: 0.8
            anchors.verticalCenterOffset: 1.2
            width: parent.radius * 2
            height: width
            radius: width / 2
            color: parent.shadowColor
        }
        Rectangle {
            anchors.centerIn: parent
            width: parent.radius * 2
            height: width
            radius: width / 2
            color: parent.nodeColor
        }
    }

    // Segmented 10-tick horizontal progress bar
    component TickBar: Row {
        property real percent: 0
        property color activeColor: hud.cAccent
        property color trackColor: Qt.rgba(1, 0.98, 0.95, 0.34)
        property int count: 10
        property int segW: 8
        property int segH: 3
        spacing: 3

        Repeater {
            model: parent.count
            delegate: Rectangle {
                width: parent.segW
                height: parent.segH
                radius: 1
                readonly property bool lit: (index + 1) <= Math.round(Math.max(0, Math.min(100, parent.percent)) / (100 / parent.count))
                color: lit ? parent.activeColor : parent.trackColor
                border.width: 0
            }
        }
    }

    function pad2(n) {
        const v = Math.round(Number(n) || 0)
        return (v < 10 ? "0" : "") + v
    }

    function selectMediaSource(src) {
        if (!src || src === rootRef.mediaSource) return
        if (rootRef.selectMediaSource) rootRef.selectMediaSource(src)
        else if (rootRef.mediaService && rootRef.mediaService.selectSource) rootRef.mediaService.selectSource(src)
    }

    readonly property var media: rootRef.media || ({
        title: rootRef.stats.media?.title || "",
        artist: rootRef.stats.media?.artist || "",
        label: rootRef.stats.media?.player_label || "",
        position: rootRef.smoothMediaPos || rootRef.stats.media?.pos || 0,
        length: rootRef.stats.media?.len || 0
    })

    // Build dynamic 1-click player source list: AUTO + every detected MPRIS player
    readonly property var sourceTabs: {
        const list = [{ id: "auto", label: "AUTO" }]
        const detected = rootRef.mediaSources || rootRef.stats.players || []
        for (let i = 0; i < detected.length; i++) {
            const p = detected[i]
            if (p && p.id && p.label) {
                list.push({ id: String(p.id), label: String(p.label).toUpperCase() })
            }
        }
        return list
    }

    // Smooth looping running-text marquee (ONLY scrolls when text exceeds box width!)
    component MarqueeHudText: Item {
        id: mq
        property string text: ""
        property color color: hud.cInk
        property color shadowColor: hud.cShadow
        property string fontFamily: hud.fHud
        property real fontSize: 17
        property int fontWeight: Font.Bold
        property real gap: 48
        property real speedPxPerSec: 36

        clip: true
        implicitHeight: m1.contentHeight + 3

        readonly property real textW: m1.contentWidth
        readonly property bool overflow: textW > (width + 1)

        readonly property bool canAnimate: mq.overflow && !(hud.rootRef && hud.rootRef.desktopOccluded)

        property real offsetX: 0
        Component.onCompleted: {
            if (canAnimate) mqAnim.restart()
        }
        onTextChanged: {
            offsetX = 0
            if (canAnimate) mqAnim.restart()
            else mqAnim.stop()
        }
        onCanAnimateChanged: {
            offsetX = 0
            if (canAnimate) mqAnim.restart()
            else mqAnim.stop()
        }

        SequentialAnimation {
            id: mqAnim
            running: mq.canAnimate
            loops: Animation.Infinite
            PauseAnimation { duration: 1400 }
            NumberAnimation {
                target: mq
                property: "offsetX"
                from: 0
                to: -(mq.textW + mq.gap)
                duration: Math.max(2500, Math.round(((mq.textW + mq.gap) / mq.speedPxPerSec) * 1000))
                easing.type: Easing.Linear
            }
        }

        Item {
            id: track
            x: mq.overflow ? mq.offsetX : (mq.width - mq.textW)
            y: 0
            width: mq.overflow ? (mq.textW * 2 + mq.gap) : mq.textW
            height: mq.height

            // Copy 1 shadow + fg
            Text {
                x: 1; y: 1.5
                text: mq.text
                color: mq.shadowColor
                font.family: mq.fontFamily
                font.pixelSize: Math.round(mq.fontSize)
                font.weight: mq.fontWeight
            }
            Text {
                id: m1
                x: 0; y: 0
                text: mq.text
                color: mq.color
                font.family: mq.fontFamily
                font.pixelSize: Math.round(mq.fontSize)
                font.weight: mq.fontWeight
            }
            // Copy 2 shadow + fg (for seamless looping only when overflowing)
            Text {
                visible: mq.overflow
                x: mq.textW + mq.gap + 1; y: 1.5
                text: mq.text
                color: mq.shadowColor
                font.family: mq.fontFamily
                font.pixelSize: Math.round(mq.fontSize)
                font.weight: mq.fontWeight
            }
            Text {
                visible: mq.overflow
                x: mq.textW + mq.gap; y: 0
                text: mq.text
                color: mq.color
                font.family: mq.fontFamily
                font.pixelSize: Math.round(mq.fontSize)
                font.weight: mq.fontWeight
            }
        }
    }

    // Single full-screen WlrLayer.Bottom transparent overlay so leader lines can
    // reference exact normalized screen coordinates matching the character silhouette.
    PanelWindow {
        id: hudWin
        WlrLayershell.layer: WlrLayer.Bottom
        WlrLayershell.namespace: "ronan-qs-hud"
        exclusionMode: ExclusionMode.Ignore
        aboveWindows: false
        focusable: false
        color: "transparent"

        anchors {
            left: true
            right: true
            top: true
            bottom: true
        }

        // Normalized coordinate helpers (tuned on 1536x960 logical screen)
        function nx(px) { return (px / 1536.0) * hudWin.width }
        function ny(py) { return (py / 960.0) * hudWin.height }

        // Passive pointer & ear-drag forwarder (z:-10) below all HUD controls (z:0).
        Item {
            anchors.fill: parent
            z: -10
            MouseArea {
                anchors.fill: parent
                hoverEnabled: true
                readonly property bool canInteract: Boolean(hud.rootRef && hud.rootRef.pointerBus && hud.rootRef.pointerBus.desktopInteractive)
                acceptedButtons: canInteract ? Qt.LeftButton : Qt.NoButton
                onPressed: (mouse) => {
                    if (hud.rootRef && hud.rootRef.pointerBus) {
                        const bus = hud.rootRef.pointerBus
                        bus.desktopMouseX = mouse.x
                        bus.desktopMouseY = mouse.y
                        bus.desktopMouseActive = true
                        bus.desktopPressX = mouse.x
                        bus.desktopPressY = mouse.y
                        bus.desktopMousePressed = true
                    }
                }
                onPositionChanged: (mouse) => {
                    if (hud.rootRef && hud.rootRef.pointerBus) {
                        hud.rootRef.pointerBus.desktopMouseX = mouse.x
                        hud.rootRef.pointerBus.desktopMouseY = mouse.y
                        hud.rootRef.pointerBus.desktopMouseActive = true
                    }
                }
                onReleased: (mouse) => {
                    if (hud.rootRef && hud.rootRef.pointerBus) {
                        const bus = hud.rootRef.pointerBus
                        bus.desktopMouseX = mouse.x
                        bus.desktopMouseY = mouse.y
                        bus.desktopMousePressed = false
                    }
                }
                onCanceled: {
                    if (hud.rootRef && hud.rootRef.pointerBus) {
                        hud.rootRef.pointerBus.desktopMousePressed = false
                    }
                }
                onExited: {
                    if (hud.rootRef && hud.rootRef.pointerBus && !hud.rootRef.pointerBus.desktopMousePressed) {
                        hud.rootRef.pointerBus.desktopMouseActive = false
                    }
                }
            }
        }

        // ==================== VECTOR LEADER LINES (NO SCRIMS, NO BOXES) ====================
        Canvas {
            id: vectorLines
            anchors.fill: parent
            onPaint: {
                const ctx = getContext("2d")
                ctx.reset()
                const strokePoly = (pts, col, w, shadowCss) => {
                    ctx.lineWidth = w
                    ctx.lineCap = "round"
                    ctx.lineJoin = "round"
                    ctx.strokeStyle = shadowCss
                    ctx.beginPath()
                    for (let i = 0; i < pts.length; i++) {
                        if (i === 0) ctx.moveTo(pts[i][0] + 1, pts[i][1] + 1.5)
                        else ctx.lineTo(pts[i][0] + 1, pts[i][1] + 1.5)
                    }
                    ctx.stroke()
                    ctx.strokeStyle = col
                    ctx.beginPath()
                    for (let i = 0; i < pts.length; i++) {
                        if (i === 0) ctx.moveTo(pts[i][0], pts[i][1])
                        else ctx.lineTo(pts[i][0], pts[i][1])
                    }
                    ctx.stroke()
                }
                const X = hudWin.nx
                const Y = hudWin.ny
                const sh = (tone) => tone === "light" ? "rgba(255, 255, 255, 0.70)" : "rgba(12, 13, 26, 0.62)"
                const d = hud.cfgDate
                const c = hud.cfgCpu
                const r = hud.cfgRam
                const m = hud.cfgMedia

                // 1. DATE callout
                strokePoly([[X(d.anchor[0]), Y(d.anchor[1])], [X(d.elbow[0]), Y(d.elbow[1])], [X(d.endX), Y(d.elbow[1])]], hud.rgbaCss(Qt.color(hud.accentFor(d.tone)), 0.96), 1.6, sh(d.tone))

                // 2. CPU / TEMP callout
                const cpuStroke = c.tone === "light" ? "rgba(17, 21, 32, 0.76)" : "rgba(255, 250, 245, 0.78)"
                strokePoly([[X(c.anchor[0]), Y(c.anchor[1])], [X(c.elbow[0]), Y(c.elbow[1])], [X(c.endX), Y(c.elbow[1])]], cpuStroke, 1.4, sh(c.tone))

                // 3. RAM / DISK / ZRAM callout
                const ramStroke = r.tone === "light" ? "rgba(17, 21, 32, 0.56)" : "rgba(255, 250, 245, 0.56)"
                strokePoly([[X(r.anchor[0]), Y(r.anchor[1])], [X(r.elbow[0]), Y(r.elbow[1])], [X(r.endX), Y(r.elbow[1])]], ramStroke, 1.4, sh(r.tone))

                // 4. MEDIA PLAYER + CAVA callout
                strokePoly([[X(m.anchor[0]), Y(m.anchor[1])], [X(m.elbow[0]), Y(m.elbow[1])], [X(m.endX), Y(m.elbow[1])]], hud.rgbaCss(Qt.color(hud.accentFor(m.tone)), 0.96), 1.6, sh(m.tone))
            }
            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()
            Connections {
                target: hud
                function onCAccentChanged() { vectorLines.requestPaint() }
            }
            Connections {
                target: rootRef
                function onActiveThemeObjChanged() { vectorLines.requestPaint() }
            }
        }

        // ==================== 1. LEFT-UPPER: DATE / DAY / WEATHER ====================
        AnchorNode {
            x: hudWin.nx(hud.cfgDate.anchor[0]) - width / 2
            y: hudWin.ny(hud.cfgDate.anchor[1]) - height / 2
            nodeColor: hud.accentFor(hud.cfgDate.tone)
            shadowColor: hud.shadowFor(hud.cfgDate.tone)
            radius: 3.8
            ring: true
        }
        Item {
            x: hudWin.nx(hud.cfgDate.x)
            y: hudWin.ny(hud.cfgDate.y)
            width: 292
            height: 86

            HudText {
                x: 0; y: 0
                text: Qt.formatDateTime(rootRef.nowDate, "dd")
                fontSize: 74
                fontWeight: Font.ExtraLight
                color: hud.inkFor(hud.cfgDate.tone)
                shadowColor: hud.shadowFor(hud.cfgDate.tone)
            }
            Column {
                x: 112; y: 12
                spacing: 3
                HudText {
                    text: Qt.formatDateTime(rootRef.nowDate, "MMM yyyy").toUpperCase()
                    color: hud.accentFor(hud.cfgDate.tone)
                    shadowColor: hud.shadowFor(hud.cfgDate.tone)
                    fontSize: 11
                    fontWeight: Font.Bold
                    letterSpacing: 2.2
                }
                HudText {
                    text: Qt.formatDateTime(rootRef.nowDate, "dddd").toUpperCase()
                    color: hud.inkFor(hud.cfgDate.tone)
                    shadowColor: hud.shadowFor(hud.cfgDate.tone)
                    fontSize: 19
                    fontWeight: Font.Light
                    letterSpacing: 2.0
                }
                HudText {
                    readonly property string wTemp: (rootRef.stats.weather && rootRef.stats.weather.temp_c !== "") ? (rootRef.stats.weather.temp_c + "°C") : "--°C"
                    readonly property string wLoc: (rootRef.stats.weather && rootRef.stats.weather.location) ? String(rootRef.stats.weather.location).split(",")[0].toUpperCase() : "LOCAL"
                    text: wTemp + " · " + wLoc
                    color: hud.subInkFor(hud.cfgDate.tone)
                    shadowColor: hud.shadowFor(hud.cfgDate.tone)
                    fontSize: 10
                    fontWeight: Font.Medium
                    letterSpacing: 1.5
                }
            }
        }

        // ==================== 2. LEFT-MID: CPU & TEMP ====================
        AnchorNode {
            x: hudWin.nx(hud.cfgCpu.anchor[0]) - width / 2
            y: hudWin.ny(hud.cfgCpu.anchor[1]) - height / 2
            nodeColor: hud.inkFor(hud.cfgCpu.tone)
            shadowColor: hud.shadowFor(hud.cfgCpu.tone)
            radius: 3.4
            ring: true
        }
        Item {
            x: hudWin.nx(hud.cfgCpu.x)
            y: hudWin.ny(hud.cfgCpu.y)
            width: 230
            height: 70

            Row {
                spacing: 14
                Column {
                    spacing: 2
                    HudText {
                        text: "CPU"
                        color: hud.accentFor(hud.cfgCpu.tone)
                        shadowColor: hud.shadowFor(hud.cfgCpu.tone)
                        fontSize: 10
                        fontWeight: Font.Bold
                        letterSpacing: 2.0
                    }
                    HudText {
                        text: hud.pad2(rootRef.stats.cpu) + "%"
                        color: hud.inkFor(hud.cfgCpu.tone)
                        shadowColor: hud.shadowFor(hud.cfgCpu.tone)
                        fontSize: 34
                        fontWeight: Font.Light
                    }
                    TickBar {
                        percent: rootRef.stats.cpu || 0
                        activeColor: hud.accentFor(hud.cfgCpu.tone)
                        trackColor: hud.trackFor(hud.cfgCpu.tone)
                    }
                }
                Column {
                    y: 16
                    spacing: 4
                    HudText {
                        text: "TEMP  " + Math.round(rootRef.stats.temp || 0) + "°C"
                        color: hud.cyanFor(hud.cfgCpu.tone)
                        shadowColor: hud.shadowFor(hud.cfgCpu.tone)
                        fontSize: 11
                        fontWeight: Font.DemiBold
                        letterSpacing: 1.4
                    }
                    HudText {
                        text: "BAT   " + Math.round(rootRef.stats.bat || 0) + "%"
                        color: hud.subInkFor(hud.cfgCpu.tone)
                        shadowColor: hud.shadowFor(hud.cfgCpu.tone)
                        fontSize: 10.5
                        fontWeight: Font.Medium
                        letterSpacing: 1.4
                    }
                }
            }
        }

        // ==================== 3. LEFT-LOWER: RAM · DISK · ZRAM · SWAP ====================
        AnchorNode {
            x: hudWin.nx(hud.cfgRam.anchor[0]) - width / 2
            y: hudWin.ny(hud.cfgRam.anchor[1]) - height / 2
            nodeColor: hud.secondFor(hud.cfgRam.tone)
            shadowColor: hud.shadowFor(hud.cfgRam.tone)
            radius: 3.4
            ring: true
        }
        Item {
            x: hudWin.nx(hud.cfgRam.x)
            y: hudWin.ny(hud.cfgRam.y)
            width: 270
            height: 118

            Column {
                spacing: 3
                HudText {
                    text: "RAM  ·  " + Number(rootRef.stats.ram_used || 0).toFixed(1) + " / " + Number(rootRef.stats.ram_total || 0).toFixed(0) + "G"
                    color: hud.secondFor(hud.cfgRam.tone)
                    shadowColor: hud.shadowFor(hud.cfgRam.tone)
                    fontSize: 10
                    fontWeight: Font.Bold
                    letterSpacing: 1.7
                }
                HudText {
                    text: hud.pad2(rootRef.stats.ram) + "%"
                    color: hud.inkFor(hud.cfgRam.tone)
                    shadowColor: hud.shadowFor(hud.cfgRam.tone)
                    fontSize: 34
                    fontWeight: Font.Light
                }
                TickBar {
                    percent: rootRef.stats.ram || 0
                    activeColor: hud.secondFor(hud.cfgRam.tone)
                    trackColor: hud.trackFor(hud.cfgRam.tone)
                    segW: 11
                }
            }

            // Secondary storage/zram/swap line neatly BELOW the horizontal leader rule
            HudText {
                x: 0
                y: 80
                text: {
                    let parts = ["DISK " + Math.round(rootRef.stats.disk_pct || 0) + "%"]
                    if (rootRef.stats.has_zram) parts.push("ZRAM " + Math.round(rootRef.stats.zram_pct || 0) + "%")
                    if (rootRef.stats.has_swap) parts.push("SWAP " + Math.round(rootRef.stats.swap_pct || 0) + "%")
                    return parts.join("  ·  ")
                }
                color: hud.subInkFor(hud.cfgRam.tone)
                shadowColor: hud.shadowFor(hud.cfgRam.tone)
                fontSize: 10
                fontWeight: Font.Medium
                letterSpacing: 1.3
            }
        }

        // ==================== 4. RIGHT-MID: MEDIA PLAYER + VISUALIZER ====================
        AnchorNode {
            x: hudWin.nx(hud.cfgMedia.anchor[0]) - width / 2
            y: hudWin.ny(hud.cfgMedia.anchor[1]) - height / 2
            nodeColor: hud.accentFor(hud.cfgMedia.tone)
            shadowColor: hud.shadowFor(hud.cfgMedia.tone)
            radius: 3.8
            ring: true
        }

        Item {
            id: npBlock
            x: hudWin.nx(hud.cfgMedia.x)
            y: hudWin.ny(hud.cfgMedia.y)
            width: hudWin.nx(hud.cfgMedia.w || 314)
            height: 160

            HoverHandler { id: npHover }

            // Dynamic 1-click inline source switcher: AUTO | YouTube | Spotify | ... (only detected players!)
            Row {
                anchors.right: parent.right
                y: 0
                spacing: 8

                Repeater {
                    model: hud.sourceTabs
                    delegate: Row {
                        spacing: 8
                        readonly property bool active: rootRef.mediaSource === modelData.id

                        Text {
                            visible: index > 0
                            text: "|"
                            color: hud.cfgMedia.tone === "light" ? Qt.rgba(0.07, 0.08, 0.13, 0.32) : Qt.rgba(1, 0.98, 0.95, 0.34)
                            font.family: hud.fHud
                            font.pixelSize: 9
                            anchors.verticalCenter: parent.verticalCenter
                        }

                        Item {
                            implicitWidth: tabLbl.implicitWidth
                            implicitHeight: 16
                            anchors.verticalCenter: parent.verticalCenter

                            HudText {
                                id: tabLbl
                                text: modelData.label
                                color: parent.parent.active ? hud.accentFor(hud.cfgMedia.tone) : (tabMa.containsMouse ? hud.inkFor(hud.cfgMedia.tone) : hud.subInkFor(hud.cfgMedia.tone))
                                shadowColor: hud.shadowFor(hud.cfgMedia.tone)
                                fontSize: 9.5
                                fontWeight: parent.parent.active ? Font.Bold : Font.Medium
                                letterSpacing: 1.4
                            }
                            Rectangle {
                                visible: parent.parent.active
                                anchors.bottom: parent.bottom
                                width: parent.width
                                height: 1.5
                                color: hud.accentFor(hud.cfgMedia.tone)
                            }
                            MouseArea {
                                id: tabMa
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: hud.selectMediaSource(modelData.id)
                            }
                        }
                    }
                }
            }

            // Song Title — running text marquee ONLY when overflowing!
            MarqueeHudText {
                anchors.right: parent.right
                y: 26
                width: parent.width
                text: rootRef.hasMedia ? hud.media.title : "NO TRACK · IDLE"
                color: hud.inkFor(hud.cfgMedia.tone)
                shadowColor: hud.shadowFor(hud.cfgMedia.tone)
                fontSize: 17
                fontWeight: Font.Bold
            }

            // Artist + Time + Hover Controls
            Row {
                anchors.right: parent.right
                y: 55
                spacing: 10

                Row {
                    visible: npHover.hovered
                    spacing: 9
                    anchors.verticalCenter: parent.verticalCenter
                    Repeater {
                        model: [
                            { ico: "󰒮", act: "previous" },
                            { ico: rootRef.isPlaying ? "󰏤" : "󰐊", act: "play-pause" },
                            { ico: "󰒭", act: "next" }
                        ]
                        delegate: Item {
                            width: 18; height: 18
                            HudText {
                                anchors.centerIn: parent
                                text: modelData.ico
                                color: ctlMa.containsMouse ? hud.accentFor(hud.cfgMedia.tone) : hud.inkFor(hud.cfgMedia.tone)
                                shadowColor: hud.shadowFor(hud.cfgMedia.tone)
                                fontSize: 13
                            }
                            MouseArea {
                                id: ctlMa
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: rootRef.playerAction(modelData.act)
                            }
                        }
                    }
                }

                HudText {
                    anchors.verticalCenter: parent.verticalCenter
                    maxWidth: parent.parent.width - 74
                    elideMode: Text.ElideRight
                    hAlign: Text.AlignRight
                    text: {
                        if (!rootRef.hasMedia) return "IDLE"
                        const plbl = hud.media.label
                        const art = hud.media.artist
                        const pos = rootRef.fmtTime(hud.media.position)
                        const len = rootRef.fmtTime(hud.media.length)
                        const head = art ? art : plbl
                        return (head ? head + " · " : "") + pos + " / " + len
                    }
                    color: hud.subInkFor(hud.cfgMedia.tone)
                    shadowColor: hud.shadowFor(hud.cfgMedia.tone)
                    fontSize: 11
                }
            }

            // Thin progress overlay sitting right ON the horizontal leader line
            Item {
                id: progTrack
                anchors.right: parent.right
                y: hudWin.ny(hud.cfgMedia.elbow[1]) - npBlock.y - height / 2
                width: parent.width
                height: 16

                readonly property real len: hud.media.length
                readonly property real pos: hud.media.position
                readonly property real frac: rootRef.hasMedia && len > 0 ? Math.max(0, Math.min(1, pos / len)) : 0

                Rectangle {
                    visible: rootRef.hasMedia
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width * parent.frac
                    height: 2.6
                    color: hud.accentFor(hud.cfgMedia.tone)
                }
                AnchorNode {
                    visible: rootRef.hasMedia
                    x: Math.max(0, Math.min(parent.width, parent.width * parent.frac)) - width / 2
                    anchors.verticalCenter: parent.verticalCenter
                    nodeColor: hud.inkFor(hud.cfgMedia.tone)
                    shadowColor: hud.shadowFor(hud.cfgMedia.tone)
                    radius: 3.4
                    ring: true
                }
            }

            // Floating 24-bar vector cava waveform right beneath the leader line
            Row {
                anchors.right: parent.right
                y: (hudWin.ny(hud.cfgMedia.elbow[1]) - npBlock.y) + 12
                width: parent.width
                height: 36
                spacing: (width - 24 * 2.8) / 23

                Repeater {
                    model: rootRef.cavaBars
                    delegate: Item {
                        width: 2.8
                        height: 36
                        Rectangle {
                            anchors.top: parent.top
                            width: parent.width
                            height: Math.max(3, 34 * (Math.min(100, modelData) / 100.0))
                            radius: 1.4
                            color: (index < 6 && rootRef.isPlaying)
                                ? hud.accentFor(hud.cfgMedia.tone)
                                : (hud.cfgMedia.tone === "light"
                                    ? Qt.rgba(0.07, 0.08, 0.13, rootRef.isPlaying ? 0.72 : 0.36)
                                    : Qt.rgba(1, 0.98, 0.95, rootRef.isPlaying ? 0.80 : 0.42))
                            Behavior on height {
                                enabled: rootRef.isPlaying && !rootRef.desktopOccluded
                                NumberAnimation { duration: 75; easing.type: Easing.OutQuad }
                            }
                        }
                    }
                }
            }
        }
    }
}
