// Ronan Shell Quick Settings — native Quickshell / QtQuick reimplementation.
// Rayin RPG · Golden Glass theme with expressive Caelestia-style motion.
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
    readonly property color cAccentHi: "#ffe084"
    readonly property color cBronze: "#b68064"
    readonly property color cGreen: "#8db580"
    readonly property color cRed: "#d46a5f"
    readonly property color cBlue: "#7a89c2"
    readonly property string fTitle: "Cinzel"
    readonly property string fMono: "JetBrainsMono Nerd Font Mono"
    readonly property string homeDir: Quickshell.env("HOME") || ""
    readonly property string avatarPath: homeDir + "/.cache/ronan-shell/avatar-circle.png"
    readonly property string ctlPath: homeDir + "/.config/ronan-shell/scripts/ronan-ctl"
    readonly property string lockscreenPath: homeDir + "/.config/ronan-shell/scripts/lockscreen.sh"

    // ---- Caelestia expressive motion tokens ----
    readonly property int durSpatial: 460
    readonly property int durFastSpatial: 300
    readonly property int durEffects: 190
    readonly property var curveSpatial: [0.38, 1.21, 0.22, 1, 1, 1]
    readonly property var curveEffects: [0.34, 0.8, 0.34, 1, 1, 1]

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

    Behavior on reveal { SpatialAnim { duration: 380 } }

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
    property bool micMuted: false
    property bool awakeOn: false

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
    property bool hasMedia: false
    property string mediaStatus: ""
    property string mediaArtist: ""
    property string mediaTitle: ""
    property string mediaArt: ""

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
        easing.type: Easing.BezierSpline
        easing.bezierCurve: root.curveSpatial
    }
    component FastSpatialAnim: NumberAnimation {
        duration: root.durFastSpatial
        easing.type: Easing.BezierSpline
        easing.bezierCurve: root.curveSpatial
    }
    component EffectsAnim: NumberAnimation {
        duration: root.durEffects
        easing.type: Easing.BezierSpline
        easing.bezierCurve: root.curveEffects
    }
    component StaggerEffectsAnim: SequentialAnimation {
        id: stagger
        property int durMs: root.durEffects
        property int delayMs: 0
        PauseAnimation { duration: stagger.delayMs }
        NumberAnimation {
            duration: stagger.durMs
            easing.type: Easing.BezierSpline
            easing.bezierCurve: root.curveEffects
        }
    }

    component GlassCard: Rectangle {
        id: card
        radius: 18
        color: "#f21b1611"
        border.width: 1
        border.color: "#66b68064"

        // Warm top-edge wash
        Rectangle {
            anchors.fill: parent
            radius: card.radius
            gradient: Gradient {
                orientation: Gradient.Vertical
                GradientStop { position: 0.0; color: "#14f5bf56" }
                GradientStop { position: 0.22; color: "#05f5bf56" }
                GradientStop { position: 1.0; color: "#00000000" }
            }
        }

        // Centre highlight hairline
        Rectangle {
            anchors.top: parent.top
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.topMargin: 1
            width: parent.width * 0.58
            height: 1
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0.0; color: "#00f5bf56" }
                GradientStop { position: 0.5; color: "#88f5bf56" }
                GradientStop { position: 1.0; color: "#00f5bf56" }
            }
            opacity: 0.75
        }

        // Modern-runic corner brackets
        Rectangle {
            anchors.left: parent.left
            anchors.top: parent.top
            anchors.leftMargin: 8
            anchors.topMargin: 8
            width: 12
            height: 1
            color: "#8cd9b56a"
            opacity: 0.55
        }
        Rectangle {
            anchors.left: parent.left
            anchors.top: parent.top
            anchors.leftMargin: 8
            anchors.topMargin: 8
            width: 1
            height: 12
            color: "#8cd9b56a"
            opacity: 0.55
        }
        Rectangle {
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            anchors.rightMargin: 8
            anchors.bottomMargin: 8
            width: 12
            height: 1
            color: "#8cd9b56a"
            opacity: 0.55
        }
        Rectangle {
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            anchors.rightMargin: 8
            anchors.bottomMargin: 8
            width: 1
            height: 12
            color: "#8cd9b56a"
            opacity: 0.55
        }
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
        radius: 9
        color: mouse.pressed
            ? (dangerous ? "#40d46a5f" : "#40f5bf56")
            : (mouse.containsMouse ? (dangerous ? "#24d46a5f" : "#1ff5bf56") : "transparent")
        border.width: 1
        border.color: mouse.containsMouse
            ? (dangerous ? "#99d46a5f" : "#8cf5bf56")
            : "transparent"
        scale: mouse.pressed ? 0.88 : 1.0

        Behavior on color { ColorAnimation { duration: 130 } }
        Behavior on border.color { ColorAnimation { duration: 130 } }
        Behavior on scale { FastSpatialAnim { duration: 180 } }

        Text {
            anchors.centerIn: parent
            text: btn.glyph
            color: mouse.containsMouse ? btn.hoverColor : btn.glyphColor
            font.family: root.fMono
            font.pixelSize: Math.round(btn.size * 0.45)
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

        implicitWidth: pbText.implicitWidth + (compact ? 22 : 30)
        implicitHeight: compact ? 26 : 32
        radius: 8
        opacity: active ? 1 : 0.42
        color: primary
            ? (danger ? root.cRed : (mouse.containsMouse ? root.cAccentHi : root.cAccent))
            : (mouse.containsMouse ? (danger ? "#26d46a5f" : "#1ff5bf56") : "#1215110d")
        border.width: primary ? 0 : 1
        border.color: mouse.containsMouse
            ? (danger ? "#99d46a5f" : "#99f5bf56")
            : "#5643321f"
        scale: mouse.pressed ? 0.94 : 1.0

        Behavior on color { ColorAnimation { duration: 130 } }
        Behavior on border.color { ColorAnimation { duration: 130 } }
        Behavior on scale { FastSpatialAnim { duration: 180 } }

        Text {
            id: pbText
            anchors.centerIn: parent
            text: pb.label
            color: pb.primary ? "#1c140a" : (mouse.containsMouse ? (pb.danger ? root.cRed : root.cAccentHi) : root.cText)
            font.family: root.fMono
            font.pixelSize: pb.compact ? 10 : 11
            font.bold: true
            font.letterSpacing: 0.8
            font.capitalization: Font.AllUppercase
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
        root.refreshMedia()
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
    function refreshMedia() {
        if (!mediaProc.running)
            mediaProc.running = true
    }
    function refreshNotifs() {
        if (!notifListProc.running)
            notifListProc.running = true
    }
    function refreshMixer() {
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

    function applyMedia(raw) {
        const line = (raw || "").split("\n")[0] || ""
        if (line.trim().length === 0) {
            root.hasMedia = false
            root.mediaStatus = ""
            root.mediaArtist = ""
            root.mediaTitle = ""
            root.mediaArt = ""
            return
        }
        const p = line.split("\t")
        root.mediaStatus = (p[0] || "").trim()
        root.mediaArtist = (p[1] || "").trim()
        root.mediaTitle = (p[2] || "").trim()
        root.mediaArt = (p[3] || "").trim()
        root.hasMedia = root.mediaTitle.length > 0 || root.mediaArtist.length > 0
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
                body: String(it.body || "")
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
        Quickshell.execDetached([root.ctlPath, "toggle", "ronan-settings"])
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
        Quickshell.execDetached([root.ctlPath, "toggle", "wifi-popup"])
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
        Quickshell.execDetached([
            "/usr/bin/python3", Quickshell.shellPath("notif-action.py"),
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
        Quickshell.execDetached(["playerctl", "-p", "spotify", action])
        if (action === "play-pause")
            root.mediaStatus = root.mediaStatus === "Playing" ? "Paused" : "Playing"
        mediaDelay.restart()
    }

    // ---- Notifications ----
    function dismissNotif(id) {
        if (id < 0)
            return
        for (let i = 0; i < notifModel.count; i++) {
            if (notifModel.get(i).notifId === id) {
                notifModel.remove(i)
                break
            }
        }
        Quickshell.execDetached([
            "/usr/bin/python3", Quickshell.shellPath("notif-action.py"),
            "dismiss", String(id)
        ])
        notifDelay.restart()
    }

    function clearNotifs() {
        notifModel.clear()
        Quickshell.execDetached([
            "/usr/bin/python3", Quickshell.shellPath("notif-action.py"), "clear"
        ])
        notifDelay.restart()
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
        id: mediaPoll
        interval: 3000
        running: root.opened
        repeat: true
        onTriggered: root.refreshMedia()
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
    Timer { id: mediaDelay; interval: 340; repeat: false; onTriggered: root.refreshMedia() }
    Timer { id: notifDelay; interval: 220; repeat: false; onTriggered: root.refreshNotifs() }
    Timer { id: wifiClickTimer; interval: 240; repeat: false; onTriggered: root.commitWifiToggle() }
    Timer { id: btClickTimer; interval: 240; repeat: false; onTriggered: root.commitBtToggle() }

    property double lastWifiPopupMs: 0
    property double lastBtPopupMs: 0

    // ---- Probe processes ----
    Process {
        id: fastProc
        command: ["/bin/sh", Quickshell.shellPath("state-fast.sh")]
        stdout: StdioCollector {
            onStreamFinished: root.applyFast(text)
        }
    }

    Process {
        id: slowProc
        command: ["/bin/sh", Quickshell.shellPath("state-slow.sh")]
        stdout: StdioCollector {
            onStreamFinished: root.applySlow(text)
        }
    }

    Process {
        id: mediaProc
        command: ["/bin/sh", Quickshell.shellPath("media.sh")]
        stdout: StdioCollector {
            onStreamFinished: root.applyMedia(text)
        }
    }

    Process {
        id: notifListProc
        command: ["/usr/bin/python3", Quickshell.shellPath("notif-action.py"), "list"]
        stdout: StdioCollector {
            onStreamFinished: root.applyNotifs(text)
        }
    }

    Process {
        id: mixerProc
        command: ["/usr/bin/python3", Quickshell.shellPath("mixer.py")]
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
    // Layer-shell surface: full-screen scrim + wide modern-RPG command hub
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

        readonly property real panelWidth: Math.min(1420, Math.max(960, win.width - 64))
        readonly property real bodyHeight: Math.max(480, Math.min(640, win.height - 230))

        Item {
            anchors.fill: parent
            focus: root.opened
            Keys.onEscapePressed: root.handleEscape()

            // ---- Backdrop scrim ----
            Rectangle {
                anchors.fill: parent
                color: "#000000"
                opacity: 0.56 * Math.max(0, Math.min(1, root.reveal))
                MouseArea {
                    anchors.fill: parent
                    onClicked: {
                        if (!root.modalOpen)
                            root.close()
                    }
                }
            }
            Rectangle {
                anchors.fill: parent
                opacity: 0.55 * Math.max(0, Math.min(1, root.reveal))
                gradient: Gradient {
                    orientation: Gradient.Vertical
                    GradientStop { position: 0.0; color: "#00000000" }
                    GradientStop { position: 1.0; color: "#66100704" }
                }
            }

            // ---- Wide golden-glass command panel ----
            Rectangle {
                id: panel
                width: win.panelWidth
                height: 40 + headerCard.height + 16 + win.bodyHeight
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.top: parent.top
                anchors.topMargin: 30
                radius: 20
                gradient: Gradient {
                    orientation: Gradient.Vertical
                    GradientStop { position: 0.0; color: "#fb1c1712" }
                    GradientStop { position: 0.42; color: "#fb16120e" }
                    GradientStop { position: 1.0; color: "#fb100d0a" }
                }
                border.width: 1
                border.color: "#99b68064"
                transformOrigin: Item.Center
                scale: 0.965 + 0.035 * Math.min(1, root.reveal)
                opacity: Math.max(0, Math.min(1, root.reveal * 1.25))
                transform: Translate { y: -18 * (1 - Math.min(1, root.reveal)) }

                // Inner hairline frame
                Rectangle {
                    anchors.fill: parent
                    anchors.margins: 1
                    radius: panel.radius - 1
                    color: "transparent"
                    border.width: 1
                    border.color: "#24f5bf56"
                }

                // Top accent hairline
                Rectangle {
                    anchors.top: parent.top
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.topMargin: 1
                    width: parent.width * 0.42
                    height: 1
                    gradient: Gradient {
                        orientation: Gradient.Horizontal
                        GradientStop { position: 0.0; color: "#00f5bf56" }
                        GradientStop { position: 0.5; color: "#aaf5bf56" }
                        GradientStop { position: 1.0; color: "#00f5bf56" }
                    }
                }

                // Outer panel corner brackets
                Rectangle {
                    anchors.left: parent.left
                    anchors.top: parent.top
                    anchors.leftMargin: 10
                    anchors.topMargin: 10
                    width: 16
                    height: 1
                    color: "#b3e2c078"
                    opacity: 0.7
                }
                Rectangle {
                    anchors.left: parent.left
                    anchors.top: parent.top
                    anchors.leftMargin: 10
                    anchors.topMargin: 10
                    width: 1
                    height: 16
                    color: "#b3e2c078"
                    opacity: 0.7
                }
                Rectangle {
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    anchors.rightMargin: 10
                    anchors.bottomMargin: 10
                    width: 16
                    height: 1
                    color: "#b3e2c078"
                    opacity: 0.7
                }
                Rectangle {
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    anchors.rightMargin: 10
                    anchors.bottomMargin: 10
                    width: 1
                    height: 16
                    color: "#b3e2c078"
                    opacity: 0.7
                }

                // Block clicks from falling through to the backdrop scrim
                MouseArea {
                    anchors.fill: parent
                    acceptedButtons: Qt.AllButtons
                }

                ColumnLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 20
                    anchors.rightMargin: 20
                    anchors.topMargin: 20
                    anchors.bottomMargin: 20
                    spacing: 16

                    // =====================================================
                    // HEADER BAR — profile · battery · clock · session
                    // =====================================================
                    GlassCard {
                        id: headerCard
                        Layout.fillWidth: true
                        Layout.preferredHeight: 104
                        opacity: root.opened ? 1 : 0
                        transform: Translate {
                            y: root.opened ? 0 : -10
                            Behavior on y {
                                StaggerEffectsAnim { durMs: 320; delayMs: root.opened ? 20 : 0 }
                            }
                        }
                        Behavior on opacity {
                            StaggerEffectsAnim { durMs: 260; delayMs: root.opened ? 20 : 0 }
                        }

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 18
                            anchors.rightMargin: 14
                            anchors.topMargin: 14
                            anchors.bottomMargin: 14
                            spacing: 16

                            // Profile avatar
                            Item {
                                Layout.preferredWidth: 68
                                Layout.preferredHeight: 68
                                Layout.alignment: Qt.AlignVCenter

                                Rectangle {
                                    anchors.centerIn: parent
                                    width: 74
                                    height: 74
                                    radius: 16
                                    rotation: 45
                                    color: "transparent"
                                    border.width: 1
                                    border.color: "#38f5bf56"
                                }
                                ClippingWrapperRectangle {
                                    anchors.centerIn: parent
                                    width: 68
                                    height: 68
                                    radius: 14
                                    color: "#2a2015"
                                    border.width: 1
                                    border.color: "#ccd9b56a"
                                    Item {
                                        implicitWidth: 68
                                        implicitHeight: 68
                                        Image {
                                            id: headerAvatar
                                            anchors.fill: parent
                                            source: "file://" + root.avatarPath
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
                                            font.pixelSize: 22
                                            visible: headerAvatar.status !== Image.Ready
                                        }
                                    }
                                }
                            }

                            // Name + OS line
                            ColumnLayout {
                                Layout.fillWidth: true
                                Layout.alignment: Qt.AlignVCenter
                                spacing: 4

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 8
                                    Text {
                                        Layout.fillWidth: true
                                        text: root.userName
                                        elide: Text.ElideRight
                                        maximumLineCount: 1
                                        color: root.cTextBright
                                        font.family: root.fTitle
                                        font.pixelSize: 21
                                        font.bold: true
                                        font.letterSpacing: 1.0
                                    }
                                    RoundIconButton {
                                        Layout.preferredWidth: 28
                                        Layout.preferredHeight: 28
                                        size: 28
                                        glyph: "󰒓"
                                        onClicked: root.openSettings()
                                    }
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: "Arch Linux · Niri · " + root.uptimeText
                                    elide: Text.ElideRight
                                    maximumLineCount: 1
                                    color: root.cSub
                                    font.family: root.fMono
                                    font.pixelSize: 11
                                }
                            }

                            // Battery cluster
                            RowLayout {
                                Layout.alignment: Qt.AlignVCenter
                                spacing: 8
                                visible: root.hasBattery

                                Text {
                                    text: root.batteryIcon
                                    color: root.cAccent
                                    font.family: root.fMono
                                    font.pixelSize: 15
                                    Layout.alignment: Qt.AlignVCenter
                                }
                                Rectangle {
                                    Layout.preferredWidth: 112
                                    Layout.preferredHeight: 10
                                    Layout.alignment: Qt.AlignVCenter
                                    radius: 3
                                    color: "#12100c"
                                    border.width: 1
                                    border.color: "#59473525"
                                    Rectangle {
                                        anchors.left: parent.left
                                        anchors.leftMargin: 1
                                        anchors.verticalCenter: parent.verticalCenter
                                        height: parent.height - 2
                                        width: Math.max(2, (parent.width - 2) * Math.max(0, Math.min(1, root.batteryPct / 100)))
                                        radius: 2
                                        gradient: Gradient {
                                            orientation: Gradient.Horizontal
                                            GradientStop { position: 0.0; color: root.cBronze }
                                            GradientStop { position: 1.0; color: root.cAccentHi }
                                        }
                                        Behavior on width { FastSpatialAnim { duration: 420 } }
                                    }
                                }
                                Text {
                                    text: root.batteryPct + "%"
                                    color: root.cText
                                    font.family: root.fMono
                                    font.pixelSize: 11
                                    font.bold: true
                                    Layout.preferredWidth: 38
                                }
                            }

                            Rectangle {
                                Layout.preferredWidth: 1
                                Layout.preferredHeight: 46
                                Layout.alignment: Qt.AlignVCenter
                                color: "#38473525"
                            }

                            // Clock + date
                            ColumnLayout {
                                Layout.alignment: Qt.AlignVCenter
                                spacing: 0

                                Text {
                                    Layout.alignment: Qt.AlignHCenter
                                    text: root.clockText
                                    color: root.cAccentHi
                                    font.family: root.fTitle
                                    font.pixelSize: 34
                                    font.bold: true
                                    font.letterSpacing: 1.5
                                }
                                Text {
                                    Layout.alignment: Qt.AlignHCenter
                                    text: root.dateText
                                    color: root.cSub
                                    font.family: root.fMono
                                    font.pixelSize: 11
                                }
                            }

                            Rectangle {
                                Layout.preferredWidth: 1
                                Layout.preferredHeight: 46
                                Layout.alignment: Qt.AlignVCenter
                                color: "#38473525"
                            }

                            // Session actions
                            RowLayout {
                                Layout.alignment: Qt.AlignVCenter
                                spacing: 6

                                RoundIconButton {
                                    size: 36
                                    glyph: "󰌾"
                                    onClicked: root.lockScreen()
                                }
                                RoundIconButton {
                                    size: 36
                                    glyph: "󰍃"
                                    onClicked: root.askPower("logout")
                                }
                                RoundIconButton {
                                    size: 36
                                    glyph: "󰜉"
                                    onClicked: root.askPower("restart")
                                }
                                RoundIconButton {
                                    size: 36
                                    glyph: "󰐥"
                                    dangerous: true
                                    onClicked: root.askPower("shutdown")
                                }
                            }
                        }
                    }

                    // =====================================================
                    // PAGE HOST — dashboard ⇄ audio mixer
                    // =====================================================
                    Item {
                        id: pageHost
                        Layout.fillWidth: true
                        Layout.preferredHeight: win.bodyHeight
                        clip: true

                        // -------------------------------------------------
                        // DASHBOARD PAGE
                        // -------------------------------------------------
                        Item {
                            id: dashboardPage
                            anchors.fill: parent
                            visible: opacity > 0.001
                            opacity: root.opened && !root.mixerOpen ? 1 : 0
                            x: root.mixerOpen ? -pageHost.width * 0.06 : 0
                            scale: root.mixerOpen ? 0.985 : 1.0
                            transformOrigin: Item.Center
                            Behavior on opacity { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
                            Behavior on x { SpatialAnim { duration: 360 } }
                            Behavior on scale { SpatialAnim { duration: 360 } }

                            RowLayout {
                                anchors.fill: parent
                                spacing: 16

                                // =========================================
                                // LEFT COLUMN — quick controls + media
                                // =========================================
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    Layout.preferredWidth: 1
                                    spacing: 14

                                    // Quick slots / sliders card
                                    GlassCard {
                                        id: quickCard
                                        Layout.fillWidth: true
                                        Layout.fillHeight: true
                                        opacity: root.opened && !root.mixerOpen ? 1 : 0
                                        transform: Translate {
                                            y: root.opened && !root.mixerOpen ? 0 : 14
                                            Behavior on y {
                                                StaggerEffectsAnim { durMs: 360; delayMs: root.opened ? 60 : 0 }
                                            }
                                        }
                                        Behavior on opacity {
                                            StaggerEffectsAnim { durMs: 280; delayMs: root.opened ? 60 : 0 }
                                        }

                                        ColumnLayout {
                                            anchors.fill: parent
                                            anchors.leftMargin: 18
                                            anchors.rightMargin: 18
                                            anchors.topMargin: 16
                                            anchors.bottomMargin: 14
                                            spacing: 12

                                            // Card heading + pager
                                            RowLayout {
                                                Layout.fillWidth: true
                                                spacing: 8

                                                Text {
                                                    text: "QUICK SLOTS"
                                                    color: root.cAccent
                                                    font.family: root.fMono
                                                    font.pixelSize: 10
                                                    font.bold: true
                                                    font.letterSpacing: 2.0
                                                    Layout.alignment: Qt.AlignVCenter
                                                }
                                                Rectangle {
                                                    Layout.preferredWidth: 5
                                                    Layout.preferredHeight: 5
                                                    rotation: 45
                                                    color: root.cBronze
                                                    opacity: 0.85
                                                    Layout.alignment: Qt.AlignVCenter
                                                }
                                                Text {
                                                    text: root.slotPageLabel
                                                    color: root.cMuted
                                                    font.family: root.fMono
                                                    font.pixelSize: 9
                                                    font.bold: true
                                                    font.letterSpacing: 1.1
                                                    Layout.alignment: Qt.AlignVCenter
                                                }
                                                Item { Layout.fillWidth: true }
                                                RoundIconButton {
                                                    Layout.preferredWidth: 24
                                                    Layout.preferredHeight: 24
                                                    size: 24
                                                    glyph: "‹"
                                                    enabled: root.tilePage > 0
                                                    opacity: root.tilePage > 0 ? 1 : 0.3
                                                    onClicked: root.setTilePage(root.tilePage - 1)
                                                }
                                                Row {
                                                    spacing: 0
                                                    Layout.alignment: Qt.AlignVCenter
                                                    Repeater {
                                                        model: 3
                                                        delegate: Item {
                                                            id: dotItem
                                                            required property int index
                                                            width: 17
                                                            height: 22
                                                            Rectangle {
                                                                anchors.centerIn: parent
                                                                width: dotItem.index === root.tilePage ? 12 : 5
                                                                height: 5
                                                                rotation: 45
                                                                color: dotItem.index === root.tilePage ? root.cAccentHi : "#6b5a44"
                                                                Behavior on width { FastSpatialAnim { duration: 260 } }
                                                                Behavior on color { ColorAnimation { duration: 180 } }
                                                            }
                                                            MouseArea {
                                                                anchors.fill: parent
                                                                cursorShape: Qt.PointingHandCursor
                                                                onClicked: root.setTilePage(dotItem.index)
                                                            }
                                                        }
                                                    }
                                                }
                                                RoundIconButton {
                                                    Layout.preferredWidth: 24
                                                    Layout.preferredHeight: 24
                                                    size: 24
                                                    glyph: "›"
                                                    enabled: root.tilePage < 2
                                                    opacity: root.tilePage < 2 ? 1 : 0.3
                                                    onClicked: root.setTilePage(root.tilePage + 1)
                                                }
                                            }

                                            // 3 × 6 quick slots
                                            Item {
                                                id: slotHost
                                                Layout.fillWidth: true
                                                Layout.preferredHeight: 104
                                                clip: true

                                                // Page 1 — core connectivity
                                                Item {
                                                    id: slotPage0
                                                    anchors.fill: parent
                                                    x: (0 - root.tilePage) * slotHost.width
                                                    opacity: root.tilePage === 0 ? 1 : 0.25
                                                    scale: root.tilePage === 0 ? 1.0 : 0.965
                                                    Behavior on x { SpatialAnim { duration: 380 } }
                                                    Behavior on opacity { ColorAnimation { duration: 240 } }
                                                    Behavior on scale { SpatialAnim { duration: 380 } }

                                                    GridLayout {
                                                        anchors.fill: parent
                                                        columns: 6
                                                        columnSpacing: 8
                                                        rowSpacing: 8

                                                        Tile {
                                                            Layout.fillWidth: true
                                                            Layout.fillHeight: true
                                                            Layout.preferredWidth: 1
                                                            slotIndex: 1
                                                            icon: root.wifiWarn ? "󰤩" : (root.wifiOn ? "󰤨" : "󰤭")
                                                            title: "Wi-Fi"
                                                            subtitle: root.wifiSubtitleText
                                                            active: root.wifiOn
                                                            warn: root.wifiWarn
                                                            unavailable: !root.wifiAvailable
                                                            cAccent: root.cAccent
                                                            cAccentHi: root.cAccentHi
                                                            cInk: "#241a0d"
                                                            cText: root.cText
                                                            cSub: root.cSub
                                                            cMuted: root.cMuted
                                                            cCard: "#1c1712"
                                                            cCardHover: "#262019"
                                                            cBorder: "#3f3324"
                                                            fontFamily: root.fMono
                                                            onClicked: root.onWifiClicked()
                                                            onDoubleClicked: root.onWifiDouble()
                                                            onSecondaryClicked: root.onWifiSecondary()
                                                        }
                                                        Tile {
                                                            Layout.fillWidth: true
                                                            Layout.fillHeight: true
                                                            Layout.preferredWidth: 1
                                                            slotIndex: 2
                                                            icon: root.btOn ? "󰂯" : "󰂲"
                                                            title: "Bluetooth"
                                                            subtitle: root.btSubtitleText
                                                            active: root.btOn
                                                            unavailable: !root.btAvailable
                                                            cAccent: root.cAccent
                                                            cAccentHi: root.cAccentHi
                                                            cInk: "#241a0d"
                                                            cText: root.cText
                                                            cSub: root.cSub
                                                            cMuted: root.cMuted
                                                            cCard: "#1c1712"
                                                            cCardHover: "#262019"
                                                            cBorder: "#3f3324"
                                                            fontFamily: root.fMono
                                                            onClicked: root.onBtClicked()
                                                            onDoubleClicked: root.onBtDouble()
                                                            onSecondaryClicked: root.onBtSecondary()
                                                        }
                                                        Tile {
                                                            Layout.fillWidth: true
                                                            Layout.fillHeight: true
                                                            Layout.preferredWidth: 1
                                                            slotIndex: 3
                                                            icon: root.dndOn ? "󰂛" : "󰂚"
                                                            title: "DND"
                                                            subtitle: root.dndOn ? "Silent" : "Normal"
                                                            active: root.dndOn
                                                            cAccent: root.cAccent
                                                            cAccentHi: root.cAccentHi
                                                            cInk: "#241a0d"
                                                            cText: root.cText
                                                            cSub: root.cSub
                                                            cMuted: root.cMuted
                                                            cCard: "#1c1712"
                                                            cCardHover: "#262019"
                                                            cBorder: "#3f3324"
                                                            fontFamily: root.fMono
                                                            onClicked: root.toggleDnd()
                                                        }
                                                        Tile {
                                                            Layout.fillWidth: true
                                                            Layout.fillHeight: true
                                                            Layout.preferredWidth: 1
                                                            slotIndex: 4
                                                            icon: root.micMuted ? "󰍭" : "󰍬"
                                                            title: "Mic"
                                                            subtitle: root.micMuted ? "Muted" : "Active"
                                                            active: root.micAvailable && !root.micMuted
                                                            unavailable: !root.micAvailable
                                                            cAccent: root.cAccent
                                                            cAccentHi: root.cAccentHi
                                                            cInk: "#241a0d"
                                                            cText: root.cText
                                                            cSub: root.cSub
                                                            cMuted: root.cMuted
                                                            cCard: "#1c1712"
                                                            cCardHover: "#262019"
                                                            cBorder: "#3f3324"
                                                            fontFamily: root.fMono
                                                            onClicked: root.toggleMic()
                                                        }
                                                        Tile {
                                                            Layout.fillWidth: true
                                                            Layout.fillHeight: true
                                                            Layout.preferredWidth: 1
                                                            slotIndex: 5
                                                            icon: root.powerIcon
                                                            title: "Power"
                                                            subtitle: root.powerSubtitle
                                                            active: root.powerMode === "performance"
                                                            cAccent: root.cAccent
                                                            cAccentHi: root.cAccentHi
                                                            cInk: "#241a0d"
                                                            cText: root.cText
                                                            cSub: root.cSub
                                                            cMuted: root.cMuted
                                                            cCard: "#1c1712"
                                                            cCardHover: "#262019"
                                                            cBorder: "#3f3324"
                                                            fontFamily: root.fMono
                                                            onClicked: root.cyclePowerMode()
                                                        }
                                                        Tile {
                                                            Layout.fillWidth: true
                                                            Layout.fillHeight: true
                                                            Layout.preferredWidth: 1
                                                            slotIndex: 6
                                                            icon: "󰄀"
                                                            title: "Capture"
                                                            subtitle: "Region"
                                                            active: false
                                                            cAccent: root.cAccent
                                                            cAccentHi: root.cAccentHi
                                                            cInk: "#241a0d"
                                                            cText: root.cText
                                                            cSub: root.cSub
                                                            cMuted: root.cMuted
                                                            cCard: "#1c1712"
                                                            cCardHover: "#262019"
                                                            cBorder: "#3f3324"
                                                            fontFamily: root.fMono
                                                            onClicked: root.takeScreenshot()
                                                        }
                                                    }
                                                }

                                                // Page 2 — network & system
                                                Item {
                                                    id: slotPage1
                                                    anchors.fill: parent
                                                    x: (1 - root.tilePage) * slotHost.width
                                                    opacity: root.tilePage === 1 ? 1 : 0.25
                                                    scale: root.tilePage === 1 ? 1.0 : 0.965
                                                    Behavior on x { SpatialAnim { duration: 380 } }
                                                    Behavior on opacity { ColorAnimation { duration: 240 } }
                                                    Behavior on scale { SpatialAnim { duration: 380 } }

                                                    GridLayout {
                                                        anchors.fill: parent
                                                        columns: 6
                                                        columnSpacing: 8
                                                        rowSpacing: 8

                                                        Tile {
                                                            Layout.fillWidth: true
                                                            Layout.fillHeight: true
                                                            Layout.preferredWidth: 1
                                                            slotIndex: 1
                                                            icon: root.airplaneOn ? "󰀝" : "󰀞"
                                                            title: "Airplane"
                                                            subtitle: root.airplaneOn ? "On" : "Off"
                                                            active: root.airplaneOn
                                                            unavailable: !root.wifiAvailable && !root.btAvailable
                                                            cAccent: root.cAccent
                                                            cAccentHi: root.cAccentHi
                                                            cInk: "#241a0d"
                                                            cText: root.cText
                                                            cSub: root.cSub
                                                            cMuted: root.cMuted
                                                            cCard: "#1c1712"
                                                            cCardHover: "#262019"
                                                            cBorder: "#3f3324"
                                                            fontFamily: root.fMono
                                                            onClicked: root.toggleAirplane()
                                                        }
                                                        Tile {
                                                            Layout.fillWidth: true
                                                            Layout.fillHeight: true
                                                            Layout.preferredWidth: 1
                                                            slotIndex: 2
                                                            icon: "󰀃"
                                                            title: "Hotspot"
                                                            subtitle: root.hotspotOn ? "Active" : (root.wifiHasDevice ? "Off" : "Unavailable")
                                                            active: root.wifiHasDevice && root.hotspotOn
                                                            unavailable: !root.wifiHasDevice
                                                            cAccent: root.cAccent
                                                            cAccentHi: root.cAccentHi
                                                            cInk: "#241a0d"
                                                            cText: root.cText
                                                            cSub: root.cSub
                                                            cMuted: root.cMuted
                                                            cCard: "#1c1712"
                                                            cCardHover: "#262019"
                                                            cBorder: "#3f3324"
                                                            fontFamily: root.fMono
                                                            onClicked: root.toggleHotspot()
                                                        }
                                                        Tile {
                                                            Layout.fillWidth: true
                                                            Layout.fillHeight: true
                                                            Layout.preferredWidth: 1
                                                            slotIndex: 3
                                                            icon: "󰅶"
                                                            title: "Awake"
                                                            subtitle: root.awakeOn ? "On" : "Off"
                                                            active: root.awakeOn
                                                            cAccent: root.cAccent
                                                            cAccentHi: root.cAccentHi
                                                            cInk: "#241a0d"
                                                            cText: root.cText
                                                            cSub: root.cSub
                                                            cMuted: root.cMuted
                                                            cCard: "#1c1712"
                                                            cCardHover: "#262019"
                                                            cBorder: "#3f3324"
                                                            fontFamily: root.fMono
                                                            onClicked: root.toggleAwake()
                                                        }
                                                        Tile {
                                                            Layout.fillWidth: true
                                                            Layout.fillHeight: true
                                                            Layout.preferredWidth: 1
                                                            slotIndex: 4
                                                            icon: "󰔎"
                                                            title: "Dark"
                                                            subtitle: root.darkOn ? "On" : "Off"
                                                            active: root.darkOn
                                                            unavailable: !root.darkAvailable
                                                            cAccent: root.cAccent
                                                            cAccentHi: root.cAccentHi
                                                            cInk: "#241a0d"
                                                            cText: root.cText
                                                            cSub: root.cSub
                                                            cMuted: root.cMuted
                                                            cCard: "#1c1712"
                                                            cCardHover: "#262019"
                                                            cBorder: "#3f3324"
                                                            fontFamily: root.fMono
                                                            onClicked: root.toggleDark()
                                                        }
                                                        Tile {
                                                            Layout.fillWidth: true
                                                            Layout.fillHeight: true
                                                            Layout.preferredWidth: 1
                                                            slotIndex: 5
                                                            icon: "󰖔"
                                                            title: "Night Light"
                                                            subtitle: !root.nlAvailable ? "Unavailable" : (root.nlOn ? "On" : "Off")
                                                            active: root.nlAvailable && root.nlOn
                                                            unavailable: !root.nlAvailable
                                                            cAccent: root.cAccent
                                                            cAccentHi: root.cAccentHi
                                                            cInk: "#241a0d"
                                                            cText: root.cText
                                                            cSub: root.cSub
                                                            cMuted: root.cMuted
                                                            cCard: "#1c1712"
                                                            cCardHover: "#262019"
                                                            cBorder: "#3f3324"
                                                            fontFamily: root.fMono
                                                            onClicked: root.toggleNightLight()
                                                        }
                                                        Tile {
                                                            Layout.fillWidth: true
                                                            Layout.fillHeight: true
                                                            Layout.preferredWidth: 1
                                                            slotIndex: 6
                                                            icon: "󰑋"
                                                            title: "Record"
                                                            subtitle: !root.recAvailable ? "Unavailable" : (root.recOn ? "Recording" : "Ready")
                                                            active: root.recAvailable && root.recOn
                                                            unavailable: !root.recAvailable
                                                            cAccent: root.cAccent
                                                            cAccentHi: root.cAccentHi
                                                            cInk: "#241a0d"
                                                            cText: root.cText
                                                            cSub: root.cSub
                                                            cMuted: root.cMuted
                                                            cCard: "#1c1712"
                                                            cCardHover: "#262019"
                                                            cBorder: "#3f3324"
                                                            fontFamily: root.fMono
                                                            onClicked: root.toggleRec()
                                                        }
                                                    }
                                                }

                                                // Page 3 — device & sensors
                                                Item {
                                                    id: slotPage2
                                                    anchors.fill: parent
                                                    x: (2 - root.tilePage) * slotHost.width
                                                    opacity: root.tilePage === 2 ? 1 : 0.25
                                                    scale: root.tilePage === 2 ? 1.0 : 0.965
                                                    Behavior on x { SpatialAnim { duration: 380 } }
                                                    Behavior on opacity { ColorAnimation { duration: 240 } }
                                                    Behavior on scale { SpatialAnim { duration: 380 } }

                                                    GridLayout {
                                                        anchors.fill: parent
                                                        columns: 6
                                                        columnSpacing: 8
                                                        rowSpacing: 8

                                                        Tile {
                                                            Layout.fillWidth: true
                                                            Layout.fillHeight: true
                                                            Layout.preferredWidth: 1
                                                            slotIndex: 1
                                                            icon: "󰖂"
                                                            title: "VPN"
                                                            subtitle: root.vpnSubtitle
                                                            active: root.vpnAvailable && root.vpnOn
                                                            unavailable: !root.vpnAvailable
                                                            cAccent: root.cAccent
                                                            cAccentHi: root.cAccentHi
                                                            cInk: "#241a0d"
                                                            cText: root.cText
                                                            cSub: root.cSub
                                                            cMuted: root.cMuted
                                                            cCard: "#1c1712"
                                                            cCardHover: "#262019"
                                                            cBorder: "#3f3324"
                                                            fontFamily: root.fMono
                                                            onClicked: root.toggleVpn()
                                                        }
                                                        Tile {
                                                            Layout.fillWidth: true
                                                            Layout.fillHeight: true
                                                            Layout.preferredWidth: 1
                                                            slotIndex: 2
                                                            icon: "󰀂"
                                                            title: "Mobile"
                                                            subtitle: root.hasModem ? "Ready" : "No SIM"
                                                            active: false
                                                            unavailable: true
                                                            cAccent: root.cAccent
                                                            cAccentHi: root.cAccentHi
                                                            cInk: "#241a0d"
                                                            cText: root.cText
                                                            cSub: root.cSub
                                                            cMuted: root.cMuted
                                                            cCard: "#1c1712"
                                                            cCardHover: "#262019"
                                                            cBorder: "#3f3324"
                                                            fontFamily: root.fMono
                                                        }
                                                        Tile {
                                                            Layout.fillWidth: true
                                                            Layout.fillHeight: true
                                                            Layout.preferredWidth: 1
                                                            slotIndex: 3
                                                            icon: "󰑵"
                                                            title: "Rotate"
                                                            subtitle: root.hasIio ? "On" : "Unavailable"
                                                            active: false
                                                            unavailable: true
                                                            cAccent: root.cAccent
                                                            cAccentHi: root.cAccentHi
                                                            cInk: "#241a0d"
                                                            cText: root.cText
                                                            cSub: root.cSub
                                                            cMuted: root.cMuted
                                                            cCard: "#1c1712"
                                                            cCardHover: "#262019"
                                                            cBorder: "#3f3324"
                                                            fontFamily: root.fMono
                                                        }
                                                        Tile {
                                                            Layout.fillWidth: true
                                                            Layout.fillHeight: true
                                                            Layout.preferredWidth: 1
                                                            slotIndex: 4
                                                            icon: "󰍷"
                                                            title: "NFC"
                                                            subtitle: root.hasNfc ? "Ready" : "Unavailable"
                                                            active: false
                                                            unavailable: true
                                                            cAccent: root.cAccent
                                                            cAccentHi: root.cAccentHi
                                                            cInk: "#241a0d"
                                                            cText: root.cText
                                                            cSub: root.cSub
                                                            cMuted: root.cMuted
                                                            cCard: "#1c1712"
                                                            cCardHover: "#262019"
                                                            cBorder: "#3f3324"
                                                            fontFamily: root.fMono
                                                        }
                                                        Tile {
                                                            Layout.fillWidth: true
                                                            Layout.fillHeight: true
                                                            Layout.preferredWidth: 1
                                                            slotIndex: 5
                                                            icon: "󰉋"
                                                            title: "Flashlight"
                                                            subtitle: root.hasTorch ? "Ready" : "Unavailable"
                                                            active: false
                                                            unavailable: true
                                                            cAccent: root.cAccent
                                                            cAccentHi: root.cAccentHi
                                                            cInk: "#241a0d"
                                                            cText: root.cText
                                                            cSub: root.cSub
                                                            cMuted: root.cMuted
                                                            cCard: "#1c1712"
                                                            cCardHover: "#262019"
                                                            cBorder: "#3f3324"
                                                            fontFamily: root.fMono
                                                        }
                                                        Tile {
                                                            Layout.fillWidth: true
                                                            Layout.fillHeight: true
                                                            Layout.preferredWidth: 1
                                                            slotIndex: 6
                                                            icon: "󰍎"
                                                            title: "Location"
                                                            subtitle: "Unavailable"
                                                            active: false
                                                            unavailable: true
                                                            cAccent: root.cAccent
                                                            cAccentHi: root.cAccentHi
                                                            cInk: "#241a0d"
                                                            cText: root.cText
                                                            cSub: root.cSub
                                                            cMuted: root.cMuted
                                                            cCard: "#1c1712"
                                                            cCardHover: "#262019"
                                                            cBorder: "#3f3324"
                                                            fontFamily: root.fMono
                                                        }
                                                    }
                                                }
                                            }

                                            // Context summary strip
                                            Rectangle {
                                                Layout.fillWidth: true
                                                Layout.preferredHeight: 38
                                                radius: 9
                                                color: "#9c15110d"
                                                border.width: 1
                                                border.color: "#4d3d2c1e"

                                                RowLayout {
                                                    anchors.fill: parent
                                                    anchors.leftMargin: 12
                                                    anchors.rightMargin: 12
                                                    spacing: 8

                                                    Rectangle {
                                                        Layout.preferredWidth: 6
                                                        Layout.preferredHeight: 6
                                                        rotation: 45
                                                        color: root.cAccent
                                                        Layout.alignment: Qt.AlignVCenter
                                                    }
                                                    Text {
                                                        Layout.fillWidth: true
                                                        text: root.slotSummary
                                                        elide: Text.ElideRight
                                                        maximumLineCount: 1
                                                        color: root.cText
                                                        font.family: root.fMono
                                                        font.pixelSize: 11
                                                        Layout.alignment: Qt.AlignVCenter
                                                    }
                                                    Text {
                                                        text: "LIVE"
                                                        color: root.cGreen
                                                        font.family: root.fMono
                                                        font.pixelSize: 8
                                                        font.bold: true
                                                        font.letterSpacing: 1.2
                                                        Layout.alignment: Qt.AlignVCenter
                                                    }
                                                }
                                            }

                                            // Hairline divider
                                            Rectangle {
                                                Layout.fillWidth: true
                                                Layout.preferredHeight: 1
                                                color: "#2e3f3324"
                                            }

                                            // Volume + brightness sliders
                                            PillSlider {
                                                id: volSlider
                                                Layout.fillWidth: true
                                                Layout.preferredHeight: 46
                                                icon: root.volMuted ? "󰝟" : "󰕾"
                                                label: "VOL"
                                                from: 0
                                                to: 200
                                                step: 1
                                                value: root.volPct
                                                muted: root.volMuted
                                                boosted: root.volPct > 100
                                                available: root.volAvailable
                                                interactiveIcon: true
                                                showExpand: true
                                                showTicks: true
                                                cAccent: root.cAccent
                                                cAccentHi: root.cAccentHi
                                                cDanger: root.cRed
                                                cText: root.cText
                                                cSub: root.cSub
                                                cTrack: "#241d15"
                                                fontFamily: root.fMono
                                                onMoved: (v) => root.onVolumeMoved(v)
                                                onCommitted: (v) => root.onVolumeCommitted(v)
                                                onIconClicked: root.toggleMute()
                                                onExpandClicked: root.openMixer()
                                            }

                                            PillSlider {
                                                id: briSlider
                                                Layout.fillWidth: true
                                                Layout.preferredHeight: 46
                                                icon: "󰃠"
                                                label: "BRI"
                                                from: 5
                                                to: 100
                                                step: 1
                                                value: root.briPct
                                                muted: false
                                                boosted: false
                                                available: root.briAvailable
                                                interactiveIcon: false
                                                showExpand: false
                                                showTicks: true
                                                cAccent: root.cAccent
                                                cAccentHi: root.cAccentHi
                                                cDanger: root.cRed
                                                cText: root.cText
                                                cSub: root.cSub
                                                cTrack: "#241d15"
                                                fontFamily: root.fMono
                                                onMoved: (v) => {
                                                    if (root.briAvailable)
                                                        root.briPct = Math.round(v)
                                                }
                                                onCommitted: (v) => root.commitBrightness(v)
                                            }

                                            Item { Layout.fillHeight: true }

                                            // Footer micro-status
                                            RowLayout {
                                                Layout.fillWidth: true
                                                spacing: 8

                                                Text {
                                                    text: "MIC"
                                                    color: root.cMuted
                                                    font.family: root.fMono
                                                    font.pixelSize: 9
                                                    font.bold: true
                                                    font.letterSpacing: 1.2
                                                }
                                                Text {
                                                    text: root.micMuted ? "MUTED" : "ACTIVE"
                                                    color: root.micMuted ? root.cRed : root.cGreen
                                                    font.family: root.fMono
                                                    font.pixelSize: 9
                                                    font.bold: true
                                                    font.letterSpacing: 0.8
                                                }
                                                Rectangle {
                                                    Layout.preferredWidth: 4
                                                    Layout.preferredHeight: 4
                                                    rotation: 45
                                                    color: root.cMuted
                                                    opacity: 0.6
                                                }
                                                Text {
                                                    text: "POWER · " + root.powerSubtitle.toUpperCase()
                                                    color: root.cMuted
                                                    font.family: root.fMono
                                                    font.pixelSize: 9
                                                    font.bold: true
                                                    font.letterSpacing: 0.8
                                                }
                                                Item { Layout.fillWidth: true }
                                                Text {
                                                    text: "MOD+S"
                                                    color: root.cMuted
                                                    font.family: root.fMono
                                                    font.pixelSize: 8
                                                    font.letterSpacing: 1.0
                                                }
                                            }
                                        }
                                    }

                                    // Media card
                                    GlassCard {
                                        id: mediaCard
                                        Layout.fillWidth: true
                                        Layout.preferredHeight: 104
                                        opacity: root.opened && !root.mixerOpen ? 1 : 0
                                        transform: Translate {
                                            y: root.opened && !root.mixerOpen ? 0 : 16
                                            Behavior on y {
                                                StaggerEffectsAnim { durMs: 360; delayMs: root.opened ? 130 : 0 }
                                            }
                                        }
                                        Behavior on opacity {
                                            StaggerEffectsAnim { durMs: 280; delayMs: root.opened ? 130 : 0 }
                                        }

                                        RowLayout {
                                            anchors.fill: parent
                                            anchors.leftMargin: 14
                                            anchors.rightMargin: 14
                                            anchors.topMargin: 12
                                            anchors.bottomMargin: 12
                                            spacing: 12

                                            // Album art
                                            Item {
                                                Layout.preferredWidth: 64
                                                Layout.preferredHeight: 64
                                                Layout.alignment: Qt.AlignVCenter

                                                Rectangle {
                                                    anchors.centerIn: parent
                                                    width: 70
                                                    height: 70
                                                    radius: 14
                                                    rotation: 45
                                                    color: "transparent"
                                                    border.width: 1
                                                    border.color: root.hasMedia ? "#30f5bf56" : "#1f3f3324"
                                                }
                                                ClippingWrapperRectangle {
                                                    anchors.centerIn: parent
                                                    width: 64
                                                    height: 64
                                                    radius: 12
                                                    color: "#241d15"
                                                    border.width: 1
                                                    border.color: root.hasMedia ? "#66f5bf56" : "#3f3324"
                                                    Item {
                                                        implicitWidth: 64
                                                        implicitHeight: 64
                                                        Image {
                                                            id: mediaArtImg
                                                            anchors.fill: parent
                                                            source: root.mediaArt.length > 0 ? "file://" + root.mediaArt : ""
                                                            fillMode: Image.PreserveAspectCrop
                                                            asynchronous: true
                                                            smooth: true
                                                            visible: status === Image.Ready
                                                        }
                                                        Text {
                                                            anchors.centerIn: parent
                                                            text: root.hasMedia ? "♪" : "󰝚"
                                                            color: root.hasMedia ? root.cAccentHi : root.cMuted
                                                            font.family: root.fMono
                                                            font.pixelSize: 22
                                                            visible: mediaArtImg.status !== Image.Ready
                                                        }
                                                    }
                                                }
                                            }

                                            ColumnLayout {
                                                Layout.fillWidth: true
                                                Layout.fillHeight: true
                                                Layout.alignment: Qt.AlignVCenter
                                                spacing: 3

                                                Text {
                                                    text: "NOW PLAYING"
                                                    color: root.cAccent
                                                    font.family: root.fMono
                                                    font.pixelSize: 8
                                                    font.bold: true
                                                    font.letterSpacing: 1.6
                                                }
                                                Text {
                                                    Layout.fillWidth: true
                                                    text: root.hasMedia ? (root.mediaTitle.length > 0 ? root.mediaTitle : "Untitled") : "Nothing playing"
                                                    elide: Text.ElideRight
                                                    maximumLineCount: 1
                                                    color: root.cText
                                                    font.family: root.fMono
                                                    font.pixelSize: 13
                                                    font.bold: true
                                                }
                                                Text {
                                                    Layout.fillWidth: true
                                                    text: root.hasMedia ? (root.mediaArtist.length > 0 ? root.mediaArtist : "Unknown Artist") : "Silent"
                                                    elide: Text.ElideRight
                                                    maximumLineCount: 1
                                                    color: root.cSub
                                                    font.family: root.fMono
                                                    font.pixelSize: 10
                                                }
                                            }

                                            RowLayout {
                                                Layout.alignment: Qt.AlignVCenter
                                                spacing: 4
                                                enabled: root.hasMedia
                                                opacity: root.hasMedia ? 1 : 0.32

                                                RoundIconButton {
                                                    size: 34
                                                    glyph: "󰒮"
                                                    onClicked: root.mediaAction("previous")
                                                }
                                                RoundIconButton {
                                                    size: 38
                                                    glyph: root.mediaStatus === "Playing" ? "󰏤" : "󰐊"
                                                    glyphColor: root.cAccentHi
                                                    onClicked: root.mediaAction("play-pause")
                                                }
                                                RoundIconButton {
                                                    size: 34
                                                    glyph: "󰒭"
                                                    onClicked: root.mediaAction("next")
                                                }
                                            }
                                        }
                                    }
                                }

                                // =========================================
                                // RIGHT COLUMN — notifications
                                // =========================================
                                GlassCard {
                                    id: notifCard
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    Layout.preferredWidth: 1
                                    opacity: root.opened && !root.mixerOpen ? 1 : 0
                                    transform: Translate {
                                        y: root.opened && !root.mixerOpen ? 0 : 14
                                        Behavior on y {
                                            StaggerEffectsAnim { durMs: 360; delayMs: root.opened ? 100 : 0 }
                                        }
                                    }
                                    Behavior on opacity {
                                        StaggerEffectsAnim { durMs: 280; delayMs: root.opened ? 100 : 0 }
                                    }

                                    ColumnLayout {
                                        anchors.fill: parent
                                        anchors.leftMargin: 18
                                        anchors.rightMargin: 14
                                        anchors.topMargin: 16
                                        anchors.bottomMargin: 12
                                        spacing: 0

                                        RowLayout {
                                            Layout.fillWidth: true
                                            spacing: 8

                                            Text {
                                                text: "NOTIFICATIONS"
                                                color: root.cAccent
                                                font.family: root.fMono
                                                font.pixelSize: 11
                                                font.bold: true
                                                font.letterSpacing: 2.0
                                                Layout.alignment: Qt.AlignVCenter
                                            }
                                            Rectangle {
                                                Layout.preferredWidth: 5
                                                Layout.preferredHeight: 5
                                                rotation: 45
                                                color: root.cBronze
                                                opacity: 0.85
                                                Layout.alignment: Qt.AlignVCenter
                                            }
                                            Rectangle {
                                                Layout.preferredWidth: badgeText.implicitWidth + 16
                                                Layout.preferredHeight: 20
                                                radius: 6
                                                color: "#1a1510"
                                                border.width: 1
                                                border.color: "#59473525"
                                                Text {
                                                    id: badgeText
                                                    anchors.centerIn: parent
                                                    text: String(notifModel.count)
                                                    color: root.cText
                                                    font.family: root.fMono
                                                    font.pixelSize: 10
                                                    font.bold: true
                                                }
                                            }
                                            Item { Layout.fillWidth: true }
                                            PillButton {
                                                compact: true
                                                label: "Clear All"
                                                active: notifModel.count > 0
                                                onClicked: root.clearNotifs()
                                            }
                                        }

                                        Rectangle {
                                            Layout.fillWidth: true
                                            Layout.preferredHeight: 1
                                            Layout.topMargin: 12
                                            Layout.bottomMargin: 4
                                            color: "#2e3f3324"
                                        }

                                        ListView {
                                            id: notifList
                                            Layout.fillWidth: true
                                            Layout.fillHeight: true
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
                                                cAccent: root.cAccent
                                                cText: root.cText
                                                cSub: root.cSub
                                                cDanger: root.cRed
                                                fontFamily: root.fMono
                                                onDismissed: root.dismissNotif(notifDelegate.notifId)
                                            }
                                        }

                                        Item {
                                            Layout.fillWidth: true
                                            Layout.fillHeight: true
                                            visible: notifModel.count === 0

                                            Column {
                                                anchors.centerIn: parent
                                                spacing: 10

                                                Rectangle {
                                                    anchors.horizontalCenter: parent.horizontalCenter
                                                    width: 11
                                                    height: 11
                                                    rotation: 45
                                                    color: "transparent"
                                                    border.width: 1
                                                    border.color: "#665f4d3a"
                                                }
                                                Text {
                                                    anchors.horizontalCenter: parent.horizontalCenter
                                                    text: "All quiet"
                                                    color: root.cSub
                                                    font.family: root.fTitle
                                                    font.pixelSize: 16
                                                    font.bold: true
                                                }
                                                Text {
                                                    anchors.horizontalCenter: parent.horizontalCenter
                                                    text: "No notifications"
                                                    color: root.cMuted
                                                    font.family: root.fMono
                                                    font.pixelSize: 10
                                                    font.letterSpacing: 1.0
                                                }
                                            }
                                        }

                                        RowLayout {
                                            Layout.fillWidth: true
                                            Layout.preferredHeight: 24
                                            visible: notifModel.count > 0
                                            spacing: 6

                                            Rectangle {
                                                Layout.preferredWidth: 4
                                                Layout.preferredHeight: 4
                                                rotation: 45
                                                color: root.cMuted
                                                opacity: 0.6
                                            }
                                            Text {
                                                Layout.fillWidth: true
                                                text: "Scroll for older notifications"
                                                color: root.cMuted
                                                font.family: root.fMono
                                                font.pixelSize: 8
                                                font.letterSpacing: 0.6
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
                            anchors.fill: parent
                            visible: opacity > 0.001
                            opacity: root.mixerOpen && root.opened ? 1 : 0
                            x: root.mixerOpen ? 0 : pageHost.width * 0.06
                            scale: root.mixerOpen ? 1.0 : 0.985
                            transformOrigin: Item.Center
                            Behavior on opacity { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
                            Behavior on x { SpatialAnim { duration: 360 } }
                            Behavior on scale { SpatialAnim { duration: 360 } }

                            ColumnLayout {
                                anchors.fill: parent
                                spacing: 14

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 10

                                    RoundIconButton {
                                        size: 34
                                        glyph: "‹"
                                        onClicked: root.closeMixer()
                                    }
                                    ColumnLayout {
                                        Layout.alignment: Qt.AlignVCenter
                                        spacing: 0
                                        Text {
                                            text: "AUDIO MIXER"
                                            color: root.cAccentHi
                                            font.family: root.fTitle
                                            font.pixelSize: 18
                                            font.bold: true
                                            font.letterSpacing: 1.4
                                        }
                                        Text {
                                            text: "System output, microphone and application streams"
                                            color: root.cSub
                                            font.family: root.fMono
                                            font.pixelSize: 10
                                        }
                                    }
                                    Item { Layout.fillWidth: true }
                                    RoundIconButton {
                                        id: mixerRefreshBtn
                                        size: 34
                                        glyph: "󰑐"
                                        onClicked: root.refreshMixer()

                                        Text {
                                            anchors.centerIn: parent
                                            visible: root.mixerLoading
                                            text: "󰑐"
                                            color: root.cAccent
                                            font.family: root.fMono
                                            font.pixelSize: 15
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

                                RowLayout {
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    spacing: 16

                                    // System audio card
                                    GlassCard {
                                        Layout.fillWidth: true
                                        Layout.fillHeight: true
                                        Layout.preferredWidth: 1

                                        ColumnLayout {
                                            anchors.fill: parent
                                            anchors.leftMargin: 18
                                            anchors.rightMargin: 18
                                            anchors.topMargin: 16
                                            anchors.bottomMargin: 16
                                            spacing: 14

                                            Text {
                                                text: "SYSTEM AUDIO"
                                                color: root.cAccent
                                                font.family: root.fMono
                                                font.pixelSize: 10
                                                font.bold: true
                                                font.letterSpacing: 2.0
                                            }
                                            Rectangle {
                                                Layout.fillWidth: true
                                                Layout.preferredHeight: 1
                                                color: "#2e3f3324"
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
                                                onMoved: (v) => root.setMixerOut(v)
                                                onCommitted: (v) => root.commitMixerOut(v)
                                                onMuteToggled: root.toggleMixerOutMute()
                                            }

                                            Rectangle {
                                                Layout.fillWidth: true
                                                Layout.preferredHeight: 1
                                                color: "#243f3324"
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
                                                onMoved: (v) => root.setMixerMic(v)
                                                onCommitted: (v) => root.commitMixerMic(v)
                                                onMuteToggled: root.toggleMixerMicMute()
                                            }

                                            Item { Layout.fillHeight: true }

                                            RowLayout {
                                                Layout.fillWidth: true
                                                spacing: 8

                                                Rectangle {
                                                    Layout.preferredWidth: 5
                                                    Layout.preferredHeight: 5
                                                    rotation: 45
                                                    color: root.cBronze
                                                    Layout.alignment: Qt.AlignTop
                                                    Layout.topMargin: 4
                                                }
                                                Text {
                                                    Layout.fillWidth: true
                                                    text: "Drag the diamond or scroll to adjust · click the icon to mute"
                                                    color: root.cMuted
                                                    font.family: root.fMono
                                                    font.pixelSize: 9
                                                    wrapMode: Text.WordWrap
                                                }
                                            }
                                        }
                                    }

                                    // Application streams card
                                    GlassCard {
                                        Layout.fillWidth: true
                                        Layout.fillHeight: true
                                        Layout.preferredWidth: 1

                                        ColumnLayout {
                                            anchors.fill: parent
                                            anchors.leftMargin: 18
                                            anchors.rightMargin: 14
                                            anchors.topMargin: 16
                                            anchors.bottomMargin: 14
                                            spacing: 10

                                            RowLayout {
                                                Layout.fillWidth: true
                                                spacing: 8

                                                Text {
                                                    text: "APPLICATION STREAMS"
                                                    color: root.cAccent
                                                    font.family: root.fMono
                                                    font.pixelSize: 10
                                                    font.bold: true
                                                    font.letterSpacing: 2.0
                                                }
                                                Rectangle {
                                                    Layout.preferredWidth: 5
                                                    Layout.preferredHeight: 5
                                                    rotation: 45
                                                    color: root.cBronze
                                                    opacity: 0.85
                                                }
                                                Text {
                                                    text: String(mixerApps.count)
                                                    color: root.cMuted
                                                    font.family: root.fMono
                                                    font.pixelSize: 10
                                                    font.bold: true
                                                }
                                            }

                                            Rectangle {
                                                Layout.fillWidth: true
                                                Layout.preferredHeight: 1
                                                color: "#2e3f3324"
                                            }

                                            ListView {
                                                id: mixerList
                                                Layout.fillWidth: true
                                                Layout.fillHeight: true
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
                                                    height: appCol.implicitHeight + 16
                                                    radius: 8
                                                    color: appHover.hovered ? "#12f5bf56" : "transparent"
                                                    Behavior on color { ColorAnimation { duration: 140 } }

                                                    HoverHandler { id: appHover }

                                                    ColumnLayout {
                                                        id: appCol
                                                        anchors.left: parent.left
                                                        anchors.right: parent.right
                                                        anchors.top: parent.top
                                                        anchors.leftMargin: 6
                                                        anchors.rightMargin: 6
                                                        anchors.topMargin: 8
                                                        spacing: 2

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
                                                            cText: root.cText
                                                            cSub: root.cSub
                                                            fontFamily: root.fMono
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
                                                        anchors.leftMargin: 6
                                                        anchors.rightMargin: 6
                                                        height: 1
                                                        color: "#243f3324"
                                                    }
                                                }
                                            }

                                            Item {
                                                Layout.fillWidth: true
                                                Layout.fillHeight: true
                                                visible: mixerApps.count === 0

                                                Column {
                                                    anchors.centerIn: parent
                                                    spacing: 8

                                                    Text {
                                                        anchors.horizontalCenter: parent.horizontalCenter
                                                        text: root.mixerLoading ? "󰑐" : "󰝚"
                                                        color: root.cMuted
                                                        font.family: root.fMono
                                                        font.pixelSize: 24
                                                    }
                                                    Text {
                                                        anchors.horizontalCenter: parent.horizontalCenter
                                                        text: root.mixerLoading ? "Loading audio streams..." : "No active application streams"
                                                        color: root.cSub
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

                // ---- Modal confirmation overlay ----
                Rectangle {
                    id: modalLayer
                    anchors.fill: parent
                    radius: panel.radius
                    color: "#c8120e0a"
                    opacity: root.modalOpen ? 1 : 0
                    visible: opacity > 0.001
                    Behavior on opacity { EffectsAnim { duration: 200 } }

                    MouseArea {
                        anchors.fill: parent
                        acceptedButtons: Qt.AllButtons
                    }

                    Rectangle {
                        id: modalCard
                        width: Math.min(360, modalLayer.width - 48)
                        height: modalCol.implicitHeight + 40
                        anchors.centerIn: parent
                        radius: 16
                        color: "#fb1c1611"
                        border.width: 1
                        border.color: root.modalKind === "shutdown" ? "#99d46a5f" : "#b3f5bf56"
                        scale: root.modalOpen ? 1.0 : 0.9
                        opacity: root.modalOpen ? 1.0 : 0.0
                        Behavior on scale { SpatialAnim { duration: 320 } }
                        Behavior on opacity { EffectsAnim { duration: 180 } }

                        Rectangle {
                            anchors.left: parent.left
                            anchors.top: parent.top
                            anchors.leftMargin: 10
                            anchors.topMargin: 10
                            width: 14
                            height: 1
                            color: "#b3e2c078"
                            opacity: 0.7
                        }
                        Rectangle {
                            anchors.left: parent.left
                            anchors.top: parent.top
                            anchors.leftMargin: 10
                            anchors.topMargin: 10
                            width: 1
                            height: 14
                            color: "#b3e2c078"
                            opacity: 0.7
                        }
                        Rectangle {
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom
                            anchors.rightMargin: 10
                            anchors.bottomMargin: 10
                            width: 14
                            height: 1
                            color: "#b3e2c078"
                            opacity: 0.7
                        }
                        Rectangle {
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom
                            anchors.rightMargin: 10
                            anchors.bottomMargin: 10
                            width: 1
                            height: 14
                            color: "#b3e2c078"
                            opacity: 0.7
                        }

                        ColumnLayout {
                            id: modalCol
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.top: parent.top
                            anchors.leftMargin: 20
                            anchors.rightMargin: 20
                            anchors.topMargin: 20
                            spacing: 12

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 12

                                Text {
                                    text: root.modalIcon
                                    color: root.modalKind === "shutdown" ? root.cRed : root.cAccentHi
                                    font.family: root.fMono
                                    font.pixelSize: 26
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: root.modalTitle
                                    wrapMode: Text.WordWrap
                                    color: root.modalKind === "shutdown" ? root.cRed : root.cAccentHi
                                    font.family: root.fTitle
                                    font.pixelSize: 17
                                    font.bold: true
                                    font.letterSpacing: 0.6
                                }
                            }

                            Rectangle {
                                Layout.fillWidth: true
                                Layout.preferredHeight: 1
                                color: "#2e3f3324"
                            }

                            Text {
                                Layout.fillWidth: true
                                text: root.modalMsg
                                wrapMode: Text.WordWrap
                                color: root.cSub
                                font.family: root.fMono
                                font.pixelSize: 12
                                lineHeight: 1.25
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8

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
