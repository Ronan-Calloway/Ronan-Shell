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

    // Crisp shadowed text directly on transparent wallpaper (zero background box/scrim)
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

        implicitWidth: maxWidth > 0 ? maxWidth : mainTxt.contentWidth
        implicitHeight: mainTxt.contentHeight

        Text {
            x: 1
            y: 1.5
            width: parent.maxWidth > 0 ? parent.maxWidth : contentWidth
            text: parent.text
            color: hud.cShadow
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
                color: lit ? parent.activeColor : Qt.rgba(1, 0.98, 0.95, 0.34)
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
        rootRef.mediaSource = src
        rootRef.restartTelemetry()
    }

    // Build dynamic 1-click player source list: AUTO + every detected MPRIS player
    readonly property var sourceTabs: {
        const list = [{ id: "auto", label: "AUTO" }]
        const detected = (rootRef.stats && Array.isArray(rootRef.stats.players)) ? rootRef.stats.players : []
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
        property string fontFamily: hud.fHud
        property real fontSize: 17
        property int fontWeight: Font.Bold
        property real gap: 48
        property real speedPxPerSec: 36

        clip: true
        implicitHeight: m1.contentHeight + 3

        readonly property real textW: m1.contentWidth
        readonly property bool overflow: textW > (width + 1)

        property real offsetX: 0
        Component.onCompleted: {
            if (overflow) mqAnim.restart()
        }
        onTextChanged: {
            offsetX = 0
            if (overflow) mqAnim.restart()
            else mqAnim.stop()
        }
        onOverflowChanged: {
            offsetX = 0
            if (overflow) mqAnim.restart()
            else mqAnim.stop()
        }

        SequentialAnimation {
            id: mqAnim
            running: mq.overflow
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
                color: hud.cShadow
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
                color: hud.cShadow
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
                const strokePoly = (pts, col, w) => {
                    ctx.lineWidth = w
                    ctx.lineCap = "round"
                    ctx.lineJoin = "round"
                    // tight line shadow only (zero black wash/scrim!)
                    ctx.strokeStyle = "rgba(12, 13, 26, 0.62)"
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
                const ac = hud.cAccent
                const accCss = `rgba(${Math.round(ac.r*255)}, ${Math.round(ac.g*255)}, ${Math.round(ac.b*255)}, 0.96)`
                const wht = "rgba(255, 250, 245, 0.78)"
                const soft = "rgba(255, 250, 245, 0.56)"

                // 1. DATE callout anchored to character's left ear/hair edge (614, 224)
                strokePoly([[X(614), Y(224)], [X(536), Y(168)], [X(232), Y(168)]], accCss, 1.6)

                // 2. CPU / TEMP callout anchored to left scarf/shoulder edge (566, 418)
                strokePoly([[X(566), Y(418)], [X(496), Y(368)], [X(258), Y(368)]], wht, 1.4)

                // 3. RAM / DISK / ZRAM callout anchored to left sleeve fluff (478, 608)
                strokePoly([[X(478), Y(608)], [X(420), Y(650)], [X(156), Y(650)]], soft, 1.4)

                // 4. MEDIA PLAYER + CAVA callout anchored to right claw/wrench edge (1096, 424)
                strokePoly([[X(1096), Y(424)], [X(1162), Y(478)], [X(1476), Y(478)]], accCss, 1.6)
            }
            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()
            Connections {
                target: hud
                function onCAccentChanged() { vectorLines.requestPaint() }
            }
        }

        // ==================== 1. LEFT-UPPER: DATE / DAY / WEATHER ====================
        // Anchor dot right at left ear/hair silhouette
        AnchorNode {
            x: hudWin.nx(614) - width / 2
            y: hudWin.ny(224) - height / 2
            nodeColor: hud.cAccent
            radius: 3.8
            ring: true
        }
        Item {
            x: hudWin.nx(236)
            y: hudWin.ny(78)
            width: 292
            height: 86

            HudText {
                x: 0; y: 0
                text: Qt.formatDateTime(rootRef.nowDate, "dd")
                fontSize: 74
                fontWeight: Font.ExtraLight
                color: hud.cInk
            }
            Column {
                x: 112; y: 12
                spacing: 3
                HudText {
                    text: Qt.formatDateTime(rootRef.nowDate, "MMM yyyy").toUpperCase()
                    color: hud.cAccent
                    fontSize: 11
                    fontWeight: Font.Bold
                    letterSpacing: 2.2
                }
                HudText {
                    text: Qt.formatDateTime(rootRef.nowDate, "dddd").toUpperCase()
                    color: hud.cInk
                    fontSize: 19
                    fontWeight: Font.Light
                    letterSpacing: 2.0
                }
                HudText {
                    readonly property string wTemp: (rootRef.stats.weather && rootRef.stats.weather.temp_c !== "") ? (rootRef.stats.weather.temp_c + "°C") : "--°C"
                    readonly property string wLoc: (rootRef.stats.weather && rootRef.stats.weather.location) ? String(rootRef.stats.weather.location).split(",")[0].toUpperCase() : "LOCAL"
                    text: wTemp + " · " + wLoc
                    color: hud.cSubInk
                    fontSize: 10
                    fontWeight: Font.Medium
                    letterSpacing: 1.5
                }
            }
        }

        // ==================== 2. LEFT-MID: CPU & TEMP ====================
        // Anchor dot right at left scarf/shoulder edge
        AnchorNode {
            x: hudWin.nx(566) - width / 2
            y: hudWin.ny(418) - height / 2
            nodeColor: hud.cInk
            radius: 3.4
            ring: true
        }
        Item {
            x: hudWin.nx(262)
            y: hudWin.ny(296)
            width: 230
            height: 70

            Row {
                spacing: 14
                Column {
                    spacing: 2
                    HudText {
                        text: "CPU"
                        color: hud.cAccent
                        fontSize: 10
                        fontWeight: Font.Bold
                        letterSpacing: 2.0
                    }
                    HudText {
                        text: hud.pad2(rootRef.stats.cpu) + "%"
                        color: hud.cInk
                        fontSize: 34
                        fontWeight: Font.Light
                    }
                    TickBar {
                        percent: rootRef.stats.cpu || 0
                        activeColor: hud.cAccent
                    }
                }
                Column {
                    y: 16
                    spacing: 4
                    HudText {
                        text: "TEMP  " + Math.round(rootRef.stats.temp || 0) + "°C"
                        color: hud.cCyan
                        fontSize: 11
                        fontWeight: Font.DemiBold
                        letterSpacing: 1.4
                    }
                    HudText {
                        text: "BAT   " + Math.round(rootRef.stats.bat || 0) + "%"
                        color: hud.cSubInk
                        fontSize: 10.5
                        fontWeight: Font.Medium
                        letterSpacing: 1.4
                    }
                }
            }
        }

        // ==================== 3. LEFT-LOWER: RAM · DISK · ZRAM · SWAP ====================
        // Anchor dot right at left fluffy sleeve edge
        AnchorNode {
            x: hudWin.nx(478) - width / 2
            y: hudWin.ny(608) - height / 2
            nodeColor: hud.cSecond
            radius: 3.4
            ring: true
        }
        Item {
            x: hudWin.nx(160)
            y: hudWin.ny(580)
            width: 270
            height: 118

            Column {
                spacing: 3
                HudText {
                    text: "RAM  ·  " + Number(rootRef.stats.ram_used || 0).toFixed(1) + " / " + Number(rootRef.stats.ram_total || 0).toFixed(0) + "G"
                    color: hud.cSecond
                    fontSize: 10
                    fontWeight: Font.Bold
                    letterSpacing: 1.7
                }
                HudText {
                    text: hud.pad2(rootRef.stats.ram) + "%"
                    color: hud.cInk
                    fontSize: 34
                    fontWeight: Font.Light
                }
                TickBar {
                    percent: rootRef.stats.ram || 0
                    activeColor: hud.cSecond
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
                color: hud.cSubInk
                fontSize: 10
                fontWeight: Font.Medium
                letterSpacing: 1.3
            }
        }

        // ==================== 4. RIGHT-MID: MEDIA PLAYER + VISUALIZER ====================
        // Anchor dot right beside claw / wrench hand!
        AnchorNode {
            x: hudWin.nx(1096) - width / 2
            y: hudWin.ny(424) - height / 2
            nodeColor: hud.cAccent
            radius: 3.8
            ring: true
        }

        Item {
            id: npBlock
            x: hudWin.nx(1162)
            y: hudWin.ny(382)
            width: hudWin.nx(314)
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
                            color: Qt.rgba(1, 0.98, 0.95, 0.34)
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
                                color: parent.parent.active ? hud.cAccent : (tabMa.containsMouse ? hud.cInk : hud.cSubInk)
                                fontSize: 9.5
                                fontWeight: parent.parent.active ? Font.Bold : Font.Medium
                                letterSpacing: 1.4
                            }
                            Rectangle {
                                visible: parent.parent.active
                                anchors.bottom: parent.bottom
                                width: parent.width
                                height: 1.5
                                color: hud.cAccent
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
                text: rootRef.hasMedia ? rootRef.stats.media.title : "NO TRACK · IDLE"
                color: hud.cInk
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
                    maxWidth: parent.parent.width - 74
                    elideMode: Text.ElideRight
                    hAlign: Text.AlignRight
                    text: {
                        if (!rootRef.hasMedia) return "IDLE"
                        const plbl = (rootRef.stats.media && rootRef.stats.media.player_label) ? String(rootRef.stats.media.player_label) : ""
                        const art = (rootRef.stats.media && rootRef.stats.media.artist) ? rootRef.stats.media.artist : ""
                        const pos = rootRef.fmtTime(rootRef.smoothMediaPos || (rootRef.stats.media ? rootRef.stats.media.pos : 0))
                        const len = rootRef.fmtTime(rootRef.stats.media ? rootRef.stats.media.len : 0)
                        const head = art ? art : plbl
                        return (head ? head + " · " : "") + pos + " / " + len
                    }
                    color: hud.cSubInk
                    fontSize: 11
                }
            }

            // Thin progress overlay sitting right ON the horizontal leader line (y = ny(478) - ny(388) = 90)
            Item {
                id: progTrack
                anchors.right: parent.right
                y: hudWin.ny(478) - npBlock.y - height / 2
                width: parent.width
                height: 16

                readonly property real len: (rootRef.stats.media && rootRef.stats.media.len > 0) ? rootRef.stats.media.len : 1
                readonly property real pos: rootRef.smoothMediaPos || ((rootRef.stats.media && rootRef.stats.media.pos) ? rootRef.stats.media.pos : 0)
                readonly property real frac: rootRef.hasMedia ? Math.max(0, Math.min(1, pos / len)) : 0

                Rectangle {
                    visible: rootRef.hasMedia
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width * parent.frac
                    height: 2.6
                    color: hud.cAccent
                }
                AnchorNode {
                    visible: rootRef.hasMedia
                    x: Math.max(0, Math.min(parent.width, parent.width * parent.frac)) - width / 2
                    anchors.verticalCenter: parent.verticalCenter
                    nodeColor: hud.cInk
                    radius: 3.4
                    ring: true
                }
            }

            // Floating 24-bar vector cava waveform right beneath the leader line
            Row {
                anchors.right: parent.right
                y: (hudWin.ny(478) - npBlock.y) + 12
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
                            color: (index < 6 && rootRef.isPlaying) ? hud.cAccent : Qt.rgba(1, 0.98, 0.95, rootRef.isPlaying ? 0.80 : 0.42)
                            Behavior on height { NumberAnimation { duration: 75; easing.type: Easing.OutQuad } }
                        }
                    }
                }
            }
        }
    }
}
