// Ronan Shell — Frameless Callout / Vector HUD Desktop Widgets
// Pure vector leader lines, anchor nodes, crisp editorial typography,
// zero box cards, zero clutter. Adapts dynamically to the active theme palette.

import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Wayland

Scope {
    id: hud

    required property var rootRef

    readonly property string fHud: "JetBrains Mono"
    readonly property color cInk: "#fff7f0"
    readonly property color cSubInk: Qt.rgba(0.97, 0.93, 0.89, 0.88)
    readonly property color cDimInk: Qt.rgba(0.95, 0.91, 0.88, 0.68)
    readonly property color cShadow: Qt.rgba(0.06, 0.06, 0.12, 0.78)
    readonly property color cLine: Qt.rgba(1.0, 0.97, 0.94, 0.56)
    readonly property color cLineSoft: Qt.rgba(1.0, 0.97, 0.94, 0.34)
    readonly property color cAccent: rootRef.cAccent
    readonly property color cSecond: rootRef.cBronze
    readonly property color cCyan: rootRef.palColor("aqua", "#68c4d9")

    // Subtle shadowed text helper (zero QtGraphicalEffects dependency, razor sharp over clouds)
    component HudText: Item {
        property string text: ""
        property color color: hud.cInk
        property string fontFamily: hud.fHud
        property real fontSize: 12
        property int fontWeight: Font.Normal
        property real letterSpacing: 0
        property int elideMode: Text.ElideNone
        property int maxWidth: 0
        property int hAlign: Text.AlignLeft

        implicitWidth: mainTxt.implicitWidth
        implicitHeight: mainTxt.implicitHeight

        Text {
            x: 1
            y: 1.5
            width: parent.maxWidth > 0 ? parent.maxWidth : implicitWidth
            text: parent.text
            color: hud.cShadow
            font.family: parent.fontFamily
            font.pixelSize: Math.round(parent.fontSize)
            font.weight: parent.fontWeight
            font.letterSpacing: parent.letterSpacing
            elide: parent.elideMode
            horizontalAlignment: parent.hAlign
            opacity: 0.9
        }
        Text {
            id: mainTxt
            width: parent.maxWidth > 0 ? parent.maxWidth : implicitWidth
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

    // Small glowing anchor dot node
    component AnchorNode: Item {
        property color nodeColor: hud.cAccent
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
            border.width: 1.2
            border.color: rootRef.withAlpha(parent.nodeColor, 0.55)
        }
        Rectangle {
            anchors.centerIn: parent
            anchors.horizontalCenterOffset: 0.8
            anchors.verticalCenterOffset: 1.2
            width: parent.radius * 2
            height: width
            radius: width / 2
            color: hud.cShadow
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
        property int count: 10
        property int segW: 6
        property int segH: 3
        spacing: 3

        Repeater {
            model: parent.count
            delegate: Rectangle {
                width: parent.segW
                height: parent.segH
                radius: 1
                readonly property bool lit: (index + 1) <= Math.round(Math.max(0, Math.min(100, parent.percent)) / (100 / parent.count))
                color: lit ? parent.activeColor : Qt.rgba(1, 0.97, 0.94, 0.28)
            }
        }
    }

    function pad2(n) {
        const v = Math.round(Number(n) || 0)
        return (v < 10 ? "0" : "") + v
    }

    function topProcsInline() {
        const list = (rootRef.stats && Array.isArray(rootRef.stats.procs)) ? rootRef.stats.procs : []
        if (list.length === 0) return "idle"
        const parts = []
        for (let i = 0; i < Math.min(3, list.length); i++) {
            const p = list[i]
            if (!p || !p.name) continue
            let nm = String(p.name)
            if (nm.length > 13) nm = nm.slice(0, 12) + "…"
            parts.push(nm + " " + Number(p.cpu || 0).toFixed(1) + "%")
        }
        return parts.join("  ·  ")
    }

    function cycleMediaSource() {
        const order = ["auto", "youtube", "spotify"]
        const idx = order.indexOf(rootRef.mediaSource)
        rootRef.mediaSource = order[(idx + 1) % order.length]
        rootRef.restartTelemetry()
    }

    // ==================== LEFT VECTOR HUD ====================
    PanelWindow {
        id: leftHudWin
        WlrLayershell.layer: WlrLayer.Bottom
        WlrLayershell.namespace: "ronan-qs-hud-left"
        exclusionMode: ExclusionMode.Ignore
        aboveWindows: false
        focusable: false
        color: "transparent"
        implicitWidth: 420

        anchors {
            left: true
            top: true
            bottom: true
        }
        margins {
            top: 34
            bottom: 66
            left: 28
        }

        // Vector leader lines (drawn cleanly on Canvas with subtle dark shadow)
        Canvas {
            id: leftLines
            anchors.fill: parent
            onPaint: {
                const ctx = getContext("2d")
                ctx.reset()
                const strokePoly = (pts, col, w) => {
                    // shadow pass
                    ctx.lineWidth = w
                    ctx.lineCap = "round"
                    ctx.lineJoin = "round"
                    ctx.strokeStyle = "rgba(14, 15, 28, 0.52)"
                    ctx.beginPath()
                    for (let i = 0; i < pts.length; i++) {
                        if (i === 0) ctx.moveTo(pts[i][0] + 1, pts[i][1] + 1.5)
                        else ctx.lineTo(pts[i][0] + 1, pts[i][1] + 1.5)
                    }
                    ctx.stroke()
                    // main pass
                    ctx.strokeStyle = col
                    ctx.beginPath()
                    for (let i = 0; i < pts.length; i++) {
                        if (i === 0) ctx.moveTo(pts[i][0], pts[i][1])
                        else ctx.lineTo(pts[i][0], pts[i][1])
                    }
                    ctx.stroke()
                }
                const ac = hud.cAccent
                const accCss = `rgba(${Math.round(ac.r*255)}, ${Math.round(ac.g*255)}, ${Math.round(ac.b*255)}, 0.95)`

                // Date vertical stem + diagonal elbow to WM/uptime
                strokePoly([[18, 42], [18, 136]], accCss, 2.0)
                strokePoly([[18, 136], [190, 136], [218, 162]], "rgba(255,247,240,0.40)", 1.1)

                // CPU elbow callout
                strokePoly([[18, 206], [126, 206], [148, 228]], "rgba(255,247,240,0.58)", 1.2)

                // RAM staggered elbow callout (shifted right & down)
                strokePoly([[168, 294], [274, 294], [302, 266]], "rgba(255,247,240,0.58)", 1.2)

                // TEMP lower subtle branch
                strokePoly([[34, 376], [134, 376]], "rgba(255,247,240,0.38)", 1.1)

                // Calendar strip top rule
                const calTop = height - 86
                strokePoly([[14, calTop], [338, calTop]], "rgba(255,247,240,0.36)", 1.0)
            }
            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()
            Connections {
                target: hud
                function onCAccentChanged() { leftLines.requestPaint() }
            }
        }

        // Subtle feathered corner legibility backing (NOT a box — invisible radial tint!)
        Canvas {
            anchors.left: parent.left
            anchors.top: parent.top
            width: 380
            height: 440
            z: -1
            onPaint: {
                const ctx = getContext("2d")
                ctx.reset()
                const g = ctx.createRadialGradient(140, 180, 30, 140, 180, 250)
                g.addColorStop(0, "rgba(18, 19, 34, 0.24)")
                g.addColorStop(0.6, "rgba(18, 19, 34, 0.10)")
                g.addColorStop(1, "rgba(18, 19, 34, 0.0)")
                ctx.fillStyle = g
                ctx.fillRect(0, 0, width, height)
            }
        }

        // --- Date Anchor ---
        AnchorNode { x: 18 - width/2; y: 42 - height/2; nodeColor: hud.cAccent; radius: 3; ring: false }

        HudText {
            x: 34; y: 30
            text: Qt.formatDateTime(rootRef.nowDate, "dd")
            fontSize: 82
            fontWeight: Font.ExtraLight
            color: hud.cInk
        }

        Column {
            x: 158; y: 46
            spacing: 3
            HudText {
                text: Qt.formatDateTime(rootRef.nowDate, "MMM yyyy").toUpperCase()
                color: hud.cAccent
                fontSize: 11
                fontWeight: Font.DemiBold
                letterSpacing: 2.2
            }
            HudText {
                text: Qt.formatDateTime(rootRef.nowDate, "dddd").toUpperCase()
                color: hud.cInk
                fontSize: 20
                fontWeight: Font.Light
                letterSpacing: 2.2
            }
            HudText {
                readonly property string wTemp: (rootRef.stats.weather && rootRef.stats.weather.temp_c !== "") ? (rootRef.stats.weather.temp_c + "°C") : "--°C"
                readonly property string wLoc: (rootRef.stats.weather && rootRef.stats.weather.location) ? String(rootRef.stats.weather.location).split(",")[0].toUpperCase() : "LOCAL"
                text: wTemp + "  ·  " + wLoc
                color: hud.cSubInk
                fontSize: 10
                fontWeight: Font.Medium
                letterSpacing: 1.5
            }
        }

        AnchorNode { x: 218 - width/2; y: 162 - height/2; nodeColor: hud.cSecond; radius: 2.8; ring: true }
        HudText {
            x: 232; y: 155
            text: (rootRef.stats.wm || "NIRI").toUpperCase() + "  ·  " + String(rootRef.stats.uptime || "UP 0M").toUpperCase()
            color: hud.cSubInk
            fontSize: 9.5
            fontWeight: Font.Medium
            letterSpacing: 1.5
        }

        // --- Node A: CPU ---
        AnchorNode { x: 18 - width/2; y: 206 - height/2; nodeColor: hud.cAccent; radius: 3.5; ring: true }
        HudText {
            x: 34; y: 190
            text: "CPU"
            color: hud.cAccent
            fontSize: 10
            fontWeight: Font.Bold
            letterSpacing: 2.0
        }
        HudText {
            x: 32; y: 212
            text: hud.pad2(rootRef.stats.cpu) + "%"
            color: hud.cInk
            fontSize: 38
            fontWeight: Font.Light
        }
        TickBar {
            x: 35; y: 264
            percent: rootRef.stats.cpu || 0
            activeColor: hud.cAccent
        }

        // --- Node B: RAM (staggered) ---
        AnchorNode { x: 168 - width/2; y: 294 - height/2; nodeColor: hud.cSecond; radius: 3.5; ring: true }
        HudText {
            x: 184; y: 278
            text: "RAM  ·  " + Number(rootRef.stats.ram_used || 0).toFixed(1) + "G"
            color: hud.cSecond
            fontSize: 10
            fontWeight: Font.Bold
            letterSpacing: 1.8
        }
        HudText {
            x: 182; y: 300
            text: hud.pad2(rootRef.stats.ram) + "%"
            color: hud.cInk
            fontSize: 38
            fontWeight: Font.Light
        }
        TickBar {
            x: 185; y: 352
            percent: rootRef.stats.ram || 0
            activeColor: hud.cSecond
        }

        // --- Node C: TEMP & BAT ---
        AnchorNode { x: 34 - width/2; y: 376 - height/2; nodeColor: hud.cCyan; radius: 2.8; ring: false }
        HudText {
            x: 48; y: 360
            text: "TEMP"
            color: hud.cCyan
            fontSize: 9.5
            fontWeight: Font.Bold
            letterSpacing: 2.0
        }
        Row {
            x: 48; y: 382
            spacing: 10
            HudText {
                text: Math.round(rootRef.stats.temp || 0) + "°"
                color: hud.cInk
                fontSize: 22
                fontWeight: Font.Medium
            }
            HudText {
                anchors.verticalCenter: parent.verticalCenter
                text: "BAT " + Math.round(rootRef.stats.bat || 0) + "%"
                color: hud.cSubInk
                fontSize: 10
                fontWeight: Font.Medium
                letterSpacing: 1.4
            }
        }

        // --- Left Bottom: Single-Line Calendar Strip (7 days centered on today) ---
        Item {
            anchors.left: parent.left
            anchors.bottom: parent.bottom
            anchors.leftMargin: 12
            anchors.bottomMargin: 28
            width: 332
            height: 74

            // subtle misty radial scrim behind calendar text
            Canvas {
                x: -24; y: -12
                width: 380; height: 96
                z: -1
                onPaint: {
                    const ctx = getContext("2d")
                    ctx.reset()
                    const g = ctx.createRadialGradient(185, 48, 20, 185, 48, 190)
                    g.addColorStop(0, "rgba(18, 19, 34, 0.28)")
                    g.addColorStop(1, "rgba(18, 19, 34, 0.0)")
                    ctx.fillStyle = g
                    ctx.fillRect(0, 0, width, height)
                }
            }

            HudText {
                x: 2; y: 0
                text: "CALENDAR  ·  " + Qt.formatDateTime(rootRef.nowDate, "MMM").toUpperCase()
                color: hud.cSubInk
                fontSize: 9.5
                fontWeight: Font.Medium
                letterSpacing: 2.0
            }

            Row {
                x: 0; y: 26
                spacing: 0
                Repeater {
                    model: 7
                    delegate: Item {
                        width: 47
                        height: 46
                        readonly property int offset: index - 3
                        readonly property var dt: new Date(rootRef.nowDate.getFullYear(), rootRef.nowDate.getMonth(), rootRef.nowDate.getDate() + offset)
                        readonly property bool isToday: offset === 0

                        HudText {
                            anchors.horizontalCenter: parent.horizontalCenter
                            y: 0
                            text: Qt.formatDateTime(parent.dt, "ddd").slice(0, 2).toUpperCase()
                            color: parent.isToday ? hud.cAccent : hud.cDimInk
                            fontSize: 9.5
                            fontWeight: Font.DemiBold
                            letterSpacing: 1.0
                        }

                        Item {
                            anchors.horizontalCenter: parent.horizontalCenter
                            y: 16
                            width: 30
                            height: 30

                            Rectangle {
                                visible: parent.parent.isToday
                                anchors.centerIn: parent
                                width: 32; height: 32; radius: 16
                                color: "transparent"
                                border.width: 1.2
                                border.color: rootRef.withAlpha(hud.cAccent, 0.55)
                            }
                            Rectangle {
                                visible: parent.parent.isToday
                                anchors.centerIn: parent
                                width: 25; height: 25; radius: 12.5
                                color: hud.cAccent
                            }
                            HudText {
                                anchors.centerIn: parent
                                visible: !parent.parent.isToday
                                text: Qt.formatDateTime(parent.parent.dt, "d")
                                color: hud.cInk
                                fontSize: 13
                                fontWeight: Font.Normal
                            }
                            Text {
                                anchors.centerIn: parent
                                visible: parent.parent.isToday
                                text: Qt.formatDateTime(parent.parent.dt, "d")
                                color: "#141524"
                                font.family: hud.fHud
                                font.pixelSize: 13
                                font.weight: Font.Bold
                            }
                        }
                    }
                }
            }
        }
    }

    // ==================== RIGHT VECTOR HUD ====================
    PanelWindow {
        id: rightHudWin
        WlrLayershell.layer: WlrLayer.Bottom
        WlrLayershell.namespace: "ronan-qs-hud-right"
        exclusionMode: ExclusionMode.Ignore
        aboveWindows: false
        focusable: false
        color: "transparent"
        implicitWidth: 460

        anchors {
            right: true
            top: true
            bottom: true
        }
        margins {
            top: 34
            bottom: 66
            right: 28
        }

        // Vector leader lines on Canvas
        Canvas {
            id: rightLines
            anchors.fill: parent
            onPaint: {
                const ctx = getContext("2d")
                ctx.reset()
                const strokePoly = (pts, col, w) => {
                    ctx.lineWidth = w
                    ctx.lineCap = "round"
                    ctx.lineJoin = "round"
                    ctx.strokeStyle = "rgba(14, 15, 28, 0.52)"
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
                const ac = hud.cAccent
                const accCss = `rgba(${Math.round(ac.r*255)}, ${Math.round(ac.g*255)}, ${Math.round(ac.b*255)}, 0.95)`

                const rx = width - 16
                // Top-right ACTIVE PROCESSES rule
                strokePoly([[rx - 336, 58], [rx, 58]], "rgba(255,247,240,0.40)", 1.1)

                // Telemetry elbow branch below
                strokePoly([[rx, 114], [rx - 220, 114], [rx - 246, 138]], "rgba(255,247,240,0.34)", 1.1)

                // Now Playing right vertical accent stem
                const npTop = height - 270
                strokePoly([[rx, npTop], [rx, npTop + 76]], accCss, 2.0)

                // Holiday countdown rule at bottom-right
                const holY = height - 38
                if (rootRef.stats.holiday && rootRef.stats.holiday.name) {
                    strokePoly([[rx - 196, holY], [rx, holY]], "rgba(255,247,240,0.34)", 1.0)
                }
            }
            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()
            Connections {
                target: hud
                function onCAccentChanged() { rightLines.requestPaint() }
            }
            Connections {
                target: rootRef
                function onStatsChanged() { rightLines.requestPaint() }
            }
        }

        // Subtle feathered corner legibility backing (top-right & lower-right)
        Canvas {
            anchors.right: parent.right
            anchors.top: parent.top
            width: 420; height: 220
            z: -1
            onPaint: {
                const ctx = getContext("2d")
                ctx.reset()
                const g = ctx.createRadialGradient(290, 88, 20, 290, 88, 220)
                g.addColorStop(0, "rgba(18, 19, 34, 0.28)")
                g.addColorStop(1, "rgba(18, 19, 34, 0.0)")
                ctx.fillStyle = g
                ctx.fillRect(0, 0, width, height)
            }
        }
        Canvas {
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            width: 440; height: 320
            z: -1
            onPaint: {
                const ctx = getContext("2d")
                ctx.reset()
                const g = ctx.createRadialGradient(290, 150, 20, 290, 150, 230)
                g.addColorStop(0, "rgba(18, 19, 34, 0.24)")
                g.addColorStop(1, "rgba(18, 19, 34, 0.0)")
                ctx.fillStyle = g
                ctx.fillRect(0, 0, width, height)
            }
        }

        // --- Top-Right: Inline Active Processes Callout ---
        AnchorNode { x: (rightHudWin.width - 16 - 336) - width/2; y: 58 - height/2; nodeColor: hud.cAccent; radius: 3.2; ring: true }
        HudText {
            x: rightHudWin.width - 16 - 336
            y: 38
            text: "ACTIVE PROCESSES"
            color: hud.cAccent
            fontSize: 9.5
            fontWeight: Font.Bold
            letterSpacing: 2.0
        }
        HudText {
            anchors.right: parent.right
            anchors.rightMargin: 16
            y: 38
            text: "CPU"
            color: hud.cDimInk
            fontSize: 9.5
            fontWeight: Font.Medium
            letterSpacing: 1.6
        }
        HudText {
            anchors.right: parent.right
            anchors.rightMargin: 16
            y: 70
            text: hud.topProcsInline()
            color: hud.cInk
            fontSize: 12
            fontWeight: Font.Medium
            elideMode: Text.ElideLeft
            maxWidth: 400
            hAlign: Text.AlignRight
        }

        // --- Staggered Telemetry Branch: DISK · ZRAM · SWAP ---
        AnchorNode { x: (rightHudWin.width - 16 - 246) - width/2; y: 138 - height/2; nodeColor: hud.cCyan; radius: 2.8; ring: true }
        HudText {
            anchors.right: parent.right
            anchors.rightMargin: 16
            y: 131
            text: {
                let parts = ["DISK " + Math.round(rootRef.stats.disk_pct || 0) + "%"]
                if (rootRef.stats.has_zram) parts.push("ZRAM " + Math.round(rootRef.stats.zram_pct || 0) + "%")
                if (rootRef.stats.has_swap) parts.push("SWAP " + Math.round(rootRef.stats.swap_pct || 0) + "%")
                return parts.join("  ·  ")
            }
            color: hud.cSubInk
            fontSize: 9.5
            fontWeight: Font.Medium
            letterSpacing: 1.4
        }

        // --- Lower-Right: Floating Now Playing + Thin Progress Node + Floating Vector Cava ---
        Item {
            id: npBlock
            anchors.right: parent.right
            anchors.rightMargin: 32
            y: rightHudWin.height - 270
            width: 390
            height: 158

            HoverHandler { id: npHover }

            // Source label (click cycles auto -> youtube -> spotify)
            Item {
                anchors.right: parent.right
                y: 2
                implicitWidth: srcHudTxt.implicitWidth
                implicitHeight: 16
                HudText {
                    id: srcHudTxt
                    text: {
                        const mode = rootRef.mediaSource.toUpperCase()
                        if (rootRef.hasMedia) {
                            const p = (rootRef.stats.media && rootRef.stats.media.player) ? String(rootRef.stats.media.player).toUpperCase() : mode
                            return (rootRef.isPlaying ? "NOW PLAYING  ·  " : "PAUSED  ·  ") + p
                        }
                        return "MEDIA  ·  " + mode
                    }
                    color: hud.cAccent
                    fontSize: 9.5
                    fontWeight: Font.Bold
                    letterSpacing: 1.8
                }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: hud.cycleMediaSource()
                }
            }

            // Song title
            HudText {
                anchors.right: parent.right
                y: 24
                maxWidth: 380
                elideMode: Text.ElideRight
                hAlign: Text.AlignRight
                text: rootRef.hasMedia ? rootRef.stats.media.title : "Nothing playing"
                color: hud.cInk
                fontSize: 18
                fontWeight: Font.Bold
            }

            // Artist + Time OR Hover Controls
            Row {
                anchors.right: parent.right
                y: 52
                spacing: 12

                // Minimal hover-only media controls
                Row {
                    visible: npHover.hovered
                    spacing: 10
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
                                color: ctlMa.containsMouse ? hud.cAccent : hud.cInk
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
                    maxWidth: 300
                    elideMode: Text.ElideRight
                    hAlign: Text.AlignRight
                    text: {
                        const art = (rootRef.stats.media && rootRef.stats.media.artist) ? rootRef.stats.media.artist : "Idle"
                        const pos = rootRef.fmtTime(rootRef.smoothMediaPos || (rootRef.stats.media ? rootRef.stats.media.pos : 0))
                        const len = rootRef.fmtTime(rootRef.stats.media ? rootRef.stats.media.len : 0)
                        return rootRef.hasMedia ? (art + "  ·  " + pos + " / " + len) : "Click media header to switch source"
                    }
                    color: hud.cSubInk
                    fontSize: 11.5
                }
            }

            // Ultra-thin progress line with glowing node dot
            Item {
                anchors.right: parent.right
                y: 92
                width: 300
                height: 16

                readonly property real len: (rootRef.stats.media && rootRef.stats.media.len > 0) ? rootRef.stats.media.len : 1
                readonly property real pos: rootRef.smoothMediaPos || ((rootRef.stats.media && rootRef.stats.media.pos) ? rootRef.stats.media.pos : 0)
                readonly property real frac: rootRef.hasMedia ? Math.max(0, Math.min(1, pos / len)) : 0

                Rectangle {
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width
                    height: 1.4
                    color: Qt.rgba(1, 0.97, 0.94, 0.34)
                }
                Rectangle {
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width * parent.frac
                    height: 2.2
                    color: hud.cAccent
                }
                AnchorNode {
                    x: Math.max(0, Math.min(parent.width, parent.width * parent.frac)) - width / 2
                    anchors.verticalCenter: parent.verticalCenter
                    nodeColor: hud.cInk
                    radius: 3.2
                    ring: true
                }
            }

            // Floating delicate vector waveform driven live by rootRef.cavaBars
            Row {
                anchors.right: parent.right
                y: 114
                width: 300
                height: 30
                spacing: (width - 24 * 2.4) / 23

                Repeater {
                    model: rootRef.cavaBars
                    delegate: Item {
                        width: 2.4
                        height: 30
                        Rectangle {
                            anchors.top: parent.top
                            width: parent.width
                            height: Math.max(3, 28 * (Math.min(100, modelData) / 100.0))
                            radius: 1.2
                            color: (index < 6 && rootRef.isPlaying) ? hud.cAccent : Qt.rgba(1, 0.97, 0.94, rootRef.isPlaying ? 0.72 : 0.32)
                            Behavior on height { NumberAnimation { duration: 75; easing.type: Easing.OutQuad } }
                        }
                    }
                }
            }
        }

        // Right Now Playing anchor dot
        AnchorNode {
            x: (rightHudWin.width - 16) - width / 2
            y: (rightHudWin.height - 270) - height / 2
            nodeColor: hud.cAccent
            radius: 3
            ring: false
        }

        // --- Bottom-Right: Subtle Holiday Countdown Tag ---
        AnchorNode {
            visible: (rootRef.stats.holiday && rootRef.stats.holiday.name && rootRef.stats.holiday.name.length > 0)
            x: (rightHudWin.width - 16 - 196) - width / 2
            y: (rightHudWin.height - 38) - height / 2
            nodeColor: hud.cSecond
            radius: 2.6
            ring: false
        }
        HudText {
            visible: (rootRef.stats.holiday && rootRef.stats.holiday.name && rootRef.stats.holiday.name.length > 0)
            anchors.right: parent.right
            anchors.rightMargin: 16
            y: rightHudWin.height - 56
            text: (rootRef.stats.holiday ? String(rootRef.stats.holiday.name).toUpperCase() : "") + "  ·  " + (rootRef.stats.holiday ? String(rootRef.stats.holiday.days).toUpperCase() : "")
            color: hud.cSubInk
            fontSize: 9.5
            fontWeight: Font.Medium
            letterSpacing: 1.6
        }
    }
}
