import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Services.Pipewire
import Quickshell.Services.UPower
import Quickshell.Bluetooth
import Quickshell.Networking

Scope {
    id: root

    readonly property string homeDir: Quickshell.env("HOME") || ""
    readonly property string cacheDir: homeDir + "/.cache/ronan-shell"

    // ---- Native CPU / RAM / Swap / Uptime / Net / Temp / GPU ----
    property int cpuPct: 0
    property int gpuPct: 0
    property int ramPct: 0
    property real ramUsedGb: 0.0
    property real ramTotalGb: 0.0
    property int swapPct: 0
    property real swapUsedGb: 0.0
    property real swapTotalGb: 0.0
    property int zramPct: 0
    property bool hasZram: false
    property bool hasSwap: false
    property int cpuTemp: 0
    property string uptimeText: "up 0m"
    property string rxText: "0 B/s"
    property string txText: "0 B/s"
    property real rxBytesPerSec: 0
    property real txBytesPerSec: 0
    property var cpuHistory: [0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0]
    property var ramHistory: [0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0]

    // Slow / static system metadata
    property real diskUsedGb: 0.0
    property real diskTotalGb: 0.0
    property int diskPct: 0
    property string ipAddress: "Offline"
    property string kernelVersion: ""
    property string osName: "Arch Linux"
    property string hostName: "Ronan-ArchLinux"
    property string wmName: "Niri"
    property var topProcs: []
    property var distroboxes: []

    // Container pill status for Top Bar (BSD / Distrobox / Nix / Kali)
    property bool bsdAvailable: false
    property bool bsdRunning: false
    property string bsdLabel: " BSD"
    property string bsdTooltip: "FreeBSD VM"

    // Weather & Holiday
    property var weather: ({
        temp_c: "", feels_like: "", desc: "", location: "",
        humidity: "", wind: "", aqi: "", forecast: []
    })
    property var holiday: ({ name: "", days: "" })

    // ---- Native UPower Battery ----
    readonly property var batDevice: UPower.displayDevice
    readonly property bool hasBattery: Boolean(batDevice && batDevice.isPresent && batDevice.type === UPowerDeviceType.Battery)
    readonly property int batteryPct: hasBattery ? Math.round((batDevice.percentage || 0) * 100) : 100
    readonly property bool batteryCharging: hasBattery && batDevice.state === UPowerDeviceState.Charging
    readonly property bool batteryPlugged: hasBattery && (batDevice.state === UPowerDeviceState.FullyCharged || batDevice.state === UPowerDeviceState.PendingCharge)
    readonly property string batteryStatus: !hasBattery ? "AC"
        : batteryCharging ? "Charging"
        : batteryPlugged ? "Full"
        : "Discharging"
    readonly property string batteryTimeText: {
        if (!hasBattery) return ""
        const secs = batteryCharging ? (batDevice.timeToFull || 0) : (batDevice.timeToEmpty || 0)
        if (secs <= 0) return ""
        const h = Math.floor(secs / 3600)
        const m = Math.floor((secs % 3600) / 60)
        return h > 0 ? (h + "h " + m + "m") : (m + "m")
    }

    // ---- Native PipeWire Audio (Master Sink, Source, & Per-App Mixer Streams) ----
    readonly property var defaultSink: Pipewire.defaultAudioSink
    readonly property var defaultSource: Pipewire.defaultAudioSource

    PwObjectTracker {
        objects: {
            const list = []
            if (Pipewire.defaultAudioSink) list.push(Pipewire.defaultAudioSink)
            if (Pipewire.defaultAudioSource) list.push(Pipewire.defaultAudioSource)
            const nodes = Pipewire.nodes ? Pipewire.nodes.values : []
            for (let i = 0; i < nodes.length; i++) {
                const n = nodes[i]
                if (n && n.audio) list.push(n)
            }
            return list
        }
    }

    readonly property int volumePct: (defaultSink && defaultSink.audio && isFinite(defaultSink.audio.volume))
        ? Math.round(defaultSink.audio.volume * 100) : 0
    readonly property bool volumeMuted: Boolean(defaultSink && defaultSink.audio && defaultSink.audio.muted)
    readonly property int micPct: (defaultSource && defaultSource.audio && isFinite(defaultSource.audio.volume))
        ? Math.round(defaultSource.audio.volume * 100) : 0
    readonly property bool micMuted: Boolean(defaultSource && defaultSource.audio && defaultSource.audio.muted)

    readonly property var audioSinks: {
        const nodes = Pipewire.nodes ? Pipewire.nodes.values : []
        const out = []
        for (let i = 0; i < nodes.length; i++) {
            const n = nodes[i]
            if (n && n.audio && n.isSink && !n.isStream) out.push(n)
        }
        return out
    }

    readonly property var audioSources: {
        const nodes = Pipewire.nodes ? Pipewire.nodes.values : []
        const out = []
        for (let i = 0; i < nodes.length; i++) {
            const n = nodes[i]
            if (n && n.audio && !n.isSink && !n.isStream) out.push(n)
        }
        return out
    }

    readonly property var audioStreams: {
        const nodes = Pipewire.nodes ? Pipewire.nodes.values : []
        const out = []
        for (let i = 0; i < nodes.length; i++) {
            const n = nodes[i]
            if (!n || !n.audio || !n.isStream || !n.isSink) continue
            const props = n.properties || ({})
            const appName = props["application.name"] || n.nickname || n.description || n.name || "App"
            const mediaName = props["media.name"] || ""
            out.push({
                node: n,
                id: n.id,
                name: String(appName),
                media: String(mediaName),
                volume: isFinite(n.audio.volume) ? Math.round(n.audio.volume * 100) : 100,
                muted: Boolean(n.audio.muted)
            })
        }
        return out
    }

    function setVolume(pct) {
        if (!defaultSink || !defaultSink.audio) return
        const clamped = Math.max(0, Math.min(150, Number(pct)))
        defaultSink.audio.volume = clamped / 100.0
    }

    function adjustVolume(deltaPct) {
        if (!defaultSink || !defaultSink.audio) return
        const next = Math.max(0, Math.min(150, root.volumePct + Number(deltaPct)))
        defaultSink.audio.volume = next / 100.0
    }

    function toggleMute() {
        if (!defaultSink || !defaultSink.audio) return
        defaultSink.audio.muted = !defaultSink.audio.muted
    }

    function setMicVolume(pct) {
        if (!defaultSource || !defaultSource.audio) return
        const clamped = Math.max(0, Math.min(150, Number(pct)))
        defaultSource.audio.volume = clamped / 100.0
    }

    function toggleMicMute() {
        if (!defaultSource || !defaultSource.audio) return
        defaultSource.audio.muted = !defaultSource.audio.muted
    }

    function setNodeVolume(node, pct) {
        if (!node || !node.audio) return
        const clamped = Math.max(0, Math.min(150, Number(pct)))
        node.audio.volume = clamped / 100.0
    }

    function toggleNodeMute(node) {
        if (!node || !node.audio) return
        node.audio.muted = !node.audio.muted
    }

    function setDefaultSink(node) {
        if (!node) return
        Pipewire.preferredDefaultAudioSink = node
    }

    function setDefaultSource(node) {
        if (!node) return
        Pipewire.preferredDefaultAudioSource = node
    }

    // ---- Native Bluetooth ----
    readonly property var btAdapter: Bluetooth.defaultAdapter
    readonly property bool btAvailable: Boolean(btAdapter)
    readonly property bool btEnabled: Boolean(btAdapter && btAdapter.enabled)
    readonly property var btDevices: Bluetooth.devices ? Bluetooth.devices.values : []
    readonly property var btConnectedDevices: {
        const out = []
        for (let i = 0; i < btDevices.length; i++) {
            if (btDevices[i] && btDevices[i].connected) out.push(btDevices[i])
        }
        return out
    }
    readonly property string btConnectedName: btConnectedDevices.length > 0
        ? (btConnectedDevices[0].name || btConnectedDevices[0].deviceName || "Connected") : ""

    function toggleBluetooth() {
        if (!btAdapter) return
        btAdapter.enabled = !btAdapter.enabled
    }

    // ---- Native Networking ----
    readonly property bool wifiAvailable: {
        const devs = Networking.devices ? Networking.devices.values : []
        for (let i = 0; i < devs.length; i++) {
            if (devs[i] && devs[i].type === DeviceType.Wifi) return true
        }
        return false
    }
    readonly property var wifiDevice: {
        const devs = Networking.devices ? Networking.devices.values : []
        for (let i = 0; i < devs.length; i++) {
            if (devs[i] && devs[i].type === DeviceType.Wifi) return devs[i]
        }
        return null
    }
    readonly property bool wifiEnabled: Boolean(Networking.wifiEnabled)
    readonly property var wifiNetworks: (wifiDevice && wifiDevice.networks) ? wifiDevice.networks.values : []
    readonly property var activeWifiNetwork: {
        for (let i = 0; i < wifiNetworks.length; i++) {
            if (wifiNetworks[i] && wifiNetworks[i].connected) return wifiNetworks[i]
        }
        return null
    }
    readonly property bool wifiConnected: Boolean(activeWifiNetwork)
    readonly property string wifiSsid: activeWifiNetwork ? String(activeWifiNetwork.name || "") : ""
    readonly property int wifiStrength: activeWifiNetwork ? Math.round((activeWifiNetwork.signalStrength || 0) * 100) : 0

    readonly property bool wiredConnected: {
        const devs = Networking.devices ? Networking.devices.values : []
        for (let i = 0; i < devs.length; i++) {
            if (devs[i] && devs[i].type === DeviceType.Wired && devs[i].connected) return true
        }
        return false
    }
    readonly property bool networkOnline: wiredConnected || wifiConnected
    readonly property string networkIcon: {
        if (wiredConnected) return "󰈀"
        if (!wifiEnabled) return "󰤭"
        if (!wifiConnected) return "󰤯"
        if (wifiStrength >= 75) return "󰤨"
        if (wifiStrength >= 50) return "󰤥"
        if (wifiStrength >= 25) return "󰤢"
        return "󰤟"
    }
    readonly property string networkLabel: {
        if (wiredConnected) return "ETH"
        if (!wifiEnabled) return "Off"
        if (wifiConnected && wifiSsid.length > 0) return wifiSsid
        return "Offline"
    }

    function toggleWifi() {
        Networking.wifiEnabled = !Networking.wifiEnabled
    }

    function scanWifi() {
        if (wifiDevice) wifiDevice.scannerEnabled = true
    }

    // ---- Native /proc & /sys FileViews (zero fork!) ----
    FileView { id: procStat; path: "/proc/stat"; blockLoading: true; printErrors: false }
    FileView { id: procMeminfo; path: "/proc/meminfo"; blockLoading: true; printErrors: false }
    FileView { id: procUptime; path: "/proc/uptime"; blockLoading: true; printErrors: false }
    FileView { id: procNetDev; path: "/proc/net/dev"; blockLoading: true; printErrors: false }
    FileView { id: procSwaps; path: "/proc/swaps"; blockLoading: true; printErrors: false }
    FileView { id: osReleaseFile; path: "/etc/os-release"; blockLoading: true; printErrors: false }
    FileView { id: hostnameFile; path: "/etc/hostname"; blockLoading: true; printErrors: false }
    FileView { id: kernelFile; path: "/proc/sys/kernel/osrelease"; blockLoading: true; printErrors: false }

    // Dynamic hwmon & gpu paths detected once at startup
    property string tempFilePath: ""
    property string gpuBusyPath: ""
    FileView { id: tempFile; path: root.tempFilePath; blockLoading: true; printErrors: false }
    FileView { id: gpuFile; path: root.gpuBusyPath; blockLoading: true; printErrors: false }

    // Special YOASOBI synced lyrics file
    FileView {
        id: specialMonsterLrc
        path: Qt.resolvedUrl("../dashboard/special-yoasobi-monster.lrc").toString().replace(/^file:\/\//, "")
        blockLoading: true
        printErrors: false
    }

    // Cached weather file fallback
    FileView {
        id: weatherCacheFile
        path: root.cacheDir + "/weather-cache.json"
        blockLoading: true
        printErrors: false
    }

    QtObject {
        id: priv
        property real prevCpuTotal: 0
        property real prevCpuIdle: 0
        property real prevRx: -1
        property real prevTx: -1
        property double prevNetMs: 0
        property var lyricsCache: ({})
    }

    function fmtRate(bps) {
        if (bps >= 1048576) return (bps / 1048576).toFixed(1) + " MB/s"
        if (bps >= 1024) return (bps / 1024).toFixed(0) + " KB/s"
        return Math.round(bps) + " B/s"
    }

    function pollFastProc() {
        // 1. CPU from /proc/stat
        procStat.reload()
        const statTxt = procStat.text() || ""
        const firstLine = statTxt.split("\n")[0] || ""
        if (firstLine.indexOf("cpu ") === 0) {
            const parts = firstLine.trim().split(/\s+/).slice(1, 9).map(Number)
            let total = 0
            for (let i = 0; i < parts.length; i++) total += (parts[i] || 0)
            const idle = (parts[3] || 0) + (parts[4] || 0)
            if (priv.prevCpuTotal > 0) {
                const dt = total - priv.prevCpuTotal
                const di = idle - priv.prevCpuIdle
                if (dt > 0) root.cpuPct = Math.max(0, Math.min(100, Math.round(100 * (dt - di) / dt)))
            }
            priv.prevCpuTotal = total
            priv.prevCpuIdle = idle
        }

        // 2. RAM & Swap from /proc/meminfo
        procMeminfo.reload()
        const memTxt = procMeminfo.text() || ""
        let mTotal = 0, mAvail = 0, sTotal = 0, sFree = 0
        const mLines = memTxt.split("\n")
        for (let i = 0; i < mLines.length; i++) {
            const ln = mLines[i]
            if (ln.indexOf("MemTotal:") === 0) mTotal = parseInt(ln.split(/\s+/)[1] || "0", 10)
            else if (ln.indexOf("MemAvailable:") === 0) mAvail = parseInt(ln.split(/\s+/)[1] || "0", 10)
            else if (ln.indexOf("SwapTotal:") === 0) sTotal = parseInt(ln.split(/\s+/)[1] || "0", 10)
            else if (ln.indexOf("SwapFree:") === 0) sFree = parseInt(ln.split(/\s+/)[1] || "0", 10)
        }
        if (mTotal > 0) {
            const usedKb = Math.max(0, mTotal - mAvail)
            root.ramTotalGb = Number((mTotal / 1048576).toFixed(1))
            root.ramUsedGb = Number((usedKb / 1048576).toFixed(1))
            root.ramPct = Math.round(100 * usedKb / mTotal)
        }
        if (sTotal > 0) {
            const sUsed = Math.max(0, sTotal - sFree)
            root.swapTotalGb = Number((sTotal / 1048576).toFixed(1))
            root.swapUsedGb = Number((sUsed / 1048576).toFixed(1))
            root.swapPct = Math.round(100 * sUsed / sTotal)
        }

        // 3. ZRAM vs Disk Swap from /proc/swaps
        procSwaps.reload()
        const swLines = (procSwaps.text() || "").split("\n").slice(1)
        let zTot = 0, zUsed = 0, dTot = 0, dUsed = 0
        for (let i = 0; i < swLines.length; i++) {
            const cols = swLines[i].trim().split(/\s+/)
            if (cols.length < 4) continue
            const sz = parseInt(cols[2] || "0", 10)
            const us = parseInt(cols[3] || "0", 10)
            if (cols[0].indexOf("zram") !== -1) { zTot += sz; zUsed += us }
            else { dTot += sz; dUsed += us }
        }
        root.hasZram = zTot > 0
        root.zramPct = zTot > 0 ? Math.round(100 * zUsed / zTot) : 0
        root.hasSwap = dTot > 0

        // 4. Uptime
        procUptime.reload()
        const upSec = Math.floor(parseFloat((procUptime.text() || "0").split(/\s+/)[0]) || 0)
        const upD = Math.floor(upSec / 86400)
        const upH = Math.floor((upSec % 86400) / 3600)
        const upM = Math.floor((upSec % 3600) / 60)
        root.uptimeText = upD > 0 ? ("up " + upD + "d " + upH + "h") : (upH > 0 ? ("up " + upH + "h " + upM + "m") : ("up " + upM + "m"))

        // 5. Net throughput from /proc/net/dev
        procNetDev.reload()
        const nLines = (procNetDev.text() || "").split("\n").slice(2)
        let rxSum = 0, txSum = 0
        for (let i = 0; i < nLines.length; i++) {
            const colon = nLines[i].indexOf(":")
            if (colon < 0) continue
            const iface = nLines[i].slice(0, colon).trim()
            if (!iface || iface === "lo" || iface.indexOf("docker") === 0 || iface.indexOf("veth") === 0 || iface.indexOf("br-") === 0 || iface.indexOf("tailscale") === 0 || iface.indexOf("tun") === 0 || iface.indexOf("wg") === 0) continue
            const vals = nLines[i].slice(colon + 1).trim().split(/\s+/)
            if (vals.length >= 9) {
                rxSum += parseFloat(vals[0] || "0")
                txSum += parseFloat(vals[8] || "0")
            }
        }
        const nowMs = Date.now()
        if (priv.prevRx >= 0 && nowMs > priv.prevNetMs) {
            const dt = (nowMs - priv.prevNetMs) / 1000.0
            root.rxBytesPerSec = Math.max(0, (rxSum - priv.prevRx) / dt)
            root.txBytesPerSec = Math.max(0, (txSum - priv.prevTx) / dt)
            root.rxText = fmtRate(root.rxBytesPerSec)
            root.txText = fmtRate(root.txBytesPerSec)
        }
        priv.prevRx = rxSum
        priv.prevTx = txSum
        priv.prevNetMs = nowMs

        // 6. CPU Temp & GPU Busy
        if (root.tempFilePath.length > 0) {
            tempFile.reload()
            const rawT = parseInt((tempFile.text() || "").trim(), 10)
            if (isFinite(rawT) && rawT > 0) root.cpuTemp = Math.round(rawT / 1000.0)
        }
        if (root.gpuBusyPath.length > 0) {
            gpuFile.reload()
            const rawG = parseInt((gpuFile.text() || "").trim(), 10)
            if (isFinite(rawG)) root.gpuPct = Math.max(0, Math.min(100, rawG))
        }

        // 7. Sparkline history
        const ch = root.cpuHistory.slice(1); ch.push(root.cpuPct); root.cpuHistory = ch
        const rh = root.ramHistory.slice(1); rh.push(root.ramPct); root.ramHistory = rh
    }

    // One-time hardware sensor discovery (runs once at boot, <15ms shell)
    Process {
        id: sensorProbe
        command: ["/bin/sh", "-c",
            "t=''; for d in /sys/class/hwmon/hwmon*; do n=$(cat \"$d/name\" 2>/dev/null); " +
            "if [ \"$n\" = k10temp ] || [ \"$n\" = coretemp ] || [ \"$n\" = zenpower ]; then t=\"$d/temp1_input\"; break; fi; done; " +
            "[ -z \"$t\" ] && for d in /sys/class/hwmon/hwmon*; do [ -r \"$d/temp1_input\" ] && t=\"$d/temp1_input\" && break; done; " +
            "g=''; for c in /sys/class/drm/card*/device/gpu_busy_percent; do [ -r \"$c\" ] && g=\"$c\" && break; done; " +
            "printf '%s\\n%s\\n' \"$t\" \"$g\""
        ]
        stdout: StdioCollector {
            onStreamFinished: {
                const lines = (text || "").split("\n")
                if (lines[0] && lines[0].trim().length > 0) root.tempFilePath = lines[0].trim()
                if (lines[1] && lines[1].trim().length > 0) root.gpuBusyPath = lines[1].trim()
                root.pollFastProc()
            }
        }
    }

    // Slow disk + IP + BSD status probe (runs every 15s, tiny shell — ZERO Python!)
    Process {
        id: slowProbe
        command: ["/bin/sh", "-c",
            "df -B1 / 2>/dev/null | awk 'NR==2{printf \"DISK %s %s %s\\n\", $3, $2, $5}'; " +
            "ip -4 route get 1.1.1.1 2>/dev/null | awk '{for(i=1;i<=NF;i++) if($i==\"src\"){print \"IP\", $(i+1); exit}}'; " +
            "if command -v bsdctl >/dev/null 2>&1 || [ -x \"$HOME/.local/bin/bsdctl\" ]; then " +
            "  b=$(command -v bsdctl 2>/dev/null || printf '%s' \"$HOME/.local/bin/bsdctl\"); " +
            "  out=$(\"$b\" status 2>/dev/null | head -n 1 || true); " +
            "  printf 'BSD 1 %s\\n' \"$out\"; " +
            "else printf 'BSD 0\\n'; fi"
        ]
        stdout: StdioCollector {
            onStreamFinished: {
                let gotIp = false
                const lines = (text || "").split("\n")
                for (let i = 0; i < lines.length; i++) {
                    const ln = lines[i].trim()
                    if (ln.indexOf("DISK ") === 0) {
                        const p = ln.split(/\s+/)
                        const used = parseFloat(p[1] || "0") / 1073741824.0
                        const tot = parseFloat(p[2] || "0") / 1073741824.0
                        const pct = parseInt((p[3] || "0").replace("%", ""), 10)
                        root.diskUsedGb = Number(used.toFixed(1))
                        root.diskTotalGb = Number(tot.toFixed(1))
                        root.diskPct = isFinite(pct) ? pct : 0
                    } else if (ln.indexOf("IP ") === 0) {
                        root.ipAddress = ln.slice(3).trim() || "Offline"
                        gotIp = true
                    } else if (ln.indexOf("BSD ") === 0) {
                        const parts = ln.split(/\s+/)
                        root.bsdAvailable = parts[1] === "1"
                        const rest = ln.slice(6).trim()
                        root.bsdRunning = /running|up|active|online/i.test(rest)
                        root.bsdLabel = root.bsdRunning ? " BSD ●" : " BSD"
                        root.bsdTooltip = rest.length > 0 ? ("FreeBSD · " + rest) : "FreeBSD VM"
                    }
                }
                if (!gotIp) root.ipAddress = "Offline"
            }
        }
    }

    // ---- Async curl Weather (avoids Qt 6.12 QHttp2Stream segfault, ZERO Python!) ----
    Process {
        id: weatherProc
        command: ["/usr/bin/curl", "-fsSL", "--max-time", "8", "https://wttr.in/?format=j1"]
        stdout: StdioCollector {
            onStreamFinished: {
                if (!text || text.length === 0) return
                try {
                    const data = JSON.parse(text)
                    const cur = (data.current_condition && data.current_condition[0]) || null
                    const area = (data.nearest_area && data.nearest_area[0]) || null
                    if (cur) {
                        const loc = (area && area.areaName && area.areaName[0] && area.areaName[0].value) || "Local"
                        const desc = (cur.weatherDesc && cur.weatherDesc[0] && cur.weatherDesc[0].value) || ""
                        const fc = []
                        const days = data.weather || []
                        for (let i = 0; i < Math.min(3, days.length); i++) {
                            fc.push({
                                date: days[i].date || "",
                                max: days[i].maxtempC || "",
                                min: days[i].mintempC || ""
                            })
                        }
                        root.weather = {
                            temp_c: String(cur.temp_C || ""),
                            feels_like: String(cur.FeelsLikeC || ""),
                            desc: desc,
                            location: loc,
                            humidity: String(cur.humidity || "") + "%",
                            wind: String(cur.windspeedKmph || "") + " km/h",
                            aqi: "",
                            forecast: fc
                        }
                    }
                } catch (e) {}
            }
        }
    }

    function fetchWeather() {
        if (!weatherProc.running) weatherProc.running = true
    }

    // ---- Native JS LRC Parser + Async curl LRCLIB Lyrics (avoids Qt QHttp2Stream crash!) ----
    property int _lyricsReqSeq: 0
    property var _lyricsActive: null
    property var _lyricsPending: null
    property string _lyricsBuf: ""

    function _finishLyricsObj(req, obj) {
        let res = { ok: true, mode: "empty", cached: false, lines: [] }
        if (obj && obj.syncedLyrics && String(obj.syncedLyrics).trim().length > 0) {
            res = { ok: true, mode: "synced", cached: false, lines: parseLrc(obj.syncedLyrics) }
        } else if (obj && obj.plainLyrics && String(obj.plainLyrics).trim().length > 0) {
            const pl = String(obj.plainLyrics).split(/\r?\n/).map(s => ({ ts: -1.0, text: s.trim() || " " }))
            res = { ok: true, mode: "plain", cached: false, lines: pl }
        }
        priv.lyricsCache[req.key] = res
        if (req.reqId === root._lyricsReqSeq && req.callback) req.callback(res)
    }

    function _dispatchLyrics() {
        if (lyricsProc.running || !root._lyricsPending) return
        const next = root._lyricsPending
        root._lyricsPending = null
        root._lyricsActive = next
        root._lyricsBuf = ""
        lyricsProc.command = ["/usr/bin/curl", "-fsSL", "--max-time", "7", next.url]
        lyricsProc.running = true
    }

    Process {
        id: lyricsProc
        stdout: StdioCollector {
            onStreamFinished: root._lyricsBuf = text || ""
        }
        onExited: (exitCode) => {
            const req = root._lyricsActive
            root._lyricsActive = null
            const body = root._lyricsBuf || ""
            root._lyricsBuf = ""

            // If a newer song request replaced this one, discard stale result and run it now.
            if (root._lyricsPending) {
                root._dispatchLyrics()
                return
            }
            if (!req || req.reqId !== root._lyricsReqSeq) return

            if (exitCode === 0 && body.length > 0) {
                try {
                    const parsed = JSON.parse(body)
                    if (req.stage === "get") {
                        if (parsed && (parsed.syncedLyrics || parsed.plainLyrics)) {
                            root._finishLyricsObj(req, parsed)
                            return
                        }
                    } else if (Array.isArray(parsed) && parsed.length > 0) {
                        const best = parsed.find(x => x && x.syncedLyrics) || parsed[0]
                        root._finishLyricsObj(req, best)
                        return
                    }
                } catch (e) {}
            }

            if (req.stage === "get" && req.searchUrl) {
                root._lyricsPending = {
                    reqId: req.reqId,
                    key: req.key,
                    stage: "search",
                    url: req.searchUrl,
                    searchUrl: "",
                    callback: req.callback
                }
                root._dispatchLyrics()
                return
            }

            const emptyRes = { ok: true, mode: "empty", cached: false, lines: [] }
            priv.lyricsCache[req.key] = emptyRes
            if (req.callback) req.callback(emptyRes)
        }
    }

    function parseLrc(rawText) {
        const lines = []
        if (!rawText) return lines
        const rows = String(rawText).split(/\r?\n/)
        const tagRe = /\[(\d{1,3}):(\d{2})(?:\.(\d{1,3}))?\]/g
        for (let i = 0; i < rows.length; i++) {
            const row = rows[i]
            const stamps = []
            let m
            tagRe.lastIndex = 0
            while ((m = tagRe.exec(row)) !== null) {
                const mins = parseInt(m[1], 10)
                const secs = parseInt(m[2], 10)
                const frac = m[3] ? parseFloat("0." + m[3]) : 0.0
                stamps.push(mins * 60 + secs + frac)
            }
            const lyric = row.replace(/\[\d{1,3}:\d{2}(?:\.\d{1,3})?\]/g, "").trim()
            if (stamps.length > 0 && lyric.length > 0) {
                for (let j = 0; j < stamps.length; j++) {
                    lines.push({ ts: Number(stamps[j].toFixed(3)), text: lyric })
                }
            }
        }
        lines.sort((a, b) => a.ts - b.ts)
        return lines
    }

    function fetchLyrics(artist, title, force, callback) {
        const cleanTitle = String(title || "").trim()
        const cleanArtist = String(artist || "").trim()
        if (!cleanTitle) {
            if (callback) callback({ ok: true, mode: "idle", cached: false, lines: [] })
            return
        }
        const key = cleanArtist + "\0" + cleanTitle
        if (!force && priv.lyricsCache[key]) {
            if (callback) callback(priv.lyricsCache[key])
            return
        }

        // Special YOASOBI Monster synced LRC bundled locally
        const lowT = cleanTitle.toLowerCase()
        const lowA = cleanArtist.toLowerCase()
        if (lowT.indexOf("monster (kaibutsu)") !== -1 || lowT.indexOf("yoasobi - monster") !== -1 ||
            (lowT.indexOf("monster") !== -1 && lowA.indexOf("yoasobi") !== -1) ||
            (lowT.indexOf("怪物") !== -1 && lowA.indexOf("yoasobi") !== -1)) {
            const localRaw = specialMonsterLrc.text() || ""
            if (localRaw.trim().length > 0) {
                const res = { ok: true, mode: "synced", cached: true, lines: parseLrc(localRaw) }
                priv.lyricsCache[key] = res
                if (callback) callback(res)
                return
            }
        }

        // Strip common YouTube noise for better LRCLIB matching
        const normTitle = cleanTitle
            .replace(/\s*[\(\[](?:official\s*(?:music\s*)?video|lyrics?|mv|audio|hd|4k|sped\s*up|nightcore|remastered)[^\)\]]*[\)\]]/gi, "")
            .trim() || cleanTitle

        const reqId = ++root._lyricsReqSeq
        const getUrl = "https://lrclib.net/api/get?track_name=" + encodeURIComponent(normTitle) +
            (cleanArtist ? ("&artist_name=" + encodeURIComponent(cleanArtist)) : "")
        const searchUrl = "https://lrclib.net/api/search?q=" +
            encodeURIComponent((cleanArtist ? (cleanArtist + " ") : "") + normTitle)

        root._lyricsPending = {
            reqId: reqId,
            key: key,
            stage: "get",
            url: getUrl,
            searchUrl: searchUrl,
            callback: callback
        }
        if (lyricsProc.running) lyricsProc.running = false
        else root._dispatchLyrics()
    }

    // ---- Timers ----
    Timer {
        interval: 2000
        running: true
        repeat: true
        onTriggered: root.pollFastProc()
    }

    Timer {
        interval: 15000
        running: true
        repeat: true
        onTriggered: if (!slowProbe.running) slowProbe.running = true
    }

    Timer {
        interval: 900000 // 15 min weather refresh
        running: true
        repeat: true
        onTriggered: root.fetchWeather()
    }

    Component.onCompleted: {
        // Parse static OS/Host/Kernel info natively via FileView
        const osTxt = osReleaseFile.text() || ""
        const pm = osTxt.match(/^PRETTY_NAME="?([^"\n]+)"?/m)
        if (pm && pm[1]) root.osName = pm[1].trim()
        const hn = (hostnameFile.text() || "").trim()
        if (hn) root.hostName = hn
        const kv = (kernelFile.text() || "").trim().split("-")[0]
        if (kv) root.kernelVersion = kv

        // Load cached weather immediately if present
        try {
            const wc = JSON.parse(weatherCacheFile.text() || "{}")
            if (wc && wc.temp_c !== undefined) root.weather = wc
        } catch (e) {}

        sensorProbe.running = true
        slowProbe.running = true
        fetchWeather()
    }
}

