// Ronan Shell Dashboard (Quickshell / QtQuick)
// Architecture, layout, 4-tab Flickable structure & expressive animations follow Caelestia Shell,
// styled with a modern, wallpaper-adaptive Material-like theme.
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

Scope {
    id: root

    // ---- Wallpaper-adaptive palette (Material-like, from wallswitch) ----
    readonly property string palettePath: Quickshell.env("HOME") + "/.cache/ronan-shell/wallswitch-palette.json"

    FileView {
        id: paletteFile
        path: root.palettePath
        watchChanges: true
        blockLoading: true
        printErrors: false
        onFileChanged: reload()
    }

    readonly property var pal: {
        const raw = paletteFile.text()
        if (!raw || raw.length === 0)
            return ({})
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

    // Linear mix: t = 0 -> a, t = 1 -> b
    function mixColor(a, b, t) {
        const ca = (typeof a === "string") ? Qt.color(a) : a
        const cb = (typeof b === "string") ? Qt.color(b) : b
        return Qt.rgba(ca.r + (cb.r - ca.r) * t, ca.g + (cb.g - ca.g) * t, ca.b + (cb.b - ca.b) * t, ca.a + (cb.a - ca.a) * t)
    }

    function withAlpha(c, alpha) {
        return Qt.rgba(c.r, c.g, c.b, alpha)
    }

    readonly property color cBgDeep: palColor("surface", "#141210")
    readonly property color cBgCard: palColor("surface_container", "#1d1a16")
    readonly property color cBgCardSoft: palColor("surface_container_high", "#2a251e")
    readonly property color cText: palColor("on_surface", "#f5f1e6")
    readonly property color cTextBright: cText
    readonly property color cSub: palColor("on_surface_variant", "#c4bba8")
    readonly property color cMuted: mixColor(cSub, cBgDeep, 0.42)
    readonly property color cAccent: palColor("primary", "#f5bf56")
    readonly property color cOnAccent: palColor("on_primary", "#141210")
    readonly property color cBronze: palColor("secondary", "#c9944a")
    readonly property color cTertiary: palColor("tertiary", "#ffe084")
    readonly property color cOutline: palColor("outline", "#524738")
    // Semantic status colors (not part of the wallpaper palette)
    readonly property color cGreen: mixColor(cTertiary, "#8db580", 0.55)
    readonly property color cRed: "#e07a6f"
    readonly property color cBlue: cOutline

    // Derived surface / state tones (all reactive to the palette above)
    readonly property color cBorder: withAlpha(cOutline, 0.42)
    readonly property color cBorderStrong: withAlpha(cAccent, 0.55)
    readonly property color cTrack: mixColor(cBgCardSoft, cOutline, 0.18)
    readonly property color cHover: withAlpha(cText, 0.07)
    readonly property color cAccentSoft: withAlpha(cAccent, 0.16)
    readonly property color cAccentSoftStrong: withAlpha(cAccent, 0.32)
    readonly property color cSecondarySoft: withAlpha(cBronze, 0.20)
    readonly property color cScrim: withAlpha(cBgDeep, 0.22)

    readonly property string fSans: "Departure Mono"
    readonly property string fMono: "Departure Mono"
    readonly property string avatarCirclePath: Quickshell.env("HOME") + "/.cache/ronan-shell/avatar-circle.png"
    readonly property string ctlPath: Quickshell.env("HOME") + "/.config/ronan-shell/scripts/ronan-ctl"
    readonly property string userName: "Ronan Calloway"
    readonly property var localeId: Qt.locale("id_ID")

    // ---- Motion tokens ----
    readonly property int durSpatial: 280
    readonly property int durFastSpatial: 200
    readonly property int durEffects: 160
    readonly property var curveSpatial: [0.33, 1, 0.68, 1, 1, 1]
    readonly property var curveEffects: [0.25, 0.46, 0.45, 0.94, 1, 1]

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
    property string mediaPlayer: ""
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

    // Real-time ALL-processes monitor state (processes.py)
    property bool procPaused: false
    property bool procLoading: false
    property bool procSearchFocused: false
    property string procSearch: ""
    property string procSortKey: "cpu"   // pid | name | cpu | mem | gpu
    property bool procSortDesc: true
    property int procTotalCount: 0
    property int procShownCount: 0
    property int procRunningCount: 0
    property real procCpuTotal: 0
    property real procMemUsedGb: 0
    property real procMemTotalGb: 0
    property real procMemPct: 0
    property real procGpuBusyPct: -1
    property real procVramUsedMb: -1
    property real procVramTotalMb: -1
    property var procAllList: []
    property int confirmKillPid: -1
    property string confirmKillName: ""
    property string procToastText: ""
    property bool procToastErr: false
    readonly property bool procWatchActive: root.opened && root.currentTab === 4 && !root.procPaused

    ListModel {
        id: procModel
    }

    function fmtMemMb(mb) {
        if (mb >= 1024)
            return (mb / 1024).toFixed(2) + " GB"
        if (mb >= 100)
            return Math.round(mb) + " MB"
        return mb.toFixed(1) + " MB"
    }

    function setProcSort(key) {
        if (procSortKey === key) {
            procSortDesc = !procSortDesc
        } else {
            procSortKey = key
            procSortDesc = (key === "cpu" || key === "mem" || key === "gpu")
        }
        rebuildProcModel()
    }

    function applyProcSnapshot(rawLine) {
        if (!rawLine || rawLine.length === 0)
            return
        let data
        try {
            data = JSON.parse(rawLine)
        } catch (e) {
            return
        }
        if (!data || !data.procs)
            return
        procLoading = false
        procTotalCount = data.count || data.procs.length
        procRunningCount = data.running || 0
        procCpuTotal = (typeof data.cpu_total === "number") ? data.cpu_total : 0
        procMemUsedGb = (typeof data.mem_used_gb === "number") ? data.mem_used_gb : 0
        procMemTotalGb = (typeof data.mem_total_gb === "number") ? data.mem_total_gb : 0
        procMemPct = (typeof data.mem_pct === "number") ? data.mem_pct : 0
        procGpuBusyPct = (typeof data.gpu_busy_pct === "number") ? data.gpu_busy_pct : -1
        procVramUsedMb = (typeof data.vram_used_mb === "number") ? data.vram_used_mb : -1
        procVramTotalMb = (typeof data.vram_total_mb === "number") ? data.vram_total_mb : -1
        procAllList = data.procs
        rebuildProcModel()
    }

    function rebuildProcModel() {
        const src = procAllList || []
        const q = (procSearch || "").trim().toLowerCase()
        const filtered = []
        for (let i = 0; i < src.length; i++) {
            const p = src[i]
            if (q.length > 0) {
                const pidStr = "" + p.pid
                const n = (p.name || "").toLowerCase()
                const u = (p.user || "").toLowerCase()
                const c = (p.cmd || "").toLowerCase()
                if (pidStr.indexOf(q) < 0 && n.indexOf(q) < 0 && u.indexOf(q) < 0 && c.indexOf(q) < 0)
                    continue
            }
            filtered.push(p)
        }

        const key = procSortKey
        const dir = procSortDesc ? -1 : 1
        filtered.sort(function(a, b) {
            let cmp = 0
            if (key === "pid") {
                cmp = a.pid - b.pid
            } else if (key === "name") {
                const na = (a.name || "").toLowerCase()
                const nb = (b.name || "").toLowerCase()
                cmp = na < nb ? -1 : (na > nb ? 1 : 0)
            } else if (key === "mem") {
                cmp = a.mem_mb - b.mem_mb
            } else if (key === "gpu") {
                cmp = a.gpu - b.gpu
                if (cmp === 0) cmp = a.gpu_vram_mb - b.gpu_vram_mb
            } else {
                cmp = a.cpu - b.cpu
            }
            if (cmp === 0) cmp = b.mem_mb - a.mem_mb
            if (cmp === 0) return a.pid - b.pid
            return cmp * dir
        })

        procShownCount = filtered.length
        const existing = procModel.count
        const target = filtered.length
        const common = Math.min(existing, target)

        // Update in place so ListView preserves exact scroll position on live ticks.
        for (let i = 0; i < common; i++) {
            const p = filtered[i]
            procModel.set(i, {
                pid: p.pid,
                name: p.name || "",
                user: p.user || "",
                state: p.state || "",
                cpu: p.cpu || 0,
                memMb: p.mem_mb || 0,
                memPct: p.mem_pct || 0,
                gpu: p.gpu || 0,
                gpuVramMb: p.gpu_vram_mb || 0,
                gpuGttMb: p.gpu_gtt_mb || 0,
                gpuOk: !!p.gpu_ok,
                cmd: p.cmd || ""
            })
        }
        for (let i = common; i < target; i++) {
            const p = filtered[i]
            procModel.append({
                pid: p.pid,
                name: p.name || "",
                user: p.user || "",
                state: p.state || "",
                cpu: p.cpu || 0,
                memMb: p.mem_mb || 0,
                memPct: p.mem_pct || 0,
                gpu: p.gpu || 0,
                gpuVramMb: p.gpu_vram_mb || 0,
                gpuGttMb: p.gpu_gtt_mb || 0,
                gpuOk: !!p.gpu_ok,
                cmd: p.cmd || ""
            })
        }
        if (existing > target) {
            procModel.remove(target, existing - target)
        }
    }

    function refreshProcsOnce() {
        procLoading = true
        if (!procOnceProc.running)
            procOnceProc.running = true
    }

    function showProcToast(msg, isErr) {
        procToastText = msg
        procToastErr = !!isErr
        procToastTimer.restart()
    }

    function killProcess(pid, sigName) {
        confirmKillPid = -1
        confirmKillName = ""
        procKillProc.command = [
            "python3",
            Qt.resolvedUrl("processes.py").toString().replace(/^file:\/\//, ""),
            "--kill",
            "" + pid,
            sigName || "TERM"
        ]
        procKillProc.running = false
        procKillProc.running = true
    }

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

        mediaPlayer = (data.media_player || "").trim()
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
            mediaPlayer = ""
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
        const cmd = ["python3", Qt.resolvedUrl("lyrics.py").toString().replace(/^file:\/\//, ""), mediaArtist, mediaTitle]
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
        mediaCtl.command = mediaPlayer.length > 0 ? ["playerctl", "-p", mediaPlayer, cmd] : ["playerctl", cmd]
        mediaCtl.running = true
        mediaPoll.restart()
    }

    function mediaSeek(sec) {
        const clamped = mediaLen > 0 ? Math.max(0, Math.min(mediaLen, sec)) : Math.max(0, sec)
        mediaPos = clamped
        mediaPosAnchor = clamped
        mediaPosAnchorMs = Date.now()
        updateActiveLyric()
        mediaCtl.command = mediaPlayer.length > 0 ? ["playerctl", "-p", mediaPlayer, "position", clamped.toFixed(2)] : ["playerctl", "position", clamped.toFixed(2)]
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

    onProcWatchActiveChanged: {
        if (procWatchActive && procAllList.length === 0)
            procLoading = true
    }

    Process {
        id: procWatch
        running: root.procWatchActive
        command: [
            "python3",
            Qt.resolvedUrl("processes.py").toString().replace(/^file:\/\//, ""),
            "--watch",
            "--interval",
            "1.5"
        ]
        stdout: SplitParser {
            onRead: line => root.applyProcSnapshot(line)
        }
    }

    Process {
        id: procOnceProc
        command: [
            "python3",
            Qt.resolvedUrl("processes.py").toString().replace(/^file:\/\//, ""),
            "--once"
        ]
        stdout: StdioCollector {
            onStreamFinished: root.applyProcSnapshot(text)
        }
    }

    Process {
        id: procKillProc
        command: ["python3", Qt.resolvedUrl("processes.py").toString().replace(/^file:\/\//, ""), "--once"]
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    const res = JSON.parse(text)
                    if (res.ok)
                        root.showProcToast(res.msg || ("Sinyal terkirim ke PID " + res.pid), false)
                    else
                        root.showProcToast(res.error || "Gagal menghentikan proses", true)
                } catch (e) {
                    root.showProcToast("Gagal memproses hasil kill", true)
                }
                procAfterKillRefresh.restart()
            }
        }
    }

    Timer {
        id: procAfterKillRefresh
        interval: 280
        repeat: false
        onTriggered: root.refreshProcsOnce()
    }

    Timer {
        id: procToastTimer
        interval: 3400
        repeat: false
        onTriggered: root.procToastText = ""
    }

    Process {
        id: statusProc
        command: ["/bin/sh", Qt.resolvedUrl("status.sh").toString().replace(/^file:\/\//, "")]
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

    // ---- Reusable motion primitives ----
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

    // ---- Animated value readout ----
    component NumAnim: NumberAnimation {
        duration: 420
        easing.type: Easing.BezierSpline
        easing.bezierCurve: root.curveSpatial
    }

    // ---- Flat layered card ----
    component DashCard: Rectangle {
        id: card
        property string title: ""
        property string glyph: ""
        property int padding: 16
        property bool clickable: false
        property int entryDelay: 0
        property real appear: 0
        signal clicked()
        default property alias content: body.data
        radius: 22
        color: cardHover.containsMouse && clickable ? root.mixColor(root.cBgCard, root.cBgCardSoft, 0.85) : root.withAlpha(root.cBgCard, 0.62)
        border.width: 1
        border.color: cardHover.containsMouse && clickable ? root.cBorderStrong : root.cBorder
        Behavior on color { ColorAnimation { duration: 160 } }
        Behavior on border.color { ColorAnimation { duration: 160 } }

        opacity: appear
        transform: Translate { y: (1 - card.appear) * 12 }

        SequentialAnimation {
            id: entryAnim
            PauseAnimation { duration: card.entryDelay }
            NumberAnimation {
                target: card
                property: "appear"
                from: 0
                to: 1
                duration: root.durSpatial
                easing.type: Easing.BezierSpline
                easing.bezierCurve: root.curveSpatial
            }
        }

        Component.onCompleted: entryAnim.start()

        Connections {
            target: root
            function onOpenedChanged() {
                if (root.opened) {
                    card.appear = 0
                    entryAnim.restart()
                }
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
                    color: root.cSub
                    font.family: root.fMono
                    font.pixelSize: 12
                }
                Text {
                    text: card.title
                    color: root.cSub
                    font.family: root.fSans
                    font.pixelSize: 12
                    font.weight: Font.DemiBold
                    font.letterSpacing: 0.3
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

    // ---- Circular progress arc (full ring or media sweep) ----
    component ArcProgress: Item {
        id: arc
        property real ratio: 0
        property real shown: Math.max(0, Math.min(1, ratio))
        property color arcColor: root.cAccent
        property color trackColor: root.cTrack
        property int strokeWidth: 5
        property real startAngle: -90
        property real sweepAngle: 359.9
        Behavior on shown { NumberAnimation { duration: 450; easing.type: Easing.BezierSpline; easing.bezierCurve: root.curveSpatial } }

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

    // ---- Round icon button ----
    component RoundButton: Rectangle {
        id: btn
        property string glyph: ""
        property int size: 36
        signal clicked()
        width: size
        height: size
        radius: size / 2
        color: hover.pressed ? root.cAccentSoftStrong : (hover.containsMouse ? root.cAccentSoft : root.cBgCardSoft)
        border.width: 1
        border.color: hover.containsMouse ? root.cBorderStrong : root.cBorder
        scale: hover.pressed ? 0.94 : 1.0
        Behavior on color { ColorAnimation { duration: 120 } }
        Behavior on border.color { ColorAnimation { duration: 120 } }
        Behavior on scale { SpatialAnim { duration: 200 } }

        Text {
            anchors.centerIn: parent
            text: btn.glyph
            color: hover.containsMouse ? root.cAccent : root.cText
            font.family: root.fMono
            font.pixelSize: Math.round(btn.size * 0.36)
            Behavior on color { ColorAnimation { duration: 120 } }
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
            root.currentTab = Math.max(0, Math.min(4, idx))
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
        WlrLayershell.namespace: "ronan-dashboard"
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.exclusionMode: ExclusionMode.Ignore
        WlrLayershell.keyboardFocus: root.opened ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        BackgroundEffect.blurRegion: Region {
            x: Math.round(drawerWrapper.x)
            y: Math.round(drawerWrapper.y)
            width: Math.round(drawerWrapper.width)
            height: Math.round(drawerWrapper.height)
            radius: drawerBg.radius
        }

        Item {
            anchors.fill: parent
            focus: root.opened
            Keys.onEscapePressed: {
                if (root.confirmKillPid >= 0) {
                    root.confirmKillPid = -1
                    root.confirmKillName = ""
                } else {
                    root.close()
                }
            }
            Keys.onLeftPressed: {
                if (!root.procSearchFocused)
                    root.currentTab = Math.max(0, root.currentTab - 1)
            }
            Keys.onRightPressed: {
                if (!root.procSearchFocused)
                    root.currentTab = Math.min(4, root.currentTab + 1)
            }
            Keys.onPressed: event => {
                if (root.procSearchFocused)
                    return
                if (event.key === Qt.Key_1) root.currentTab = 0
                else if (event.key === Qt.Key_2) root.currentTab = 1
                else if (event.key === Qt.Key_3) root.currentTab = 2
                else if (event.key === Qt.Key_4) root.currentTab = 3
                else if (event.key === Qt.Key_5) root.currentTab = 4
            }

            // Dim scrim; click outside closes the drawer
            Rectangle {
                anchors.fill: parent
                color: root.cScrim
                opacity: root.opened ? 1 : 0
                Behavior on opacity { EffectsAnim {} }

                MouseArea {
                    anchors.fill: parent
                    onClicked: root.close()
                }
            }

            // ---- Top-anchored slide-down drawer ----
            Item {
                id: drawerWrapper

                property real offsetScale: root.opened ? 0 : 1
                Behavior on offsetScale { SpatialAnim {} }

                anchors.horizontalCenter: parent.horizontalCenter
                anchors.top: parent.top
                anchors.topMargin: 10 + (-height - 24) * offsetScale
                width: contentBox.width + 32
                height: contentBox.height + 24
                opacity: Math.max(0, 1 - offsetScale)

                // Flat layered drawer surface
                Rectangle {
                    id: drawerBg
                    anchors.fill: parent
                    radius: 24
                    color: root.withAlpha(root.cBgDeep, 0.60)
                    border.width: 1
                    border.color: root.cBorder
                    antialiasing: true

                    // Prevent clicks inside drawer from closing
                    MouseArea { anchors.fill: parent }

                    // ---- Content: Tabs + Flickable Horizontal Pages ----
                    ColumnLayout {
                        id: contentBox
                        anchors.centerIn: parent
                        spacing: 12

                        // ---- Tabs ----
                        Item {
                            id: tabsHeader
                            Layout.fillWidth: true
                            Layout.preferredWidth: viewWrapper.animW
                            Layout.preferredHeight: tabRow.implicitHeight + 6

                            property int tabCount: 5
                            readonly property var tabDefs: [
                                { icon: "◈", label: "Dashboard" },
                                { icon: "♪", label: "Media" },
                                { icon: "⚡", label: "Performance" },
                                { icon: "☁", label: "Weather" },
                                { icon: "⚙", label: "Processes" }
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
                                        implicitHeight: 34

                                        Rectangle {
                                            anchors.fill: parent
                                            anchors.leftMargin: 4
                                            anchors.rightMargin: 4
                                            radius: 12
                                            color: tabMouse.containsMouse
                                                ? (active ? root.cAccentSoft : root.cHover)
                                                : (active ? root.cAccentSoft : "transparent")
                                            border.width: active ? 1 : 0
                                            border.color: active ? root.withAlpha(root.cAccent, 0.28) : "transparent"
                                            Behavior on color { ColorAnimation { duration: 160 } }
                                            Behavior on border.color { ColorAnimation { duration: 160 } }
                                        }

                                        Row {
                                            anchors.centerIn: parent
                                            spacing: 6
                                            Text {
                                                anchors.verticalCenter: parent.verticalCenter
                                                text: modelData.icon
                                                color: active ? root.cAccent : root.cMuted
                                                font.family: root.fMono
                                                font.pixelSize: 13
                                                Behavior on color { ColorAnimation { duration: 160 } }
                                            }
                                            Text {
                                                anchors.verticalCenter: parent.verticalCenter
                                                text: modelData.label
                                                color: active ? root.cText : root.cSub
                                                font.family: root.fSans
                                                font.pixelSize: 12
                                                font.weight: active ? Font.DemiBold : Font.Normal
                                                Behavior on color { ColorAnimation { duration: 160 } }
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
                                                    root.currentTab = Math.min(4, root.currentTab + 1)
                                                else if (wheel.angleDelta.y > 0)
                                                    root.currentTab = Math.max(0, root.currentTab - 1)
                                            }
                                        }
                                    }
                                }
                            }

                            // Sliding indicator bar
                            Item {
                                id: tabIndicatorWrap
                                anchors.top: tabRow.bottom
                                anchors.topMargin: 2
                                width: Math.max(40, (tabsHeader.width / 5) * 0.34)
                                height: 2
                                x: (tabsHeader.width / 5) * root.currentTab + ((tabsHeader.width / 5) - width) / 2
                                Behavior on x { SpatialAnim {} }
                                Behavior on width { SpatialAnim {} }

                                Rectangle {
                                    anchors.fill: parent
                                    radius: 1
                                    color: root.cAccent
                                }
                            }

                            // Hairline separator
                            Rectangle {
                                anchors.top: tabIndicatorWrap.bottom
                                anchors.topMargin: 6
                                anchors.left: parent.left
                                anchors.right: parent.right
                                height: 1
                                color: root.cBorder
                            }
                        }

                        // ---- Clip + Flickable pages ----
                        Item {
                            id: viewWrapper
                            clip: true

                            readonly property Item activePage: (pageView.currentItem && pageView.currentItem.item) ? pageView.currentItem.item : null
                            readonly property real targetW: activePage ? activePage.implicitWidth : 736
                            readonly property real targetH: activePage ? activePage.implicitHeight : 320
                            property real animW: targetW
                            property real animH: targetH
                            Behavior on animW { SpatialAnim {} }
                            Behavior on animH { SpatialAnim {} }

                            Layout.preferredWidth: animW
                            Layout.preferredHeight: animH
                            implicitWidth: animW
                            implicitHeight: animH
                            width: animW
                            height: animH

                            Flickable {
                                id: pageView
                                anchors.fill: parent
                                flickableDirection: Flickable.HorizontalFlick
                                contentWidth: pagesRow.implicitWidth
                                contentHeight: pagesRow.implicitHeight
                                interactive: root.currentTab !== 4

                                readonly property Item currentItem: pageRepeater.itemAt(root.currentTab)
                                contentX: currentItem ? currentItem.x : 0
                                Behavior on contentX { SpatialAnim {} }

                                onDragEnded: {
                                    if (!currentItem) return
                                    const dx = contentX - currentItem.x
                                    if (dx > currentItem.width / 10)
                                        root.currentTab = Math.min(4, root.currentTab + 1)
                                    else if (dx < -currentItem.width / 10)
                                        root.currentTab = Math.max(0, root.currentTab - 1)
                                }

                                Row {
                                    id: pagesRow
                                    spacing: 0

                                    Repeater {
                                        id: pageRepeater
                                        model: [tabDash, tabMedia, tabPerf, tabWeather, tabProcs]
                                        delegate: Loader {
                                            required property int index
                                            required property var modelData
                                            readonly property bool isCurrent: root.currentTab === index
                                            sourceComponent: modelData
                                            active: true
                                            opacity: isCurrent ? 1 : 0.0
                                            Behavior on opacity { NumberAnimation { duration: root.durFastSpatial; easing.type: Easing.OutCubic } }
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
                DashCard {
                    Layout.row: 0
                    Layout.column: 0
                    Layout.columnSpan: 2
                    Layout.preferredWidth: 220
                    Layout.preferredHeight: 114
                    padding: 12
                    clickable: true
                    onClicked: root.currentTab = 3
                    entryDelay: 0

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
                                font.family: root.fSans
                                font.pixelSize: 22
                                font.bold: true
                            }
                            Text {
                                Layout.fillWidth: true
                                text: root.weatherDesc.length > 0 ? root.weatherDesc : "Cuaca belum dimuat"
                                color: root.cSub
                                font.family: root.fSans
                                font.pixelSize: 11
                                elide: Text.ElideRight
                                maximumLineCount: 2
                                wrapMode: Text.WordWrap
                            }
                            Text {
                                Layout.fillWidth: true
                                text: (root.weatherLoc || "wttr.in") + " · klik detail"
                                color: root.cMuted
                                font.family: root.fSans
                                font.pixelSize: 9
                                elide: Text.ElideRight
                            }
                        }
                    }
                }

                // Row 0, Col 2..4: User Profile (Caelestia User.qml)
                DashCard {
                    Layout.row: 0
                    Layout.column: 2
                    Layout.columnSpan: 3
                    Layout.preferredWidth: 310
                    Layout.preferredHeight: 114
                    padding: 12
                    entryDelay: 40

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
                                color: root.cBgCardSoft
                            }
                            Image {
                                id: avatarImg
                                anchors.fill: parent
                                anchors.margins: 4
                                source: "file://" + root.avatarCirclePath
                                fillMode: Image.PreserveAspectCrop
                                asynchronous: true
                                mipmap: true
                                smooth: true
                                antialiasing: true
                                visible: status === Image.Ready
                            }
                            Text {
                                anchors.centerIn: parent
                                text: "◉"
                                color: root.cAccent
                                font.family: root.fMono
                                font.pixelSize: 26
                                visible: avatarImg.status !== Image.Ready
                            }
                            Rectangle {
                                anchors.fill: parent
                                radius: width / 2
                                color: "transparent"
                                border.width: 1
                                border.color: root.cBorderStrong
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
                                font.family: root.fSans
                                font.pixelSize: 16
                                font.bold: true
                                elide: Text.ElideRight
                            }
                            Text {
                                Layout.fillWidth: true
                                text: "niri · " + root.osName
                                color: root.cSub
                                font.family: root.fSans
                                font.pixelSize: 11
                                elide: Text.ElideRight
                            }
                            Rectangle {
                                width: upTxt.implicitWidth + 18
                                height: 22
                                radius: 11
                                color: root.cSecondarySoft
                                border.width: 1
                                border.color: root.cBorder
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
                DashCard {
                    Layout.row: 1
                    Layout.column: 0
                    Layout.preferredWidth: 92
                    Layout.preferredHeight: 196
                    padding: 6
                    entryDelay: 80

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
                            text: ":"
                            color: root.cMuted
                            font.family: root.fMono
                            font.pixelSize: 16
                            font.bold: true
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
                            text: ":"
                            color: root.cMuted
                            font.family: root.fMono
                            font.pixelSize: 16
                            font.bold: true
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
                            color: root.cBorder
                        }
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: root.dayName
                            color: root.cSub
                            font.family: root.fSans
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
                DashCard {
                    Layout.row: 1
                    Layout.column: 1
                    Layout.columnSpan: 3
                    Layout.preferredWidth: 336
                    Layout.preferredHeight: 196
                    padding: 10
                    entryDelay: 120

                    ColumnLayout {
                        anchors.fill: parent
                        spacing: 4

                        RowLayout {
                            Layout.fillWidth: true
                            RoundButton { glyph: "◀"; size: 24; onClicked: root.prevMonth() }
                            Item {
                                Layout.fillWidth: true
                                height: 24
                                Text {
                                    anchors.centerIn: parent
                                    text: root.calTitle
                                    color: root.cAccent
                                    font.family: root.fSans
                                    font.pixelSize: 12
                                    font.bold: true
                                                                    }
                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: root.resetMonth()
                                }
                            }
                            RoundButton { glyph: "▶"; size: 24; onClicked: root.nextMonth() }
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
                                font.family: root.fSans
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
                                        color: dayCell.model.today ? root.cAccentSoft : "transparent"
                                        border.width: dayCell.model.today ? 1 : 0
                                        border.color: root.cBorderStrong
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
                DashCard {
                    Layout.row: 1
                    Layout.column: 4
                    Layout.preferredWidth: 92
                    Layout.preferredHeight: 196
                    padding: 6
                    clickable: true
                    onClicked: root.currentTab = 2
                    entryDelay: 160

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
                                        font.family: root.fSans
                                        font.pixelSize: 8
                                        font.bold: true
                                    }
                                }
                            }
                        }
                    }
                }

                // Row 0..1, Col 5: Mini Media (Caelestia dash/Media.qml with arc progress around cover)
                DashCard {
                    Layout.row: 0
                    Layout.column: 5
                    Layout.rowSpan: 2
                    Layout.preferredWidth: 188
                    Layout.preferredHeight: 320
                    padding: 12
                    entryDelay: 200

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
                                color: root.cBgCardSoft
                                border.width: 1
                                border.color: root.cBorder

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
                            font.family: root.fSans
                            font.pixelSize: 13
                            font.bold: true
                            horizontalAlignment: Text.AlignHCenter
                            elide: Text.ElideRight
                        }
                        Text {
                            Layout.fillWidth: true
                            text: root.hasMedia ? (root.mediaAlbum || "–") : "Putar musik untuk kontrol"
                            color: root.cMuted
                            font.family: root.fSans
                            font.pixelSize: 10
                            horizontalAlignment: Text.AlignHCenter
                            elide: Text.ElideRight
                        }
                        Text {
                            Layout.fillWidth: true
                            text: root.hasMedia ? (root.mediaArtist || "–") : ""
                            color: root.cSub
                            font.family: root.fSans
                            font.pixelSize: 11
                            horizontalAlignment: Text.AlignHCenter
                            elide: Text.ElideRight
                        }

                        Item { Layout.fillHeight: true }

                        RowLayout {
                            Layout.alignment: Qt.AlignHCenter
                            spacing: 8
                            RoundButton {
                                glyph: "◀◀"; size: 30; enabled: root.hasMedia; opacity: root.hasMedia ? 1 : 0.4
                                onClicked: root.mediaCmd("previous")
                            }
                            RoundButton {
                                glyph: root.mediaStatus === "Playing" ? "❚❚" : "▶"; size: 38; enabled: root.hasMedia; opacity: root.hasMedia ? 1 : 0.4
                                onClicked: root.mediaCmd("play-pause")
                            }
                            RoundButton {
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
            implicitWidth: 720
            implicitHeight: 280

            RowLayout {
                anchors.fill: parent
                spacing: 14

                // Left: CoverVisualiser (radial animated bars + circular cover)
                DashCard {
                    Layout.preferredWidth: 196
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
                            color: root.cBgCardSoft
                            border.width: 1
                            border.color: root.mediaStatus === "Playing" ? root.cAccent : root.cBorder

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
                DashCard {
                    Layout.preferredWidth: 260
                    Layout.fillHeight: true
                    title: "Now Playing"
                    glyph: "♪"
                    padding: 16

                    ColumnLayout {
                        anchors.fill: parent
                        spacing: 10

                        Text {
                            Layout.fillWidth: true
                            text: root.hasMedia ? (root.mediaTitle || "Tanpa Judul") : "Tidak ada media yang sedang diputar"
                            color: root.cTextBright
                            font.family: root.fSans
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
                            font.family: root.fSans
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
                                color: root.cTrack
                                border.width: 1
                                border.color: root.cBorder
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
                            RoundButton {
                                glyph: "◀◀"; size: 34; enabled: root.hasMedia; opacity: root.hasMedia ? 1 : 0.4
                                onClicked: root.mediaCmd("previous")
                            }
                            RoundButton {
                                glyph: root.mediaStatus === "Playing" ? "❚❚" : "▶"; size: 42; enabled: root.hasMedia; opacity: root.hasMedia ? 1 : 0.4
                                onClicked: root.mediaCmd("play-pause")
                            }
                            RoundButton {
                                glyph: "▶▶"; size: 34; enabled: root.hasMedia; opacity: root.hasMedia ? 1 : 0.4
                                onClicked: root.mediaCmd("next")
                            }
                        }
                    }
                }

                // Right: Lyrics (LRCLIB)
                DashCard {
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
                                text: "Lyrics"
                                color: root.cAccent
                                font.family: root.fMono
                                font.pixelSize: 10
                                font.bold: true
                            }
                            Item { Layout.fillWidth: true }
                            Rectangle {
                                width: 22
                                height: 22
                                radius: 11
                                color: reloadHover.containsMouse ? root.cAccentSoftStrong : root.cSecondarySoft
                                border.width: 1
                                border.color: reloadHover.containsMouse ? root.cAccent : root.cBorder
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
                                        font.family: root.fSans
                                        font.pixelSize: lrcRow.isActive ? 12 : 10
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
                                            return "Memuat lirik..."
                                        if (root.lyricsMode === "error")
                                            return "Gagal memuat lirik"
                                        if (root.lyricsMode === "empty")
                                            return "Lirik tidak tersedia"
                                        return "Putar lagu untuk menampilkan lirik"
                                    }
                                    color: root.cText
                                    font.family: root.fSans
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
            implicitHeight: 330

            ColumnLayout {
                anchors.fill: parent
                spacing: 10

                // Top Row: 2 HeroCards (CPU + Memory)
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10

                    // CPU HeroCard
                    DashCard {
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
                                    text: "⚡  CPU"
                                    color: root.cAccent
                                    font.family: root.fSans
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
                    DashCard {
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
                                    text: "◈  Memory"
                                    color: root.cBronze
                                    font.family: root.fSans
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
                    DashCard {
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
                                color: root.cTrack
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
                    DashCard {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        title: "Network"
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
                    DashCard {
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
                                color: root.cTrack
                                border.width: 1
                                border.color: root.cBorder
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
                                    font.family: root.fSans
                                    font.pixelSize: 11
                                    elide: Text.ElideRight
                                }
                            }
                        }
                    }
                }

                // Quick jump bar to the full real-time Processes tab
                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 32
                    radius: 12
                    color: jumpProcMouse.containsMouse ? root.cAccentSoft : root.withAlpha(root.cBgCard, 0.62)
                    border.width: 1
                    border.color: jumpProcMouse.containsMouse ? root.cBorderStrong : root.cBorder
                    Behavior on color { ColorAnimation { duration: 150 } }
                    Behavior on border.color { ColorAnimation { duration: 150 } }

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 14
                        anchors.rightMargin: 14
                        spacing: 8
                        Text {
                            text: "⚙"
                            color: root.cAccent
                            font.family: root.fMono
                            font.pixelSize: 12
                        }
                        Text {
                            text: "Lihat Semua Proses Real-Time (CPU · RAM · GPU · PID · Kill)"
                            color: root.cText
                            font.family: root.fSans
                            font.pixelSize: 11
                        }
                        Item { Layout.fillWidth: true }
                        Text {
                            text: (root.procTotalCount > 0 ? root.procTotalCount + " proses  " : "") + "→"
                            color: root.cAccent
                            font.family: root.fMono
                            font.pixelSize: 11
                            font.bold: true
                        }
                    }

                    MouseArea {
                        id: jumpProcMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.currentTab = 4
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
                            font.family: root.fSans
                            font.pixelSize: 22
                            font.bold: true
                        }
                        Text {
                            text: root.dateText
                            color: root.cSub
                            font.family: root.fSans
                            font.pixelSize: 11
                        }
                    }
                    Item { Layout.fillWidth: true }
                    Row {
                        spacing: 18
                        Column {
                            Text { text: "☀ Sunrise"; color: root.cMuted; font.family: root.fSans; font.pixelSize: 10 }
                            Text { text: root.weatherSunrise || "–"; color: root.cAccent; font.family: root.fMono; font.pixelSize: 12; font.bold: true }
                        }
                        Column {
                            Text { text: "☾ Sunset"; color: root.cMuted; font.family: root.fSans; font.pixelSize: 10 }
                            Text { text: root.weatherSunset || "–"; color: root.cBronze; font.family: root.fMono; font.pixelSize: 12; font.bold: true }
                        }
                    }
                }

                // Big hero weather banner
                DashCard {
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
                                font.family: root.fSans
                                font.pixelSize: 32
                                font.bold: true
                            }
                            Text {
                                text: root.weatherDesc || "Tidak ada data cuaca"
                                color: root.cSub
                                font.family: root.fSans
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
                        delegate: DashCard {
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
                                    font.family: root.fSans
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
                DashCard {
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
                                        font.family: root.fSans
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

    // =========================================================================
    // TAB 4: ALL RUNNING PROCESSES (REAL-TIME CPU / RAM / GPU / PID / KILL)
    // =========================================================================
    Component {
        id: tabProcs
        Item {
            id: procsRoot
            implicitWidth: 960
            implicitHeight: 540

            ColumnLayout {
                anchors.fill: parent
                spacing: 8

                // ---- Top Header & Controls ----
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    // Live dot + title + exact count
                    Rectangle {
                        Layout.preferredHeight: 32
                        Layout.preferredWidth: procTitleRow.implicitWidth + 20
                        radius: 12
                        color: root.withAlpha(root.cBgCard, 0.62)
                        border.width: 1
                        border.color: root.cBorder

                        Row {
                            id: procTitleRow
                            anchors.centerIn: parent
                            spacing: 7

                            Rectangle {
                                anchors.verticalCenter: parent.verticalCenter
                                width: 8
                                height: 8
                                radius: 4
                                color: root.procPaused ? root.cBronze : root.cGreen
                                opacity: livePulse ? 1.0 : 0.45
                                property bool livePulse: true
                                Timer {
                                    running: root.procWatchActive
                                    interval: 900
                                    repeat: true
                                    onTriggered: parent.livePulse = !parent.livePulse
                                }
                                Behavior on opacity { NumberAnimation { duration: 400 } }
                            }

                            Text {
                                anchors.verticalCenter: parent.verticalCenter
                                text: root.procSearch.trim().length > 0
                                    ? (root.procShownCount + " / " + root.procTotalCount + " proses")
                                    : (root.procTotalCount + " proses")
                                color: root.cTextBright
                                font.family: root.fMono
                                font.pixelSize: 11
                                font.bold: true
                            }
                            Text {
                                anchors.verticalCenter: parent.verticalCenter
                                text: "· " + root.procRunningCount + "R"
                                color: root.cMuted
                                font.family: root.fMono
                                font.pixelSize: 10
                                visible: root.procTotalCount > 0
                            }
                        }
                    }

                    // Mini live system summary chips
                    Rectangle {
                        Layout.preferredHeight: 32
                        Layout.preferredWidth: cpuChipTxt.implicitWidth + 18
                        radius: 12
                        color: root.withAlpha(root.cBgCard, 0.62)
                        border.width: 1
                        border.color: root.cBorder
                        Text {
                            id: cpuChipTxt
                            anchors.centerIn: parent
                            text: "CPU " + root.procCpuTotal.toFixed(1) + "%"
                            color: root.procCpuTotal >= 75 ? root.cRed : root.cAccent
                            font.family: root.fMono
                            font.pixelSize: 10
                            font.bold: true
                        }
                    }

                    Rectangle {
                        Layout.preferredHeight: 32
                        Layout.preferredWidth: ramChipTxt.implicitWidth + 18
                        radius: 12
                        color: root.withAlpha(root.cBgCard, 0.62)
                        border.width: 1
                        border.color: root.cBorder
                        Text {
                            id: ramChipTxt
                            anchors.centerIn: parent
                            text: "RAM " + root.procMemUsedGb.toFixed(1) + "/" + root.procMemTotalGb.toFixed(1) + "G"
                            color: root.cBronze
                            font.family: root.fMono
                            font.pixelSize: 10
                            font.bold: true
                        }
                    }

                    // Mini live system summary chips — keep GPU/VRAM clear even with zero-width flicker
                    Rectangle {
                        Layout.preferredHeight: 32
                        Layout.preferredWidth: gpuChipTxt.implicitWidth + 18
                        radius: 12
                        color: root.withAlpha(root.cBgCard, 0.62)
                        border.width: 1
                        border.color: root.cBorder
                        visible: root.procGpuBusyPct >= 0 || root.procVramUsedMb >= 0
                        Text {
                            id: gpuChipTxt
                            anchors.centerIn: parent
                            text: {
                                let parts = []
                                if (root.procGpuBusyPct >= 0) parts.push("GPU " + Math.round(root.procGpuBusyPct) + "%")
                                if (root.procVramUsedMb >= 0 && root.procVramTotalMb > 0)
                                    parts.push(Math.round(root.procVramUsedMb) + "/" + Math.round(root.procVramTotalMb) + "M")
                                return parts.length > 0 ? parts.join(" · ") : "GPU –"
                            }
                            color: root.cGreen
                            font.family: root.fMono
                            font.pixelSize: 10
                            font.bold: true
                        }
                    }

                    Item { Layout.fillWidth: true }

                    // Search / Filter input
                    Rectangle {
                        Layout.preferredWidth: 220
                        Layout.preferredHeight: 32
                        radius: 12
                        color: root.withAlpha(root.cBgCardSoft, 0.85)
                        border.width: 1
                        border.color: searchInput.activeFocus ? root.cBorderStrong : root.cBorder

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 10
                            anchors.rightMargin: 8
                            spacing: 6

                            Text {
                                text: "⌕"
                                color: searchInput.activeFocus ? root.cAccent : root.cMuted
                                font.family: root.fMono
                                font.pixelSize: 13
                            }

                            TextInput {
                                id: searchInput
                                Layout.fillWidth: true
                                Layout.alignment: Qt.AlignVCenter
                                color: root.cTextBright
                                selectionColor: root.cAccentSoftStrong
                                selectedTextColor: root.cTextBright
                                font.family: root.fMono
                                font.pixelSize: 11
                                clip: true
                                text: root.procSearch
                                onTextChanged: {
                                    root.procSearch = text
                                    root.rebuildProcModel()
                                }
                                onActiveFocusChanged: root.procSearchFocused = activeFocus
                                Keys.onEscapePressed: {
                                    if (text.length > 0)
                                        text = ""
                                    else
                                        focus = false
                                }

                                Text {
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: "Filter nama / PID / user..."
                                    color: root.cMuted
                                    font.family: root.fMono
                                    font.pixelSize: 10
                                    visible: searchInput.text.length === 0 && !searchInput.activeFocus
                                }
                            }

                            Text {
                                text: "✕"
                                color: clearHover.containsMouse ? root.cAccent : root.cMuted
                                font.family: root.fMono
                                font.pixelSize: 10
                                visible: searchInput.text.length > 0
                                MouseArea {
                                    id: clearHover
                                    anchors.fill: parent
                                    anchors.margins: -4
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: searchInput.text = ""
                                }
                            }
                        }
                    }

                    // Pause / Resume live polling
                    Rectangle {
                        Layout.preferredHeight: 32
                        Layout.preferredWidth: pauseRow.implicitWidth + 18
                        radius: 12
                        color: root.procPaused
                            ? root.cSecondarySoft
                            : (pauseMouse.containsMouse ? root.cAccentSoft : root.withAlpha(root.cBgCard, 0.62))
                        border.width: 1
                        border.color: root.procPaused || pauseMouse.containsMouse ? root.cBorderStrong : root.cBorder
                        Row {
                            id: pauseRow
                            anchors.centerIn: parent
                            spacing: 5
                            Text {
                                text: root.procPaused ? "▶" : "❚❚"
                                color: root.procPaused ? root.cAccent : root.cSub
                                font.family: root.fMono
                                font.pixelSize: 10
                            }
                            Text {
                                text: root.procPaused ? "Resume" : "Pause"
                                color: root.cText
                                font.family: root.fSans
                                font.pixelSize: 10
                                font.bold: true
                            }
                        }
                        MouseArea {
                            id: pauseMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.procPaused = !root.procPaused
                        }
                    }

                    // Manual refresh
                    RoundButton {
                        glyph: "↻"
                        size: 32
                        onClicked: root.refreshProcsOnce()
                    }
                }

                // ---- Process Table Card ----
                Rectangle {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    radius: 18
                    color: root.withAlpha(root.cBgCard, 0.68)
                    border.width: 1
                    border.color: root.cBorder
                    clip: true

                    ColumnLayout {
                        anchors.fill: parent
                        spacing: 0

                        // Sortable Header Row
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 32
                            color: root.withAlpha(root.cBgCardSoft, 0.85)

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 12
                                anchors.rightMargin: 16
                                spacing: 8

                                // PID header
                                Item {
                                    Layout.preferredWidth: 66
                                    Layout.fillHeight: true
                                    Text {
                                        anchors.verticalCenter: parent.verticalCenter
                                        text: "PID" + (root.procSortKey === "pid" ? (root.procSortDesc ? " ▼" : " ▲") : "")
                                        color: root.procSortKey === "pid" ? root.cAccent : root.cSub
                                        font.family: root.fMono
                                        font.pixelSize: 10
                                        font.bold: true
                                    }
                                    MouseArea {
                                        anchors.fill: parent
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: root.setProcSort("pid")
                                    }
                                }

                                // Process header
                                Item {
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    Text {
                                        anchors.verticalCenter: parent.verticalCenter
                                        text: "PROSES / COMMAND" + (root.procSortKey === "name" ? (root.procSortDesc ? " ▼" : " ▲") : "")
                                        color: root.procSortKey === "name" ? root.cAccent : root.cSub
                                        font.family: root.fMono
                                        font.pixelSize: 10
                                        font.bold: true
                                    }
                                    MouseArea {
                                        anchors.fill: parent
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: root.setProcSort("name")
                                    }
                                }

                                // CPU header
                                Item {
                                    Layout.preferredWidth: 82
                                    Layout.fillHeight: true
                                    Text {
                                        anchors.verticalCenter: parent.verticalCenter
                                        anchors.right: parent.right
                                        text: "CPU" + (root.procSortKey === "cpu" ? (root.procSortDesc ? " ▼" : " ▲") : "")
                                        color: root.procSortKey === "cpu" ? root.cAccent : root.cSub
                                        font.family: root.fMono
                                        font.pixelSize: 10
                                        font.bold: true
                                    }
                                    MouseArea {
                                        anchors.fill: parent
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: root.setProcSort("cpu")
                                    }
                                }

                                // RAM header
                                Item {
                                    Layout.preferredWidth: 112
                                    Layout.fillHeight: true
                                    Text {
                                        anchors.verticalCenter: parent.verticalCenter
                                        anchors.right: parent.right
                                        text: "RAM" + (root.procSortKey === "mem" ? (root.procSortDesc ? " ▼" : " ▲") : "")
                                        color: root.procSortKey === "mem" ? root.cBronze : root.cSub
                                        font.family: root.fMono
                                        font.pixelSize: 10
                                        font.bold: true
                                    }
                                    MouseArea {
                                        anchors.fill: parent
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: root.setProcSort("mem")
                                    }
                                }

                                // GPU header
                                Item {
                                    Layout.preferredWidth: 104
                                    Layout.fillHeight: true
                                    Text {
                                        anchors.verticalCenter: parent.verticalCenter
                                        anchors.right: parent.right
                                        text: "GPU / VRAM" + (root.procSortKey === "gpu" ? (root.procSortDesc ? " ▼" : " ▲") : "")
                                        color: root.procSortKey === "gpu" ? root.cGreen : root.cSub
                                        font.family: root.fMono
                                        font.pixelSize: 10
                                        font.bold: true
                                    }
                                    MouseArea {
                                        anchors.fill: parent
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: root.setProcSort("gpu")
                                    }
                                }

                                // Action header
                                Item {
                                    Layout.preferredWidth: 120
                                    Layout.fillHeight: true
                                    Text {
                                        anchors.verticalCenter: parent.verticalCenter
                                        anchors.right: parent.right
                                        text: "AKSI"
                                        color: root.cSub
                                        font.family: root.fMono
                                        font.pixelSize: 10
                                        font.bold: true
                                    }
                                }
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            height: 1
                            color: root.cBorder
                        }

                        // Scrollable ListView showing LITERALLY ALL processes
                        Item {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            clip: true

                            ListView {
                                id: procListView
                                anchors.fill: parent
                                anchors.rightMargin: 10
                                model: procModel
                                boundsBehavior: Flickable.StopAtBounds
                                cacheBuffer: 600
                                clip: true

                                ScrollBar.vertical: ScrollBar {
                                    id: procScrollBar
                                    policy: ScrollBar.AlwaysOn
                                    width: 8
                                    anchors.top: parent.top
                                    anchors.bottom: parent.bottom
                                    anchors.right: parent.right
                                    anchors.rightMargin: -9
                                    contentItem: Rectangle {
                                        implicitWidth: 6
                                        radius: 3
                                        color: procScrollBar.pressed
                                            ? root.cAccent
                                            : (procScrollBar.hovered ? root.withAlpha(root.cAccent, 0.78) : root.withAlpha(root.cOutline, 0.7))
                                    }
                                    background: Rectangle {
                                        radius: 3
                                        color: root.withAlpha(root.cBgDeep, 0.35)
                                    }
                                }

                                delegate: Rectangle {
                                    id: procRow
                                    required property int index
                                    required property int pid
                                    required property string name
                                    required property string user
                                    required property string state
                                    required property real cpu
                                    required property real memMb
                                    required property real memPct
                                    required property real gpu
                                    required property real gpuVramMb
                                    required property real gpuGttMb
                                    required property bool gpuOk
                                    required property string cmd

                                    readonly property bool isConfirming: root.confirmKillPid === pid
                                    readonly property bool isHovered: rowMouse.containsMouse

                                    width: procListView.width
                                    height: 36
                                    color: isConfirming
                                        ? root.withAlpha(root.cRed, 0.16)
                                        : (isHovered
                                            ? root.withAlpha(root.cText, 0.08)
                                            : (index % 2 === 1 ? root.withAlpha(root.cBgDeep, 0.22) : "transparent"))

                                    MouseArea {
                                        id: rowMouse
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        acceptedButtons: Qt.NoButton
                                    }

                                    // Bottom hairline divider
                                    Rectangle {
                                        anchors.left: parent.left
                                        anchors.right: parent.right
                                        anchors.bottom: parent.bottom
                                        anchors.leftMargin: 10
                                        anchors.rightMargin: 6
                                        height: 1
                                        color: root.withAlpha(root.cBorder, 0.28)
                                    }

                                    RowLayout {
                                        anchors.fill: parent
                                        anchors.leftMargin: 12
                                        anchors.rightMargin: 6
                                        spacing: 8

                                        // PID
                                        Text {
                                            Layout.preferredWidth: 66
                                            text: "" + procRow.pid
                                            color: root.cMuted
                                            font.family: root.fMono
                                            font.pixelSize: 10
                                            elide: Text.ElideRight
                                        }

                                        // Name + user/state + cmdline
                                        Column {
                                            Layout.fillWidth: true
                                            Layout.alignment: Qt.AlignVCenter
                                            spacing: 1

                                            Row {
                                                width: parent.width
                                                spacing: 6
                                                Text {
                                                    text: procRow.name
                                                    color: root.cTextBright
                                                    font.family: root.fSans
                                                    font.pixelSize: 11
                                                    font.bold: true
                                                    elide: Text.ElideRight
                                                    width: Math.min(implicitWidth, Math.max(80, parent.width - 108))
                                                }
                                                Text {
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    text: procRow.user
                                                    color: procRow.user === "root" ? root.cBronze : root.cMuted
                                                    font.family: root.fMono
                                                    font.pixelSize: 9
                                                }
                                                Rectangle {
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    width: 14
                                                    height: 13
                                                    radius: 3
                                                    color: procRow.state === "R"
                                                        ? root.withAlpha(root.cGreen, 0.25)
                                                        : (procRow.state === "Z" ? root.withAlpha(root.cRed, 0.3) : root.withAlpha(root.cOutline, 0.25))
                                                    Text {
                                                        anchors.centerIn: parent
                                                        text: procRow.state
                                                        color: procRow.state === "R" ? root.cGreen : (procRow.state === "Z" ? root.cRed : root.cSub)
                                                        font.family: root.fMono
                                                        font.pixelSize: 8
                                                        font.bold: true
                                                    }
                                                }
                                            }

                                            Text {
                                                width: parent.width
                                                text: procRow.cmd
                                                color: root.cMuted
                                                font.family: root.fMono
                                                font.pixelSize: 9
                                                elide: Text.ElideRight
                                                opacity: 0.78
                                            }
                                        }

                                        // CPU % + mini bar
                                        Column {
                                            Layout.preferredWidth: 82
                                            Layout.alignment: Qt.AlignVCenter
                                            spacing: 3
                                            Text {
                                                width: parent.width
                                                horizontalAlignment: Text.AlignRight
                                                text: procRow.cpu.toFixed(1) + "%"
                                                color: procRow.cpu >= 25 ? root.cRed : (procRow.cpu >= 5 ? root.cAccent : root.cText)
                                                font.family: root.fMono
                                                font.pixelSize: 10
                                                font.bold: procRow.cpu >= 5
                                            }
                                            Rectangle {
                                                width: parent.width
                                                height: 3
                                                radius: 2
                                                color: root.withAlpha(root.cTrack, 0.7)
                                                Rectangle {
                                                    width: parent.width * Math.max(0, Math.min(1, procRow.cpu / 100.0))
                                                    height: parent.height
                                                    radius: 2
                                                    color: procRow.cpu >= 25 ? root.cRed : root.cAccent
                                                }
                                            }
                                        }

                                        // RAM MB/GB + % + mini bar
                                        Column {
                                            Layout.preferredWidth: 112
                                            Layout.alignment: Qt.AlignVCenter
                                            spacing: 3
                                            Row {
                                                anchors.right: parent.right
                                                spacing: 4
                                                Text {
                                                    text: root.fmtMemMb(procRow.memMb)
                                                    color: procRow.memPct >= 10 ? root.cBronze : root.cText
                                                    font.family: root.fMono
                                                    font.pixelSize: 10
                                                    font.bold: procRow.memPct >= 5
                                                }
                                                Text {
                                                    text: procRow.memPct.toFixed(1) + "%"
                                                    color: root.cMuted
                                                    font.family: root.fMono
                                                    font.pixelSize: 9
                                                    anchors.verticalCenter: parent.verticalCenter
                                                }
                                            }
                                            Rectangle {
                                                width: parent.width
                                                height: 3
                                                radius: 2
                                                color: root.withAlpha(root.cTrack, 0.7)
                                                Rectangle {
                                                    width: parent.width * Math.max(0, Math.min(1, procRow.memPct / 100.0))
                                                    height: parent.height
                                                    radius: 2
                                                    color: root.cBronze
                                                }
                                            }
                                        }

                                        // GPU % + VRAM MB
                                        Column {
                                            Layout.preferredWidth: 104
                                            Layout.alignment: Qt.AlignVCenter
                                            spacing: 2
                                            Text {
                                                width: parent.width
                                                horizontalAlignment: Text.AlignRight
                                                text: procRow.gpuOk ? (procRow.gpu.toFixed(1) + "%") : "–"
                                                color: !procRow.gpuOk
                                                    ? root.cMuted
                                                    : (procRow.gpu >= 2 ? root.cGreen : root.cSub)
                                                font.family: root.fMono
                                                font.pixelSize: 10
                                                font.bold: procRow.gpu >= 2
                                            }
                                            Text {
                                                width: parent.width
                                                horizontalAlignment: Text.AlignRight
                                                text: procRow.gpuOk
                                                    ? (procRow.gpuVramMb > 0 ? Math.round(procRow.gpuVramMb) + " MB VRAM" : (procRow.gpuGttMb > 0 ? Math.round(procRow.gpuGttMb) + " MB GTT" : ""))
                                                    : "no access"
                                                color: root.cMuted
                                                font.family: root.fMono
                                                font.pixelSize: 8
                                                opacity: procRow.gpuOk ? 0.85 : 0.55
                                            }
                                        }

                                        // Kill action (direct per row, PID-locked inline confirm)
                                        Item {
                                            Layout.preferredWidth: 120
                                            Layout.preferredHeight: 24
                                            Layout.alignment: Qt.AlignVCenter

                                            // Default single Kill pill
                                            Rectangle {
                                                visible: !procRow.isConfirming
                                                anchors.right: parent.right
                                                anchors.verticalCenter: parent.verticalCenter
                                                width: 54
                                                height: 22
                                                radius: 8
                                                color: killBtnMouse.containsMouse
                                                    ? root.withAlpha(root.cRed, 0.28)
                                                    : root.withAlpha(root.cBgCardSoft, 0.65)
                                                border.width: 1
                                                border.color: killBtnMouse.containsMouse
                                                    ? root.cRed
                                                    : root.withAlpha(root.cBorder, 0.9)
                                                Behavior on color { ColorAnimation { duration: 120 } }
                                                Behavior on border.color { ColorAnimation { duration: 120 } }

                                                Text {
                                                    anchors.centerIn: parent
                                                    text: "Kill"
                                                    color: killBtnMouse.containsMouse ? root.cRed : root.cSub
                                                    font.family: root.fMono
                                                    font.pixelSize: 10
                                                    font.bold: true
                                                }
                                                MouseArea {
                                                    id: killBtnMouse
                                                    anchors.fill: parent
                                                    hoverEnabled: true
                                                    cursorShape: Qt.PointingHandCursor
                                                    onClicked: {
                                                        root.confirmKillPid = procRow.pid
                                                        root.confirmKillName = procRow.name
                                                    }
                                                }
                                            }

                                            // Inline confirm: TERM | KILL | X
                                            Row {
                                                visible: procRow.isConfirming
                                                anchors.right: parent.right
                                                anchors.verticalCenter: parent.verticalCenter
                                                spacing: 3

                                                Rectangle {
                                                    width: 42
                                                    height: 22
                                                    radius: 6
                                                    color: termMouse.containsMouse ? root.withAlpha(root.cBronze, 0.42) : root.withAlpha(root.cBronze, 0.22)
                                                    border.width: 1
                                                    border.color: root.cBronze
                                                    Text {
                                                        anchors.centerIn: parent
                                                        text: "TERM"
                                                        color: root.cTextBright
                                                        font.family: root.fMono
                                                        font.pixelSize: 8
                                                        font.bold: true
                                                    }
                                                    MouseArea {
                                                        id: termMouse
                                                        anchors.fill: parent
                                                        hoverEnabled: true
                                                        cursorShape: Qt.PointingHandCursor
                                                        onClicked: root.killProcess(procRow.pid, "TERM")
                                                    }
                                                }

                                                Rectangle {
                                                    width: 42
                                                    height: 22
                                                    radius: 6
                                                    color: forceMouse.containsMouse ? root.withAlpha(root.cRed, 0.55) : root.withAlpha(root.cRed, 0.32)
                                                    border.width: 1
                                                    border.color: root.cRed
                                                    Text {
                                                        anchors.centerIn: parent
                                                        text: "KILL"
                                                        color: root.cTextBright
                                                        font.family: root.fMono
                                                        font.pixelSize: 8
                                                        font.bold: true
                                                    }
                                                    MouseArea {
                                                        id: forceMouse
                                                        anchors.fill: parent
                                                        hoverEnabled: true
                                                        cursorShape: Qt.PointingHandCursor
                                                        onClicked: root.killProcess(procRow.pid, "KILL")
                                                    }
                                                }

                                                Rectangle {
                                                    width: 22
                                                    height: 22
                                                    radius: 6
                                                    color: cancelMouse.containsMouse ? root.cHover : root.withAlpha(root.cBgCardSoft, 0.7)
                                                    border.width: 1
                                                    border.color: root.cBorder
                                                    Text {
                                                        anchors.centerIn: parent
                                                        text: "✕"
                                                        color: root.cSub
                                                        font.family: root.fMono
                                                        font.pixelSize: 9
                                                    }
                                                    MouseArea {
                                                        id: cancelMouse
                                                        anchors.fill: parent
                                                        hoverEnabled: true
                                                        cursorShape: Qt.PointingHandCursor
                                                        onClicked: {
                                                            root.confirmKillPid = -1
                                                            root.confirmKillName = ""
                                                        }
                                                    }
                                                }
                                            }
                                        }
                                    }
                                }
                            }

                            // Loading / Empty state
                            ColumnLayout {
                                anchors.centerIn: parent
                                spacing: 6
                                visible: procModel.count === 0

                                Text {
                                    Layout.alignment: Qt.AlignHCenter
                                    text: root.procLoading ? "Memuat semua proses..." : "Tidak ada proses yang cocok"
                                    color: root.cText
                                    font.family: root.fSans
                                    font.pixelSize: 13
                                    font.bold: true
                                }
                                Text {
                                    Layout.alignment: Qt.AlignHCenter
                                    text: root.procSearch.trim().length > 0
                                        ? ("Filter: \"" + root.procSearch + "\"")
                                        : "Membaca /proc & /proc/*/fdinfo..."
                                    color: root.cMuted
                                    font.family: root.fMono
                                    font.pixelSize: 10
                                }
                            }
                        }
                    }
                }

                // ---- Bottom status / toast bar ----
                RowLayout {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 20
                    spacing: 8

                    Text {
                        text: root.procToastText.length > 0
                            ? root.procToastText
                            : (root.confirmKillPid >= 0
                                ? ("Konfirmasi kill: " + root.confirmKillName + " (PID " + root.confirmKillPid + ") — TERM (halus) atau KILL (paksa)")
                                : "Scroll ke bawah untuk melihat semua proses · Klik header kolom untuk urutkan · GPU via DRM fdinfo (no access = proses root)")
                        color: root.procToastText.length > 0
                            ? (root.procToastErr ? root.cRed : root.cGreen)
                            : (root.confirmKillPid >= 0 ? root.cBronze : root.cMuted)
                        font.family: root.fMono
                        font.pixelSize: 10
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }

                    Text {
                        text: root.procPaused ? "PAUSED" : "LIVE 1.5s"
                        color: root.procPaused ? root.cBronze : root.cGreen
                        font.family: root.fMono
                        font.pixelSize: 9
                        font.bold: true
                    }
                }
            }
        }
    }
}
