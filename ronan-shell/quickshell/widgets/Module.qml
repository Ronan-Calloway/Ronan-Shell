// Ronan Shell Desktop Widgets (Quickshell / QtQuick)
// Modern Warm Obsidian & Amber Glass desktop widgets on WlrLayer.Bottom.

import QtQuick
import QtQuick.Layouts
import QtQuick.Controls
import QtMultimedia
import Quickshell
import Quickshell.Io
import Quickshell.Wayland

Scope {
    id: root

    property var pointerBus: null

    // ---- Wallpaper-adaptive palette ----
    readonly property string palettePath: Quickshell.env("HOME") + "/.cache/ronan-shell/wallswitch-palette.json"
    readonly property string activeThemePath: Quickshell.env("HOME") + "/.cache/ronan-shell/active-theme.json"
    readonly property string settingsFilePath: Quickshell.env("HOME") + "/.config/ronan-shell/shell-settings.json"
    readonly property string widgetsDir: Quickshell.env("HOME") + "/.config/ronan-shell/quickshell/widgets"
    readonly property string dashboardDir: Quickshell.env("HOME") + "/.config/ronan-shell/quickshell/dashboard"
    readonly property string scriptsDir: Quickshell.env("HOME") + "/.config/ronan-shell/scripts"

    FileView {
        id: shellSettingsFile
        path: root.settingsFilePath
        watchChanges: true
        blockLoading: true
        printErrors: false
        onFileChanged: reload()
    }
    readonly property bool showVisualizer: {
        const raw = shellSettingsFile.text()
        if (!raw || raw.length === 0) return true
        try {
            const obj = JSON.parse(raw)
            if (obj && obj.widgets && obj.widgets.show_visualizer !== undefined) {
                return Boolean(obj.widgets.show_visualizer)
            }
        } catch (e) {}
        return true
    }

    FileView {
        id: paletteFile
        path: root.palettePath
        watchChanges: true
        blockLoading: true
        printErrors: false
        onFileChanged: reload()
    }

    FileView {
        id: activeThemeFile
        path: root.activeThemePath
        watchChanges: true
        blockLoading: true
        printErrors: false
        onFileChanged: reload()
    }

    readonly property var activeThemeObj: {
        const raw = activeThemeFile.text()
        if (!raw || raw.length === 0) return ({})
        try {
            const obj = JSON.parse(raw)
            return (obj && typeof obj === "object") ? obj : ({})
        } catch (e) {
            return ({})
        }
    }
    readonly property string activeThemeId: (activeThemeObj && typeof activeThemeObj.id === "string" && activeThemeObj.id.length > 0) ? activeThemeObj.id : "rayin-rpg"
    readonly property bool isRayinTheme: activeThemeId === "rayin-rpg"
    readonly property string widgetLayout: (activeThemeObj && typeof activeThemeObj.widget_layout === "string" && activeThemeObj.widget_layout.length > 0) ? activeThemeObj.widget_layout : ""
    readonly property bool isDrakeEditorial: widgetLayout === "drake-editorial"

    readonly property var pal: {
        const raw = paletteFile.text()
        if (!raw || raw.length === 0) return ({})
        try {
            const obj = JSON.parse(raw)
            return (obj && typeof obj === "object") ? obj : ({})
        } catch (e) {
            return ({})
        }
    }

    function palColor(key, fallback) {
        const v = root.pal ? root.pal[key] : undefined
        return (typeof v === "string" && v.length > 0) ? v : fallback
    }

    function mixColor(a, b, t) {
        return Qt.rgba(a.r + (b.r - a.r) * t, a.g + (b.g - a.g) * t, a.b + (b.b - a.b) * t, a.a + (b.a - a.a) * t)
    }

    function withAlpha(c, alpha) {
        return Qt.rgba(c.r, c.g, c.b, alpha)
    }

    readonly property color cBgDeep: palColor("surface", "#141210")
    readonly property color cBgCard: palColor("surface_container", "#1d1a16")
    readonly property color cBgCardSoft: palColor("surface_container_high", "#2a251e")
    readonly property color cText: palColor("on_surface", "#f5f1e6")
    readonly property color cSub: palColor("on_surface_variant", "#c4bba8")
    readonly property color cMuted: mixColor(cSub, cBgDeep, 0.45)
    readonly property color cAccent: palColor("primary", "#f5bf56")
    readonly property color cOnAccent: palColor("on_primary", "#141210")
    readonly property color cBronze: palColor("secondary", "#c9944a")
    readonly property color cTertiary: palColor("tertiary", "#ffe084")
    readonly property color cGreen: mixColor(cTertiary, "#8db580", 0.55)
    readonly property color cRed: "#e07a6f"

    readonly property color cCardBg: withAlpha(cBgDeep, 0.45)
    readonly property color cCardSoftBg: withAlpha(cBgCardSoft, 0.36)
    readonly property color cBorder: withAlpha(cAccent, 0.20)
    readonly property color cBorderSubtle: withAlpha(cText, 0.08)
    readonly property color cTrack: withAlpha(cText, 0.10)
    readonly property color cHover: withAlpha(cText, 0.08)

    readonly property string fSans: "Departure Mono"
    readonly property string fMono: "Departure Mono"

    // ---- Live state ----
    required property var mediaService
    property var systemService: null
    readonly property string mediaSource: mediaService.selectedSource
    readonly property var mediaPlayer: mediaService.globalPlayer
    readonly property var media: mediaService.snapshot(mediaPlayer)
    readonly property var mediaSources: mediaService.sources

    function selectMediaSource(source) {
        return mediaService.selectSource(source)
    }

    IpcHandler {
        target: "widget-media"
        function selectSource(source: string): bool {
            return root.selectMediaSource(source)
        }
        function snapshot(): string { return JSON.stringify(root.media) }
    }
    property var _fallbackStats: ({
        cpu: 0, gpu: 0, ram: 0, ram_used: 0, ram_total: 0,
        bat: 100, bat_status: "Full", temp: 0, uptime: "up 0m",
        disk_used: 0, disk_total: 0, disk_pct: 0,
        ip: "Offline", rx: "0 B/s", tx: "0 B/s", kernel: "",
        os_name: "Arch Linux", hostname: "Ronan-ArchLinux", wm: "Niri",
        procs: [], dbs: [],
        weather: { temp_c: "", desc: "", location: "" },
        holiday: { name: "", days: "" }
    })

    readonly property var stats: systemService ? ({
        cpu: systemService.cpuPct,
        gpu: systemService.gpuPct,
        ram: systemService.ramPct,
        ram_used: systemService.ramUsedGb,
        ram_total: systemService.ramTotalGb,
        zram_pct: systemService.zramPct,
        swap_pct: systemService.swapPct,
        has_zram: systemService.hasZram,
        has_swap: systemService.hasSwap,
        bat: systemService.batteryPct,
        bat_status: systemService.batteryStatus,
        temp: systemService.cpuTemp,
        uptime: systemService.uptimeText,
        disk_used: systemService.diskUsedGb,
        disk_total: systemService.diskTotalGb,
        disk_pct: systemService.diskPct,
        ip: systemService.ipAddress,
        rx: systemService.rxText,
        tx: systemService.txText,
        kernel: systemService.kernelVersion,
        os_name: systemService.osName,
        hostname: systemService.hostName,
        wm: systemService.wmName,
        procs: systemService.topProcs,
        dbs: systemService.distroboxes,
        weather: systemService.weather,
        holiday: systemService.holiday
    }) : _fallbackStats

    property var _fallbackCpuHistory: [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
    property var _fallbackRamHistory: [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
    readonly property var cpuHistory: systemService ? systemService.cpuHistory : _fallbackCpuHistory
    readonly property var ramHistory: systemService ? systemService.ramHistory : _fallbackRamHistory
    property var cavaBars: [4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4]

    readonly property bool isPlaying: media.status === "Playing"
    readonly property bool hasMedia: media.title.length > 0
    property var niriService: null
    readonly property bool desktopOccluded: niriService ? niriService.desktopOccluded : Boolean(stats.desktop_occluded)

    // ---- Synced Lyrics state ----
    readonly property string lyricsKey: media.artist + "\0" + media.title
    onLyricsKeyChanged: fetchLyrics()
    property string lyricsMode: "idle"   // idle | loading | synced | plain | none
    property var lyricsLines: []
    property int activeLyricIdx: -1
    readonly property real mediaPosition: media.position
    onMediaPositionChanged: updateActiveLyric()

    function updateActiveLyric() {
        if (lyricsMode !== "synced" || !lyricsLines || lyricsLines.length === 0) {
            if (activeLyricIdx !== -1) activeLyricIdx = -1
            return
        }
        const pos = mediaPosition
        let idx = -1
        for (let i = 0; i < lyricsLines.length; i++) {
            if (pos + 0.15 >= lyricsLines[i].ts) idx = i
            else break
        }
        if (idx !== activeLyricIdx) activeLyricIdx = idx
    }

    function fetchLyrics() {
        const title = media.title
        const artist = media.artist
        if (!title) {
            lyricsMode = "idle"
            lyricsLines = []
            activeLyricIdx = -1
            return
        }
        lyricsMode = "loading"
        lyricsLines = []
        activeLyricIdx = -1
        if (root.systemService) {
            const wantKey = lyricsKey
            root.systemService.fetchLyrics(artist, title, false, function(obj) {
                if (wantKey !== root.lyricsKey) return
                if (obj && obj.ok) {
                    root.lyricsMode = obj.mode || "none"
                    root.lyricsLines = Array.isArray(obj.lines) ? obj.lines : []
                    root.updateActiveLyric()
                } else {
                    root.lyricsMode = "none"
                    root.lyricsLines = []
                }
            })
            return
        }
        if (lyricsProc.running) return
        lyricsProc.targetKey = lyricsKey
        lyricsProc.command = ["python3", root.dashboardDir + "/lyrics.py", artist, title]
        lyricsProc.running = true
    }

    Process {
        id: lyricsProc
        property string targetKey: ""
        property string buf: ""
        onStarted: buf = ""
        stdout: SplitParser {
            splitMarker: ""
            onRead: data => { lyricsProc.buf += data }
        }
        onExited: (code, status) => {
            if (targetKey !== root.lyricsKey) {
                root.fetchLyrics()
                return
            }
            try {
                const obj = JSON.parse(buf)
                if (obj && obj.ok) {
                    root.lyricsMode = obj.mode || "none"
                    root.lyricsLines = Array.isArray(obj.lines) ? obj.lines : []
                    root.updateActiveLyric()
                    return
                }
            } catch (e) {}
            root.lyricsMode = "none"
            root.lyricsLines = []
        }
    }

    // ---- Clock & Calendar ----
    property date nowDate: new Date()
    Timer {
        interval: 1000
        running: true
        repeat: true
        onTriggered: root.nowDate = new Date()
    }

    function greetingText(h) {
        if (h < 5) return "Late Night, Ronan"
        if (h < 12) return "Good Morning, Ronan"
        if (h < 17) return "Good Afternoon, Ronan"
        if (h < 21) return "Good Evening, Ronan"
        return "Late Night, Ronan"
    }

    function fmtTime(secs) {
        if (!secs || secs < 0) return "0:00"
        const s = Math.floor(secs)
        const m = Math.floor(s / 60)
        const r = s % 60
        return m + ":" + (r < 10 ? "0" + r : r)
    }

    function runAction(cmd) {
        actionProc.command = ["bash", "-lc", cmd]
        actionProc.running = true
    }

    function playerAction(act) {
        mediaService.action(mediaPlayer, act)
    }

    Process {
        id: actionProc
    }

    Process {
        id: telemetryProc
        command: root.telemetryCommand()
        running: !root.systemService
        stdout: SplitParser {
            onRead: data => {
                if (!data || data.trim().length === 0) return
                try {
                    const obj = JSON.parse(data)
                    if (obj && typeof obj === "object") {
                        root._fallbackStats = obj
                        const c = root._fallbackCpuHistory.slice(1)
                        c.push(Number(obj.cpu || 0))
                        root._fallbackCpuHistory = c
                        const r = root._fallbackRamHistory.slice(1)
                        r.push(Number(obj.ram || 0))
                        root._fallbackRamHistory = r

                    }
                } catch (e) {}
            }
        }
    }

    function telemetryCommand() {
        const command = ["python3", root.widgetsDir + "/telemetry.py", "--watch", "--skip-media"]
        if (root.niriService) command.push("--skip-occlusion")
        return command
    }

    Process {
        id: cavaProc
        command: ["cava", "-p", root.widgetsDir + "/cava.conf"]
        running: root.isPlaying && root.showVisualizer && !root.desktopOccluded
        stdout: SplitParser {
            onRead: line => {
                const data = line.trim().replace(/;$/, "").split(";")
                if (data.length !== 24 || !data.every(value => /^[0-9]+$/.test(value))) return
                root.cavaBars = data.map(Number)
            }
        }
        onRunningChanged: {
            if (!running) {
                root.cavaBars = [4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4]
            }
        }
    }

    // ---- Reusable Modern Glass Card ----
    component GlassCard: Rectangle {
        default property alias content: innerCol.data
        property int pad: 14
        property int spacing: 8
        radius: 16
        color: root.cCardBg
        border.width: 1
        border.color: root.cBorder
        implicitHeight: innerCol.implicitHeight + pad * 2

        ColumnLayout {
            id: innerCol
            anchors {
                fill: parent
                margins: parent.pad
            }
            spacing: parent.spacing
        }
    }

    // ---- Reusable Smooth Arc Gauge ----
    component ArcGauge: Item {
        property string label: "CPU"
        property real value: 0
        property color arcColor: root.cAccent
        property real animatedValue: value

        Behavior on animatedValue {
            NumberAnimation { duration: 420; easing.type: Easing.OutCubic }
        }
        onAnimatedValueChanged: gaugeCanvas.requestPaint()
        onArcColorChanged: gaugeCanvas.requestPaint()

        implicitWidth: 66
        implicitHeight: 74

        Canvas {
            id: gaugeCanvas
            width: 58
            height: 58
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: parent.top

            onPaint: {
                const ctx = getContext("2d")
                ctx.reset()
                const cx = width / 2
                const cy = height / 2
                const r = 23
                const start = Math.PI * 0.75
                const sweep = Math.PI * 1.5
                const frac = Math.max(0, Math.min(1, parent.animatedValue / 100))

                ctx.lineWidth = 4.5
                ctx.lineCap = "round"
                ctx.strokeStyle = root.withAlpha(root.cText, 0.10)
                ctx.beginPath()
                ctx.arc(cx, cy, r, start, start + sweep)
                ctx.stroke()

                if (frac > 0.005) {
                    ctx.strokeStyle = parent.arcColor
                    ctx.beginPath()
                    ctx.arc(cx, cy, r, start, start + sweep * frac)
                    ctx.stroke()
                }
            }

            Text {
                anchors.centerIn: parent
                text: Math.round(parent.parent.animatedValue) + "%"
                color: root.cText
                font.family: root.fMono
                font.pixelSize: 11
                font.weight: Font.DemiBold
            }
        }

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            text: parent.label
            color: root.cSub
            font.family: root.fSans
            font.pixelSize: 10
            font.weight: Font.Medium
            font.letterSpacing: 0.6
        }
    }

    // ==================== NON-RAYIN DESKTOP HUDS ====================
    LazyLoader {
        active: !root.isRayinTheme && root.isDrakeEditorial
        component: DrakeEditorialHud {
            rootRef: root
        }
    }

    LazyLoader {
        active: !root.isRayinTheme && !root.isDrakeEditorial
        component: VectorHud {
            rootRef: root
        }
    }

    // ==================== LEFT COLUMN (RAYIN-RPG ONLY) ====================
    PanelWindow {
        id: leftWin
        visible: root.isRayinTheme
        WlrLayershell.layer: WlrLayer.Bottom
        WlrLayershell.namespace: "ronan-qs-widgets-left"
        exclusionMode: ExclusionMode.Ignore
        aboveWindows: false
        focusable: false
        color: "transparent"
        implicitWidth: 286

        anchors {
            left: true
            top: true
            bottom: true
        }
        margins {
            top: 44
            bottom: 72
            left: 16
        }

        ColumnLayout {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            spacing: 10

            // 1A. Rayin-only Top Video Card (unloaded automatically outside rayin-rpg)
            Loader {
                Layout.fillWidth: true
                active: root.isRayinTheme
                visible: active
                Layout.preferredHeight: active ? 166 : 0
                sourceComponent: Rectangle {
                    width: 286
                    height: 166
                    radius: 16
                    clip: true
                    color: root.cCardBg
                    border.width: 1
                    border.color: root.cBorder

                    MediaPlayer {
                        id: clockVideoPlayer
                        source: "file://" + Quickshell.env("HOME") + "/.config/ronan-shell/assets/clock-widget.mp4"
                        loops: MediaPlayer.Infinite
                        autoPlay: true
                        videoOutput: fgVideo
                        audioOutput: AudioOutput {
                            muted: true
                            volume: 0
                        }
                    }

                    VideoOutput {
                        id: fgVideo
                        anchors.fill: parent
                        fillMode: VideoOutput.PreserveAspectCrop
                    }
                }
            }

            // 1B. Non-Rayin Lightweight OS / System Info + Clock Card (keeps left column to 2 compact widgets)
            GlassCard {
                Layout.fillWidth: true
                visible: !root.isRayinTheme
                pad: 14
                spacing: 8

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 1
                        Text {
                            text: Qt.formatDateTime(root.nowDate, "hh:mm ap").toUpperCase()
                            color: root.cText
                            font.family: root.fMono
                            font.pixelSize: 20
                            font.weight: Font.Bold
                        }
                        Text {
                            text: Qt.formatDateTime(root.nowDate, "ddd, d MMM yyyy")
                            color: root.cSub
                            font.family: root.fSans
                            font.pixelSize: 10
                        }
                    }
                    Rectangle {
                        radius: 8
                        color: root.withAlpha(root.cAccent, 0.16)
                        border.width: 1
                        border.color: root.withAlpha(root.cAccent, 0.32)
                        implicitWidth: osBadgeRow.implicitWidth + 14
                        implicitHeight: 24
                        RowLayout {
                            id: osBadgeRow
                            anchors.centerIn: parent
                            spacing: 5
                            Text {
                                text: "󰣇"
                                color: root.cAccent
                                font.family: root.fMono
                                font.pixelSize: 12
                            }
                            Text {
                                text: root.stats.wm || "Niri"
                                color: root.cAccent
                                font.family: root.fMono
                                font.pixelSize: 10
                                font.weight: Font.Bold
                            }
                        }
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    height: 1
                    color: root.cBorderSubtle
                }

                GridLayout {
                    Layout.fillWidth: true
                    columns: 2
                    rowSpacing: 4
                    columnSpacing: 8

                    Text { text: "OS"; color: root.cMuted; font.family: root.fMono; font.pixelSize: 10 }
                    Text {
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignRight
                        text: root.stats.os_name || "Arch Linux"
                        color: root.cText
                        font.family: root.fMono
                        font.pixelSize: 10
                        elide: Text.ElideRight
                    }

                    Text { text: "Kernel"; color: root.cMuted; font.family: root.fMono; font.pixelSize: 10 }
                    Text {
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignRight
                        text: root.stats.kernel || "-"
                        color: root.cSub
                        font.family: root.fMono
                        font.pixelSize: 10
                        elide: Text.ElideRight
                    }

                    Text { text: "Host"; color: root.cMuted; font.family: root.fMono; font.pixelSize: 10 }
                    Text {
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignRight
                        text: (root.stats.hostname || "localhost") + " · " + (root.stats.uptime || "up 0m")
                        color: root.cSub
                        font.family: root.fMono
                        font.pixelSize: 10
                        elide: Text.ElideRight
                    }

                    Text { text: "Net"; color: root.cMuted; font.family: root.fMono; font.pixelSize: 10 }
                    Text {
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignRight
                        text: root.stats.ip || "Offline"
                        color: root.cBronze
                        font.family: root.fMono
                        font.pixelSize: 10
                        elide: Text.ElideRight
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4
                    RowLayout {
                        Layout.fillWidth: true
                        Text {
                            text: "Disk /"
                            color: root.cMuted
                            font.family: root.fMono
                            font.pixelSize: 10
                        }
                        Item { Layout.fillWidth: true }
                        Text {
                            text: (root.stats.disk_used || 0) + " / " + (root.stats.disk_total || 0) + " GiB (" + Math.round(root.stats.disk_pct || 0) + "%)"
                            color: root.cSub
                            font.family: root.fMono
                            font.pixelSize: 10
                        }
                    }
                    Rectangle {
                        Layout.fillWidth: true
                        height: 5
                        radius: 3
                        color: root.cTrack
                        Rectangle {
                            height: parent.height
                            radius: 3
                            width: Math.max(4, parent.width * Math.min(1, (root.stats.disk_pct || 0) / 100.0))
                            color: root.cAccent
                            Behavior on width { NumberAnimation { duration: 300 } }
                        }
                    }
                }
            }

            // 2. Modern Calendar Card
            GlassCard {
                Layout.fillWidth: true
                pad: 14
                spacing: 8

                readonly property int curYear: root.nowDate.getFullYear()
                readonly property int curMonth: root.nowDate.getMonth()
                readonly property int curDay: root.nowDate.getDate()
                readonly property int firstDow: new Date(curYear, curMonth, 1).getDay()
                readonly property int daysInMonth: new Date(curYear, curMonth + 1, 0).getDate()

                RowLayout {
                    Layout.fillWidth: true
                    Text {
                        text: Qt.formatDateTime(root.nowDate, "MMMM yyyy")
                        color: root.cText
                        font.family: root.fSans
                        font.pixelSize: 13
                        font.weight: Font.DemiBold
                    }
                    Item { Layout.fillWidth: true }
                    Text {
                        text: "Today"
                        color: root.cAccent
                        font.family: root.fSans
                        font.pixelSize: 11
                        font.weight: Font.Medium
                    }
                }

                GridLayout {
                    Layout.fillWidth: true
                    columns: 7
                    rowSpacing: 3
                    columnSpacing: 2

                    Repeater {
                        model: ["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"]
                        Text {
                            Layout.fillWidth: true
                            horizontalAlignment: Text.AlignHCenter
                            text: modelData
                            color: root.cMuted
                            font.family: root.fSans
                            font.pixelSize: 10
                            font.weight: Font.DemiBold
                        }
                    }

                    Repeater {
                        model: 42
                        delegate: Item {
                            readonly property int dayNum: index - (new Date(root.nowDate.getFullYear(), root.nowDate.getMonth(), 1).getDay()) + 1
                            readonly property int maxDays: new Date(root.nowDate.getFullYear(), root.nowDate.getMonth() + 1, 0).getDate()
                            readonly property bool valid: dayNum >= 1 && dayNum <= maxDays
                            readonly property bool isToday: valid && dayNum === root.nowDate.getDate()
                            Layout.fillWidth: true
                            implicitHeight: 22

                            Rectangle {
                                anchors.centerIn: parent
                                width: 24
                                height: 22
                                radius: 7
                                color: parent.isToday ? root.cAccent : "transparent"
                                Text {
                                    anchors.centerIn: parent
                                    visible: parent.parent.valid
                                    text: parent.parent.dayNum
                                    color: parent.parent.isToday ? root.cOnAccent : root.cSub
                                    font.family: root.fMono
                                    font.pixelSize: 11
                                    font.weight: parent.parent.isToday ? Font.Bold : Font.Normal
                                }
                            }
                        }
                    }
                }
            }

            // 3. Rayin-only Bottom Video Card (unloaded automatically outside rayin-rpg)
            Loader {
                Layout.fillWidth: true
                active: root.isRayinTheme
                visible: active
                Layout.preferredHeight: active ? 166 : 0
                sourceComponent: Rectangle {
                    width: 286
                    height: 166
                    radius: 16
                    clip: true
                    color: root.cCardBg
                    border.width: 1
                    border.color: root.cBorder

                    MediaPlayer {
                        id: bottomVideoPlayer
                        source: "file://" + Quickshell.env("HOME") + "/.config/ronan-shell/assets/bottom-video.mp4"
                        loops: MediaPlayer.Infinite
                        autoPlay: true
                        videoOutput: bottomVideoOut
                        audioOutput: AudioOutput {
                            muted: true
                            volume: 0
                        }
                    }

                    VideoOutput {
                        id: bottomVideoOut
                        anchors.fill: parent
                        fillMode: VideoOutput.PreserveAspectCrop
                    }
                }
            }

        }
    }

    // ==================== RIGHT COLUMN (RAYIN-RPG ONLY) ====================
    PanelWindow {
        id: rightWin
        visible: root.isRayinTheme
        WlrLayershell.layer: WlrLayer.Bottom
        WlrLayershell.namespace: "ronan-qs-widgets-right"
        exclusionMode: ExclusionMode.Ignore
        aboveWindows: false
        focusable: false
        color: "transparent"
        implicitWidth: 332

        anchors {
            right: true
            top: true
            bottom: true
        }
        margins {
            top: 44
            bottom: 72
            right: 16
        }

        ColumnLayout {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            spacing: 10

            // 1. System Telemetry Card
            GlassCard {
                Layout.fillWidth: true
                pad: 14
                spacing: 8

                RowLayout {
                    Layout.fillWidth: true
                    Text {
                        text: "System"
                        color: root.cText
                        font.family: root.fSans
                        font.pixelSize: 12
                        font.weight: Font.DemiBold
                    }
                    Item { Layout.fillWidth: true }
                    Text {
                        text: (root.stats.temp || 0) + "°C  •  " + (root.stats.uptime || "up 0m")
                        color: root.cSub
                        font.family: root.fMono
                        font.pixelSize: 10
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 4
                    ArcGauge { Layout.fillWidth: true; label: "CPU"; value: root.stats.cpu || 0; arcColor: root.cAccent }
                    ArcGauge { Layout.fillWidth: true; label: "GPU"; value: root.stats.gpu || 0; arcColor: root.cBronze }
                    ArcGauge { Layout.fillWidth: true; label: "RAM"; value: root.stats.ram || 0; arcColor: root.cTertiary }
                    ArcGauge { Layout.fillWidth: true; label: "BAT"; value: root.stats.bat || 0; arcColor: root.cGreen }
                }

                Canvas {
                    id: sparkCanvas
                    Layout.fillWidth: true
                    height: 30

                    Connections {
                        target: root
                        function onCpuHistoryChanged() { sparkCanvas.requestPaint() }
                    }

                    onPaint: {
                        const ctx = getContext("2d")
                        ctx.reset()
                        const drawLine = (arr, col, fillAlpha) => {
                            if (!arr || arr.length < 2) return
                            const n = arr.length
                            const dx = width / (n - 1)
                            ctx.lineWidth = 1.6
                            ctx.strokeStyle = col
                            ctx.beginPath()
                            for (let i = 0; i < n; i++) {
                                const x = i * dx
                                const y = height - 3 - ((Math.max(0, Math.min(100, arr[i])) / 100) * (height - 6))
                                if (i === 0) ctx.moveTo(x, y)
                                else ctx.lineTo(x, y)
                            }
                            ctx.stroke()
                            if (fillAlpha > 0) {
                                ctx.lineTo(width, height)
                                ctx.lineTo(0, height)
                                ctx.closePath()
                                ctx.fillStyle = root.withAlpha(col, fillAlpha)
                                ctx.fill()
                            }
                        }
                        drawLine(root.ramHistory, root.cGreen, 0.08)
                        drawLine(root.cpuHistory, root.cAccent, 0.14)
                    }
                }
            }

            // 2. Media & Audio Visualizer Card
            GlassCard {
                Layout.fillWidth: true
                pad: 14
                spacing: 8

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 6
                    Repeater {
                        model: [
                            { key: "auto", label: "Auto" },
                            { key: "youtube", label: "YouTube" },
                            { key: "spotify", label: "Spotify" }
                        ]
                        delegate: Rectangle {
                            readonly property bool active: root.mediaSource === modelData.key
                            radius: 8
                            implicitWidth: srcLbl.implicitWidth + 16
                            implicitHeight: 22
                            color: active ? root.cAccent : root.cCardSoftBg
                            Text {
                                id: srcLbl
                                anchors.centerIn: parent
                                text: modelData.label
                                color: active ? root.cOnAccent : root.cSub
                                font.family: root.fSans
                                font.pixelSize: 10
                                font.weight: active ? Font.Bold : Font.Medium
                            }
                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: root.mediaSource = modelData.key
                            }
                        }
                    }
                    Item { Layout.fillWidth: true }
                    Text {
                        text: root.fmtTime(root.media.position) + " / " + root.fmtTime(root.media.length)
                        color: root.cMuted
                        font.family: root.fMono
                        font.pixelSize: 10
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10

                    Rectangle {
                        width: 44
                        height: 44
                        radius: 10
                        clip: true
                        color: root.cCardSoftBg
                        Image {
                            anchors.fill: parent
                            fillMode: Image.PreserveAspectCrop
                            source: root.media.art
                            visible: source.toString().length > 0
                        }
                        Text {
                            anchors.centerIn: parent
                            visible: !root.media.art
                            text: "󰎈"
                            color: root.cAccent
                            font.family: root.fMono
                            font.pixelSize: 18
                        }
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        Text {
                            Layout.fillWidth: true
                            text: root.media.title || "Nothing playing"
                            color: root.cText
                            font.family: root.fSans
                            font.pixelSize: 12
                            font.weight: Font.DemiBold
                            elide: Text.ElideRight
                        }
                        Text {
                            Layout.fillWidth: true
                            text: root.media.artist || "Idle"
                            color: root.cSub
                            font.family: root.fSans
                            font.pixelSize: 10
                            elide: Text.ElideRight
                        }
                    }

                    RowLayout {
                        spacing: 4
                        Repeater {
                            model: [
                                { icon: "󰒮", cmd: "previous", primary: false },
                                { icon: root.isPlaying ? "󰏤" : "󰐊", cmd: "play-pause", primary: true },
                                { icon: "󰒭", cmd: "next", primary: false }
                            ]
                            delegate: Rectangle {
                                width: modelData.primary ? 30 : 26
                                height: modelData.primary ? 30 : 26
                                radius: width / 2
                                color: modelData.primary ? root.cAccent : (btnMa.containsMouse ? root.cHover : root.cCardSoftBg)
                                Text {
                                    anchors.centerIn: parent
                                    text: modelData.icon
                                    color: modelData.primary ? root.cOnAccent : root.cText
                                    font.family: root.fMono
                                    font.pixelSize: modelData.primary ? 14 : 12
                                }
                                MouseArea {
                                    id: btnMa
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: root.playerAction(modelData.cmd)
                                }
                            }
                        }
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    height: 4
                    radius: 2
                    color: root.cTrack
                    Rectangle {
                        height: parent.height
                        radius: 2
                        readonly property real len: root.media.length
                        readonly property real pos: root.media.position
                        width: Math.max(0, Math.min(parent.width, parent.width * (len > 0 ? pos / len : 0)))
                        color: root.cAccent
                        Behavior on width { NumberAnimation { duration: 300 } }
                    }
                }

                    Row {
                    Layout.fillWidth: true
                    height: 24
                    spacing: 4
                    Repeater {
                        model: root.cavaBars
                        delegate: Item {
                            width: (parent.width - 23 * 4) / 24
                            height: 24
                            Rectangle {
                                anchors.bottom: parent.bottom
                                width: parent.width
                                height: Math.max(3, 24 * (Math.min(100, modelData) / 100))
                                radius: 2
                                color: root.isPlaying ? root.cAccent : root.withAlpha(root.cSub, 0.25)
                                Behavior on height { NumberAnimation { duration: 75; easing.type: Easing.OutQuad } }
                            }
                        }
                    }
                }

                // Compact live lyrics strip
                Rectangle {
                    Layout.fillWidth: true
                    visible: root.hasMedia
                    radius: 10
                    color: root.cCardSoftBg
                    implicitHeight: lyrCol.implicitHeight + 14

                    ColumnLayout {
                        id: lyrCol
                        anchors {
                            left: parent.left
                            right: parent.right
                            verticalCenter: parent.verticalCenter
                            margins: 10
                        }
                        spacing: 3

                        Text {
                            Layout.fillWidth: true
                            visible: root.lyricsMode === "loading" || root.lyricsMode === "none" || root.lyricsMode === "idle"
                            horizontalAlignment: Text.AlignHCenter
                            text: root.lyricsMode === "loading" ? "Memuat lirik..." : "Lirik tidak tersedia"
                            color: root.cMuted
                            font.family: root.fSans
                            font.pixelSize: 10
                        }

                        Text {
                            Layout.fillWidth: true
                            visible: root.lyricsMode === "synced" && root.activeLyricIdx > 0
                            horizontalAlignment: Text.AlignHCenter
                            text: (root.lyricsMode === "synced" && root.activeLyricIdx > 0 && root.lyricsLines[root.activeLyricIdx - 1]) ? root.lyricsLines[root.activeLyricIdx - 1].text : ""
                            color: root.cMuted
                            font.family: root.fSans
                            font.pixelSize: 10
                            elide: Text.ElideRight
                        }

                        Text {
                            Layout.fillWidth: true
                            visible: root.lyricsMode === "synced" || root.lyricsMode === "plain"
                            horizontalAlignment: Text.AlignHCenter
                            text: {
                                if (root.lyricsMode === "synced") {
                                    if (root.activeLyricIdx >= 0 && root.lyricsLines[root.activeLyricIdx])
                                        return root.lyricsLines[root.activeLyricIdx].text
                                    return root.lyricsLines.length > 0 ? "♪  •  •  •" : ""
                                }
                                if (root.lyricsMode === "plain" && root.lyricsLines.length > 0)
                                    return root.lyricsLines[0].text
                                return ""
                            }
                            color: root.cAccent
                            font.family: root.fSans
                            font.pixelSize: 11
                            font.weight: Font.DemiBold
                            wrapMode: Text.WordWrap
                            maximumLineCount: 2
                            elide: Text.ElideRight
                        }

                        Text {
                            Layout.fillWidth: true
                            visible: root.lyricsMode === "synced" && (root.activeLyricIdx + 1) < root.lyricsLines.length
                            horizontalAlignment: Text.AlignHCenter
                            text: (root.lyricsMode === "synced" && (root.activeLyricIdx + 1) < root.lyricsLines.length && root.lyricsLines[root.activeLyricIdx + 1]) ? root.lyricsLines[root.activeLyricIdx + 1].text : ""
                            color: root.cMuted
                            font.family: root.fSans
                            font.pixelSize: 10
                            elide: Text.ElideRight
                        }
                    }
                }
            }

            // 3. Top Processes Card
            GlassCard {
                Layout.fillWidth: true
                pad: 14
                spacing: 6

                RowLayout {
                    Layout.fillWidth: true
                    Text {
                        text: "Processes"
                        color: root.cText
                        font.family: root.fSans
                        font.pixelSize: 12
                        font.weight: Font.DemiBold
                    }
                    Item { Layout.fillWidth: true }
                    Text {
                        text: "CPU  /  MEM"
                        color: root.cMuted
                        font.family: root.fMono
                        font.pixelSize: 9
                    }
                }

                Repeater {
                    model: root.stats.procs || []
                    delegate: RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        Text {
                            text: modelData.name
                            color: root.cText
                            font.family: root.fMono
                            font.pixelSize: 11
                            elide: Text.ElideRight
                            Layout.fillWidth: true
                        }
                        Rectangle {
                            width: 48
                            height: 4
                            radius: 2
                            color: root.cTrack
                            Rectangle {
                                height: parent.height
                                radius: 2
                                width: Math.max(2, parent.width * Math.min(1, (modelData.cpu || 0) / 100))
                                color: root.cAccent
                            }
                        }
                        Text {
                            text: Number(modelData.cpu || 0).toFixed(1) + "%"
                            color: root.cAccent
                            font.family: root.fMono
                            font.pixelSize: 10
                            Layout.preferredWidth: 42
                            horizontalAlignment: Text.AlignRight
                        }
                        Text {
                            text: Number(modelData.mem || 0).toFixed(1) + "%"
                            color: root.cSub
                            font.family: root.fMono
                            font.pixelSize: 10
                            Layout.preferredWidth: 42
                            horizontalAlignment: Text.AlignRight
                        }
                    }
                }
            }

            // 4. Quick Actions Pill Bar
            GlassCard {
                Layout.fillWidth: true
                pad: 8
                spacing: 0

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 6
                    Repeater {
                        model: [
                            { icon: "󰆍", tip: "Terminal", cmd: "kitty" },
                            { icon: "󰄀", tip: "Screenshot", cmd: "~/.local/bin/screenshot-region-satty" },
                            { icon: "󰕮", tip: "Dashboard", cmd: root.scriptsDir + "/ronan-ctl toggle center" },
                            { icon: "󰂚", tip: "Quick Settings", cmd: root.scriptsDir + "/ronan-ctl toggle quick-settings" },
                            { icon: "󰌾", tip: "Lock", cmd: root.scriptsDir + "/lockscreen.sh" },
                            { icon: "󰤄", tip: "Sleep", cmd: "systemctl suspend" }
                        ]
                        delegate: Rectangle {
                            Layout.fillWidth: true
                            implicitHeight: 32
                            radius: 10
                            color: qaMa.containsMouse ? root.withAlpha(root.cAccent, 0.18) : root.cCardSoftBg
                            border.width: 1
                            border.color: qaMa.containsMouse ? root.withAlpha(root.cAccent, 0.45) : "transparent"
                            Behavior on color { ColorAnimation { duration: 140 } }

                            Text {
                                anchors.centerIn: parent
                                text: modelData.icon
                                color: qaMa.containsMouse ? root.cAccent : root.cText
                                font.family: root.fMono
                                font.pixelSize: 15
                            }
                            MouseArea {
                                id: qaMa
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: root.runAction(modelData.cmd)
                            }
                        }
                    }
                }
            }

            // 5. Weather & Holiday Row
            RowLayout {
                Layout.fillWidth: true
                spacing: 10

                GlassCard {
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    pad: 12
                    spacing: 2
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        Text {
                            text: "󰖕"
                            color: root.cAccent
                            font.family: root.fMono
                            font.pixelSize: 20
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 1
                            Text {
                                text: (root.stats.weather && root.stats.weather.temp_c !== "") ? (root.stats.weather.temp_c + "°C") : "--°C"
                                color: root.cText
                                font.family: root.fMono
                                font.pixelSize: 13
                                font.weight: Font.DemiBold
                            }
                            Text {
                                Layout.fillWidth: true
                                text: (root.stats.weather && root.stats.weather.location) ? root.stats.weather.location : "Weather"
                                color: root.cSub
                                font.family: root.fSans
                                font.pixelSize: 10
                                elide: Text.ElideRight
                            }
                        }
                    }
                }

                GlassCard {
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    pad: 12
                    spacing: 2
                    visible: (root.stats.holiday && root.stats.holiday.name && root.stats.holiday.name.length > 0)
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 1
                            Text {
                                Layout.fillWidth: true
                                text: root.stats.holiday ? root.stats.holiday.name : ""
                                color: root.cText
                                font.family: root.fSans
                                font.pixelSize: 11
                                font.weight: Font.DemiBold
                                elide: Text.ElideRight
                            }
                            Text {
                                text: "Upcoming"
                                color: root.cMuted
                                font.family: root.fSans
                                font.pixelSize: 9
                            }
                        }
                        Rectangle {
                            radius: 7
                            color: root.withAlpha(root.cAccent, 0.16)
                            implicitWidth: holDays.implicitWidth + 10
                            implicitHeight: 20
                            Text {
                                id: holDays
                                anchors.centerIn: parent
                                text: root.stats.holiday ? root.stats.holiday.days : ""
                                color: root.cAccent
                                font.family: root.fMono
                                font.pixelSize: 9
                                font.weight: Font.Bold
                            }
                        }
                    }
                }
            }
        }
    }
}

