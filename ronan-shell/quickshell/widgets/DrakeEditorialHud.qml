// Ronan Shell — Arknights-Style Split-Polarity Editorial Desktop HUD
// Tailored specifically for Crimson & Azure Drake 8K diagonal-split wallpapers:
//   - Bottom-Left (over white geometric mesh): frameless dark-ink editorial clock, date & telemetry
//   - Bottom-Right (over dark glowing city-map): translucent chamfered tactical media deck + visualizer
//   - Keeps center hero dragon/character/wings and upper-right monochrome portrait 100% unobstructed.

import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Wayland

Scope {
    id: hud

    required property var rootRef

    readonly property string fMono: "JetBrains Mono"
    readonly property color cInkDark: "#0e121b"
    readonly property color cSubDark: Qt.rgba(0.055, 0.071, 0.106, 0.72)
    readonly property color cRuleDark: Qt.rgba(0.055, 0.071, 0.106, 0.22)
    readonly property color cTrackDark: Qt.rgba(0.055, 0.071, 0.106, 0.14)
    readonly property color cHaloLight: Qt.rgba(1.0, 1.0, 1.0, 0.78)

    readonly property color cInkLight: "#f6f9ff"
    readonly property color cSubLight: Qt.rgba(0.92, 0.95, 1.0, 0.76)
    readonly property color cShadowDark: Qt.rgba(0.02, 0.03, 0.06, 0.92)

    readonly property color cAccent: rootRef.cAccent
    readonly property color cAccentDark: (rootRef.activeThemeObj && typeof rootRef.activeThemeObj.accent_dark === "string" && rootRef.activeThemeObj.accent_dark.length > 0) ? rootRef.activeThemeObj.accent_dark : rootRef.cAccent
    readonly property color cSecond: rootRef.cBronze
    readonly property color cBgDeep: (rootRef.activeThemeObj && typeof rootRef.activeThemeObj.bg_deep === "string" && rootRef.activeThemeObj.bg_deep.length > 0) ? rootRef.activeThemeObj.bg_deep : "#0b111d"

    function pad2(n) {
        const v = Math.round(Number(n) || 0)
        return (v < 10 ? "0" : "") + v
    }

    function selectMediaSource(src) {
        if (!src || src === rootRef.mediaSource) return
        rootRef.mediaSource = src
        rootRef.restartTelemetry()
    }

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

    // Crisp shadowed text helper
    component EdText: Item {
        property string text: ""
        property color color: hud.cInkDark
        property color shadowColor: hud.cHaloLight
        property real fontSize: 11
        property int fontWeight: Font.Normal
        property real letterSpacing: 0
        property int elideMode: Text.ElideNone
        property int maxWidth: 0
        property int hAlign: Text.AlignLeft
        property real shadowDx: 0.7
        property real shadowDy: 1.0

        implicitWidth: maxWidth > 0 ? maxWidth : mainTxt.contentWidth
        implicitHeight: mainTxt.contentHeight

        Text {
            x: parent.shadowDx
            y: parent.shadowDy
            width: parent.maxWidth > 0 ? parent.maxWidth : contentWidth
            text: parent.text
            color: parent.shadowColor
            font.family: hud.fMono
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
            font.family: hud.fMono
            font.pixelSize: Math.round(parent.fontSize)
            font.weight: parent.fontWeight
            font.letterSpacing: parent.letterSpacing
            elide: parent.elideMode
            horizontalAlignment: parent.hAlign
        }
    }

    // Smooth looping running-text marquee (ONLY scrolls when text overflows)
    component MarqueeEdText: Item {
        id: mq
        property string text: ""
        property color color: hud.cInkLight
        property color shadowColor: hud.cShadowDark
        property real fontSize: 15
        property int fontWeight: Font.Bold
        property real gap: 44
        property real speedPxPerSec: 36

        clip: true
        implicitHeight: m1.contentHeight + 2

        readonly property real textW: m1.contentWidth
        readonly property bool overflow: textW > (width + 1)
        property real offsetX: 0

        Component.onCompleted: { if (overflow) mqAnim.restart() }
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
            PauseAnimation { duration: 1500 }
            NumberAnimation {
                target: mq
                property: "offsetX"
                from: 0
                to: -(mq.textW + mq.gap)
                duration: Math.max(2400, Math.round(((mq.textW + mq.gap) / mq.speedPxPerSec) * 1000))
                easing.type: Easing.Linear
            }
        }

        Item {
            x: mq.overflow ? mq.offsetX : 0
            y: 0
            width: mq.overflow ? (mq.textW * 2 + mq.gap) : mq.textW
            height: mq.height

            Text {
                x: 1; y: 1.2
                text: mq.text
                color: mq.shadowColor
                font.family: hud.fMono
                font.pixelSize: Math.round(mq.fontSize)
                font.weight: mq.fontWeight
            }
            Text {
                id: m1
                text: mq.text
                color: mq.color
                font.family: hud.fMono
                font.pixelSize: Math.round(mq.fontSize)
                font.weight: mq.fontWeight
            }
            Text {
                visible: mq.overflow
                x: mq.textW + mq.gap + 1; y: 1.2
                text: mq.text
                color: mq.shadowColor
                font.family: hud.fMono
                font.pixelSize: Math.round(mq.fontSize)
                font.weight: mq.fontWeight
            }
            Text {
                visible: mq.overflow
                x: mq.textW + mq.gap; y: 0
                text: mq.text
                color: mq.color
                font.family: hud.fMono
                font.pixelSize: Math.round(mq.fontSize)
                font.weight: mq.fontWeight
            }
        }
    }

    PanelWindow {
        id: edWin
        WlrLayershell.layer: WlrLayer.Bottom
        WlrLayershell.namespace: "ronan-qs-drake-hud"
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

        function nx(px) { return (px / 1536.0) * edWin.width }
        function ny(py) { return (py / 960.0) * edWin.height }

        // Passive pointer bus forwarder (z:-10) below all interactive HUD controls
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

        // ==================== 1. BOTTOM-LEFT LIGHT EDITORIAL BLOCK (OVER WHITE MESH) ====================
        Item {
            id: leftEditorial
            x: edWin.nx(34)
            y: edWin.ny(532)
            width: edWin.nx(282)
            height: 244

            // 1. Top micro-tag row: solid obsidian badge + accent /// slashes + '+' + hairline rule
            RowLayout {
                width: parent.width
                height: 18
                spacing: 6

                Rectangle {
                    implicitWidth: badgeLbl.contentWidth + 12
                    implicitHeight: 16
                    color: hud.cInkDark
                    radius: 1
                    Text {
                        id: badgeLbl
                        anchors.centerIn: parent
                        text: "CHRONO // SYS"
                        color: "#f6f9ff"
                        font.family: hud.fMono
                        font.pixelSize: 9
                        font.weight: Font.Bold
                        font.letterSpacing: 1.1
                    }
                }

                Text {
                    text: "///"
                    color: hud.cAccentDark
                    font.family: hud.fMono
                    font.pixelSize: 10
                    font.weight: Font.Black
                    font.letterSpacing: -1.2
                }

                Rectangle {
                    Layout.fillWidth: true
                    height: 1
                    color: hud.cRuleDark
                    Layout.alignment: Qt.AlignVCenter
                }

                Text {
                    text: "+"
                    color: hud.cInkDark
                    font.family: hud.fMono
                    font.pixelSize: 11
                    font.weight: Font.Bold
                    Layout.alignment: Qt.AlignVCenter
                }
            }

            // 2. Oversized Editorial Clock + Stacked Date / Weather
            Item {
                y: 26
                width: parent.width
                height: 62

                Rectangle {
                    x: 0
                    y: 7
                    width: 3
                    height: 48
                    color: hud.cAccent
                }

                EdText {
                    id: clockTxt
                    x: 11
                    y: 0
                    text: Qt.formatDateTime(rootRef.nowDate, "HH:mm")
                    color: hud.cInkDark
                    shadowColor: hud.cHaloLight
                    fontSize: 48
                    fontWeight: Font.Bold
                    letterSpacing: -1.2
                    shadowDx: 0
                    shadowDy: 1
                }

                Column {
                    x: clockTxt.x + clockTxt.implicitWidth + 12
                    anchors.verticalCenter: clockTxt.verticalCenter
                    spacing: 2

                    EdText {
                        text: Qt.formatDateTime(rootRef.nowDate, "dddd").toUpperCase()
                        color: hud.cAccentDark
                        shadowColor: hud.cHaloLight
                        fontSize: 10
                        fontWeight: Font.Black
                        letterSpacing: 1.6
                    }
                    EdText {
                        text: Qt.formatDateTime(rootRef.nowDate, "dd MMM yyyy").toUpperCase()
                        color: hud.cInkDark
                        shadowColor: hud.cHaloLight
                        fontSize: 10.5
                        fontWeight: Font.DemiBold
                        letterSpacing: 0.9
                    }
                    EdText {
                        readonly property string wTemp: (rootRef.stats.weather && rootRef.stats.weather.temp_c !== "") ? (rootRef.stats.weather.temp_c + "°C") : "--°C"
                        readonly property string wLoc: (rootRef.stats.weather && rootRef.stats.weather.location) ? String(rootRef.stats.weather.location).split(",")[0].toUpperCase() : "LOCAL"
                        text: wTemp + " · " + wLoc
                        color: hud.cSubDark
                        shadowColor: hud.cHaloLight
                        fontSize: 9.5
                        fontWeight: Font.Medium
                        letterSpacing: 0.8
                    }
                }
            }

            // 3. Crisp hairline divider
            Rectangle {
                y: 98
                width: parent.width
                height: 1
                color: hud.cRuleDark
            }

            // 4. Compact 2-Column Tactical Telemetry Strip (CPU + RAM)
            Row {
                y: 112
                width: parent.width
                spacing: 18

                readonly property real colW: (width - 18) / 2

                // CPU Column
                Column {
                    width: parent.colW
                    spacing: 4

                    EdText {
                        text: "CPU  //"
                        color: hud.cAccentDark
                        shadowColor: hud.cHaloLight
                        fontSize: 9.5
                        fontWeight: Font.Bold
                        letterSpacing: 1.3
                    }
                    EdText {
                        text: hud.pad2(rootRef.stats.cpu) + "%"
                        color: hud.cInkDark
                        shadowColor: hud.cHaloLight
                        fontSize: 24
                        fontWeight: Font.Bold
                        letterSpacing: -0.5
                    }
                    Rectangle {
                        width: parent.width
                        height: 3
                        color: hud.cTrackDark
                        Rectangle {
                            width: parent.width * Math.max(0, Math.min(1, (rootRef.stats.cpu || 0) / 100.0))
                            height: parent.height
                            color: hud.cAccent
                            Behavior on width { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                        }
                    }
                    EdText {
                        text: "TEMP  " + Math.round(rootRef.stats.temp || 0) + "°C"
                        color: hud.cSubDark
                        shadowColor: hud.cHaloLight
                        fontSize: 9.5
                        fontWeight: Font.Medium
                        letterSpacing: 0.9
                    }
                }

                // RAM Column
                Column {
                    width: parent.colW
                    spacing: 4

                    EdText {
                        text: "RAM  //"
                        color: hud.cInkDark
                        shadowColor: hud.cHaloLight
                        fontSize: 9.5
                        fontWeight: Font.Bold
                        letterSpacing: 1.3
                    }
                    EdText {
                        text: hud.pad2(rootRef.stats.ram) + "%"
                        color: hud.cInkDark
                        shadowColor: hud.cHaloLight
                        fontSize: 24
                        fontWeight: Font.Bold
                        letterSpacing: -0.5
                    }
                    Rectangle {
                        width: parent.width
                        height: 3
                        color: hud.cTrackDark
                        Rectangle {
                            width: parent.width * Math.max(0, Math.min(1, (rootRef.stats.ram || 0) / 100.0))
                            height: parent.height
                            color: hud.cInkDark
                            Behavior on width { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                        }
                    }
                    EdText {
                        text: Number(rootRef.stats.ram_used || 0).toFixed(1) + " / " + Number(rootRef.stats.ram_total || 0).toFixed(0) + "G"
                        color: hud.cSubDark
                        shadowColor: hud.cHaloLight
                        fontSize: 9.5
                        fontWeight: Font.Medium
                        letterSpacing: 0.8
                    }
                }
            }

            // 5. Crisp micro-footer strip
            Rectangle {
                y: 196
                width: parent.width
                height: 1
                color: hud.cRuleDark
            }
            EdText {
                y: 204
                maxWidth: parent.width
                elideMode: Text.ElideRight
                text: {
                    let parts = ["DISK " + Math.round(rootRef.stats.disk_pct || 0) + "%"]
                    if (rootRef.stats.has_zram) parts.push("ZRAM " + Math.round(rootRef.stats.zram_pct || 0) + "%")
                    else if (rootRef.stats.has_swap) parts.push("SWAP " + Math.round(rootRef.stats.swap_pct || 0) + "%")
                    parts.push("BAT " + Math.round(rootRef.stats.bat || 0) + "%")
                    return parts.join("  ·  ")
                }
                color: hud.cSubDark
                shadowColor: hud.cHaloLight
                fontSize: 9.5
                fontWeight: Font.DemiBold
                letterSpacing: 1.0
            }
        }

        // ==================== 2. BOTTOM-RIGHT DARK TACTICAL MEDIA DECK (OVER CITY-MAP) ====================
        Item {
            id: rightDeck
            x: edWin.nx(1182)
            y: edWin.ny(628)
            width: edWin.nx(320)
            height: 178

            // Chamfered 45° tactical deck frame (Canvas)
            Item {
                id: deckBox
                width: parent.width
                height: 146

                Canvas {
                    id: deckFrame
                    anchors.fill: parent
                    onPaint: {
                        const ctx = getContext("2d")
                        ctx.reset()
                        const w = width
                        const h = height
                        const cut = 14

                        const trace = () => {
                            ctx.beginPath()
                            ctx.moveTo(0.5, 0.5)
                            ctx.lineTo(w - cut, 0.5)
                            ctx.lineTo(w - 0.5, cut)
                            ctx.lineTo(w - 0.5, h - 0.5)
                            ctx.lineTo(cut, h - 0.5)
                            ctx.lineTo(0.5, h - cut)
                            ctx.closePath()
                        }

                        // Translucent dark obsidian-tinted glass body
                        trace()
                        ctx.fillStyle = "rgba(8, 11, 18, 0.54)"
                        ctx.fill()

                        // Crisp 1px accent hairline border
                        const ac = hud.cAccent
                        ctx.strokeStyle = `rgba(${Math.round(ac.r * 255)}, ${Math.round(ac.g * 255)}, ${Math.round(ac.b * 255)}, 0.42)`
                        ctx.lineWidth = 1.0
                        ctx.stroke()

                        // Bold 2.5px vertical accent left rail
                        ctx.fillStyle = `rgba(${Math.round(ac.r * 255)}, ${Math.round(ac.g * 255)}, ${Math.round(ac.b * 255)}, 0.92)`
                        ctx.fillRect(0.5, 0.5, 2.5, h - cut)

                        // Tiny white '+' registration ticks at top-left & bottom-right corners
                        ctx.strokeStyle = "rgba(246, 249, 255, 0.72)"
                        ctx.lineWidth = 1.0
                        ctx.beginPath()
                        // TL '+'
                        ctx.moveTo(6, 9); ctx.lineTo(12, 9)
                        ctx.moveTo(9, 6); ctx.lineTo(9, 12)
                        // BR '+'
                        ctx.moveTo(w - 12, h - 9); ctx.lineTo(w - 6, h - 9)
                        ctx.moveTo(w - 9, h - 12); ctx.lineTo(w - 9, h - 6)
                        ctx.stroke()
                    }
                    onWidthChanged: requestPaint()
                    onHeightChanged: requestPaint()
                    Connections {
                        target: hud
                        function onCAccentChanged() { deckFrame.requestPaint() }
                    }
                }

                // Header: LIVE/IDLE pill + clickable source tabs
                RowLayout {
                    x: 16
                    y: 12
                    width: parent.width - 32
                    height: 18
                    spacing: 8

                    Rectangle {
                        implicitWidth: liveLbl.contentWidth + 10
                        implicitHeight: 15
                        radius: 1
                        color: rootRef.isPlaying ? hud.cAccent : Qt.rgba(0.95, 0.97, 1.0, 0.16)
                        Text {
                            id: liveLbl
                            anchors.centerIn: parent
                            text: rootRef.isPlaying ? "LIVE" : "IDLE"
                            color: rootRef.isPlaying ? hud.cBgDeep : hud.cSubLight
                            font.family: hud.fMono
                            font.pixelSize: 8.5
                            font.weight: Font.Black
                            font.letterSpacing: 1.0
                        }
                    }

                    Item { Layout.fillWidth: true }

                    Row {
                        spacing: 7
                        Repeater {
                            model: hud.sourceTabs
                            delegate: Row {
                                spacing: 7
                                readonly property bool active: rootRef.mediaSource === modelData.id

                                Text {
                                    visible: index > 0
                                    text: "|"
                                    color: Qt.rgba(0.96, 0.98, 1.0, 0.28)
                                    font.family: hud.fMono
                                    font.pixelSize: 8.5
                                    anchors.verticalCenter: parent.verticalCenter
                                }

                                Item {
                                    implicitWidth: srcLbl.implicitWidth
                                    implicitHeight: 15
                                    anchors.verticalCenter: parent.verticalCenter

                                    EdText {
                                        id: srcLbl
                                        text: modelData.label
                                        color: parent.parent.active ? hud.cAccent : (srcMa.containsMouse ? hud.cInkLight : hud.cSubLight)
                                        shadowColor: hud.cShadowDark
                                        fontSize: 8.5
                                        fontWeight: parent.parent.active ? Font.Bold : Font.Medium
                                        letterSpacing: 1.0
                                    }
                                    Rectangle {
                                        visible: parent.parent.active
                                        anchors.bottom: parent.bottom
                                        width: parent.width
                                        height: 1.3
                                        color: hud.cAccent
                                    }
                                    MouseArea {
                                        id: srcMa
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: hud.selectMediaSource(modelData.id)
                                    }
                                }
                            }
                        }
                    }
                }

                // Track Title Marquee
                MarqueeEdText {
                    x: 16
                    y: 36
                    width: parent.width - 32
                    text: rootRef.hasMedia ? rootRef.stats.media.title : "NO TRACK · STANDBY"
                    color: hud.cInkLight
                    shadowColor: hud.cShadowDark
                    fontSize: 15
                    fontWeight: Font.Bold
                }

                // Artist + Pos/Len + Always-visible Playback Controls
                RowLayout {
                    x: 16
                    y: 62
                    width: parent.width - 32
                    height: 22
                    spacing: 8

                    EdText {
                        Layout.fillWidth: true
                        maxWidth: parent.width - 78
                        elideMode: Text.ElideRight
                        text: {
                            if (!rootRef.hasMedia) return "READY"
                            const plbl = (rootRef.stats.media && rootRef.stats.media.player_label) ? String(rootRef.stats.media.player_label) : ""
                            const art = (rootRef.stats.media && rootRef.stats.media.artist) ? rootRef.stats.media.artist : ""
                            const pos = rootRef.fmtTime(rootRef.smoothMediaPos || (rootRef.stats.media ? rootRef.stats.media.pos : 0))
                            const len = rootRef.fmtTime(rootRef.stats.media ? rootRef.stats.media.len : 0)
                            const head = art ? art : plbl
                            return (head ? head + " · " : "") + pos + " / " + len
                        }
                        color: hud.cSubLight
                        shadowColor: hud.cShadowDark
                        fontSize: 10
                    }

                    Row {
                        spacing: 6
                        Repeater {
                            model: [
                                { ico: "󰒮", act: "previous" },
                                { ico: rootRef.isPlaying ? "󰏤" : "󰐊", act: "play-pause" },
                                { ico: "󰒭", act: "next" }
                            ]
                            delegate: Item {
                                width: 20
                                height: 20
                                Rectangle {
                                    anchors.fill: parent
                                    radius: 2
                                    color: ctlMa.containsMouse ? rootRef.withAlpha(hud.cAccent, 0.28) : Qt.rgba(1, 1, 1, 0.06)
                                    border.width: 1
                                    border.color: ctlMa.containsMouse ? hud.cAccent : Qt.rgba(1, 1, 1, 0.14)
                                }
                                Text {
                                    anchors.centerIn: parent
                                    text: modelData.ico
                                    color: ctlMa.containsMouse ? hud.cAccent : hud.cInkLight
                                    font.family: hud.fMono
                                    font.pixelSize: 11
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
                }

                // Flat 2.5px Accent Progress Bar
                Item {
                    x: 16
                    y: 92
                    width: parent.width - 32
                    height: 3

                    readonly property real len: (rootRef.stats.media && rootRef.stats.media.len > 0) ? rootRef.stats.media.len : 1
                    readonly property real pos: rootRef.smoothMediaPos || ((rootRef.stats.media && rootRef.stats.media.pos) ? rootRef.stats.media.pos : 0)
                    readonly property real frac: rootRef.hasMedia ? Math.max(0, Math.min(1, pos / len)) : 0

                    Rectangle {
                        anchors.fill: parent
                        color: Qt.rgba(0.96, 0.98, 1.0, 0.16)
                    }
                    Rectangle {
                        visible: rootRef.hasMedia
                        width: parent.width * parent.frac
                        height: parent.height
                        color: hud.cAccent
                    }
                }

                // Compact 24-Bar Geometric Spectral Visualizer
                Row {
                    x: 16
                    y: 105
                    width: parent.width - 32
                    height: 28
                    spacing: (width - 24 * 3.0) / 23

                    Repeater {
                        model: rootRef.cavaBars
                        delegate: Item {
                            width: 3.0
                            height: 28
                            Rectangle {
                                anchors.bottom: parent.bottom
                                width: parent.width
                                height: Math.max(2.5, 26 * (Math.min(100, modelData) / 100.0))
                                radius: 1
                                color: (index < 7 && rootRef.isPlaying)
                                    ? hud.cAccent
                                    : Qt.rgba(0.96, 0.98, 1.0, rootRef.isPlaying ? 0.72 : 0.30)
                                Behavior on height { NumberAnimation { duration: 75; easing.type: Easing.OutQuad } }
                            }
                        }
                    }
                }
            }

            // Floating micro-telemetry line neatly below the deck over the dark city-map
            EdText {
                x: 2
                y: 155
                maxWidth: parent.width - 4
                elideMode: Text.ElideRight
                text: {
                    const rx = rootRef.stats.rx || "0 B/s"
                    const tx = rootRef.stats.tx || "0 B/s"
                    const up = rootRef.stats.uptime || "up 0m"
                    return "NET ↓" + rx + "  ↑" + tx + "   ///   " + up.toUpperCase()
                }
                color: hud.cSubLight
                shadowColor: hud.cShadowDark
                fontSize: 9.5
                fontWeight: Font.Medium
                letterSpacing: 0.9
            }
        }
    }
}

