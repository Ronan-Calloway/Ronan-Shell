// Ronan Shell — Slanted Tactical Drake Desktop HUD (Crimson & Azure Drake 8K)
//   - Left (over white geometric mesh): frameless slanted clock, ribbon, dual arc gauges & telemetry
//   - Right glowing city-map, bottom-center above dock & upper-right portrait stay 100% open.

import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Wayland

Scope {
    id: hud

    required property var rootRef

    readonly property string fDisplay: "Adwaita Sans"
    readonly property string fMono: "JetBrains Mono"

    readonly property color cInkDark: "#0e1424"
    readonly property color cSubDark: Qt.rgba(0.055, 0.078, 0.141, 0.78)
    readonly property color cRuleDark: Qt.rgba(0.055, 0.078, 0.141, 0.20)
    readonly property color cTrackDark: Qt.rgba(0.055, 0.078, 0.141, 0.14)
    readonly property color cHaloLight: Qt.rgba(1.0, 1.0, 1.0, 0.84)

    readonly property color cInkLight: "#f7faff"
    readonly property color cSubLight: Qt.rgba(0.88, 0.93, 1.0, 0.78)
    readonly property color cShadowDark: Qt.rgba(0.015, 0.025, 0.055, 0.92)

    readonly property color cAccent: rootRef.cAccent
    readonly property color cAccentDark: (rootRef.activeThemeObj && typeof rootRef.activeThemeObj.accent_dark === "string" && rootRef.activeThemeObj.accent_dark.length > 0) ? rootRef.activeThemeObj.accent_dark : rootRef.cAccent
    readonly property color cSecond: rootRef.cBronze
    readonly property color cBgDeep: (rootRef.activeThemeObj && typeof rootRef.activeThemeObj.bg_deep === "string" && rootRef.activeThemeObj.bg_deep.length > 0) ? rootRef.activeThemeObj.bg_deep : "#0b111d"

    function rgbCss(c, a) {
        return `rgba(${Math.round(c.r * 255)}, ${Math.round(c.g * 255)}, ${Math.round(c.b * 255)}, ${a})`
    }

    // Crisp shadowed text helper
    component EdText: Item {
        property string text: ""
        property string fontFamily: hud.fMono
        property color color: hud.cInkDark
        property color shadowColor: hud.cHaloLight
        property real fontSize: 11
        property int fontWeight: Font.Normal
        property bool fontItalic: false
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
            font.family: parent.fontFamily
            font.pixelSize: Math.round(parent.fontSize)
            font.weight: parent.fontWeight
            font.italic: parent.fontItalic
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
            font.italic: parent.fontItalic
            font.letterSpacing: parent.letterSpacing
            elide: parent.elideMode
            horizontalAlignment: parent.hAlign
        }
    }

    // Semi-circle radial tactical arc gauge with graduated ticks and gold endpoint cap
    component ArcGauge: Item {
        id: ag
        property real value: 0
        property string label: "CPU"
        property color arcColor: hud.cAccent
        property color tipColor: hud.cSecond

        property real animValue: 0
        onValueChanged: animValue = Math.max(0, Math.min(100, value || 0))
        Component.onCompleted: animValue = Math.max(0, Math.min(100, value || 0))
        Behavior on animValue { NumberAnimation { duration: 360; easing.type: Easing.OutCubic } }
        onAnimValueChanged: arcCanvas.requestPaint()
        onArcColorChanged: arcCanvas.requestPaint()
        onTipColorChanged: arcCanvas.requestPaint()

        width: 132
        height: 102

        Canvas {
            id: arcCanvas
            anchors.fill: parent
            onPaint: {
                const ctx = getContext("2d")
                ctx.reset()
                const w = width
                const h = height
                const cx = w / 2.0
                const cy = h * 0.68
                const r = Math.min(w * 0.41, h * 0.56)

                // Sweep from 155 deg to 385 deg (230 deg tactical open-bottom arc)
                const startA = 155.0 * Math.PI / 180.0
                const sweepA = 230.0 * Math.PI / 180.0
                const endA = startA + sweepA
                const frac = Math.max(0.0, Math.min(1.0, ag.animValue / 100.0))
                const valA = startA + sweepA * frac

                // Very subtle translucent white halo arc so ticks stay crisp over mesh lines
                ctx.beginPath()
                ctx.arc(cx, cy, r, startA, endA, false)
                ctx.lineWidth = 14
                ctx.lineCap = "butt"
                ctx.strokeStyle = "rgba(255, 255, 255, 0.52)"
                ctx.stroke()

                // Outer graduated tick marks (24 segments)
                const ticks = 24
                for (let i = 0; i <= ticks; i++) {
                    const a = startA + (sweepA * i / ticks)
                    const major = (i % 6 === 0)
                    const r0 = r + 5.5
                    const r1 = r + (major ? 10.5 : 8.2)
                    ctx.beginPath()
                    ctx.moveTo(cx + Math.cos(a) * r0, cy + Math.sin(a) * r0)
                    ctx.lineTo(cx + Math.cos(a) * r1, cy + Math.sin(a) * r1)
                    ctx.lineWidth = major ? 1.5 : 1.0
                    ctx.strokeStyle = (i / ticks <= frac)
                        ? hud.rgbCss(ag.arcColor, major ? 0.95 : 0.72)
                        : "rgba(14, 20, 36, 0.24)"
                    ctx.stroke()
                }

                // Base inactive arc track
                ctx.beginPath()
                ctx.arc(cx, cy, r, startA, endA, false)
                ctx.lineWidth = 6.5
                ctx.lineCap = "butt"
                ctx.strokeStyle = "rgba(14, 20, 36, 0.14)"
                ctx.stroke()

                // Inner thin hairline guide ring
                ctx.beginPath()
                ctx.arc(cx, cy, r - 7.5, startA, endA, false)
                ctx.lineWidth = 1.0
                ctx.strokeStyle = "rgba(14, 20, 36, 0.16)"
                ctx.stroke()

                // Active progress arc
                if (frac > 0.005) {
                    ctx.beginPath()
                    ctx.arc(cx, cy, r, startA, valA, false)
                    ctx.lineWidth = 6.5
                    ctx.lineCap = "butt"
                    ctx.strokeStyle = hud.rgbCss(ag.arcColor, 0.95)
                    ctx.stroke()

                    // Crisp secondary-gold endpoint marker tick
                    const tx0 = cx + Math.cos(valA) * (r - 5.5)
                    const ty0 = cy + Math.sin(valA) * (r - 5.5)
                    const tx1 = cx + Math.cos(valA) * (r + 5.5)
                    const ty1 = cy + Math.sin(valA) * (r + 5.5)
                    ctx.beginPath()
                    ctx.moveTo(tx0, ty0)
                    ctx.lineTo(tx1, ty1)
                    ctx.lineWidth = 2.6
                    ctx.strokeStyle = hud.rgbCss(ag.tipColor, 1.0)
                    ctx.stroke()
                }
            }
            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()
        }

        Column {
            anchors.horizontalCenter: parent.horizontalCenter
            y: parent.height * 0.42
            spacing: -2

            EdText {
                anchors.horizontalCenter: parent.horizontalCenter
                text: ag.label
                fontFamily: hud.fMono
                fontSize: 9.5
                fontWeight: Font.Bold
                letterSpacing: 1.8
                color: hud.cSubDark
                shadowColor: hud.cHaloLight
                shadowDx: 0
                shadowDy: 0.8
            }
            EdText {
                anchors.horizontalCenter: parent.horizontalCenter
                text: Math.round(ag.animValue) + "%"
                fontFamily: hud.fDisplay
                fontSize: 22
                fontWeight: Font.ExtraBold
                fontItalic: true
                color: hud.cInkDark
                shadowColor: hud.cHaloLight
                shadowDx: 0
                shadowDy: 1
            }
        }
    }

    // Smooth looping running-text marquee (ONLY scrolls when overflowing)
    component MarqueeEdText: Item {
        id: mq
        property string text: ""
        property string fontFamily: hud.fDisplay
        property color color: hud.cInkLight
        property color shadowColor: hud.cShadowDark
        property real fontSize: 15
        property int fontWeight: Font.ExtraBold
        property bool fontItalic: true
        property real letterSpacing: 0.5
        property real gap: 44
        property real speedPxPerSec: 36

        clip: true
        implicitHeight: m1.contentHeight + 2

        readonly property real textW: m1.contentWidth
        readonly property bool overflow: textW > (width + 1)
        readonly property bool canAnimate: mq.overflow && !(hud.rootRef && hud.rootRef.desktopOccluded)
        property real offsetX: 0

        Component.onCompleted: { if (canAnimate) mqAnim.restart() }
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
                font.family: mq.fontFamily
                font.pixelSize: Math.round(mq.fontSize)
                font.weight: mq.fontWeight
                font.italic: mq.fontItalic
                font.letterSpacing: mq.letterSpacing
            }
            Text {
                id: m1
                text: mq.text
                color: mq.color
                font.family: mq.fontFamily
                font.pixelSize: Math.round(mq.fontSize)
                font.weight: mq.fontWeight
                font.italic: mq.fontItalic
                font.letterSpacing: mq.letterSpacing
            }
            Text {
                visible: mq.overflow
                x: mq.textW + mq.gap + 1; y: 1.2
                text: mq.text
                color: mq.shadowColor
                font.family: mq.fontFamily
                font.pixelSize: Math.round(mq.fontSize)
                font.weight: mq.fontWeight
                font.italic: mq.fontItalic
                font.letterSpacing: mq.letterSpacing
            }
            Text {
                visible: mq.overflow
                x: mq.textW + mq.gap; y: 0
                text: mq.text
                color: mq.color
                font.family: mq.fontFamily
                font.pixelSize: Math.round(mq.fontSize)
                font.weight: mq.fontWeight
                font.italic: mq.fontItalic
                font.letterSpacing: mq.letterSpacing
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

        // ==================== 1. LEFT: SLANTED LIGHT TACTICAL TELEMETRY ====================
        Item {
            id: leftTactical
            x: edWin.nx(36)
            y: edWin.ny(488)
            width: 282
            height: 312

            // 1A. Kinetic diagonal gold slash + Oversized Bold Italic Clock
            Item {
                x: 0
                y: 0
                width: parent.width
                height: 66

                Canvas {
                    id: clockSlash
                    x: 0
                    y: 12
                    width: 14
                    height: 46
                    onPaint: {
                        const ctx = getContext("2d")
                        ctx.reset()
                        ctx.fillStyle = hud.rgbCss(hud.cSecond, 0.96)
                        ctx.beginPath()
                        ctx.moveTo(9, 0)
                        ctx.lineTo(13.5, 0)
                        ctx.lineTo(4.5, height)
                        ctx.lineTo(0, height)
                        ctx.closePath()
                        ctx.fill()
                    }
                    Connections {
                        target: hud
                        function onCSecondChanged() { clockSlash.requestPaint() }
                    }
                }

                EdText {
                    id: clockBig
                    x: 18
                    y: -2
                    text: Qt.formatDateTime(rootRef.nowDate, "HH:mm")
                    fontFamily: hud.fDisplay
                    color: hud.cInkDark
                    shadowColor: hud.cHaloLight
                    fontSize: 60
                    fontWeight: Font.ExtraBold
                    fontItalic: true
                    letterSpacing: -1.5
                    shadowDx: 0
                    shadowDy: 1.4
                }

                // Subtle seconds tag sitting right next to clock
                EdText {
                    x: clockBig.x + clockBig.implicitWidth + 8
                    y: 38
                    text: ":" + Qt.formatDateTime(rootRef.nowDate, "ss")
                    fontFamily: hud.fMono
                    color: hud.cAccentDark
                    shadowColor: hud.cHaloLight
                    fontSize: 13
                    fontWeight: Font.Bold
                    fontItalic: true
                    shadowDx: 0
                    shadowDy: 1
                }
            }

            // 1B. Slanted Accent Date Ribbon + Detached Gold End Tab
            Item {
                x: 2
                y: 70
                width: parent.width
                height: 24

                Canvas {
                    id: dateRibbonBg
                    anchors.fill: parent
                    property real bodyW: Math.min(width - 26, dateLbl.implicitWidth + 32)
                    onBodyWChanged: requestPaint()
                    onPaint: {
                        const ctx = getContext("2d")
                        ctx.reset()
                        const h = height
                        const sk = 9
                        const bw = bodyW
                        // Main slanted accent ribbon
                        ctx.fillStyle = hud.rgbCss(hud.cAccent, 0.96)
                        ctx.beginPath()
                        ctx.moveTo(sk, 0)
                        ctx.lineTo(bw + sk, 0)
                        ctx.lineTo(bw, h)
                        ctx.lineTo(0, h)
                        ctx.closePath()
                        ctx.fill()

                        // Detached slanted secondary-gold accent tab
                        const gx = bw + 6
                        ctx.fillStyle = hud.rgbCss(hud.cSecond, 0.98)
                        ctx.beginPath()
                        ctx.moveTo(gx + sk, 0)
                        ctx.lineTo(gx + sk + 9, 0)
                        ctx.lineTo(gx + 9, h)
                        ctx.lineTo(gx, h)
                        ctx.closePath()
                        ctx.fill()
                    }
                    Connections {
                        target: hud
                        function onCAccentChanged() { dateRibbonBg.requestPaint() }
                        function onCSecondChanged() { dateRibbonBg.requestPaint() }
                    }
                }

                EdText {
                    id: dateLbl
                    x: 19
                    anchors.verticalCenter: parent.verticalCenter
                    text: Qt.formatDateTime(rootRef.nowDate, "ddd  dd  MMM").toUpperCase()
                    fontFamily: hud.fDisplay
                    fontSize: 11.5
                    fontWeight: Font.ExtraBold
                    fontItalic: true
                    letterSpacing: 1.8
                    color: "#f8fbff"
                    shadowColor: Qt.rgba(0, 0, 0, 0.25)
                    shadowDx: 0
                    shadowDy: 1
                }
            }

            // 1C. Crisp Weather Line + Subtle Rule
            RowLayout {
                x: 6
                y: 102
                width: parent.width - 10
                height: 20
                spacing: 8

                readonly property string wTemp: (rootRef.stats.weather && rootRef.stats.weather.temp_c !== "") ? (rootRef.stats.weather.temp_c + "°") : "--°"
                readonly property string wLoc: (rootRef.stats.weather && rootRef.stats.weather.location) ? String(rootRef.stats.weather.location).split(",")[0].toUpperCase() : "LOCAL"

                Text {
                    text: "󰖕"
                    color: hud.cAccentDark
                    font.family: hud.fMono
                    font.pixelSize: 13
                }
                EdText {
                    text: parent.wTemp
                    fontFamily: hud.fDisplay
                    fontSize: 12.5
                    fontWeight: Font.ExtraBold
                    color: hud.cInkDark
                    shadowColor: hud.cHaloLight
                }
                Rectangle {
                    width: 1
                    height: 11
                    color: hud.cRuleDark
                }
                EdText {
                    text: parent.wLoc
                    fontFamily: hud.fMono
                    fontSize: 10
                    fontWeight: Font.Bold
                    letterSpacing: 1.4
                    color: hud.cSubDark
                    shadowColor: hud.cHaloLight
                }
                Rectangle {
                    Layout.fillWidth: true
                    height: 1
                    color: hud.cRuleDark
                    Layout.alignment: Qt.AlignVCenter
                }
                Text {
                    text: "+"
                    color: hud.cAccentDark
                    font.family: hud.fMono
                    font.pixelSize: 11
                    font.weight: Font.Bold
                }
            }

            // 1D. Dual Semi-Circle Tactical Arc Gauges (CPU + RAM)
            Row {
                x: 0
                y: 130
                spacing: 14

                ArcGauge {
                    label: "CPU"
                    value: rootRef.stats.cpu || 0
                    arcColor: hud.cAccent
                    tipColor: hud.cSecond
                }
                ArcGauge {
                    label: "RAM"
                    value: rootRef.stats.ram || 0
                    arcColor: hud.cAccentDark
                    tipColor: hud.cSecond
                }
            }

            // 1E. Compact Slanted Lower Telemetry Strip (TEMP · BAT + gold bars · DISK/SWAP)
            Rectangle {
                x: 4
                y: 242
                width: parent.width - 8
                height: 1
                color: hud.cRuleDark
            }

            RowLayout {
                x: 6
                y: 252
                width: parent.width - 12
                height: 22
                spacing: 10

                EdText {
                    text: "󰔏 " + Math.round(rootRef.stats.temp || 0) + "°C"
                    fontFamily: hud.fMono
                    fontSize: 11
                    fontWeight: Font.Bold
                    color: hud.cInkDark
                    shadowColor: hud.cHaloLight
                }

                Item { Layout.fillWidth: true }

                EdText {
                    text: "󱐋 " + Math.round(rootRef.stats.bat || 0) + "%"
                    fontFamily: hud.fMono
                    fontSize: 11
                    fontWeight: Font.Bold
                    color: hud.cInkDark
                    shadowColor: hud.cHaloLight
                }

                // 6 slanted gold battery bars
                Canvas {
                    id: batBars
                    width: 48
                    height: 10
                    readonly property int lit: Math.max(0, Math.min(6, Math.round((rootRef.stats.bat || 0) / (100.0 / 6.0))))
                    onLitChanged: requestPaint()
                    onPaint: {
                        const ctx = getContext("2d")
                        ctx.reset()
                        const segW = 5.0
                        const gap = 2.4
                        const sk = 3.0
                        for (let i = 0; i < 6; i++) {
                            const x = i * (segW + gap)
                            ctx.fillStyle = (i < lit) ? hud.rgbCss(hud.cSecond, 0.98) : "rgba(14, 20, 36, 0.16)"
                            ctx.beginPath()
                            ctx.moveTo(x + sk, 0)
                            ctx.lineTo(x + sk + segW, 0)
                            ctx.lineTo(x + segW, height)
                            ctx.lineTo(x, height)
                            ctx.closePath()
                            ctx.fill()
                        }
                    }
                    Connections {
                        target: hud
                        function onCSecondChanged() { batBars.requestPaint() }
                    }
                }
            }

            RowLayout {
                x: 6
                y: 279
                width: parent.width - 12
                height: 18
                spacing: 8

                EdText {
                    text: "DISK " + Math.round(rootRef.stats.disk_pct || 0) + "%"
                    fontFamily: hud.fMono
                    fontSize: 9.5
                    fontWeight: Font.Bold
                    letterSpacing: 1.0
                    color: hud.cSubDark
                    shadowColor: hud.cHaloLight
                }

                EdText {
                    text: "·"
                    fontSize: 10
                    color: hud.cAccentDark
                    shadowColor: hud.cHaloLight
                }

                EdText {
                    text: {
                        if (rootRef.stats.has_zram) return "ZRAM " + Math.round(rootRef.stats.zram_pct || 0) + "%"
                        if (rootRef.stats.has_swap) return "SWAP " + Math.round(rootRef.stats.swap_pct || 0) + "%"
                        return "RAM " + Number(rootRef.stats.ram_used || 0).toFixed(1) + "/" + Number(rootRef.stats.ram_total || 0).toFixed(0) + "G"
                    }
                    fontFamily: hud.fMono
                    fontSize: 9.5
                    fontWeight: Font.Bold
                    letterSpacing: 1.0
                    color: hud.cSubDark
                    shadowColor: hud.cHaloLight
                }

                Item { Layout.fillWidth: true }

                EdText {
                    text: "///"
                    fontFamily: hud.fMono
                    fontSize: 9.5
                    fontWeight: Font.Black
                    letterSpacing: -1.0
                    color: hud.cAccentDark
                    shadowColor: hud.cHaloLight
                }
            }
        }

    }
}
