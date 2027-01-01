// Ronan Shell Quick Settings — native Quickshell / QtQuick reimplementation.
// Modern-elegant theme: flat warm surfaces, soft radius, gold accent.
//
// Toggle via:
//   ~/.config/ronan-shell/scripts/quickshell-quick-settings-toggle.sh [mixer]
// or:
//   ~/.config/ronan-shell/scripts/ronan-ctl toggle quick-settings
//   ~/.config/ronan-shell/scripts/ronan-ctl toggle quick-settings:mixer

import QtQuick
import QtQuick.Layouts
import "components"
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Widgets

Scope {
    id: root

    // ---- Wallpaper-adaptive modern palette (matches Rayin & Dashboard) ----
    readonly property string palettePath: homeDir + "/.cache/ronan-shell/wallswitch-palette.json"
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
        if (!raw || raw.length === 0) return ({})
        try {
            const obj = JSON.parse(raw)
            return (obj && typeof obj === "object") ? obj : ({})
        } catch (e) { return ({}) }
    }
    function palColor(key, fallback) {
        const v = root.pal ? root.pal[key] : undefined
        return (typeof v === "string" && v.length > 0) ? v : fallback
    }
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
    readonly property color cBgHover: mixColor(cBgCardSoft, cText, 0.08)
    readonly property color cText: palColor("on_surface", "#f5f1e6")
    readonly property color cTextBright: mixColor(cText, "#ffffff", 0.35)
    readonly property color cSub: palColor("on_surface_variant", "#c4bba8")
    readonly property color cMuted: mixColor(cSub, cBgDeep, 0.35)
    readonly property color cAccent: palColor("primary", "#f5bf56")
    readonly property color cOnAccent: palColor("on_primary", "#141210")
    readonly property color cAccentHi: palColor("tertiary", "#ffe084")
    readonly property color cBronze: palColor("secondary", "#c9944a")
    readonly property color cOutline: palColor("outline", "#524738")
    readonly property color cBorder: withAlpha(cOutline, 0.72)
    readonly property color cGreen: "#8db580"
    readonly property color cRed: "#d46a5f"
    readonly property color cBlue: "#7a89c2"
    readonly property string fTitle: "Adwaita Sans, Noto Sans"
    readonly property string fUi: "Departure Mono"
    readonly property string fMono: "Departure Mono"
    readonly property string homeDir: Quickshell.env("HOME") || ""
    readonly property string avatarPath: homeDir + "/.cache/ronan-shell/avatar-circle.png"
    readonly property string ctlPath: homeDir + "/.config/ronan-shell/scripts/ronan-ctl"
    readonly property string lockscreenPath: homeDir + "/.config/ronan-shell/scripts/lockscreen.sh"

    // ---- Motion tokens ----
    readonly property int durSpatial: 260
    readonly property int durFastSpatial: 180
    readonly property int durEffects: 160

    // ---- Panel / page state ----
    property bool opened: false
    property real reveal: opened ? 1 : 0
    property bool mixerOpen: false
    property int tilePage: 0
    property bool modalOpen: false
    property string modalKind: ""
    property string modalIcon: ""
    property string modalTitle: ""
    property string modalMsg: ""
    property string modalBtn: ""
    property date now: new Date()

    Behavior on reveal { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }

    // ---- Fast state (audio, brightness, dnd, dark, power, battery, user) ----
    property string userName: "Ronan Calloway"
    property int uptimeSec: 0
    property int uid: 1000
    property bool hasBattery: false
    property int batteryPct: 0
    property string batteryStatus: ""
    property bool volAvailable: true
    property int volPct: 50
    property bool volMuted: false
    property bool volBoostAllowed: false
    property int pendingBoostVal: 100
    property bool briAvailable: true
    property int briPct: 80
    property bool dndOn: false
    property bool darkAvailable: true
    property bool darkOn: false
    property string powerMode: "balanced"
    property bool micAvailable: true
    property int micPct: 100
    property bool micMuted: false
    property bool awakeOn: false
    property bool notifExpanded: false

    // ---- Slow state (network, bluetooth, night light, recorder, hardware) ----
    property bool wifiAvailable: true
    property bool wifiOn: false
    property string wifiSsid: ""
    property string wifiConn: "full"
    property bool wifiHasDevice: false
    property bool btAvailable: true
    property bool btOn: false
    property string btDev: ""
    property bool hotspotOn: false
    property bool vpnAvailable: false
    property var vpnNames: []
    property string vpnName: ""
    property bool vpnOn: false
    property bool hasModem: false
    property bool nlAvailable: false
    property string nlName: ""
    property string nlPath: ""
    property bool nlOn: false
    property bool recAvailable: false
    property string recName: ""
    property string recPath: ""
    property bool recOn: false
    property bool hasIio: false
    property bool hasNfc: false
    property bool hasTorch: false

    // ---- Media mini card ----
    required property var mediaService
    property var notificationService: null
    property var systemService: null
    property var onOpenSettings: null
    property var onOpenWifiPopup: null
    readonly property var media: mediaService.snapshot(mediaService.globalPlayer)
    readonly property bool hasMedia: media.title.length > 0 || media.artist.length > 0
    readonly property string mediaStatus: media.status
    readonly property string mediaArtist: media.artist
    readonly property string mediaTitle: media.title
    readonly property string mediaArt: media.art
    readonly property real mediaPos: media.position
    readonly property real mediaLen: media.length
    readonly property real mediaProgress: mediaLen > 0 ? Math.max(0, Math.min(1, mediaPos / mediaLen)) : 0

    // ---- Notifications & mixer ----
    ListModel { id: notifModel }
    ListModel { id: mixerApps }
    property bool mixerLoading: false
    property int mixerOutPct: 100
    property bool mixerOutMuted: false
    property int mixerMicPct: 100
    property bool mixerMicMuted: false

    // ---- Small reusable motion components ----
    component SpatialAnim: NumberAnimation {
        duration: root.durSpatial
        easing.type: Easing.OutCubic
    }
    component FastSpatialAnim: NumberAnimation {
        duration: root.durFastSpatial
        easing.type: Easing.OutCubic
    }
    component EffectsAnim: NumberAnimation {
        duration: root.durEffects
        easing.type: Easing.OutCubic
    }
    component StaggerEffectsAnim: SequentialAnimation {
        id: stagger
        property int durMs: root.durEffects
        property int delayMs: 0
        PauseAnimation { duration: stagger.delayMs }
        NumberAnimation {
            duration: stagger.durMs
            easing.type: Easing.OutCubic
        }
    }

    component GlassCard: Rectangle {
        id: card
        radius: 18
        color: root.withAlpha(root.cBgCard, 0.68)
        border.width: 1
        border.color: root.cBorder
    }

    component RoundIconButton: Rectangle {
        id: btn
        property string glyph: ""
        property int size: 32
        property bool dangerous: false
        property color glyphColor: root.cSub
        property color hoverColor: dangerous ? root.cRed : root.cAccentHi
        signal clicked()

        implicitWidth: size
        implicitHeight: size
        width: size
        height: size
        radius: width / 2
        color: mouse.pressed
            ? (dangerous ? "#40ef7480" : root.cBgHover)
            : (mouse.containsMouse ? (dangerous ? "#26ef7480" : root.cBgHover) : "transparent")
        border.width: 0
        scale: mouse.pressed ? 0.9 : 1.0

        Behavior on color { ColorAnimation { duration: 130 } }
        Behavior on scale { FastSpatialAnim { duration: 180 } }

        Text {
            anchors.centerIn: parent
            text: btn.glyph
            color: mouse.containsMouse ? btn.hoverColor : btn.glyphColor
            font.family: root.fMono
            font.pixelSize: Math.round(btn.size * 0.46)
            Behavior on color { ColorAnimation { duration: 130 } }
        }
        MouseArea {
            id: mouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: btn.clicked()
        }
    }

    component PillButton: Rectangle {
        id: pb
        property string label: ""
        property bool primary: false
        property bool danger: false
        property bool active: true
        property bool compact: false
        signal clicked()

        implicitWidth: pbText.implicitWidth + (compact ? 16 : 24)
        implicitHeight: compact ? 22 : 28
        radius: 7
        opacity: active ? 1 : 0.42
        color: primary
            ? (danger ? (mouse.containsMouse ? "#ff8b96" : root.cRed) : (mouse.containsMouse ? root.cAccentHi : root.cAccent))
            : (mouse.containsMouse ? (danger ? "#26ef7480" : root.cBgHover) : root.cBgCardSoft)
        border.width: 0
        scale: mouse.pressed ? 0.95 : 1.0

        Behavior on color { ColorAnimation { duration: 130 } }
        Behavior on scale { FastSpatialAnim { duration: 180 } }

        Text {
            id: pbText
            anchors.centerIn: parent
            text: pb.label
            color: pb.primary ? root.cOnAccent : (mouse.containsMouse ? (pb.danger ? root.cRed : root.cAccentHi) : root.cText)
            font.family: root.fUi
            font.pixelSize: pb.compact ? 10 : 11
            font.bold: true
            Behavior on color { ColorAnimation { duration: 130 } }
        }
        MouseArea {
            id: mouse
            anchors.fill: parent
            enabled: pb.active
            hoverEnabled: true
            cursorShape: pb.active ? Qt.PointingHandCursor : Qt.ArrowCursor
            onClicked: pb.clicked()
        }
    }

    // ---- Derived display helpers ----
    readonly property string clockText: pad2(now.getHours()) + ":" + pad2(now.getMinutes())
    readonly property string dateText: {
        const days = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
        const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        return days[now.getDay()] + ", " + months[now.getMonth()] + " " + now.getDate()
    }
    readonly property string uptimeText: {
        const secs = Math.max(0, root.uptimeSec)
        const hours = Math.floor(secs / 3600)
        const mins = Math.floor((secs % 3600) / 60)
        if (hours > 0)
            return "up " + hours + "h " + mins + "m"
        return "up " + mins + "m"
    }
    readonly property string batteryIcon: {
        if (root.batteryStatus === "Charging")
            return "󰂄"
        if (root.batteryPct >= 90)
            return "󰁹"
        if (root.batteryPct >= 50)
            return "󰂀"
        return "󰁽"
    }
    readonly property bool airplaneOn: !wifiOn && !btOn
    readonly property bool wifiWarn: {
        if (!wifiOn || wifiSsid.length === 0)
            return false
        return wifiConn === "limited" || wifiConn === "none" || wifiConn === "portal"
    }
    readonly property string wifiSubtitleText: {
        if (!wifiAvailable)
            return "Unavailable"
        if (wifiOn && wifiSsid.length > 0) {
            if (wifiConn === "portal")
                return wifiSsid + " · Perlu login"
            if (wifiConn === "limited" || wifiConn === "none")
                return wifiSsid + " · Tanpa internet"
            return wifiSsid
        }
        return wifiOn ? "On" : "Off"
    }
    readonly property string btSubtitleText: {
        if (!btAvailable)
            return "Unavailable"
        if (!btOn)
            return "Off"
        return btDev.length > 0 ? btDev : "On"
    }
    readonly property string powerSubtitle: {
        if (powerMode === "power-saver")
            return "Power Saver"
        if (powerMode === "performance")
            return "Performance"
        return "Balanced"
    }
    readonly property string powerIcon: {
        if (powerMode === "performance")
            return "󰓅"
        if (powerMode === "power-saver")
            return "󰾆"
        return "󰾅"
    }
    readonly property string vpnSubtitle: {
        if (!vpnAvailable)
            return "No VPN"
        if (vpnOn)
            return "Connected"
        return vpnName.length > 0 ? vpnName.slice(0, 14) : "No VPN"
    }

    readonly property string slotPageLabel: {
        const names = ["CONNECTIVITY", "SYSTEM", "HARDWARE"]
        const idx = Math.max(0, Math.min(2, root.tilePage))
        return "PAGE " + pad2(idx + 1) + " / 03 · " + names[idx]
    }
    readonly property string slotSummary: {
        if (root.tilePage === 0) {
            if (root.wifiOn) {
                const ssid = root.wifiSsid.length > 0 ? root.wifiSsid : "On"
                return "Wi-Fi · " + ssid + (root.wifiWarn ? " · Check connection" : "")
            }
            if (root.btOn)
                return "Bluetooth · " + (root.btDev.length > 0 ? root.btDev : "On")
            return "Connectivity · Wi-Fi & Bluetooth off"
        }
        if (root.tilePage === 1)
            return "System · DND " + (root.dndOn ? "On" : "Off") + " · Mic " + (root.micMuted ? "Muted" : "Active") + " · " + root.powerSubtitle
        return "Hardware · Night Light " + (root.nlAvailable ? (root.nlOn ? "On" : "Off") : "N/A") + " · Record " + (root.recAvailable ? (root.recOn ? "REC" : "Ready") : "N/A")
    }

    // ---- Modal / page control ----
    function open(startMixer) {
        root.modalOpen = false
        root.modalKind = ""
        root.tilePage = 0
        root.mixerOpen = startMixer === true
        root.opened = true
        root.now = new Date()
        root.refreshAll()
        if (root.mixerOpen)
            root.refreshMixer()
    }

    function close() {
        if (!root.opened)
            return
        root.modalOpen = false
        root.modalKind = ""
        root.opened = false
    }

    function toggle() {
        if (root.opened)
            root.close()
        else
            root.open(false)
    }

    function toggleMixer() {
        if (!root.opened) {
            root.open(true)
        } else if (!root.mixerOpen) {
            root.mixerOpen = true
            root.refreshMixer()
        } else {
            root.close()
        }
    }

    function openMixer() {
        root.mixerOpen = true
        root.refreshMixer()
    }

    function closeMixer() {
        root.mixerOpen = false
    }

    function setTilePage(idx) {
        root.tilePage = Math.max(0, Math.min(2, idx))
    }

    function showModal(icon, title, msg, btn, kind) {
        root.modalIcon = icon
        root.modalTitle = title
        root.modalMsg = msg
        root.modalBtn = btn
        root.modalKind = kind
        root.modalOpen = true
    }

    function cancelModal() {
        root.modalOpen = false
        root.modalKind = ""
    }

    function handleEscape() {
        if (root.modalOpen) {
            if (root.modalKind === "volume") {
                root.modalOpen = false
                root.modalKind = ""
                root.volPct = 100
                root.modalOpen = false
                fastDelay.restart()
            } else {
                root.cancelModal()
            }
            return
        }
        if (root.mixerOpen) {
            root.closeMixer()
            return
        }
        root.close()
    }

    function confirmModal() {
        const kind = root.modalKind
        if (kind === "volume") {
            root.confirmVolumeBoost()
            return
        }
        root.modalOpen = false
        root.modalKind = ""
        if (kind === "shutdown") {
            root.close()
            Quickshell.execDetached(["systemctl", "poweroff"])
        } else if (kind === "restart") {
            root.close()
            Quickshell.execDetached(["systemctl", "reboot"])
        } else if (kind === "logout") {
            root.close()
            Quickshell.execDetached(["niri", "msg", "action", "quit", "-s"])
        }
    }

    function pad2(n) {
        return n < 10 ? "0" + n : "" + n
    }

    // ---- Probes ----
    function refreshAll() {
        root.refreshFast()
        root.refreshSlow()
        root.refreshNotifs()
        if (root.mixerOpen)
            root.refreshMixer()
    }

    function refreshFast() {
        if (!fastProc.running)
            fastProc.running = true
    }
    function refreshSlow() {
        if (!slowProc.running)
            slowProc.running = true
    }
    function syncNativeNotifs() {
        if (!root.notificationService) return
        root.dndOn = root.notificationService.dnd
        const hist = root.notificationService.history || []
        notifModel.clear()
        for (let i = 0; i < hist.length; i++) {
            const it = hist[i]
            if (!it) continue
            const acts = (it.actions || []).map(a => ({ key: a.id, label: a.label }))
            notifModel.append({
                notifId: Number(it.id),
                app: String(it.app || "Notification"),
                summary: String(it.summary || ""),
                body: String(it.body || ""),
                iconPath: String(it.appIcon || ""),
                imagePath: String(it.image || ""),
                hasReply: Boolean(it.hasInlineReply),
                actionsJson: JSON.stringify(acts)
            })
        }
    }

    function syncNativeMixer() {
        if (!root.systemService) return
        root.mixerLoading = false
        root.mixerOutPct = root.systemService.volumePct
        root.mixerOutMuted = root.systemService.volumeMuted
        root.mixerMicPct = root.systemService.micPct
        root.mixerMicMuted = root.systemService.micMuted
        mixerApps.clear()
        const streams = root.systemService.audioStreams || []
        for (let i = 0; i < streams.length; i++) {
            const s = streams[i]
            mixerApps.append({
                sid: Number(s.id),
                app: String(s.name || ("Stream #" + s.id)),
                media: String(s.media || ""),
                pct: Math.max(0, Math.min(200, Math.round(Number(s.volume) || 0))),
                muted: Boolean(s.muted)
            })
        }
    }

    Connections {
        target: root.notificationService
        enabled: Boolean(root.notificationService)
        function onHistoryChanged() { root.syncNativeNotifs() }
        function onDndChanged() { root.dndOn = root.notificationService.dnd }
    }

    Connections {
        target: root.systemService
        enabled: Boolean(root.systemService)
        function onAudioStreamsChanged() { if (root.mixerOpen) root.syncNativeMixer() }
        function onVolumePctChanged() { if (root.mixerOpen) root.mixerOutPct = root.systemService.volumePct }
        function onVolumeMutedChanged() { if (root.mixerOpen) root.mixerOutMuted = root.systemService.volumeMuted }
        function onMicPctChanged() { if (root.mixerOpen) root.mixerMicPct = root.systemService.micPct }
        function onMicMutedChanged() { if (root.mixerOpen) root.mixerMicMuted = root.systemService.micMuted }
    }

    function refreshNotifs() {
        if (root.notificationService) {
            root.syncNativeNotifs()
            return
        }
        if (!notifListProc.running)
            notifListProc.running = true
    }
    function refreshMixer() {
        if (root.systemService) {
            root.syncNativeMixer()
            return
        }
        root.mixerLoading = true
        if (!mixerProc.running)
            mixerProc.running = true
    }

    function parseKv(raw) {
        const out = {}
        const lines = (raw || "").split("\n")
        for (let i = 0; i < lines.length; i++) {
            const line = lines[i]
            const idx = line.indexOf("=")
            if (idx > 0)
                out[line.slice(0, idx)] = line.slice(idx + 1).trim()
        }
        return out
    }

    function parseWpctl(raw) {
        const txt = raw || ""
        const muted = txt.indexOf("[MUTED]") >= 0
        let pct = 50
        const m = txt.match(/Volume:\s*([0-9.]+)/)
        if (m) {
            const v = parseFloat(m[1])
            if (!isNaN(v))
                pct = Math.round(v * 100)
        }
        pct = Math.max(0, Math.min(200, pct))
        return { pct: pct, muted: muted }
    }

    function applyFast(raw) {
        const d = root.parseKv(raw)
        if ("name" in d && d.name.length > 0)
            root.userName = d.name
        if ("uid" in d) {
            const u = parseInt(d.uid, 10)
            if (!isNaN(u))
                root.uid = u
        }
        if ("uptime" in d) {
            const up = parseInt(d.uptime, 10)
            root.uptimeSec = isNaN(up) ? 0 : up
        }
        if ("bat_cap" in d) {
            const cap = parseInt(d.bat_cap, 10)
            if (!isNaN(cap)) {
                root.hasBattery = true
                root.batteryPct = Math.max(0, Math.min(100, cap))
                root.batteryStatus = d.bat_status || ""
            } else {
                root.hasBattery = false
            }
        }
        root.volAvailable = d.have_wpctl !== "0"
        root.micAvailable = d.have_wpctl !== "0"
        root.briAvailable = d.have_bri !== "0" && d.bri !== undefined && d.bri !== "" && d.bmax !== undefined && d.bmax !== ""
        if (!volSlider.dragging) {
            const v = root.parseWpctl(d.vol || "")
            if (root.volAvailable) {
                root.volPct = v.pct
                root.volMuted = v.muted
                if (v.pct > 100)
                    root.volBoostAllowed = true
            }
        }
        const mic = root.parseWpctl(d.mic || "")
        if (!micSlider.dragging && root.micAvailable)
            root.micPct = Math.min(100, mic.pct)
        root.micMuted = mic.muted
        if (d.have_bri !== "0" && d.bri !== undefined && d.bmax !== undefined) {
            const bri = parseInt(d.bri, 10)
            const bmax = parseInt(d.bmax, 10)
            if (!isNaN(bri) && !isNaN(bmax) && bmax > 0 && !briSlider.dragging)
                root.briPct = Math.max(5, Math.min(100, Math.round(100 * bri / bmax)))
        }
        root.dndOn = d.dnd === "1"
        root.awakeOn = d.awake === "1"
        root.darkAvailable = d.have_gs !== "0"
        root.darkOn = d.dark ? d.dark.indexOf("prefer-dark") >= 0 : true
        if ("pwr" in d && d.pwr.length > 0) {
            const pm = d.pwr
            if (pm === "performance" || pm === "power-saver" || pm === "balanced")
                root.powerMode = pm
            else
                root.powerMode = "balanced"
        }
    }

    function applySlow(raw) {
        const d = root.parseKv(raw)
        root.wifiAvailable = d.have_nm !== "0"
        if (root.wifiAvailable) {
            root.wifiOn = (d.wifi || "").toLowerCase() === "enabled"
            root.wifiSsid = d.ssid || ""
            root.wifiConn = (d.conn || "full").toLowerCase() || "full"
            root.wifiHasDevice = (d.devs || "").indexOf("wifi") >= 0
            root.hotspotOn = d.hs === "1"
            const vpns = (d.vpns || "").split("|").filter(x => x.length > 0)
            root.vpnNames = vpns
            root.vpnAvailable = vpns.length > 0
            root.vpnName = vpns.length > 0 ? vpns[0] : ""
            const act = (d.active || "").split("|")
            let actVpn = false
            for (let i = 0; i < act.length; i++) {
                for (let j = 0; j < vpns.length; j++) {
                    if (act[i].indexOf(vpns[j] + ":") === 0) {
                        actVpn = true
                        break
                    }
                }
                if (actVpn)
                    break
            }
            root.vpnOn = actVpn
        } else {
            root.wifiOn = false
            root.wifiSsid = ""
            root.wifiConn = "full"
            root.wifiHasDevice = false
            root.hotspotOn = false
            root.vpnNames = []
            root.vpnAvailable = false
            root.vpnName = ""
            root.vpnOn = false
        }
        root.btAvailable = d.have_bt !== "0"
        root.btOn = root.btAvailable && d.bt_on === "1"
        root.btDev = root.btAvailable ? (d.bt_dev || "") : ""
        root.hasModem = d.has_modem === "1"
        root.nlName = d.nl_name || ""
        root.nlPath = d.nl_path || ""
        root.nlAvailable = root.nlPath.length > 0 && root.nlName.length > 0
        root.nlOn = root.nlAvailable && d.nl_on === "1"
        root.recName = d.rec_name || ""
        root.recPath = d.rec_path || ""
        root.recAvailable = root.recPath.length > 0 && root.recName.length > 0
        root.recOn = root.recAvailable && d.rec_on === "1"
        root.hasIio = d.has_iio === "1"
        root.hasNfc = d.has_nfc === "1"
        root.hasTorch = d.has_torch === "1"
    }


    function applyNotifs(raw) {
        let items = []
        try {
            items = JSON.parse(raw || "[]")
        } catch (e) {
            items = []
        }
        if (!Array.isArray(items))
            items = []
        notifModel.clear()
        for (let i = 0; i < items.length; i++) {
            const it = items[i] || {}
            let nid = -1
            if (it.id !== null && it.id !== undefined) {
                const n = Number(it.id)
                if (!isNaN(n))
                    nid = n
            }
            notifModel.append({
                notifId: nid,
                app: String(it.app || "Notification"),
                summary: String(it.summary || ""),
                body: String(it.body || ""),
                iconPath: String(it.icon || ""),
                imagePath: String(it.image || ""),
                hasReply: it.hasReply === true,
                actionsJson: JSON.stringify(Array.isArray(it.actions) ? it.actions : [])
            })
        }
    }

    function applyMixer(raw) {
        let obj = null
        try {
            obj = JSON.parse(raw || "{}")
        } catch (e) {
            obj = null
        }
        root.mixerLoading = false
        if (!obj)
            return
        const out = root.parseWpctl(obj.out || "")
        root.mixerOutPct = out.pct
        root.mixerOutMuted = out.muted
        const mic = root.parseWpctl(obj.mic || "")
        root.mixerMicPct = mic.pct
        root.mixerMicMuted = mic.muted
        mixerApps.clear()
        const apps = Array.isArray(obj.apps) ? obj.apps : []
        for (let i = 0; i < apps.length; i++) {
            const a = apps[i] || {}
            const sid = Number(a.index)
            if (isNaN(sid))
                continue
            const pct = Math.max(0, Math.min(200, Math.round(Number(a.pct) || 0)))
            mixerApps.append({
                sid: sid,
                app: String(a.app || ("Stream #" + sid)),
                media: String(a.media || ""),
                pct: pct,
                muted: !!a.muted
            })
        }
    }

    function applyMediaRaw(raw) {
        root.applyMedia(raw)
    }

    function updateClock() {
        root.now = new Date()
    }

    // ---- Volume / brightness ----
    function onVolumeMoved(v) {
        if (!root.volAvailable)
            return
        if (v > 100 && !root.volBoostAllowed) {
            if (!root.modalOpen)
                root.requestVolumeBoost(v)
            return
        }
        if (root.modalOpen && root.modalKind === "volume")
            return
        const iv = Math.max(0, Math.min(200, Math.round(v)))
        if (iv !== root.volPct)
            root.volPct = iv
    }

    function requestVolumeBoost(v) {
        root.pendingBoostVal = Math.max(101, Math.min(200, Math.round(v)))
        root.volPct = 100
        root.volBoostAllowed = false
        Quickshell.execDetached(["wpctl", "set-volume", "-l", "2.0", "@DEFAULT_AUDIO_SINK@", "1.00"])
        root.showModal(
            "󰀦",
            "High Volume Warning",
            "Raising volume above 100% (up to 200%) may cause audio distortion or damage hearing/speakers. Continue?",
            "Continue",
            "volume"
        )
    }

    function confirmVolumeBoost() {
        root.volBoostAllowed = true
        root.modalOpen = false
        root.modalKind = ""
        const target = Math.max(101, Math.min(200, root.pendingBoostVal))
        root.volPct = target
        Quickshell.execDetached([
            "wpctl", "set-volume", "-l", "2.0", "@DEFAULT_AUDIO_SINK@",
            (target / 100.0).toFixed(2)
        ])
        fastDelay.restart()
    }

    function onVolumeCommitted(v) {
        if (root.modalOpen && root.modalKind === "volume")
            return
        if (v > 100 && !root.volBoostAllowed) {
            root.requestVolumeBoost(v)
            return
        }
        const iv = Math.max(0, Math.min(200, Math.round(v)))
        root.volPct = iv
        if (root.volAvailable) {
            Quickshell.execDetached([
                "wpctl", "set-volume", "-l", "2.0", "@DEFAULT_AUDIO_SINK@",
                (iv / 100.0).toFixed(2)
            ])
        }
        fastDelay.restart()
    }

    function toggleMute() {
        if (!root.volAvailable)
            return
        root.volMuted = !root.volMuted
        Quickshell.execDetached(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"])
        fastDelay.restart()
    }

    function onMicMoved(v) {
        if (!root.micAvailable)
            return
        const iv = Math.max(0, Math.min(100, Math.round(v)))
        if (iv !== root.micPct)
            root.micPct = iv
    }

    function onMicCommitted(v) {
        const iv = Math.max(0, Math.min(100, Math.round(v)))
        root.micPct = iv
        if (root.micAvailable) {
            Quickshell.execDetached([
                "wpctl", "set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SOURCE@",
                (iv / 100.0).toFixed(2)
            ])
        }
        fastDelay.restart()
    }

    function commitBrightness(v) {
        if (!root.briAvailable)
            return
        const iv = Math.max(5, Math.min(100, Math.round(v)))
        root.briPct = iv
        Quickshell.execDetached(["brightnessctl", "set", iv + "%"])
        fastDelay.restart()
    }

    // ---- Session / profile actions ----
    function lockScreen() {
        root.close()
        Quickshell.execDetached(["/bin/sh", root.lockscreenPath])
    }

    function askPower(kind) {
        if (kind === "shutdown")
            root.showModal("󰐥", "Shut Down System", "Power off your computer now?", "Shut Down", "shutdown")
        else if (kind === "restart")
            root.showModal("󰜉", "Restart System", "Reboot your computer now?", "Restart", "restart")
        else if (kind === "logout")
            root.showModal("󰍃", "Log Out Session", "Exit Niri and close your current session?", "Log Out", "logout")
    }

    function openSettings() {
        root.close()
        if (root.onOpenSettings) {
            root.onOpenSettings("")
            return
        }
        Quickshell.execDetached(["/bin/sh", root.homeDir + "/.config/ronan-shell/scripts/quickshell-settings-toggle.sh"])
    }

    function openThemes() {
        root.close()
        if (root.onOpenSettings) {
            root.onOpenSettings("themes")
            return
        }
        Quickshell.execDetached(["/bin/sh", root.homeDir + "/.config/ronan-shell/scripts/quickshell-settings-toggle.sh", "themes"])
    }

    // ---- Connectivity tiles ----
    function onWifiClicked() {
        if (!root.wifiAvailable)
            return
        if (wifiClickTimer.running) {
            wifiClickTimer.stop()
            root.openWifiPopup()
        } else {
            wifiClickTimer.restart()
        }
    }

    function onWifiDouble() {
        wifiClickTimer.stop()
        root.openWifiPopup()
    }

    function onWifiSecondary() {
        wifiClickTimer.stop()
        root.openWifiPopup()
    }

    function commitWifiToggle() {
        if (!root.wifiAvailable)
            return
        root.wifiOn = !root.wifiOn
        root.wifiSsid = ""
        root.wifiConn = "full"
        Quickshell.execDetached(["nmcli", "radio", "wifi", root.wifiOn ? "on" : "off"])
        slowDelay.restart()
    }

    function openWifiPopup() {
        const t = Date.now()
        if (t - lastWifiPopupMs < 350)
            return
        lastWifiPopupMs = t
        root.close()
        if (root.onOpenWifiPopup) {
            root.onOpenWifiPopup()
            return
        }
        Quickshell.execDetached(["/bin/sh", root.homeDir + "/.config/ronan-shell/scripts/quickshell-bar-popup.sh", "wifi"])
    }

    function onBtClicked() {
        if (!root.btAvailable)
            return
        if (btClickTimer.running) {
            btClickTimer.stop()
            root.openBtPopup()
        } else {
            btClickTimer.restart()
        }
    }

    function onBtDouble() {
        btClickTimer.stop()
        root.openBtPopup()
    }

    function onBtSecondary() {
        btClickTimer.stop()
        root.openBtPopup()
    }

    function commitBtToggle() {
        if (!root.btAvailable)
            return
        root.btOn = !root.btOn
        root.btDev = ""
        Quickshell.execDetached(["bluetoothctl", "power", root.btOn ? "on" : "off"])
        slowDelay.restart()
    }

    function openBtPopup() {
        const t = Date.now()
        if (t - lastBtPopupMs < 350)
            return
        lastBtPopupMs = t
        root.close()
        Quickshell.execDetached([root.ctlPath, "toggle", "bluetooth-popup"])
    }

    function toggleDnd() {
        root.dndOn = !root.dndOn
        if (root.notificationService) {
            root.notificationService.setDnd(root.dndOn)
            return
        }
        Quickshell.execDetached([
            "/usr/bin/python3", Qt.resolvedUrl("notif-action.py").toString().replace(/^file:\/\//, ""),
            "dnd", root.dndOn ? "1" : "0"
        ])
        fastDelay.restart()
    }

    function toggleMic() {
        if (!root.micAvailable)
            return
        root.micMuted = !root.micMuted
        Quickshell.execDetached(["wpctl", "set-mute", "@DEFAULT_AUDIO_SOURCE@", "toggle"])
        fastDelay.restart()
    }

    function cyclePowerMode() {
        const modes = ["power-saver", "balanced", "performance"]
        const idx = modes.indexOf(root.powerMode)
        const next = modes[(idx + 1) % modes.length]
        root.powerMode = next
        Quickshell.execDetached(["/usr/bin/python3", "/usr/bin/powerprofilesctl", "set", next])
        fastDelay.restart()
    }

    function takeScreenshot() {
        root.close()
        Quickshell.execDetached(["/bin/sh", "-c", "sleep 0.16; exec niri msg action screenshot"])
    }

    function toggleAirplane() {
        const next = !root.airplaneOn
        root.wifiOn = !next
        if (!next) {
            root.wifiSsid = ""
            root.wifiConn = "full"
        } else {
            root.wifiSsid = ""
        }
        Quickshell.execDetached(["nmcli", "radio", "all", next ? "off" : "on"])
        slowDelay.restart()
        fastDelay.restart()
    }

    function toggleHotspot() {
        if (!root.wifiHasDevice)
            return
        root.hotspotOn = !root.hotspotOn
        if (root.hotspotOn)
            Quickshell.execDetached(["nmcli", "device", "wifi", "hotspot"])
        else
            Quickshell.execDetached(["nmcli", "connection", "down", "Hotspot"])
        slowDelay.restart()
    }

    function toggleAwake() {
        root.awakeOn = !root.awakeOn
        if (root.awakeOn) {
            Quickshell.execDetached([
                "/bin/sh", "-c",
                'RT="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/ronan-shell"; mkdir -p "$RT"; : > "$RT/keep-awake.lock"; pkill -u "$(id -u)" -x swayidle 2>/dev/null || true'
            ])
        } else {
            Quickshell.execDetached([
                "/bin/sh", "-c",
                'RT="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/ronan-shell"; rm -f "$RT/keep-awake.lock"; systemctl --user restart ronan-shell.service'
            ])
        }
        fastDelay.restart()
    }

    function toggleDark() {
        if (!root.darkAvailable)
            return
        root.darkOn = !root.darkOn
        Quickshell.execDetached([
            "gsettings", "set", "org.gnome.desktop.interface", "color-scheme",
            root.darkOn ? "prefer-dark" : "default"
        ])
        fastDelay.restart()
    }

    function toggleNightLight() {
        if (!root.nlAvailable)
            return
        root.nlOn = !root.nlOn
        if (root.nlOn) {
            if (root.nlName === "wlsunset")
                Quickshell.execDetached([root.nlPath, "-t", "4500", "-T", "6500"])
            else
                Quickshell.execDetached([root.nlPath, "-P", "-r", "-O", "4500"])
        } else {
            Quickshell.execDetached(["pkill", "-u", String(root.uid), "-x", root.nlName])
        }
        slowDelay.restart()
    }

    function toggleRec() {
        if (!root.recAvailable)
            return
        root.recOn = !root.recOn
        if (root.recOn) {
            const out = root.homeDir + "/Videos/rec-" + Math.floor(Date.now() / 1000) + ".mp4"
            Quickshell.execDetached([
                "/bin/sh", "-c",
                'mkdir -p "$HOME/Videos"; exec "$1" -f "$2"',
                "sh", root.recPath, out
            ])
        } else {
            Quickshell.execDetached(["pkill", "-INT", "-u", String(root.uid), "-x", root.recName])
        }
        slowDelay.restart()
    }

    function toggleVpn() {
        if (!root.vpnAvailable || root.vpnName.length === 0)
            return
        root.vpnOn = !root.vpnOn
        Quickshell.execDetached([
            "nmcli", "connection", root.vpnOn ? "up" : "down", root.vpnName
        ])
        slowDelay.restart()
    }

    // ---- Media ----
    function mediaAction(action) {
        mediaService.action(mediaService.globalPlayer, action)
    }

    // ---- Notifications ----
    function dismissNotif(id) {
        if (id < 0)
            return
        if (root.notificationService) {
            root.notificationService.dismissHistory(id)
            return
        }
        for (let i = 0; i < notifModel.count; i++) {
            if (notifModel.get(i).notifId === id) {
                notifModel.remove(i)
                break
            }
        }
        Quickshell.execDetached([
            "/usr/bin/python3", Qt.resolvedUrl("notif-action.py").toString().replace(/^file:\/\//, ""),
            "dismiss", String(id)
        ])
        notifDelay.restart()
    }

    function clearNotifs() {
        if (root.notificationService) {
            root.notificationService.clearAll()
            return
        }
        notifModel.clear()
        Quickshell.execDetached([
            "/usr/bin/python3", Qt.resolvedUrl("notif-action.py").toString().replace(/^file:\/\//, ""), "clear"
        ])
        notifDelay.restart()
    }

    function replyNotif(id, text) {
        if (id < 0)
            return
        const trimmed = String(text || "").trim()
        if (trimmed.length === 0)
            return
        if (root.notificationService) {
            root.notificationService.sendReply(id, trimmed)
            root.notificationService.dismissHistory(id)
            return
        }
        Quickshell.execDetached([
            "/usr/bin/python3", Qt.resolvedUrl("notif-action.py").toString().replace(/^file:\/\//, ""),
            "reply", String(id), trimmed
        ])
        root.dismissNotif(id)
    }

    function notifAction(id, key) {
        if (id < 0 || !key)
            return
        if (root.notificationService) {
            root.notificationService.invokeAction(id, String(key))
            root.notificationService.dismissHistory(id)
            return
        }
        Quickshell.execDetached([
            "/usr/bin/python3", Qt.resolvedUrl("notif-action.py").toString().replace(/^file:\/\//, ""),
            "action", String(id), String(key)
        ])
        root.dismissNotif(id)
    }

    // ---- Mixer actions ----
    function setMixerOut(v) {
        const iv = Math.max(0, Math.min(200, Math.round(v)))
        root.mixerOutPct = iv
        root.volPct = iv
        if (iv > 100)
            root.volBoostAllowed = true
    }

    function commitMixerOut(v) {
        const iv = Math.max(0, Math.min(200, Math.round(v)))
        root.mixerOutPct = iv
        root.volPct = iv
        if (iv > 100)
            root.volBoostAllowed = true
        Quickshell.execDetached([
            "wpctl", "set-volume", "-l", "2.0", "@DEFAULT_AUDIO_SINK@",
            (iv / 100.0).toFixed(2)
        ])
        fastDelay.restart()
    }

    function toggleMixerOutMute() {
        root.mixerOutMuted = !root.mixerOutMuted
        root.volMuted = root.mixerOutMuted
        Quickshell.execDetached(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", root.mixerOutMuted ? "1" : "0"])
        fastDelay.restart()
    }

    function setMixerMic(v) {
        root.mixerMicPct = Math.max(0, Math.min(200, Math.round(v)))
    }

    function commitMixerMic(v) {
        const iv = Math.max(0, Math.min(200, Math.round(v)))
        root.mixerMicPct = iv
        Quickshell.execDetached([
            "wpctl", "set-volume", "-l", "2.0", "@DEFAULT_AUDIO_SOURCE@",
            (iv / 100.0).toFixed(2)
        ])
        fastDelay.restart()
    }

    function toggleMixerMicMute() {
        root.mixerMicMuted = !root.mixerMicMuted
        root.micMuted = root.mixerMicMuted
        Quickshell.execDetached([
            "wpctl", "set-mute", "@DEFAULT_AUDIO_SOURCE@", root.mixerMicMuted ? "1" : "0"
        ])
        fastDelay.restart()
    }

    // ---- Timers ----
    Timer {
        interval: 1000
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: root.updateClock()
    }

    Timer {
        id: fastPoll
        interval: 2000
        running: root.opened
        repeat: true
        onTriggered: root.refreshFast()
    }
    Timer {
        id: slowPoll
        interval: 5500
        running: root.opened
        repeat: true
        onTriggered: root.refreshSlow()
    }
    Timer {
        id: notifPoll
        interval: 4500
        running: root.opened
        repeat: true
        onTriggered: root.refreshNotifs()
    }

    Timer { id: fastDelay; interval: 180; repeat: false; onTriggered: root.refreshFast() }
    Timer { id: slowDelay; interval: 700; repeat: false; onTriggered: root.refreshSlow() }
    Timer { id: notifDelay; interval: 220; repeat: false; onTriggered: root.refreshNotifs() }
    Timer { id: wifiClickTimer; interval: 240; repeat: false; onTriggered: root.commitWifiToggle() }
    Timer { id: btClickTimer; interval: 240; repeat: false; onTriggered: root.commitBtToggle() }

    property double lastWifiPopupMs: 0
    property double lastBtPopupMs: 0

    // ---- Probe processes ----
    Process {
        id: fastProc
        command: ["/bin/sh", Qt.resolvedUrl("state-fast.sh").toString().replace(/^file:\/\//, "")]
        stdout: StdioCollector {
            onStreamFinished: root.applyFast(text)
        }
    }

    Process {
        id: slowProc
        command: ["/bin/sh", Qt.resolvedUrl("state-slow.sh").toString().replace(/^file:\/\//, "")]
        stdout: StdioCollector {
            onStreamFinished: root.applySlow(text)
        }
    }

    Process {
        id: notifListProc
        command: ["/usr/bin/python3", Qt.resolvedUrl("notif-action.py").toString().replace(/^file:\/\//, ""), "list"]
        stdout: StdioCollector {
            onStreamFinished: root.applyNotifs(text)
        }
    }

    Process {
        id: mixerProc
        command: ["/usr/bin/python3", Qt.resolvedUrl("mixer.py").toString().replace(/^file:\/\//, "")]
        stdout: StdioCollector {
            onStreamFinished: root.applyMixer(text)
        }
    }

    // ---- IPC endpoint ----
    IpcHandler {
        target: "quick-settings"
        function toggle(): void { root.toggle() }
        function toggleMixer(): void { root.toggleMixer() }
        function show(): void { root.open(false) }
        function showMixer(): void { root.open(true) }
        function hide(): void { root.close() }
        function isOpen(): string { return root.opened ? "1" : "0" }
    }

    // =========================================================================
    // Layer-shell surface: full-screen scrim + compact modern panel
    // =========================================================================
    PanelWindow {
        id: win
        visible: root.opened || root.reveal > 0.002
        screen: Quickshell.screens.length > 0 ? Quickshell.screens[0] : null
        anchors.top: true
        anchors.bottom: true
        anchors.left: true
        anchors.right: true
        color: "transparent"
        exclusiveZone: 0
        WlrLayershell.namespace: "ronan-rpg-quick-settings"
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.exclusionMode: ExclusionMode.Ignore
        WlrLayershell.keyboardFocus: root.opened ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        BackgroundEffect.blurRegion: Region {
            x: Math.round(panel.x)
            y: Math.round(panel.y)
            width: Math.round(panel.width)
            height: Math.round(panel.height)
            radius: panel.radius
        }

        readonly property real panelW: Math.min(424, Math.max(360, win.width - 24))

        Item {
            anchors.fill: parent
            focus: root.opened
            Keys.onEscapePressed: root.handleEscape()

            // ---- Backdrop scrim ----
            Rectangle {
                anchors.fill: parent
                color: root.cBgDeep
                opacity: 0.14 * Math.max(0, Math.min(1, root.reveal))
                MouseArea {
                    anchors.fill: parent
                    onClicked: {
                        if (!root.modalOpen)
                            root.close()
                    }
                }
            }
            // ---- Compact panel (top-right) — Modern Ricing Quick Settings ----
            Rectangle {
                id: panel
                width: win.panelW
                height: rootCol.implicitHeight + 28
                anchors.top: parent.top
                anchors.topMargin: 42
                anchors.right: parent.right
                anchors.rightMargin: 12
                radius: 22
                color: root.withAlpha(root.cBgDeep, 0.62)
                border.width: 1
                border.color: root.cBorder
                transformOrigin: Item.TopRight
                scale: 0.97 + 0.03 * Math.min(1, root.reveal)
                opacity: Math.max(0, Math.min(1, root.reveal * 1.25))
                transform: Translate { y: -12 * (1 - Math.min(1, root.reveal)) }

                // Block clicks from falling through to the backdrop scrim
                MouseArea {
                    anchors.fill: parent
                    acceptedButtons: Qt.AllButtons
                }

                ColumnLayout {
                    id: rootCol
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.leftMargin: 14
                    anchors.rightMargin: 14
                    anchors.topMargin: 14
                    spacing: 12

                    // =====================================================
                    // HEADER ROW — avatar · name · uptime · session actions
                    // =====================================================
                    RowLayout {
                        id: headerRow
                        Layout.fillWidth: true
                        Layout.preferredHeight: 44
                        spacing: 10
                        opacity: root.opened ? 1 : 0
                        transform: Translate {
                            y: root.opened ? 0 : -6
                            Behavior on y { StaggerEffectsAnim { durMs: 220; delayMs: root.opened ? 10 : 0 } }
                        }
                        Behavior on opacity { StaggerEffectsAnim { durMs: 180; delayMs: root.opened ? 10 : 0 } }

                        // Circular avatar
                        Item {
                            Layout.preferredWidth: 40
                            Layout.preferredHeight: 40
                            Layout.alignment: Qt.AlignVCenter

                            Rectangle {
                                anchors.fill: parent
                                radius: 20
                                color: root.withAlpha(root.cBgCardSoft, 0.72)
                                antialiasing: true
                                Image {
                                    id: headerAvatar
                                    anchors.fill: parent
                                    source: "file://" + root.avatarPath
                                    fillMode: Image.PreserveAspectCrop
                                    mipmap: true
                                    smooth: true
                                    antialiasing: true
                                    asynchronous: true
                                    visible: status === Image.Ready
                                }
                                Text {
                                    anchors.centerIn: parent
                                    text: "●"
                                    color: root.cAccent
                                    font.family: root.fMono
                                    font.pixelSize: 13
                                    visible: headerAvatar.status !== Image.Ready
                                }
                            }
                        }

                        // Name + uptime
                        ColumnLayout {
                            Layout.fillWidth: true
                            Layout.alignment: Qt.AlignVCenter
                            spacing: 1

                            Text {
                                Layout.fillWidth: true
                                text: root.userName
                                elide: Text.ElideRight
                                maximumLineCount: 1
                                color: root.cTextBright
                                font.family: root.fUi
                                font.pixelSize: 14
                                font.bold: true
                            }
                            Text {
                                Layout.fillWidth: true
                                text: root.uptimeText
                                elide: Text.ElideRight
                                maximumLineCount: 1
                                color: root.cSub
                                font.family: root.fUi
                                font.pixelSize: 11
                            }
                        }

                        // Session & quick actions: Theme · Settings · Lock · Logout · Restart · Shutdown
                        RowLayout {
                            Layout.alignment: Qt.AlignVCenter
                            spacing: 2

                            RoundIconButton {
                                size: 30
                                glyph: "󰏘"
                                onClicked: root.openThemes()
                            }
                            RoundIconButton {
                                size: 30
                                glyph: "󰒓"
                                onClicked: root.openSettings()
                            }
                            RoundIconButton {
                                size: 30
                                glyph: "󰌾"
                                onClicked: root.lockScreen()
                            }
                            RoundIconButton {
                                size: 30
                                glyph: "󰍃"
                                onClicked: root.askPower("logout")
                            }
                            RoundIconButton {
                                size: 30
                                glyph: "󰜉"
                                onClicked: root.askPower("restart")
                            }
                            RoundIconButton {
                                size: 30
                                glyph: "󰐥"
                                dangerous: true
                                onClicked: root.askPower("shutdown")
                            }
                        }
                    }

                    // =====================================================
                    // PAGE HOST — dashboard ⇄ audio mixer
                    // =====================================================
                    Item {
                        id: pageHost
                        Layout.fillWidth: true
                        Layout.preferredHeight: root.mixerOpen ? mixerPage.height : dashboardPage.height
                        clip: true

                        // -------------------------------------------------
                        // DASHBOARD PAGE (Modern Ricing Layout)
                        // -------------------------------------------------
                        Item {
                            id: dashboardPage
                            width: pageHost.width
                            height: dashCol.implicitHeight
                            visible: opacity > 0.001
                            opacity: root.opened && !root.mixerOpen ? 1 : 0
                            x: root.mixerOpen ? -pageHost.width * 0.04 : 0
                            scale: root.mixerOpen ? 0.985 : 1.0
                            transformOrigin: Item.Center
                            Behavior on opacity { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                            Behavior on x { SpatialAnim { duration: 260 } }
                            Behavior on scale { SpatialAnim { duration: 260 } }

                            ColumnLayout {
                                id: dashCol
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.top: parent.top
                                spacing: 12

                                // 2 × 3 Pill Toggle Grid
                                GridLayout {
                                    Layout.fillWidth: true
                                    columns: 2
                                    columnSpacing: 10
                                    rowSpacing: 10

                                    Tile {
                                        Layout.fillWidth: true
                                        Layout.preferredWidth: 1
                                        icon: root.wifiWarn ? "󰤩" : (root.wifiOn ? "󰤨" : "󰤭")
                                        title: "Network"
                                        subtitle: root.wifiSubtitleText
                                        active: root.wifiOn
                                        warn: root.wifiWarn
                                        unavailable: !root.wifiAvailable
                                        hasChevron: true
                                        cAccent: root.cAccent
                                        cAccentHi: root.cAccentHi
                                        cText: root.cText
                                        cSub: root.cSub
                                        cMuted: root.cMuted
                                        cCard: root.cBgCardSoft
                                        cInk: root.cOnAccent
                                        cCardHover: root.cBgHover
                                        cBorder: root.cBorder
                                        fontFamily: root.fMono
                                        labelFont: root.fUi
                                        onClicked: root.commitWifiToggle()
                                        onChevronClicked: root.openWifiPopup()
                                        onDoubleClicked: root.openWifiPopup()
                                        onSecondaryClicked: root.openWifiPopup()
                                    }
                                    Tile {
                                        Layout.fillWidth: true
                                        Layout.preferredWidth: 1
                                        icon: root.btOn ? "󰂯" : "󰂲"
                                        title: "Bluetooth"
                                        subtitle: root.btSubtitleText
                                        active: root.btOn
                                        unavailable: !root.btAvailable
                                        hasChevron: true
                                        cAccent: root.cAccent
                                        cAccentHi: root.cAccentHi
                                        cText: root.cText
                                        cSub: root.cSub
                                        cMuted: root.cMuted
                                        cCard: root.cBgCardSoft
                                        cInk: root.cOnAccent
                                        cCardHover: root.cBgHover
                                        cBorder: root.cBorder
                                        fontFamily: root.fMono
                                        labelFont: root.fUi
                                        onClicked: root.onBtClicked()
                                        onChevronClicked: root.openBtPopup()
                                        onDoubleClicked: root.onBtDouble()
                                        onSecondaryClicked: root.onBtSecondary()
                                    }
                                    Tile {
                                        Layout.fillWidth: true
                                        Layout.preferredWidth: 1
                                        icon: root.dndOn ? "󰂛" : "󰂚"
                                        title: "Do not disturb"
                                        subtitle: root.dndOn ? "On" : "Off"
                                        active: root.dndOn
                                        cAccent: root.cAccent
                                        cAccentHi: root.cAccentHi
                                        cText: root.cText
                                        cSub: root.cSub
                                        cMuted: root.cMuted
                                        cCard: root.cBgCardSoft
                                        cInk: root.cOnAccent
                                        cCardHover: root.cBgHover
                                        cBorder: root.cBorder
                                        fontFamily: root.fMono
                                        labelFont: root.fUi
                                        onClicked: root.toggleDnd()
                                    }
                                    Tile {
                                        Layout.fillWidth: true
                                        Layout.preferredWidth: 1
                                        icon: "󰅶"
                                        title: "Keep awake"
                                        subtitle: root.awakeOn ? "On" : "Off"
                                        active: root.awakeOn
                                        cAccent: root.cAccent
                                        cAccentHi: root.cAccentHi
                                        cText: root.cText
                                        cSub: root.cSub
                                        cMuted: root.cMuted
                                        cCard: root.cBgCardSoft
                                        cInk: root.cOnAccent
                                        cCardHover: root.cBgHover
                                        cBorder: root.cBorder
                                        fontFamily: root.fMono
                                        labelFont: root.fUi
                                        onClicked: root.toggleAwake()
                                    }
                                    Tile {
                                        Layout.fillWidth: true
                                        Layout.preferredWidth: 1
                                        icon: root.powerIcon
                                        title: "Power mode"
                                        subtitle: root.powerSubtitle
                                        active: root.powerMode === "performance"
                                        cAccent: root.cAccent
                                        cAccentHi: root.cAccentHi
                                        cText: root.cText
                                        cSub: root.cSub
                                        cMuted: root.cMuted
                                        cCard: root.cBgCardSoft
                                        cInk: root.cOnAccent
                                        cCardHover: root.cBgHover
                                        cBorder: root.cBorder
                                        fontFamily: root.fMono
                                        labelFont: root.fUi
                                        onClicked: root.cyclePowerMode()
                                    }
                                    Tile {
                                        Layout.fillWidth: true
                                        Layout.preferredWidth: 1
                                        icon: "󰖔"
                                        title: "Night light"
                                        subtitle: !root.nlAvailable ? "Unavailable" : (root.nlOn ? "On" : "Off")
                                        active: root.nlAvailable && root.nlOn
                                        unavailable: !root.nlAvailable
                                        cAccent: root.cAccent
                                        cAccentHi: root.cAccentHi
                                        cText: root.cText
                                        cSub: root.cSub
                                        cMuted: root.cMuted
                                        cCard: root.cBgCardSoft
                                        cInk: root.cOnAccent
                                        cCardHover: root.cBgHover
                                        cBorder: root.cBorder
                                        fontFamily: root.fMono
                                        labelFont: root.fUi
                                        onClicked: root.toggleNightLight()
                                    }
                                }

                                // Thick Pill Sliders (Speaker · Mic · Brightness)
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 8

                                    PillSlider {
                                        id: volSlider
                                        Layout.fillWidth: true
                                        icon: root.volMuted ? "󰝟" : "󰕾"
                                        from: 0
                                        to: 200
                                        step: 1
                                        value: root.volPct
                                        muted: root.volMuted
                                        boosted: root.volPct > 100
                                        available: root.volAvailable
                                        interactiveIcon: true
                                        showExpand: true
                                        cAccent: root.cAccent
                                        cAccentHi: root.cAccentHi
                                        cDanger: root.cRed
                                        cText: root.cText
                                        cSub: root.cSub
                                        cTrack: root.cBgCardSoft
                                        cBorder: root.cBorder
                                        cCardHover: root.cBgHover
                                        cInk: root.cOnAccent
                                        fontFamily: root.fMono
                                        labelFont: root.fUi
                                        onMoved: (v) => root.onVolumeMoved(v)
                                        onCommitted: (v) => root.onVolumeCommitted(v)
                                        onIconClicked: root.toggleMute()
                                        onExpandClicked: root.openMixer()
                                    }

                                    PillSlider {
                                        id: micSlider
                                        Layout.fillWidth: true
                                        icon: root.micMuted ? "󰍭" : "󰍬"
                                        from: 0
                                        to: 100
                                        step: 1
                                        value: root.micPct
                                        muted: root.micMuted
                                        boosted: false
                                        available: root.micAvailable
                                        interactiveIcon: true
                                        showExpand: true
                                        cAccent: root.cAccent
                                        cAccentHi: root.cAccentHi
                                        cDanger: root.cRed
                                        cText: root.cText
                                        cSub: root.cSub
                                        cTrack: root.cBgCardSoft
                                        cBorder: root.cBorder
                                        cCardHover: root.cBgHover
                                        cInk: root.cOnAccent
                                        fontFamily: root.fMono
                                        labelFont: root.fUi
                                        onMoved: (v) => root.onMicMoved(v)
                                        onCommitted: (v) => root.onMicCommitted(v)
                                        onIconClicked: root.toggleMic()
                                        onExpandClicked: root.openMixer()
                                    }

                                    PillSlider {
                                        id: briSlider
                                        visible: root.briAvailable
                                        Layout.fillWidth: true
                                        icon: "󰃠"
                                        from: 5
                                        to: 100
                                        step: 1
                                        value: root.briPct
                                        muted: false
                                        boosted: false
                                        available: root.briAvailable
                                        interactiveIcon: false
                                        showExpand: false
                                        cAccent: root.cAccent
                                        cAccentHi: root.cAccentHi
                                        cDanger: root.cRed
                                        cText: root.cText
                                        cSub: root.cSub
                                        cTrack: root.cBgCardSoft
                                        cBorder: root.cBorder
                                        cCardHover: root.cBgHover
                                        cInk: root.cOnAccent
                                        fontFamily: root.fMono
                                        labelFont: root.fUi
                                        onMoved: (v) => {
                                            if (root.briAvailable)
                                                root.briPct = Math.round(v)
                                        }
                                        onCommitted: (v) => root.commitBrightness(v)
                                    }
                                }

                                // Compact Media Player Card (with progress bar & circular amber play button)
                                Rectangle {
                                    id: mediaCard
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: 74
                                    radius: 16
                                    color: root.withAlpha(root.cBgCard, 0.68)
                                    border.width: 1
                                    border.color: root.cBorder

                                    RowLayout {
                                        anchors.fill: parent
                                        anchors.leftMargin: 10
                                        anchors.rightMargin: 10
                                        spacing: 10

                                        Item {
                                            Layout.preferredWidth: 52
                                            Layout.preferredHeight: 52
                                            Layout.alignment: Qt.AlignVCenter

                                            ClippingWrapperRectangle {
                                                anchors.fill: parent
                                                radius: 12
                                                color: root.withAlpha(root.cBgCardSoft, 0.72)
                                                Item {
                                                    implicitWidth: 52
                                                    implicitHeight: 52
                                                    Image {
                                                        id: mediaArtImg
                                                        anchors.fill: parent
                                                        source: root.mediaArt
                                                        fillMode: Image.PreserveAspectCrop
                                                        asynchronous: true
                                                        smooth: true
                                                        visible: status === Image.Ready
                                                    }
                                                    Text {
                                                        anchors.centerIn: parent
                                                        text: root.hasMedia ? "♪" : "󰝚"
                                                        color: root.hasMedia ? root.cAccent : root.cMuted
                                                        font.family: root.fMono
                                                        font.pixelSize: 20
                                                        visible: mediaArtImg.status !== Image.Ready
                                                    }
                                                }
                                            }
                                        }

                                        ColumnLayout {
                                            Layout.fillWidth: true
                                            Layout.alignment: Qt.AlignVCenter
                                            spacing: 3

                                            Text {
                                                Layout.fillWidth: true
                                                text: root.hasMedia ? (root.mediaTitle.length > 0 ? root.mediaTitle : "Untitled") : "Nothing playing"
                                                elide: Text.ElideRight
                                                maximumLineCount: 1
                                                color: root.cTextBright
                                                font.family: root.fUi
                                                font.pixelSize: 13
                                                font.bold: true
                                            }
                                            Text {
                                                Layout.fillWidth: true
                                                text: root.hasMedia ? (root.mediaArtist.length > 0 ? root.mediaArtist : "Unknown Artist") : "Silent"
                                                elide: Text.ElideRight
                                                maximumLineCount: 1
                                                color: root.cSub
                                                font.family: root.fUi
                                                font.pixelSize: 11
                                            }
                                            // Thin progress bar
                                            Rectangle {
                                                Layout.fillWidth: true
                                                Layout.preferredHeight: 3
                                                Layout.topMargin: 3
                                                radius: 1.5
                                                color: root.withAlpha(root.cBgCardSoft, 0.72)
                                                Rectangle {
                                                    anchors.left: parent.left
                                                    anchors.top: parent.top
                                                    anchors.bottom: parent.bottom
                                                    radius: 1.5
                                                    width: Math.max(0, parent.width * root.mediaProgress)
                                                    color: root.cAccent
                                                    Behavior on width { NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
                                                }
                                            }
                                        }

                                        RowLayout {
                                            Layout.alignment: Qt.AlignVCenter
                                            spacing: 4
                                            enabled: root.hasMedia
                                            opacity: root.hasMedia ? 1 : 0.35

                                            RoundIconButton {
                                                size: 28
                                                glyph: "󰒮"
                                                onClicked: root.mediaAction("previous")
                                            }
                                            Rectangle {
                                                width: 36
                                                height: 36
                                                radius: 18
                                                color: playMouse.containsMouse ? root.cAccentHi : root.cAccent
                                                scale: playMouse.pressed ? 0.92 : 1.0
                                                Behavior on color { ColorAnimation { duration: 130 } }
                                                Behavior on scale { FastSpatialAnim { duration: 150 } }
                                                Text {
                                                    anchors.centerIn: parent
                                                    text: root.mediaStatus === "Playing" ? "󰏤" : "󰐊"
                                                    color: root.cOnAccent
                                                    font.family: root.fMono
                                                    font.pixelSize: 16
                                                }
                                                MouseArea {
                                                    id: playMouse
                                                    anchors.fill: parent
                                                    hoverEnabled: true
                                                    cursorShape: Qt.PointingHandCursor
                                                    onClicked: root.mediaAction("play-pause")
                                                }
                                            }
                                            RoundIconButton {
                                                size: 28
                                                glyph: "󰒭"
                                                onClicked: root.mediaAction("next")
                                            }
                                        }
                                    }
                                }

                                // Bottom Status Chips (Battery · Notifications · Capture)
                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 8

                                    Rectangle {
                                        visible: root.hasBattery
                                        Layout.preferredHeight: 32
                                        Layout.preferredWidth: batRow.implicitWidth + 18
                                        radius: 16
                                        color: root.withAlpha(root.cBgCardSoft, 0.72)
                                        border.width: 1
                                        border.color: root.cBorder
                                        RowLayout {
                                            id: batRow
                                            anchors.centerIn: parent
                                            spacing: 6
                                            Text {
                                                text: root.batteryIcon
                                                color: root.cAccent
                                                font.family: root.fMono
                                                font.pixelSize: 12
                                            }
                                            Text {
                                                text: root.batteryPct + "% · " + (root.batteryStatus === "Charging" ? "Charging" : "Battery")
                                                color: root.cText
                                                font.family: root.fUi
                                                font.pixelSize: 11
                                                font.bold: true
                                            }
                                        }
                                    }

                                    Rectangle {
                                        Layout.fillWidth: true
                                        Layout.preferredHeight: 32
                                        radius: 16
                                        color: root.notifExpanded
                                            ? root.cAccent
                                            : (notifChipMouse.containsMouse ? root.cBgHover : root.cBgCardSoft)
                                        border.width: 1
                                        border.color: root.notifExpanded ? "transparent" : root.cBorder
                                        Behavior on color { ColorAnimation { duration: 150 } }
                                        RowLayout {
                                            anchors.centerIn: parent
                                            spacing: 6
                                            Text {
                                                text: notifModel.count > 0 ? "󰂚" : "󰂜"
                                                color: root.notifExpanded ? root.cOnAccent : (notifModel.count > 0 ? root.cAccent : root.cSub)
                                                font.family: root.fMono
                                                font.pixelSize: 12
                                            }
                                            Text {
                                                text: notifModel.count > 0 ? ("Notifications · " + notifModel.count) : "Notifications"
                                                color: root.notifExpanded ? root.cOnAccent : root.cText
                                                font.family: root.fUi
                                                font.pixelSize: 11
                                                font.bold: true
                                            }
                                        }
                                        MouseArea {
                                            id: notifChipMouse
                                            anchors.fill: parent
                                            hoverEnabled: true
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: root.notifExpanded = !root.notifExpanded
                                        }
                                    }

                                    Rectangle {
                                        Layout.preferredHeight: 32
                                        Layout.preferredWidth: capRow.implicitWidth + 18
                                        radius: 16
                                        color: capMouse.containsMouse ? root.cBgHover : root.cBgCardSoft
                                        border.width: 1
                                        border.color: root.cBorder
                                        Behavior on color { ColorAnimation { duration: 150 } }
                                        RowLayout {
                                            id: capRow
                                            anchors.centerIn: parent
                                            spacing: 6
                                            Text {
                                                text: "󰄀"
                                                color: root.cAccent
                                                font.family: root.fMono
                                                font.pixelSize: 12
                                            }
                                            Text {
                                                text: "Capture"
                                                color: root.cText
                                                font.family: root.fUi
                                                font.pixelSize: 11
                                                font.bold: true
                                            }
                                        }
                                        MouseArea {
                                            id: capMouse
                                            anchors.fill: parent
                                            hoverEnabled: true
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: root.takeScreenshot()
                                        }
                                    }
                                }

                                // Collapsible Notifications Drawer
                                GlassCard {
                                    id: notifCard
                                    visible: root.notifExpanded
                                    Layout.fillWidth: true
                                    implicitHeight: notifCol.implicitHeight + 16
                                    radius: 16

                                    ColumnLayout {
                                        id: notifCol
                                        anchors.left: parent.left
                                        anchors.right: parent.right
                                        anchors.top: parent.top
                                        anchors.leftMargin: 10
                                        anchors.rightMargin: 8
                                        anchors.topMargin: 8
                                        spacing: 4

                                        RowLayout {
                                            Layout.fillWidth: true
                                            Layout.preferredHeight: 22
                                            spacing: 5

                                            Text {
                                                text: "Notifications"
                                                color: root.cAccent
                                                font.family: root.fUi
                                                font.pixelSize: 12
                                                font.bold: true
                                                Layout.alignment: Qt.AlignVCenter
                                            }
                                            Item { Layout.fillWidth: true }
                                            PillButton {
                                                compact: true
                                                label: "Clear All"
                                                active: notifModel.count > 0
                                                onClicked: root.clearNotifs()
                                            }
                                        }

                                        ListView {
                                            id: notifList
                                            Layout.fillWidth: true
                                            Layout.preferredHeight: notifModel.count === 0 ? 26 : Math.min(240, contentHeight)
                                            visible: notifModel.count > 0
                                            clip: true
                                            spacing: 0
                                            model: notifModel
                                            boundsBehavior: Flickable.StopAtBounds

                                            delegate: NotifCard {
                                                id: notifDelegate
                                                required property int index
                                                notifId: {
                                                    const row = notifModel.get(index)
                                                    return row && row.notifId !== undefined ? row.notifId : -1
                                                }
                                                app: {
                                                    const row = notifModel.get(index)
                                                    return row ? row.app : ""
                                                }
                                                summary: {
                                                    const row = notifModel.get(index)
                                                    return row ? row.summary : ""
                                                }
                                                body: {
                                                    const row = notifModel.get(index)
                                                    return row ? row.body : ""
                                                }
                                                iconPath: {
                                                    const row = notifModel.get(index)
                                                    return row ? row.iconPath : ""
                                                }
                                                imagePath: {
                                                    const row = notifModel.get(index)
                                                    return row ? row.imagePath : ""
                                                }
                                                hasReply: {
                                                    const row = notifModel.get(index)
                                                    return row ? row.hasReply : false
                                                }
                                                actionsJson: {
                                                    const row = notifModel.get(index)
                                                    return row ? row.actionsJson : "[]"
                                                }
                                                cAccent: root.cAccent
                                                cAccentHi: root.cAccentHi
                                                cText: root.cText
                                                cSub: root.cSub
                                                cDanger: root.cRed
                                                cInk: root.cOnAccent
                                                cCard: root.cBgCardSoft
                                                cCardHover: root.cBgHover
                                                cBorder: root.cBorder
                                                fontFamily: root.fMono
                                                labelFont: root.fUi
                                                onDismissed: root.dismissNotif(notifDelegate.notifId)
                                                onReplied: (text) => root.replyNotif(notifDelegate.notifId, text)
                                                onActionClicked: (key) => root.notifAction(notifDelegate.notifId, key)
                                            }
                                        }

                                        Item {
                                            Layout.fillWidth: true
                                            Layout.preferredHeight: 26
                                            visible: notifModel.count === 0
                                            Text {
                                                anchors.verticalCenter: parent.verticalCenter
                                                text: "All quiet — no notifications"
                                                color: root.cMuted
                                                font.family: root.fUi
                                                font.pixelSize: 10
                                            }
                                        }
                                    }
                                }
                            }
                        }

                        // -------------------------------------------------
                        // AUDIO MIXER PAGE
                        // -------------------------------------------------
                        Item {
                            id: mixerPage
                            width: pageHost.width
                            height: mixerCol.implicitHeight
                            visible: opacity > 0.001
                            opacity: root.mixerOpen && root.opened ? 1 : 0
                            x: root.mixerOpen ? 0 : pageHost.width * 0.04
                            scale: root.mixerOpen ? 1.0 : 0.985
                            transformOrigin: Item.Center
                            Behavior on opacity { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                            Behavior on x { SpatialAnim { duration: 260 } }
                            Behavior on scale { SpatialAnim { duration: 260 } }

                            ColumnLayout {
                                id: mixerCol
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.top: parent.top
                                spacing: 8

                                RowLayout {
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: 30
                                    spacing: 8

                                    RoundIconButton {
                                        size: 26
                                        glyph: "‹"
                                        onClicked: root.closeMixer()
                                    }
                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        Layout.alignment: Qt.AlignVCenter
                                        spacing: 0
                                        Text {
                                            text: "Audio Mixer"
                                            color: root.cTextBright
                                            font.family: root.fUi
                                            font.pixelSize: 16
                                            font.bold: true
                                        }
                                        Text {
                                            Layout.fillWidth: true
                                            text: "System output, microphone & app streams"
                                            elide: Text.ElideRight
                                            maximumLineCount: 1
                                            color: root.cSub
                                            font.family: root.fUi
                                            font.pixelSize: 10
                                        }
                                    }
                                    RoundIconButton {
                                        id: mixerRefreshBtn
                                        size: 26
                                        glyph: "󰑐"
                                        onClicked: root.refreshMixer()

                                        Text {
                                            anchors.centerIn: parent
                                            visible: root.mixerLoading
                                            text: "󰑐"
                                            color: root.cAccent
                                            font.family: root.fMono
                                            font.pixelSize: 12
                                            RotationAnimator on rotation {
                                                running: root.mixerLoading
                                                from: 0
                                                to: 360
                                                duration: 900
                                                loops: Animation.Infinite
                                            }
                                        }
                                    }
                                }

                                // System audio
                                GlassCard {
                                    Layout.fillWidth: true
                                    implicitHeight: sysCol.implicitHeight + 17

                                    ColumnLayout {
                                        id: sysCol
                                        anchors.left: parent.left
                                        anchors.right: parent.right
                                        anchors.top: parent.top
                                        anchors.leftMargin: 10
                                        anchors.rightMargin: 10
                                        anchors.topMargin: 9
                                        spacing: 5

                                        RowLayout {
                                            Layout.fillWidth: true
                                            spacing: 5

                                            Text {
                                                text: "System Audio"
                                                color: root.cAccent
                                                font.family: root.fUi
                                                font.pixelSize: 12
                                                font.bold: true
                                            }
                                            Item { Layout.fillWidth: true }
                                        }

                                        Rectangle {
                                            Layout.fillWidth: true
                                            Layout.preferredHeight: 1
                                            color: root.withAlpha(root.cText, 0.08)
                                        }

                                        MixerRow {
                                            Layout.fillWidth: true
                                            title: "System Output"
                                            subtitle: "Default Speaker / Sink"
                                            icon: root.mixerOutMuted ? "󰝟" : "󰕾"
                                            value: root.mixerOutPct
                                            from: 0
                                            to: 200
                                            muted: root.mixerOutMuted
                                            cAccent: root.cAccent
                                            cAccentHi: root.cAccentHi
                                            cDanger: root.cRed
                                            cText: root.cText
                                            cSub: root.cSub
                                            fontFamily: root.fMono
                                            labelFont: root.fUi
                                            onMoved: (v) => root.setMixerOut(v)
                                            onCommitted: (v) => root.commitMixerOut(v)
                                            onMuteToggled: root.toggleMixerOutMute()
                                        }

                                        Rectangle {
                                            Layout.fillWidth: true
                                            Layout.preferredHeight: 1
                                            color: root.withAlpha(root.cText, 0.08)
                                        }

                                        MixerRow {
                                            Layout.fillWidth: true
                                            title: "Microphone Input"
                                            subtitle: "Default Mic / Source"
                                            icon: root.mixerMicMuted ? "󰝟" : "󰍬"
                                            value: root.mixerMicPct
                                            from: 0
                                            to: 200
                                            muted: root.mixerMicMuted
                                            cAccent: root.cAccent
                                            cAccentHi: root.cAccentHi
                                            cDanger: root.cRed
                                            cText: root.cText
                                            cSub: root.cSub
                                            fontFamily: root.fMono
                                            labelFont: root.fUi
                                            onMoved: (v) => root.setMixerMic(v)
                                            onCommitted: (v) => root.commitMixerMic(v)
                                            onMuteToggled: root.toggleMixerMicMute()
                                        }
                                    }
                                }

                                // Application streams
                                GlassCard {
                                    Layout.fillWidth: true
                                    implicitHeight: appCol.implicitHeight + 17

                                    ColumnLayout {
                                        id: appCol
                                        anchors.left: parent.left
                                        anchors.right: parent.right
                                        anchors.top: parent.top
                                        anchors.leftMargin: 10
                                        anchors.rightMargin: 8
                                        anchors.topMargin: 9
                                        spacing: 4

                                        RowLayout {
                                            Layout.fillWidth: true
                                            spacing: 5

                                            Text {
                                                text: "Application Streams"
                                                color: root.cAccent
                                                font.family: root.fUi
                                                font.pixelSize: 12
                                                font.bold: true
                                            }
                                            Text {
                                                text: String(mixerApps.count)
                                                color: root.cMuted
                                                font.family: root.fUi
                                                font.pixelSize: 10
                                                font.bold: true
                                            }
                                            Item { Layout.fillWidth: true }
                                        }

                                        Rectangle {
                                            Layout.fillWidth: true
                                            Layout.preferredHeight: 1
                                            color: root.withAlpha(root.cText, 0.08)
                                        }

                                        ListView {
                                            id: mixerList
                                            Layout.fillWidth: true
                                            Layout.preferredHeight: mixerApps.count > 0 ? Math.min(200, contentHeight) : 0
                                            visible: mixerApps.count > 0
                                            clip: true
                                            spacing: 0
                                            model: mixerApps
                                            boundsBehavior: Flickable.StopAtBounds

                                            delegate: Rectangle {
                                                id: appCard
                                                required property int index
                                                required property int sid
                                                required property string app
                                                required property string media
                                                required property int pct
                                                required property bool muted

                                                width: mixerList.width
                                                height: appRow.implicitHeight + 8
                                                radius: 12
                                                color: appHover.hovered ? root.cBgCardSoft : "transparent"
                                                Behavior on color { ColorAnimation { duration: 140 } }

                                                HoverHandler { id: appHover }

                                                ColumnLayout {
                                                    id: appRow
                                                    anchors.left: parent.left
                                                    anchors.right: parent.right
                                                    anchors.top: parent.top
                                                    anchors.leftMargin: 2
                                                    anchors.rightMargin: 2
                                                    anchors.topMargin: 4
                                                    spacing: 1

                                                    MixerRow {
                                                        Layout.fillWidth: true
                                                        title: appCard.app
                                                        subtitle: appCard.media
                                                        icon: appCard.muted ? "󰝟" : "󰎇"
                                                        value: appCard.pct
                                                        from: 0
                                                        to: 200
                                                        muted: appCard.muted
                                                        cAccent: root.cAccent
                                                        cAccentHi: root.cAccentHi
                                                        cDanger: root.cRed
                                                cInk: root.cOnAccent
                                                cCard: root.cBgCardSoft
                                                cCardHover: root.cBgHover
                                                cBorder: root.cBorder
                                                        cText: root.cText
                                                        cSub: root.cSub
                                                        fontFamily: root.fMono
                                                        labelFont: root.fUi
                                                        onMoved: (v) => mixerApps.setProperty(appCard.index, "pct", Math.round(v))
                                                        onCommitted: (v) => {
                                                            const iv = Math.max(0, Math.min(200, Math.round(v)))
                                                            mixerApps.setProperty(appCard.index, "pct", iv)
                                                            Quickshell.execDetached([
                                                                "pactl", "set-sink-input-volume", String(appCard.sid), iv + "%"
                                                            ])
                                                        }
                                                        onMuteToggled: () => {
                                                            const nm = !appCard.muted
                                                            mixerApps.setProperty(appCard.index, "muted", nm)
                                                            Quickshell.execDetached([
                                                                "pactl", "set-sink-input-mute", String(appCard.sid), nm ? "1" : "0"
                                                            ])
                                                        }
                                                    }
                                                }

                                                Rectangle {
                                                    anchors.left: parent.left
                                                    anchors.right: parent.right
                                                    anchors.bottom: parent.bottom
                                                    anchors.leftMargin: 2
                                                    anchors.rightMargin: 2
                                                    height: 1
                                                    color: root.withAlpha(root.cText, 0.08)
                                                }
                                            }
                                        }

                                        Item {
                                            Layout.fillWidth: true
                                            Layout.preferredHeight: mixerApps.count === 0 ? 28 : 0
                                            visible: mixerApps.count === 0

                                            RowLayout {
                                                anchors.fill: parent
                                                spacing: 6

                                                Text {
                                                    text: root.mixerLoading ? "󰑐" : "󰝚"
                                                    color: root.cMuted
                                                    font.family: root.fMono
                                                    font.pixelSize: 12
                                                    Layout.alignment: Qt.AlignVCenter
                                                }
                                                Text {
                                                    Layout.fillWidth: true
                                                    text: root.mixerLoading ? "Loading audio streams..." : "No active application streams"
                                                    color: root.cSub
                                                    font.family: root.fUi
                                                    font.pixelSize: 11
                                                    elide: Text.ElideRight
                                                    maximumLineCount: 1
                                                    Layout.alignment: Qt.AlignVCenter
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                // ---- Modal confirmation overlay ----
                Rectangle {
                    id: modalLayer
                    anchors.fill: parent
                    radius: panel.radius
                    color: "#d40a0806"
                    opacity: root.modalOpen ? 1 : 0
                    visible: opacity > 0.001
                    Behavior on opacity { EffectsAnim { duration: 180 } }

                    MouseArea {
                        anchors.fill: parent
                        acceptedButtons: Qt.AllButtons
                    }

                    Rectangle {
                        id: modalCard
                        width: Math.min(300, modalLayer.width - 40)
                        height: modalCol.implicitHeight + 30
                        anchors.centerIn: parent
                        radius: 18
                        color: root.withAlpha(root.cBgCard, 0.68)
                        border.width: 1
                        border.color: root.modalKind === "shutdown" ? "#99ef7480" : root.cBorder
                        scale: root.modalOpen ? 1.0 : 0.9
                        opacity: root.modalOpen ? 1.0 : 0.0
                        Behavior on scale { SpatialAnim { duration: 280 } }
                        Behavior on opacity { EffectsAnim { duration: 160 } }

                        ColumnLayout {
                            id: modalCol
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.top: parent.top
                            anchors.leftMargin: 16
                            anchors.rightMargin: 16
                            anchors.topMargin: 14
                            spacing: 10

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 9

                                Text {
                                    text: root.modalIcon
                                    color: root.modalKind === "shutdown" ? root.cRed : root.cAccent
                                    font.family: root.fMono
                                    font.pixelSize: 20
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: root.modalTitle
                                    wrapMode: Text.WordWrap
                                    color: root.modalKind === "shutdown" ? root.cRed : root.cTextBright
                                    font.family: root.fUi
                                    font.pixelSize: 15
                                    font.bold: true
                                }
                            }

                            Rectangle {
                                Layout.fillWidth: true
                                Layout.preferredHeight: 1
                                color: root.withAlpha(root.cText, 0.08)
                            }

                            Text {
                                Layout.fillWidth: true
                                text: root.modalMsg
                                wrapMode: Text.WordWrap
                                color: root.cSub
                                font.family: root.fUi
                                font.pixelSize: 11
                                lineHeight: 1.2
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 7

                                Item { Layout.fillWidth: true }
                                PillButton {
                                    label: "Cancel"
                                    onClicked: {
                                        if (root.modalKind === "volume") {
                                            root.modalOpen = false
                                            root.modalKind = ""
                                            root.volPct = 100
                                            fastDelay.restart()
                                        } else {
                                            root.cancelModal()
                                        }
                                    }
                                }
                                PillButton {
                                    label: root.modalBtn
                                    primary: true
                                    danger: root.modalKind === "shutdown"
                                    onClicked: root.confirmModal()
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
