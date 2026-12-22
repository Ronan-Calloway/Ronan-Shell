// Ronan Shell Dashboard (Quickshell / QtQuick)
// Architecture, layout, 4-tab Flickable structure & expressive animations follow Caelestia Shell,
// styled with the Rayin RPG · Golden Glass theme.
//
// Toggle via:
//   ~/.config/ronan-shell/scripts/quickshell-dashboard-toggle.sh
// or (when ~/.config/ronan-shell/dashboard-backend == "quickshell"):
//   ~/.config/ronan-shell/scripts/ronan-ctl toggle center

import QtQuick
import QtQuick.Layouts
import QtQuick.Controls
import QtQuick.Shapes
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Widgets

ShellRoot {
    id: root

    // ---- Rayin RPG · Golden Glass palette ----
    readonly property color cBgDeep: "#16120e"
    readonly property color cBgCard: "#241d16"
    readonly property color cBgCardSoft: "#2b231b"
    readonly property color cText: "#f3efe2"
    readonly property color cTextBright: "#faf8f2"
    readonly property color cSub: "#c9bda4"
    readonly property color cMuted: "#96876f"
    readonly property color cAccent: "#f5bf56"
    readonly property color cBronze: "#b68064"
    readonly property color cGreen: "#8db580"
    readonly property color cRed: "#d46a5f"
    readonly property color cBlue: "#7a89c2"
    readonly property string fTitle: "Cinzel"
    readonly property string fMono: "JetBrainsMono Nerd Font Mono"
    readonly property string avatarCirclePath: Quickshell.env("HOME") + "/.cache/ronan-shell/avatar-circle.png"
    readonly property string ctlPath: Quickshell.env("HOME") + "/.config/ronan-shell/scripts/ronan-ctl"
    readonly property string userName: "Ronan Calloway"
    readonly property var localeId: Qt.locale("id_ID")

    // ---- Caelestia expressive animation tokens ----
    readonly property int durSpatial: 500
    readonly property int durFastSpatial: 350
    readonly property int durEffects: 200
    readonly property var curveSpatial: [0.38, 1.21, 0.22, 1, 1, 1]
    readonly property var curveEffects: [0.34, 0.8, 0.34, 1, 1, 1]

    property bool opened: false
    property int currentTab: 0
    property date now: new Date()
    property int calMonth: now.getMonth()
    property int calYear: now.getFullYear()

    // Live status values (filled by status.sh)
    property string loadText: "–"
    property string coresText: ""
    property real loadRatio: 0
    property real cpuRatio: 0
    property string cpuText: "–"
    property string cpuTemp: ""
    property string cpuModel: ""
    property string memText: "–"
    property real memRatio: 0
    property string swapText: "–"
    property real swapRatio: 0
    property string diskText: "–"
    property real diskRatio: 0
    property string batteryText: "–"
    property real batteryRatio: 0
    property string batteryStatus: ""
    property bool hasBattery: false
    property string uptimeText: "–"
    property string osName: "Arch Linux"
    property string kernelText: ""
    property string netIface: "–"
    property string netIp: "Offline"

    property string weatherTemp: ""
    property string weatherFeels: ""
    property string weatherDesc: ""
    property string weatherLoc: ""
    property string weatherHumidity: ""
    property string weatherWind: ""
    property string weatherUv: ""
    property string weatherPressure: ""
    property string weatherSunrise: ""
    property string weatherSunset: ""
    property string weatherAqi: ""
    property var weatherForecast: []

    property bool hasMedia: false
    property string mediaTitle: ""
    property string mediaArtist: ""
    property string mediaAlbum: ""
    property string mediaArt: ""
    property string mediaStatus: ""
    property real mediaPos: 0
    property real mediaLen: 0
    property real mediaPosAnchor: 0
    property double mediaPosAnchorMs: 0

    // Real-time synced lyrics state (LRCLIB)
    property string lyricsKey: ""
    property string lyricsMode: "idle"   // idle | loading | synced | plain | empty | error
    property bool lyricsCached: false
    property var lyricsLines: []
    property int activeLyricIdx: -1

    readonly property real mediaRatio: {
        if (mediaLen <= 0)
            return 0
        return Math.max(0, Math.min(1, (mediaPos % mediaLen) / mediaLen))
    }
    readonly property string mediaTimeText: {
        if (mediaLen <= 0)
            return "0:00 / 0:00"
        return fmtTime(mediaPos) + " / " + fmtTime(mediaLen)
    }

    function fmtTime(sec) {
        const s = Math.max(0, Math.floor(sec))
        return Math.floor(s / 60) + ":" + (s % 60 < 10 ? "0" + (s % 60) : "" + (s % 60))
    }

    function pad2(n) {
        return n < 10 ? "0" + n : "" + n
    }

    readonly property string clockHour: pad2(now.getHours())
    readonly property string clockMinute: pad2(now.getMinutes())
    readonly property string clockSecond: pad2(now.getSeconds())
    readonly property string dayName: {
        const days = ["Minggu", "Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu"]
        return days[now.getDay()]
    }
    readonly property string dateText: {
        const months = ["Januari", "Februari", "Maret", "April", "Mei", "Juni",
                        "Juli", "Agustus", "September", "Oktober", "November", "Desember"]
        return dayName + ", " + now.getDate() + " " + months[now.getMonth()] + " " + now.getFullYear()
    }
    readonly property string calTitle: {
        const months = ["Januari", "Februari", "Maret", "April", "Mei", "Juni",
                        "Juli", "Agustus", "September", "Oktober", "November", "Desember"]
        return months[calMonth] + " " + calYear
    }

    function prevMonth() {
        if (calMonth === 0) {
            calMonth = 11
            calYear -= 1
        } else {
            calMonth -= 1
        }
    }
    function nextMonth() {
        if (calMonth === 11) {
            calMonth = 0
            calYear += 1
        } else {
            calMonth += 1
        }
    }
    function resetMonth() {
        calMonth = now.getMonth()
        calYear = now.getFullYear()
    }

    function weatherGlyph(descOrCode) {
        const d = (descOrCode || "").toLowerCase()
        if (d.indexOf("thunder") >= 0 || d.indexOf("storm") >= 0 || d === "389" || d === "200")
            return "⚡"
        if (d.indexOf("rain") >= 0 || d.indexOf("drizzle") >= 0 || d.indexOf("shower") >= 0 || d === "293" || d === "296" || d === "308")
            return "☂"
        if (d.indexOf("snow") >= 0 || d.indexOf("sleet") >= 0 || d.indexOf("ice") >= 0)
            return "❄"
        if (d.indexOf("cloud") >= 0 || d.indexOf("overcast") >= 0 || d.indexOf("mist") >= 0 || d.indexOf("fog") >= 0)
            return "☁"
        if (d.indexOf("sun") >= 0 || d.indexOf("clear") >= 0 || d === "113")
            return "☀"
        return "◈"
    }

    function open() {
        opened = true
        refresh()
    }
    function close() {
        opened = false
    }
    function toggle() {
        opened ? close() : open()
    }
    function refresh() {
        if (!statusProc.running)
            statusProc.running = true
    }

    function applyStats(data) {
        const total = parseInt(data.mem_total || "0", 10)
        const avail = parseInt(data.mem_avail || "0", 10)
        if (total > 0) {
            const used = total - avail
            memRatio = used / total
            memText = (used / 1048576).toFixed(1) + " / " + (total / 1048576).toFixed(1) + " GB"
        }
        const swTotal = parseInt(data.swap_total || "0", 10)
        const swFree = parseInt(data.swap_free || "0", 10)
        if (swTotal > 0) {
            const swUsed = swTotal - swFree
            swapRatio = swUsed / swTotal
            swapText = (swUsed / 1048576).toFixed(1) + " / " + (swTotal / 1048576).toFixed(1) + " GB"
        } else {
            swapRatio = 0
            swapText = "Off"
        }
        if (data.cpu) {
            const c = parseInt(data.cpu, 10)
            if (!isNaN(c)) {
                cpuRatio = c / 100
                cpuText = c + "%"
            }
        }
        cpuTemp = (data.cpu_temp || "").trim()
        cpuModel = (data.cpu_model || "").trim()
        if (data.load) {
            loadText = data.load
            const first = parseFloat(data.load)
            const cores = Math.max(1, parseInt(data.cores || "1", 10))
            loadRatio = isNaN(first) ? 0 : Math.min(1, first / cores)
            coresText = cores + " cores"
            if (cpuText === "–")
                cpuRatio = loadRatio
        }
        if (data.disk) {
            const p = data.disk.split("|")
            if (p.length >= 3) {
                diskRatio = (parseInt(String(p[2]).replace("%", ""), 10) || 0) / 100
                diskText = (p[0] / 1048576).toFixed(1) + " / " + (p[1] / 1048576).toFixed(1) + " GB"
            }
        }
        if (data.battery) {
            const cap = parseInt(data.battery, 10)
            hasBattery = true
            batteryRatio = cap / 100
            batteryStatus = (data.battery_status || "").trim()
            batteryText = cap + "%" + (batteryStatus ? " · " + batteryStatus : "")
        } else {
            hasBattery = false
            batteryText = "AC Power"
            batteryRatio = 0
        }
        const up = parseInt(data.uptime || "0", 10)
        if (up > 0) {
            const d = Math.floor(up / 86400)
            const h = Math.floor((up % 86400) / 3600)
            const m = Math.floor((up % 3600) / 60)
            uptimeText = (d > 0 ? d + "d " : "") + h + "h " + m + "m"
        }
        if (data.os)
            osName = data.os
        kernelText = (data.kernel || "").trim()
        netIface = (data.net_iface || "–").trim() || "–"
        netIp = (data.net_ip || "Offline").trim() || "Offline"

        weatherTemp = (data.weather_temp || "").trim()
        weatherFeels = (data.weather_feels || "").trim()
        weatherDesc = (data.weather_desc || "").trim()
        weatherLoc = (data.weather_loc || "").trim()
        weatherHumidity = (data.weather_humidity || "").trim()
        weatherWind = (data.weather_wind || "").trim()
        weatherUv = (data.weather_uv || "").trim()
        weatherPressure = (data.weather_pressure || "").trim()
        weatherSunrise = (data.weather_sunrise || "").trim()
        weatherSunset = (data.weather_sunset || "").trim()
        weatherAqi = (data.weather_aqi || "").trim()

        const fcRaw = (data.weather_forecast || "").trim()
        if (fcRaw.length > 0) {
            const items = fcRaw.split(";")
            const parsed = []
            for (let i = 0; i < items.length; i++) {
                const cols = items[i].split("|")
                if (cols.length >= 4) {
                    parsed.push({
                        label: cols[0],
                        min: cols[1],
                        max: cols[2],
                        code: cols[3]
                    })
                }
            }
            weatherForecast = parsed
        } else {
            weatherForecast = []
        }

        mediaTitle = (data.media_title || "").trim()
        mediaArtist = (data.media_artist || "").trim()
        mediaAlbum = (data.media_album || "").trim()
        mediaArt = (data.media_art || "").trim()
        mediaStatus = (data.media_status || "").trim()
        const pos = parseFloat(data.media_pos || "0")
        const lenRaw = parseFloat(data.media_len || "0")
        mediaPos = isNaN(pos) ? 0 : pos
        mediaPosAnchor = mediaPos
        mediaPosAnchorMs = Date.now()
        mediaLen = isNaN(lenRaw) ? 0 : lenRaw / 1000000
        hasMedia = mediaTitle.length > 0 || mediaArtist.length > 0 || mediaStatus.length > 0
        if (!hasMedia) {
            mediaTitle = ""
            mediaArtist = ""
            mediaAlbum = ""
            mediaArt = ""
            mediaStatus = ""
            mediaPos = 0
            mediaPosAnchor = 0
            mediaLen = 0
        }
        const nextKey = mediaArtist + "\0" + mediaTitle
        if (nextKey !== lyricsKey) {
            lyricsKey = nextKey
            fetchLyrics(false)
        }
        updateActiveLyric()
    }

    function fetchLyrics(force) {
        if (!hasMedia || mediaTitle.length === 0) {
            lyricsMode = "idle"
            lyricsCached = false
            lyricsLines = []
            activeLyricIdx = -1
            return
        }
        lyricsMode = "loading"
        lyricsCached = false
        lyricsLines = []
        activeLyricIdx = -1
        const cmd = ["python3", Quickshell.shellPath("lyrics.py"), mediaArtist, mediaTitle]
        if (force)
            cmd.push("--force")
        lyricsProc.targetKey = mediaArtist + "\0" + mediaTitle
        lyricsProc.command = cmd
        lyricsProc.running = false
        lyricsProc.running = true
    }

    function updateActiveLyric() {
        if (lyricsMode !== "synced" || !lyricsLines || lyricsLines.length === 0) {
            if (activeLyricIdx !== -1)
                activeLyricIdx = -1
            return
        }
        const pos = mediaPos
        let idx = -1
        for (let i = 0; i < lyricsLines.length; i++) {
            if (pos + 0.15 >= lyricsLines[i].ts)
                idx = i
            else
                break
        }
        if (idx !== activeLyricIdx)
            activeLyricIdx = idx
    }

    function mediaCmd(cmd) {
        mediaCtl.command = ["playerctl", cmd]
        mediaCtl.running = true
        mediaPoll.restart()
    }

    function mediaSeek(sec) {
        const clamped = mediaLen > 0 ? Math.max(0, Math.min(mediaLen, sec)) : Math.max(0, sec)
        mediaPos = clamped
        mediaPosAnchor = clamped
        mediaPosAnchorMs = Date.now()
        updateActiveLyric()
        mediaCtl.command = ["playerctl", "position", clamped.toFixed(2)]
        mediaCtl.running = true
        mediaPoll.restart()
    }

    Timer {
        interval: 100
        running: root.opened && root.hasMedia && root.mediaStatus === "Playing"
        repeat: true
        onTriggered: {
            if (root.mediaPosAnchorMs > 0) {
                let p = root.mediaPosAnchor + Math.max(0, (Date.now() - root.mediaPosAnchorMs) / 1000.0)
                if (root.mediaLen > 0)
                    p = Math.min(p, root.mediaLen)
                root.mediaPos = p
                root.updateActiveLyric()
            }
        }
    }

    Timer {
        interval: 1000
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: root.now = new Date()
    }

    Timer {
        id: mediaPoll
        interval: 350
        repeat: false
        onTriggered: root.refresh()
    }

    Timer {
        interval: 2000
        running: root.opened
        repeat: true
        triggeredOnStart: true
        onTriggered: root.refresh()
    }

    Process {
        id: statusProc
        command: ["/bin/sh", Quickshell.shellPath("status.sh")]
        stdout: StdioCollector {
            onStreamFinished: {
                const data = {}
                const lines = text.split("\n")
                for (let i = 0; i < lines.length; i++) {
                    const idx = lines[i].indexOf("=")
                    if (idx > 0)
                        data[lines[i].slice(0, idx)] = lines[i].slice(idx + 1)
                }
                root.applyStats(data)
            }
        }
    }

    Process {
        id: mediaCtl
        command: ["playerctl", "status"]
    }

    Process {
        id: lyricsProc
        property string targetKey: ""
        stdout: StdioCollector {
            onStreamFinished: {
                if (lyricsProc.targetKey !== root.lyricsKey)
                    return
                try {
                    const obj = JSON.parse(text)
                    root.lyricsMode = obj.mode || "empty"
                    root.lyricsCached = !!obj.cached
                    root.lyricsLines = obj.lines || []
                    root.activeLyricIdx = -1
                    root.updateActiveLyric()
                } catch (e) {
                    root.lyricsMode = "error"
                    root.lyricsCached = false
                    root.lyricsLines = []
                    root.activeLyricIdx = -1
                }
            }
        }
    }

    // ---- Reusable expressive Caelestia animations ----
    component SpatialAnim: NumberAnimation {
        duration: root.durSpatial
        easing.type: Easing.BezierSpline
        easing.bezierCurve: root.curveSpatial
    }
    component EffectsAnim: NumberAnimation {
        duration: root.durEffects
        easing.type: Easing.BezierSpline
        easing.bezierCurve: root.curveEffects
    }

    // ---- Reusable RPG bento card ----
    component RpgCard: Rectangle {
        id: card
        property string title: ""
        property string glyph: ""
        property int padding: 14
        property bool clickable: false
        signal clicked()
        default property alias content: body.data
        radius: 20
        color: cardHover.containsMouse && clickable ? "#f02c231a" : "#e8241d16"
        border.width: 1
        border.color: cardHover.containsMouse && clickable ? "#99f5bf56" : "#5cb68064"
        Behavior on color { ColorAnimation { duration: 150 } }
        Behavior on border.color { ColorAnimation { duration: 150 } }

        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.leftMargin: 18
            anchors.rightMargin: 18
            anchors.topMargin: 1
            height: 1
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0.0; color: "#00f5bf56" }
                GradientStop { position: 0.5; color: "#77f5bf56" }
                GradientStop { position: 1.0; color: "#00f5bf56" }
            }
        }

        MouseArea {
            id: cardHover
            anchors.fill: parent
            enabled: card.clickable
            hoverEnabled: card.clickable
            cursorShape: card.clickable ? Qt.PointingHandCursor : Qt.ArrowCursor
            onClicked: card.clicked()
        }

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: card.padding
            spacing: 8

            RowLayout {
                visible: card.title.length > 0
                spacing: 6
                Text {
                    text: card.glyph
                    color: root.cAccent
                    font.family: root.fMono
                    font.pixelSize: 12
                }
                Text {
                    text: card.title.toUpperCase()
                    color: root.cAccent
                    font.family: root.fTitle
                    font.pixelSize: 11
                    font.bold: true
                    font.letterSpacing: 1.4
                }
                Item { Layout.fillWidth: true }
            }

            Item {
                id: body
                Layout.fillWidth: true
                Layout.fillHeight: true
            }
        }
    }

    // ---- Circular RPG progress arc (supports full ring or Caelestia media sweep) ----
    component ArcProgress: Item {
        id: arc
        property real ratio: 0
        property real shown: Math.max(0, Math.min(1, ratio))
        property color arcColor: root.cAccent
        property color trackColor: "#3a2f25"
        property int strokeWidth: 5
        property real startAngle: -90
        property real sweepAngle: 359.9
        Behavior on shown { SpatialAnim { duration: 450 } }

        Shape {
            anchors.fill: parent
            preferredRendererType: Shape.CurveRenderer

            ShapePath {
                strokeWidth: arc.strokeWidth
                strokeColor: arc.trackColor
                fillColor: "transparent"
                capStyle: ShapePath.RoundCap
                PathAngleArc {
                    centerX: arc.width / 2
                    centerY: arc.height / 2
                    radiusX: Math.max(4, Math.min(arc.width, arc.height) / 2 - arc.strokeWidth / 2 - 2)
                    radiusY: radiusX
                    startAngle: arc.startAngle
                    sweepAngle: arc.sweepAngle
                }
            }
            ShapePath {
                strokeWidth: arc.strokeWidth
                strokeColor: arc.arcColor
                fillColor: "transparent"
                capStyle: ShapePath.RoundCap
                PathAngleArc {
                    centerX: arc.width / 2
                    centerY: arc.height / 2
                    radiusX: Math.max(4, Math.min(arc.width, arc.height) / 2 - arc.strokeWidth / 2 - 2)
                    radiusY: radiusX
                    startAngle: arc.startAngle
                    sweepAngle: arc.sweepAngle * arc.shown
                }
            }
        }
    }

    // ---- Round RPG button ----
    component RpgRoundButton: Rectangle {
        id: btn
        property string glyph: ""
        property int size: 36
        signal clicked()
        width: size
        height: size
        radius: size / 2
        color: hover.pressed ? "#55f5bf56" : (hover.containsMouse ? "#38f5bf56" : "#8a16120e")
        border.width: 1
        border.color: hover.containsMouse ? "#ccf5bf56" : "#66b68064"
        scale: hover.pressed ? 0.92 : 1.0
        Behavior on color { ColorAnimation { duration: 120 } }
        Behavior on border.color { ColorAnimation { duration: 120 } }
        Behavior on scale { SpatialAnim { duration: 220 } }

        Text {
            anchors.centerIn: parent
            text: btn.glyph
            color: root.cAccent
            font.family: root.fMono
            font.pixelSize: Math.round(btn.size * 0.36)
            font.bold: true
        }
        MouseArea {
            id: hover
            anchors.fill: parent
            enabled: btn.enabled
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: btn.clicked()
        }
    }

    IpcHandler {
        target: "dashboard"
        function toggle(): void { root.toggle() }
        function show(): void { root.open() }
        function hide(): void { root.close() }
        function setTab(idx: int): void {
            root.currentTab = Math.max(0, Math.min(3, idx))
            if (!root.opened) root.open()
        }
        function isOpen(): string { return root.opened ? "1" : "0" }
    }

    PanelWindow {
        id: win
        visible: root.opened || drawerWrapper.offsetScale < 0.995
        screen: Quickshell.screens.length > 0 ? Quickshell.screens[0] : null
        anchors.top: true
        anchors.bottom: true
        anchors.left: true
        anchors.right: true
        color: "transparent"
        exclusiveZone: 0
        WlrLayershell.namespace: "ronan-rpg-dashboard"
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.exclusionMode: ExclusionMode.Ignore
        WlrLayershell.keyboardFocus: root.opened ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None

        Item {
            anchors.fill: parent
            focus: root.opened
            Keys.onEscapePressed: root.close()
            Keys.onLeftPressed: root.currentTab = Math.max(0, root.currentTab - 1)
            Keys.onRightPressed: root.currentTab = Math.min(3, root.currentTab + 1)
            Keys.onPressed: event => {
                if (event.key === Qt.Key_1) root.currentTab = 0
                else if (event.key === Qt.Key_2) root.currentTab = 1
                else if (event.key === Qt.Key_3) root.currentTab = 2
                else if (event.key === Qt.Key_4) root.currentTab = 3
            }

            // Dim scrim; click outside closes the drawer
            Rectangle {
                anchors.fill: parent
                color: "#000000"
                opacity: root.opened ? 0.36 : 0
                Behavior on opacity { EffectsAnim {} }

                MouseArea {
                    anchors.fill: parent
                    onClicked: root.close()
                }
            }

            // ---- Caelestia Wrapper: top-anchored slide-down drawer ----
            Item {
                id: drawerWrapper

                property real offsetScale: root.opened ? 0 : 1
                Behavior on offsetScale { SpatialAnim {} }

                anchors.horizontalCenter: parent.horizontalCenter
                anchors.top: parent.top
                anchors.topMargin: 8 + (-height - 24) * offsetScale
                width: contentBox.width + 24
                height: contentBox.height + 22
                opacity: Math.max(0, 1 - offsetScale)

                // Golden Glass drawer shell
                Rectangle {
                    id: drawerBg
                    anchors.fill: parent
                    radius: 26
                    gradient: Gradient {
                        GradientStop { position: 0.0; color: "#f5262019" }
                        GradientStop { position: 0.55; color: "#f51a1510" }
                        GradientStop { position: 1.0; color: "#f5130f0c" }
                    }
                    border.width: 1.5
                    border.color: "#88f5bf56"

                    // Prevent clicks inside drawer from closing
                    MouseArea { anchors.fill: parent }

                    // Inner bronze filigree border
                    Rectangle {
                        anchors.fill: parent
                        anchors.margins: 5
                        radius: 21
                        color: "transparent"
                        border.width: 1
                        border.color: "#2eb68064"
                    }

                    // ---- Caelestia Content: Tabs + Flickable Horizontal Pages ----
                    ColumnLayout {
                        id: contentBox
                        anchors.centerIn: parent
                        spacing: 10

                        // ---- Caelestia Tabs.qml ----
                        Item {
                            id: tabsHeader
                            Layout.preferredWidth: viewWrapper.width
                            Layout.preferredHeight: tabRow.implicitHeight + 10

                            property int tabCount: 4
                            readonly property var tabDefs: [
                                { icon: "◈", label: "Dashboard" },
                                { icon: "♪", label: "Media" },
                                { icon: "⚡", label: "Performance" },
                                { icon: "☁", label: "Weather" }
                            ]

                            RowLayout {
                                id: tabRow
                                anchors.top: parent.top
                                anchors.left: parent.left
                                anchors.right: parent.right
                                spacing: 0

                                Repeater {
                                    model: tabsHeader.tabDefs
                                    delegate: Item {
                                        required property int index
                                        required property var modelData
                                        readonly property bool active: root.currentTab === index

                                        Layout.fillWidth: true
                                        Layout.preferredWidth: 1
                                        implicitHeight: 36

                                        Rectangle {
                                            anchors.fill: parent
                                            anchors.leftMargin: 6
                                            anchors.rightMargin: 6
                                            radius: 12
                                            color: tabMouse.containsMouse
                                                ? (active ? "#26f5bf56" : "#18f3efe2")
                                                : (active ? "#16f5bf56" : "transparent")
                                            Behavior on color { ColorAnimation { duration: 140 } }
                                        }

                                        Column {
                                            anchors.centerIn: parent
                                            spacing: 1
                                            Text {
                                                anchors.horizontalCenter: parent.horizontalCenter
                                                text: modelData.icon
                                                color: active ? root.cAccent : root.cMuted
                                                font.family: root.fMono
                                                font.pixelSize: 15
                                                Behavior on color { ColorAnimation { duration: 140 } }
                                            }
                                            Text {
                                                anchors.horizontalCenter: parent.horizontalCenter
                                                text: modelData.label
                                                color: active ? root.cAccent : root.cSub
                                                font.family: root.fTitle
                                                font.pixelSize: 11
                                                font.bold: active
                                                font.letterSpacing: 0.9
                                                Behavior on color { ColorAnimation { duration: 140 } }
                                            }
                                        }

                                        MouseArea {
                                            id: tabMouse
                                            anchors.fill: parent
                                            hoverEnabled: true
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: root.currentTab = index
                                            onWheel: wheel => {
                                                if (wheel.angleDelta.y < 0)
                                                    root.currentTab = Math.min(3, root.currentTab + 1)
                                                else if (wheel.angleDelta.y > 0)
                                                    root.currentTab = Math.max(0, root.currentTab - 1)
                                            }
                                        }
                                    }
                                }
                            }

                            // Sliding gold indicator bar (Caelestia Tabs.qml)
                            Item {
                                id: tabIndicatorWrap
                                anchors.top: tabRow.bottom
                                anchors.topMargin: 5
                                width: Math.max(48, (tabsHeader.width / 4) * 0.48)
                                height: 3
                                x: (tabsHeader.width / 4) * root.currentTab + ((tabsHeader.width / 4) - width) / 2
                                Behavior on x { SpatialAnim {} }
                                Behavior on width { SpatialAnim {} }

                                Rectangle {
                                    anchors.fill: parent
                                    radius: 2
                                    color: root.cAccent
                                }
                            }

                            // Separator line
                            Rectangle {
                                anchors.top: tabIndicatorWrap.bottom
                                anchors.topMargin: 2
                                anchors.left: parent.left
                                anchors.right: parent.right
                                height: 1
                                color: "#4db68064"
                            }
                        }

                        // ---- Caelestia ClipRect + Flickable ----
                        Item {
                            id: viewWrapper
                            clip: true

                            readonly property real targetW: pageView.currentItem ? pageView.currentItem.implicitWidth : 736
                            readonly property real targetH: pageView.currentItem ? pageView.currentItem.implicitHeight : 320
                            width: targetW
                            height: targetH
                            Behavior on width { SpatialAnim {} }
                            Behavior on height { SpatialAnim {} }

                            Flickable {
                                id: pageView
                                anchors.fill: parent
                                flickableDirection: Flickable.HorizontalFlick
                                contentWidth: pagesRow.implicitWidth
                                contentHeight: pagesRow.implicitHeight
                                interactive: true

                                readonly property Item currentItem: pageRepeater.itemAt(root.currentTab)
                                contentX: currentItem ? currentItem.x : 0
                                Behavior on contentX { SpatialAnim {} }

                                onDragEnded: {
                                    if (!currentItem) return
                                    const dx = contentX - currentItem.x
                                    if (dx > currentItem.width / 10)
                                        root.currentTab = Math.min(3, root.currentTab + 1)
                                    else if (dx < -currentItem.width / 10)
                                        root.currentTab = Math.max(0, root.currentTab - 1)
                                }

                                Row {
                                    id: pagesRow
                                    spacing: 0

                                    Repeater {
                                        id: pageRepeater
                                        model: [tabDash, tabMedia, tabPerf, tabWeather]
                                        delegate: Loader {
                                            required property int index
                                            required property var modelData
                                            sourceComponent: modelData
                                            active: true
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    // =========================================================================
    // TAB 0: DASHBOARD BENTO GRID (Caelestia Dash.qml)
    // =========================================================================
    Component {
        id: tabDash
        Item {
            implicitWidth: dashGrid.implicitWidth
            implicitHeight: dashGrid.implicitHeight

            GridLayout {
                id: dashGrid
                columns: 6
                rowSpacing: 10
                columnSpacing: 10

                // Row 0, Col 0..1: SmallWeather (click -> Weather tab)
                RpgCard {
                    Layout.row: 0
                    Layout.column: 0
                    Layout.columnSpan: 2
                    Layout.preferredWidth: 220
                    Layout.preferredHeight: 114
                    padding: 12
                    clickable: true
                    onClicked: root.currentTab = 3

                    RowLayout {
                        anchors.fill: parent
                        spacing: 10

                        Text {
                            text: root.weatherGlyph(root.weatherDesc)
                            color: root.cAccent
                            font.family: root.fMono
                            font.pixelSize: 34
                            Layout.alignment: Qt.AlignVCenter
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            Layout.alignment: Qt.AlignVCenter
                            spacing: 2

                            Text {
                                text: root.weatherTemp.length > 0 ? root.weatherTemp + "°C" : "--°C"
                                color: root.cTextBright
                                font.family: root.fTitle
                                font.pixelSize: 22
                                font.bold: true
                            }
                            Text {
                                Layout.fillWidth: true
                                text: root.weatherDesc.length > 0 ? root.weatherDesc : "Cuaca belum dimuat"
                                color: root.cSub
                                font.family: root.fTitle
                                font.pixelSize: 11
                                elide: Text.ElideRight
                                maximumLineCount: 2
                                wrapMode: Text.WordWrap
                            }
                            Text {
                                Layout.fillWidth: true
                                text: (root.weatherLoc || "wttr.in") + " · klik detail"
                                color: root.cMuted
                                font.family: root.fTitle
                                font.pixelSize: 9
                                elide: Text.ElideRight
                            }
                        }
                    }
                }

                // Row 0, Col 2..4: User Profile (Caelestia User.qml)
                RpgCard {
                    Layout.row: 0
                    Layout.column: 2
                    Layout.columnSpan: 3
                    Layout.preferredWidth: 310
                    Layout.preferredHeight: 114
                    padding: 12

                    RowLayout {
                        anchors.fill: parent
                        spacing: 12

                        Item {
                            width: 72
                            height: 72
                            Layout.alignment: Qt.AlignVCenter

                            Rectangle {
                                anchors.fill: parent
                                radius: width / 2
                                color: "#3316120e"
                            }
                            Image {
                                id: avatarImg
                                anchors.fill: parent
                                anchors.margins: 4
                                source: "file://" + root.avatarCirclePath
                                fillMode: Image.PreserveAspectCrop
                                asynchronous: true
                                smooth: true
                                visible: status === Image.Ready
                            }
                            Text {
                                anchors.centerIn: parent
                                text: "◆"
                                color: root.cAccent
                                font.family: root.fMono
                                font.pixelSize: 26
                                visible: avatarImg.status !== Image.Ready
                            }
                            Rectangle {
                                anchors.fill: parent
                                radius: width / 2
                                color: "transparent"
                                border.width: 2
                                border.color: "#ccf5bf56"
                            }
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            Layout.alignment: Qt.AlignVCenter
                            spacing: 4

                            Text {
                                Layout.fillWidth: true
                                text: root.userName
                                color: root.cTextBright
                                font.family: root.fTitle
                                font.pixelSize: 16
                                font.bold: true
                                elide: Text.ElideRight
                            }
                            Text {
                                Layout.fillWidth: true
                                text: "niri · " + root.osName
                                color: root.cSub
                                font.family: root.fTitle
                                font.pixelSize: 11
                                elide: Text.ElideRight
                            }
                            Rectangle {
                                width: upTxt.implicitWidth + 18
                                height: 22
                                radius: 11
                                color: "#26b68064"
                                border.width: 1
                                border.color: "#59b68064"
                                Text {
                                    id: upTxt
                                    anchors.centerIn: parent
                                    text: "◷  up " + root.uptimeText
                                    color: root.cText
                                    font.family: root.fMono
                                    font.pixelSize: 10
                                }
                            }
                        }
                    }
                }

                // Row 1, Col 0: Vertical DateTime (Caelestia DateTime.qml)
                RpgCard {
                    Layout.row: 1
                    Layout.column: 0
                    Layout.preferredWidth: 92
                    Layout.preferredHeight: 196
                    padding: 6

                    Column {
                        anchors.centerIn: parent
                        spacing: 0
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: root.clockHour
                            color: root.cTextBright
                            font.family: root.fMono
                            font.pixelSize: 24
                            font.bold: true
                        }
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: "◆"
                            color: root.cAccent
                            font.family: root.fMono
                            font.pixelSize: 7
                        }
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: root.clockMinute
                            color: root.cTextBright
                            font.family: root.fMono
                            font.pixelSize: 24
                            font.bold: true
                        }
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: "◆"
                            color: root.cAccent
                            font.family: root.fMono
                            font.pixelSize: 7
                        }
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: root.clockSecond
                            color: root.cAccent
                            font.family: root.fMono
                            font.pixelSize: 18
                            font.bold: true
                        }
                        Rectangle {
                            anchors.horizontalCenter: parent.horizontalCenter
                            width: 52
                            height: 1
                            color: "#66b68064"
                        }
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: root.dayName
                            color: root.cSub
                            font.family: root.fTitle
                            font.pixelSize: 10
                            font.bold: true
                        }
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: root.now.getDate() + "/" + (root.now.getMonth() + 1) + "/" + root.now.getFullYear()
                            color: root.cMuted
                            font.family: root.fMono
                            font.pixelSize: 9
                        }
                    }
                }

                // Row 1, Col 1..3: Calendar (Caelestia Calendar.qml)
                RpgCard {
                    Layout.row: 1
                    Layout.column: 1
                    Layout.columnSpan: 3
                    Layout.preferredWidth: 336
                    Layout.preferredHeight: 196
                    padding: 10

                    ColumnLayout {
                        anchors.fill: parent
                        spacing: 4

                        RowLayout {
                            Layout.fillWidth: true
                            RpgRoundButton { glyph: "◀"; size: 24; onClicked: root.prevMonth() }
                            Item {
                                Layout.fillWidth: true
                                height: 24
                                Text {
                                    anchors.centerIn: parent
                                    text: root.calTitle
                                    color: root.cAccent
                                    font.family: root.fTitle
                                    font.pixelSize: 12
                                    font.bold: true
                                    font.letterSpacing: 1.2
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: root.resetMonth()
                                }
                            }
                            RpgRoundButton { glyph: "▶"; size: 24; onClicked: root.nextMonth() }
                        }

                        DayOfWeekRow {
                            Layout.fillWidth: true
                            locale: root.localeId
                            spacing: 0
                            delegate: Text {
                                required property var model
                                horizontalAlignment: Text.AlignHCenter
                                text: model.shortName
                                color: (model.day === 0 || model.day === 6) ? root.cBronze : root.cSub
                                font.family: root.fTitle
                                font.pixelSize: 10
                                font.bold: true
                            }
                        }

                        Item {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            MonthGrid {
                                id: monthGrid
                                anchors.fill: parent
                                month: root.calMonth
                                year: root.calYear
                                locale: root.localeId
                                spacing: 0

                                delegate: Item {
                                    id: dayCell
                                    required property var model
                                    Rectangle {
                                        anchors.centerIn: parent
                                        width: 20
                                        height: 20
                                        radius: 10
                                        color: dayCell.model.today ? "#38f5bf56" : "transparent"
                                        border.width: dayCell.model.today ? 1 : 0
                                        border.color: "#ccf5bf56"
                                        Text {
                                            anchors.centerIn: parent
                                            text: "" + dayCell.model.day
                                            color: dayCell.model.today ? root.cAccent
                                                : (dayCell.model.month === monthGrid.month ? root.cText : root.cMuted)
                                            opacity: dayCell.model.month === monthGrid.month ? 1 : 0.35
                                            font.family: root.fMono
                                            font.pixelSize: 11
                                            font.bold: dayCell.model.today
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                // Row 1, Col 4: Resources (Caelestia Resources.qml, click -> Performance tab)
                RpgCard {
                    Layout.row: 1
                    Layout.column: 4
                    Layout.preferredWidth: 92
                    Layout.preferredHeight: 196
                    padding: 6
                    clickable: true
                    onClicked: root.currentTab = 2

                    ColumnLayout {
                        anchors.centerIn: parent
                        spacing: 7

                        Repeater {
                            model: [
                                { label: "CPU", val: root.cpuRatio, txt: root.cpuText, col: root.cAccent },
                                { label: "RAM", val: root.memRatio, txt: Math.round(root.memRatio * 100) + "%", col: root.cBronze },
                                { label: "DSK", val: root.diskRatio, txt: Math.round(root.diskRatio * 100) + "%", col: root.cGreen }
                            ]
                            delegate: Item {
                                required property var modelData
                                Layout.alignment: Qt.AlignHCenter
                                width: 54
                                height: 54
                                ArcProgress {
                                    anchors.fill: parent
                                    ratio: modelData.val
                                    arcColor: modelData.col
                                    strokeWidth: 4
                                }
                                Column {
                                    anchors.centerIn: parent
                                    Text {
                                        anchors.horizontalCenter: parent.horizontalCenter
                                        text: modelData.txt
                                        color: root.cTextBright
                                        font.family: root.fMono
                                        font.pixelSize: 10
                                        font.bold: true
                                    }
                                    Text {
                                        anchors.horizontalCenter: parent.horizontalCenter
                                        text: modelData.label
                                        color: root.cSub
                                        font.family: root.fTitle
                                        font.pixelSize: 8
                                        font.bold: true
                                    }
                                }
                            }
                        }
                    }
                }

                // Row 0..1, Col 5: Mini Media (Caelestia dash/Media.qml with arc progress around cover)
                RpgCard {
                    Layout.row: 0
                    Layout.column: 5
                    Layout.rowSpan: 2
                    Layout.preferredWidth: 188
                    Layout.preferredHeight: 320
                    padding: 12

                    ColumnLayout {
                        anchors.fill: parent
                        spacing: 6

                        // Circular cover with Caelestia 180° top progress arc
                        Item {
                            Layout.alignment: Qt.AlignHCenter
                            width: 128
                            height: 128

                            ArcProgress {
                                anchors.fill: parent
                                ratio: root.mediaRatio
                                arcColor: root.cAccent
                                strokeWidth: 4
                                startAngle: -180
                                sweepAngle: 180
                            }

                            ClippingWrapperRectangle {
                                anchors.centerIn: parent
                                width: 106
                                height: 106
                                radius: 53
                                color: "#3316120e"
                                border.width: 1
                                border.color: "#66b68064"

                                Item {
                                    implicitWidth: 106
                                    implicitHeight: 106
                                    Image {
                                        id: dashCover
                                        anchors.fill: parent
                                        source: root.mediaArt
                                        fillMode: Image.PreserveAspectCrop
                                        asynchronous: true
                                        smooth: true
                                        visible: status === Image.Ready
                                    }
                                    Text {
                                        anchors.centerIn: parent
                                        text: "♪"
                                        color: root.cMuted
                                        font.family: root.fMono
                                        font.pixelSize: 40
                                        visible: dashCover.status !== Image.Ready
                                    }
                                }
                            }

                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: root.currentTab = 1
                            }
                        }

                        Text {
                            Layout.fillWidth: true
                            text: root.hasMedia ? (root.mediaTitle || "Tanpa judul") : "Tidak ada media"
                            color: root.cAccent
                            font.family: root.fTitle
                            font.pixelSize: 13
                            font.bold: true
                            horizontalAlignment: Text.AlignHCenter
                            elide: Text.ElideRight
                        }
                        Text {
                            Layout.fillWidth: true
                            text: root.hasMedia ? (root.mediaAlbum || "–") : "Putar musik untuk kontrol"
                            color: root.cMuted
                            font.family: root.fTitle
                            font.pixelSize: 10
                            horizontalAlignment: Text.AlignHCenter
                            elide: Text.ElideRight
                        }
                        Text {
                            Layout.fillWidth: true
                            text: root.hasMedia ? (root.mediaArtist || "–") : ""
                            color: root.cSub
                            font.family: root.fTitle
                            font.pixelSize: 11
                            horizontalAlignment: Text.AlignHCenter
                            elide: Text.ElideRight
                        }

                        Item { Layout.fillHeight: true }

                        RowLayout {
                            Layout.alignment: Qt.AlignHCenter
                            spacing: 8
                            RpgRoundButton {
                                glyph: "◀◀"; size: 30; enabled: root.hasMedia; opacity: root.hasMedia ? 1 : 0.4
                                onClicked: root.mediaCmd("previous")
                            }
                            RpgRoundButton {
                                glyph: root.mediaStatus === "Playing" ? "❚❚" : "▶"; size: 38; enabled: root.hasMedia; opacity: root.hasMedia ? 1 : 0.4
                                onClicked: root.mediaCmd("play-pause")
                            }
                            RpgRoundButton {
                                glyph: "▶▶"; size: 30; enabled: root.hasMedia; opacity: root.hasMedia ? 1 : 0.4
                                onClicked: root.mediaCmd("next")
                            }
                        }
                    }
                }
            }
        }
    }

    // =========================================================================
    // TAB 1: MEDIA PLAYER, VISUALISER & REAL-TIME LYRICS
    // =========================================================================
    Component {
        id: tabMedia
        Item {
            implicitWidth: 780
            implicitHeight: 280

            RowLayout {
                anchors.fill: parent
                spacing: 14

                // Left: CoverVisualiser (radial animated bars + circular cover)
                RpgCard {
                    Layout.preferredWidth: 204
                    Layout.fillHeight: true
                    padding: 8

                    Item {
                        anchors.fill: parent

                        Repeater {
                            model: 24
                            delegate: Rectangle {
                                id: visBar
                                required property int index
                                readonly property real angleDeg: index * 15
                                readonly property real baseH: root.mediaStatus === "Playing" ? (7 + (index % 5) * 3) : 4

                                width: 3
                                height: baseH
                                radius: 2
                                color: index % 2 === 0 ? root.cAccent : root.cBronze
                                opacity: root.mediaStatus === "Playing" ? 0.9 : 0.3
                                x: parent.width / 2 - width / 2
                                y: parent.height / 2 - 68 - height
                                transform: Rotation {
                                    origin.x: visBar.width / 2
                                    origin.y: 68 + visBar.height
                                    angle: visBar.angleDeg
                                }

                                SequentialAnimation on height {
                                    running: root.mediaStatus === "Playing" && root.opened && root.currentTab === 1
                                    loops: Animation.Infinite
                                    NumberAnimation {
                                        from: 4
                                        to: 11 + (visBar.index % 4) * 5
                                        duration: 240 + (visBar.index % 6) * 65
                                        easing.type: Easing.InOutSine
                                    }
                                    NumberAnimation {
                                        from: 11 + (visBar.index % 4) * 5
                                        to: 4
                                        duration: 240 + (visBar.index % 6) * 65
                                        easing.type: Easing.InOutSine
                                    }
                                }
                            }
                        }

                        ClippingWrapperRectangle {
                            anchors.centerIn: parent
                            width: 122
                            height: 122
                            radius: 61
                            color: "#3316120e"
                            border.width: 2
                            border.color: root.mediaStatus === "Playing" ? root.cAccent : "#66b68064"

                            Item {
                                implicitWidth: 122
                                implicitHeight: 122
                                Image {
                                    id: bigCover
                                    anchors.fill: parent
                                    source: root.mediaArt
                                    fillMode: Image.PreserveAspectCrop
                                    asynchronous: true
                                    smooth: true
                                    visible: status === Image.Ready
                                }
                                Text {
                                    anchors.centerIn: parent
                                    text: "♪"
                                    color: root.cMuted
                                    font.family: root.fMono
                                    font.pixelSize: 46
                                    visible: bigCover.status !== Image.Ready
                                }
                            }
                        }
                    }
                }

                // Middle: Details + Seekable Progress + Controls
                RpgCard {
                    Layout.preferredWidth: 266
                    Layout.fillHeight: true
                    title: "Now Playing"
                    glyph: "♪"
                    padding: 16

                    ColumnLayout {
                        anchors.fill: parent
                        spacing: 10

                        Rectangle {
                            width: statusLbl.implicitWidth + 18
                            height: 22
                            radius: 11
                            color: root.mediaStatus === "Playing" ? "#33f5bf56" : "#26b68064"
                            border.width: 1
                            border.color: root.mediaStatus === "Playing" ? root.cAccent : "#66b68064"
                            Text {
                                id: statusLbl
                                anchors.centerIn: parent
                                text: root.hasMedia ? (root.mediaStatus || "Ready") : "Idle"
                                color: root.mediaStatus === "Playing" ? root.cAccent : root.cSub
                                font.family: root.fMono
                                font.pixelSize: 10
                                font.bold: true
                            }
                        }

                        Text {
                            Layout.fillWidth: true
                            text: root.hasMedia ? (root.mediaTitle || "Tanpa Judul") : "Tidak ada media yang sedang diputar"
                            color: root.cTextBright
                            font.family: root.fTitle
                            font.pixelSize: 16
                            font.bold: true
                            maximumLineCount: 2
                            wrapMode: Text.WordWrap
                            elide: Text.ElideRight
                        }
                        Text {
                            Layout.fillWidth: true
                            text: root.hasMedia ? ((root.mediaArtist || "Unknown Artist") + (root.mediaAlbum ? "  ·  " + root.mediaAlbum : "")) : "Buka Spotify / YouTube / player MPRIS lainnya"
                            color: root.cSub
                            font.family: root.fTitle
                            font.pixelSize: 12
                            elide: Text.ElideRight
                        }

                        Item { Layout.fillHeight: true }

                        // Seekable progress bar
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 5

                            Rectangle {
                                id: seekTrack
                                Layout.fillWidth: true
                                height: 7
                                radius: 4
                                color: "#3a2f25"
                                border.width: 1
                                border.color: "#44b68064"
                                Rectangle {
                                    width: parent.width * root.mediaRatio
                                    height: parent.height
                                    radius: 4
                                    color: root.cAccent
                                    Behavior on width { NumberAnimation { duration: 120 } }
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    anchors.topMargin: -5
                                    anchors.bottomMargin: -5
                                    enabled: root.hasMedia && root.mediaLen > 0
                                    cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                                    onClicked: function(mouse) {
                                        const ratio = Math.max(0, Math.min(1, mouse.x / width))
                                        root.mediaSeek(ratio * root.mediaLen)
                                    }
                                }
                            }
                            RowLayout {
                                Layout.fillWidth: true
                                Text {
                                    text: root.mediaTimeText
                                    color: root.cMuted
                                    font.family: root.fMono
                                    font.pixelSize: 11
                                }
                                Item { Layout.fillWidth: true }
                            }
                        }

                        // Controls
                        RowLayout {
                            Layout.alignment: Qt.AlignLeft
                            spacing: 10
                            RpgRoundButton {
                                glyph: "◀◀"; size: 34; enabled: root.hasMedia; opacity: root.hasMedia ? 1 : 0.4
                                onClicked: root.mediaCmd("previous")
                            }
                            RpgRoundButton {
                                glyph: root.mediaStatus === "Playing" ? "❚❚" : "▶"; size: 42; enabled: root.hasMedia; opacity: root.hasMedia ? 1 : 0.4
                                onClicked: root.mediaCmd("play-pause")
                            }
                            RpgRoundButton {
                                glyph: "▶▶"; size: 34; enabled: root.hasMedia; opacity: root.hasMedia ? 1 : 0.4
                                onClicked: root.mediaCmd("next")
                            }
                        }
                    }
                }

                // Right: Real-Time Synced Lyrics (LRCLIB)
                RpgCard {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    padding: 14

                    ColumnLayout {
                        anchors.fill: parent
                        spacing: 8

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 6

                            Text {
                                text: "♪"
                                color: root.cAccent
                                font.family: root.fMono
                                font.pixelSize: 12
                            }
                            Text {
                                text: "LYRICS"
                                color: root.cAccent
                                font.family: root.fMono
                                font.pixelSize: 10
                                font.bold: true
                                font.letterSpacing: 1.5
                            }
                            Item { Layout.fillWidth: true }
                            Rectangle {
                                width: lrcBadge.implicitWidth + 14
                                height: 20
                                radius: 10
                                color: root.lyricsMode === "synced" ? "#2ef5bf56" : "#22b68064"
                                border.width: 1
                                border.color: root.lyricsMode === "synced" ? "#88f5bf56" : "#44b68064"
                                Text {
                                    id: lrcBadge
                                    anchors.centerIn: parent
                                    text: {
                                        if (root.lyricsMode === "synced")
                                            return "SINKRON" + (root.lyricsCached ? " · CACHE" : "")
                                        if (root.lyricsMode === "plain")
                                            return "PLAIN" + (root.lyricsCached ? " · CACHE" : "")
                                        if (root.lyricsMode === "loading")
                                            return "MEMUAT..."
                                        if (root.lyricsMode === "error")
                                            return "GAGAL"
                                        if (root.lyricsMode === "empty")
                                            return "TIDAK ADA"
                                        return "LRCLIB"
                                    }
                                    color: root.lyricsMode === "synced" ? root.cAccent : root.cSub
                                    font.family: root.fMono
                                    font.pixelSize: 9
                                    font.bold: true
                                }
                            }
                            Rectangle {
                                width: 22
                                height: 22
                                radius: 11
                                color: reloadHover.containsMouse ? "#3df5bf56" : "#22b68064"
                                border.width: 1
                                border.color: reloadHover.containsMouse ? root.cAccent : "#44b68064"
                                visible: root.hasMedia
                                Text {
                                    anchors.centerIn: parent
                                    text: "↻"
                                    color: root.cText
                                    font.family: root.fMono
                                    font.pixelSize: 12
                                }
                                MouseArea {
                                    id: reloadHover
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: root.fetchLyrics(true)
                                }
                            }
                        }

                        // Synced / Plain scrollable lyrics list
                        Item {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            clip: true

                            ListView {
                                id: lyricsView
                                anchors.fill: parent
                                spacing: 6
                                model: root.lyricsLines
                                visible: root.lyricsLines && root.lyricsLines.length > 0
                                boundsBehavior: Flickable.StopAtBounds
                                highlightMoveDuration: 260

                                Connections {
                                    target: root
                                    function onActiveLyricIdxChanged() {
                                        if (root.activeLyricIdx >= 0 && root.lyricsMode === "synced") {
                                            lyricsView.positionViewAtIndex(root.activeLyricIdx, ListView.Center)
                                        }
                                    }
                                    function onLyricsLinesChanged() {
                                        lyricsView.contentY = 0
                                        if (root.activeLyricIdx >= 0 && root.lyricsMode === "synced") {
                                            lyricsView.positionViewAtIndex(root.activeLyricIdx, ListView.Center)
                                        }
                                    }
                                }

                                Behavior on contentY {
                                    NumberAnimation {
                                        duration: 320
                                        easing.type: Easing.BezierSpline
                                        easing.bezierCurve: root.curveEffects
                                    }
                                }

                                delegate: Item {
                                    id: lrcRow
                                    required property int index
                                    required property var modelData
                                    readonly property bool isActive: root.lyricsMode === "synced" && index === root.activeLyricIdx
                                    readonly property bool isPast: root.lyricsMode === "synced" && root.activeLyricIdx >= 0 && index < root.activeLyricIdx

                                    width: lyricsView.width
                                    height: lrcTxt.implicitHeight + 6

                                    Rectangle {
                                        anchors.left: parent.left
                                        anchors.top: parent.top
                                        anchors.bottom: parent.bottom
                                        anchors.topMargin: 2
                                        anchors.bottomMargin: 2
                                        width: 3
                                        radius: 2
                                        color: root.cAccent
                                        visible: lrcRow.isActive
                                    }

                                    Text {
                                        id: lrcTxt
                                        anchors.left: parent.left
                                        anchors.right: parent.right
                                        anchors.verticalCenter: parent.verticalCenter
                                        anchors.leftMargin: lrcRow.isActive ? 10 : 2
                                        anchors.rightMargin: 4
                                        text: lrcRow.modelData.text || "♪"
                                        wrapMode: Text.WordWrap
                                        font.family: root.fTitle
                                        font.pixelSize: lrcRow.isActive ? 13 : 11
                                        font.bold: lrcRow.isActive
                                        color: lrcRow.isActive ? root.cAccent : (lrcRow.isPast ? root.cMuted : root.cSub)
                                        opacity: lrcRow.isActive ? 1.0 : (lrcRow.isPast ? 0.45 : 0.68)

                                        Behavior on color { ColorAnimation { duration: 180 } }
                                        Behavior on opacity { NumberAnimation { duration: 180 } }
                                        Behavior on anchors.leftMargin { NumberAnimation { duration: 180 } }
                                    }

                                    MouseArea {
                                        anchors.fill: parent
                                        enabled: root.lyricsMode === "synced" && lrcRow.modelData.ts >= 0
                                        cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                                        onClicked: root.mediaSeek(lrcRow.modelData.ts)
                                    }
                                }
                            }

                            // Empty / Loading / Idle placeholder
                            ColumnLayout {
                                anchors.centerIn: parent
                                width: parent.width - 16
                                spacing: 6
                                visible: !root.lyricsLines || root.lyricsLines.length === 0

                                Text {
                                    Layout.alignment: Qt.AlignHCenter
                                    text: root.lyricsMode === "error" ? "!" : "♪"
                                    color: root.cAccent
                                    font.family: root.fMono
                                    font.pixelSize: 24
                                    opacity: 0.8
                                }
                                Text {
                                    Layout.fillWidth: true
                                    horizontalAlignment: Text.AlignHCenter
                                    wrapMode: Text.WordWrap
                                    text: {
                                        if (root.lyricsMode === "loading")
                                            return "Mencari lirik sinkron..."
                                        if (root.lyricsMode === "error")
                                            return "Gagal memuat lirik dari LRCLIB"
                                        if (root.lyricsMode === "empty")
                                            return "Lirik belum tersedia di LRCLIB"
                                        return "Putar lagu untuk memuat lirik real-time"
                                    }
                                    color: root.cText
                                    font.family: root.fTitle
                                    font.pixelSize: 12
                                    font.bold: true
                                }
                                Text {
                                    Layout.fillWidth: true
                                    horizontalAlignment: Text.AlignHCenter
                                    wrapMode: Text.WordWrap
                                    text: root.hasMedia ? (root.mediaArtist + " — " + root.mediaTitle) : "Sumber: LRCLIB"
                                    color: root.cMuted
                                    font.family: root.fMono
                                    font.pixelSize: 10
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    // =========================================================================
    // TAB 2: PERFORMANCE (Caelestia Performance.qml)
    // =========================================================================
    Component {
        id: tabPerf
        Item {
            implicitWidth: 730
            implicitHeight: 292

            ColumnLayout {
                anchors.fill: parent
                spacing: 10

                // Top Row: 2 HeroCards (CPU + Memory)
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10

                    // CPU HeroCard
                    RpgCard {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 136
                        padding: 14

                        RowLayout {
                            anchors.fill: parent
                            spacing: 16

                            ColumnLayout {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                spacing: 4
                                Text {
                                    text: "⚡ CPU"
                                    color: root.cAccent
                                    font.family: root.fTitle
                                    font.pixelSize: 16
                                    font.bold: true
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: root.cpuModel || root.coresText || "Processor"
                                    color: root.cMuted
                                    font.family: root.fMono
                                    font.pixelSize: 10
                                    elide: Text.ElideRight
                                }
                                Item { Layout.fillHeight: true }
                                Text {
                                    text: "Temp: " + (root.cpuTemp.length > 0 ? root.cpuTemp + "°C" : "–") + "   ·   " + root.coresText
                                    color: root.cSub
                                    font.family: root.fMono
                                    font.pixelSize: 11
                                }
                                Text {
                                    text: "Load: " + root.loadText
                                    color: root.cSub
                                    font.family: root.fMono
                                    font.pixelSize: 11
                                }
                            }

                            Item {
                                width: 86
                                height: 86
                                Layout.alignment: Qt.AlignVCenter
                                ArcProgress {
                                    anchors.fill: parent
                                    ratio: root.cpuRatio
                                    arcColor: root.cAccent
                                    strokeWidth: 6
                                }
                                Text {
                                    anchors.centerIn: parent
                                    text: root.cpuText
                                    color: root.cTextBright
                                    font.family: root.fMono
                                    font.pixelSize: 15
                                    font.bold: true
                                }
                            }
                        }
                    }

                    // Memory HeroCard
                    RpgCard {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 136
                        padding: 14

                        RowLayout {
                            anchors.fill: parent
                            spacing: 16

                            ColumnLayout {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                spacing: 4
                                Text {
                                    text: "◈ MEMORY"
                                    color: root.cBronze
                                    font.family: root.fTitle
                                    font.pixelSize: 16
                                    font.bold: true
                                }
                                Text {
                                    text: "RAM Terpakai"
                                    color: root.cMuted
                                    font.family: root.fMono
                                    font.pixelSize: 10
                                }
                                Item { Layout.fillHeight: true }
                                Text {
                                    text: "RAM: " + root.memText
                                    color: root.cSub
                                    font.family: root.fMono
                                    font.pixelSize: 11
                                }
                                Text {
                                    text: "Swap: " + root.swapText
                                    color: root.cSub
                                    font.family: root.fMono
                                    font.pixelSize: 11
                                }
                            }

                            Item {
                                width: 86
                                height: 86
                                Layout.alignment: Qt.AlignVCenter
                                ArcProgress {
                                    anchors.fill: parent
                                    ratio: root.memRatio
                                    arcColor: root.cBronze
                                    strokeWidth: 6
                                }
                                Text {
                                    anchors.centerIn: parent
                                    text: Math.round(root.memRatio * 100) + "%"
                                    color: root.cTextBright
                                    font.family: root.fMono
                                    font.pixelSize: 15
                                    font.bold: true
                                }
                            }
                        }
                    }
                }

                // Bottom Row: Storage + Network + Battery Tank
                RowLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    spacing: 12

                    // StorageCard
                    RpgCard {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        title: "Storage (/)"
                        glyph: "▤"
                        padding: 14

                        ColumnLayout {
                            anchors.fill: parent
                            spacing: 8
                            Text {
                                text: root.diskText
                                color: root.cTextBright
                                font.family: root.fMono
                                font.pixelSize: 15
                                font.bold: true
                            }
                            Rectangle {
                                Layout.fillWidth: true
                                height: 8
                                radius: 4
                                color: "#3a2f25"
                                Rectangle {
                                    width: parent.width * Math.max(0, Math.min(1, root.diskRatio))
                                    height: parent.height
                                    radius: 4
                                    color: root.cGreen
                                    Behavior on width { SpatialAnim { duration: 450 } }
                                }
                            }
                            Item { Layout.fillHeight: true }
                            Text {
                                text: Math.round(root.diskRatio * 100) + "% terpakai"
                                color: root.cSub
                                font.family: root.fMono
                                font.pixelSize: 11
                            }
                        }
                    }

                    // Network / System Card
                    RpgCard {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        title: "Network & Realm"
                        glyph: "◎"
                        padding: 14

                        ColumnLayout {
                            anchors.fill: parent
                            spacing: 6
                            Text {
                                text: root.netIface + "  ·  " + root.netIp
                                color: root.cTextBright
                                font.family: root.fMono
                                font.pixelSize: 13
                                font.bold: true
                                elide: Text.ElideRight
                                Layout.fillWidth: true
                            }
                            Text {
                                text: "Kernel: " + (root.kernelText || "–")
                                color: root.cSub
                                font.family: root.fMono
                                font.pixelSize: 10
                                elide: Text.ElideRight
                                Layout.fillWidth: true
                            }
                            Item { Layout.fillHeight: true }
                            Text {
                                text: "Uptime: " + root.uptimeText
                                color: root.cAccent
                                font.family: root.fMono
                                font.pixelSize: 11
                            }
                        }
                    }

                    // BatteryTank (Caelestia BatteryTank.qml)
                    RpgCard {
                        Layout.preferredWidth: 190
                        Layout.fillHeight: true
                        title: "Power"
                        glyph: "✦"
                        padding: 14

                        RowLayout {
                            anchors.fill: parent
                            spacing: 12

                            Rectangle {
                                width: 34
                                Layout.fillHeight: true
                                radius: 10
                                color: "#3a2f25"
                                border.width: 1
                                border.color: "#66b68064"
                                clip: true

                                Rectangle {
                                    anchors.left: parent.left
                                    anchors.right: parent.right
                                    anchors.bottom: parent.bottom
                                    height: parent.height * (root.hasBattery ? Math.max(0.05, Math.min(1, root.batteryRatio)) : 1.0)
                                    color: root.hasBattery && root.batteryRatio < 0.2 ? root.cRed : root.cGreen
                                    Behavior on height { SpatialAnim { duration: 450 } }
                                }
                            }

                            ColumnLayout {
                                Layout.fillWidth: true
                                Layout.alignment: Qt.AlignVCenter
                                spacing: 4
                                Text {
                                    text: root.hasBattery ? Math.round(root.batteryRatio * 100) + "%" : "AC"
                                    color: root.cTextBright
                                    font.family: root.fMono
                                    font.pixelSize: 20
                                    font.bold: true
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: root.hasBattery ? (root.batteryStatus || "Battery") : "Plugged in"
                                    color: root.cSub
                                    font.family: root.fTitle
                                    font.pixelSize: 11
                                    elide: Text.ElideRight
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    // =========================================================================
    // TAB 3: WEATHER (Caelestia WeatherTab.qml)
    // =========================================================================
    Component {
        id: tabWeather
        Item {
            implicitWidth: 720
            implicitHeight: 308

            ColumnLayout {
                anchors.fill: parent
                spacing: 10

                // Header row
                RowLayout {
                    Layout.fillWidth: true
                    Column {
                        spacing: 2
                        Text {
                            text: root.weatherLoc || "Lokasi belum tersedia"
                            color: root.cTextBright
                            font.family: root.fTitle
                            font.pixelSize: 22
                            font.bold: true
                        }
                        Text {
                            text: root.dateText
                            color: root.cSub
                            font.family: root.fTitle
                            font.pixelSize: 11
                        }
                    }
                    Item { Layout.fillWidth: true }
                    Row {
                        spacing: 18
                        Column {
                            Text { text: "☀ Sunrise"; color: root.cMuted; font.family: root.fTitle; font.pixelSize: 10 }
                            Text { text: root.weatherSunrise || "–"; color: root.cAccent; font.family: root.fMono; font.pixelSize: 12; font.bold: true }
                        }
                        Column {
                            Text { text: "☾ Sunset"; color: root.cMuted; font.family: root.fTitle; font.pixelSize: 10 }
                            Text { text: root.weatherSunset || "–"; color: root.cBronze; font.family: root.fMono; font.pixelSize: 12; font.bold: true }
                        }
                    }
                }

                // Big hero weather banner
                RpgCard {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 90
                    padding: 12

                    RowLayout {
                        anchors.centerIn: parent
                        spacing: 16

                        Text {
                            text: root.weatherGlyph(root.weatherDesc)
                            color: root.cAccent
                            font.family: root.fMono
                            font.pixelSize: 44
                        }
                        Column {
                            spacing: 0
                            Text {
                                text: root.weatherTemp.length > 0 ? root.weatherTemp + "°C" : "--°C"
                                color: root.cTextBright
                                font.family: root.fTitle
                                font.pixelSize: 32
                                font.bold: true
                            }
                            Text {
                                text: root.weatherDesc || "Tidak ada data cuaca"
                                color: root.cSub
                                font.family: root.fTitle
                                font.pixelSize: 13
                            }
                        }
                    }
                }

                // Detail metrics row
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12

                    Repeater {
                        model: [
                            { label: "Feels Like", val: root.weatherFeels ? root.weatherFeels + "°C" : "–" },
                            { label: "Humidity", val: root.weatherHumidity ? root.weatherHumidity + "%" : "–" },
                            { label: "Wind", val: root.weatherWind ? root.weatherWind + " km/h" : "–" },
                            { label: "Pressure", val: root.weatherPressure ? root.weatherPressure + " hPa" : "–" },
                            { label: "AQI", val: root.weatherAqi || "–" }
                        ]
                        delegate: RpgCard {
                            required property var modelData
                            Layout.fillWidth: true
                            Layout.preferredHeight: 62
                            padding: 8
                            Column {
                                anchors.centerIn: parent
                                spacing: 2
                                Text {
                                    anchors.horizontalCenter: parent.horizontalCenter
                                    text: modelData.label
                                    color: root.cMuted
                                    font.family: root.fTitle
                                    font.pixelSize: 10
                                }
                                Text {
                                    anchors.horizontalCenter: parent.horizontalCenter
                                    text: modelData.val
                                    color: root.cTextBright
                                    font.family: root.fMono
                                    font.pixelSize: 14
                                    font.bold: true
                                }
                            }
                        }
                    }
                }

                // 5-day forecast strip
                RpgCard {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    padding: 10
                    visible: root.weatherForecast.length > 0

                    RowLayout {
                        anchors.fill: parent
                        spacing: 10
                        Repeater {
                            model: root.weatherForecast
                            delegate: Item {
                                required property var modelData
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                Column {
                                    anchors.centerIn: parent
                                    spacing: 2
                                    Text {
                                        anchors.horizontalCenter: parent.horizontalCenter
                                        text: modelData.label
                                        color: root.cSub
                                        font.family: root.fTitle
                                        font.pixelSize: 10
                                        font.bold: true
                                    }
                                    Text {
                                        anchors.horizontalCenter: parent.horizontalCenter
                                        text: root.weatherGlyph(modelData.code)
                                        color: root.cAccent
                                        font.family: root.fMono
                                        font.pixelSize: 18
                                    }
                                    Text {
                                        anchors.horizontalCenter: parent.horizontalCenter
                                        text: modelData.min + "° / " + modelData.max + "°"
                                        color: root.cTextBright
                                        font.family: root.fMono
                                        font.pixelSize: 11
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
