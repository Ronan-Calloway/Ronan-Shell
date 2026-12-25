// Ronan Shell Bar Popups (Quickshell / QtQuick)
// Compact vertical Volume (0-200%) & full-featured Wi-Fi (scan, connect, disconnect, forget, QR) popups with smooth animations.

import QtQuick
import QtQuick.Layouts
import QtQuick.Controls
import Quickshell
import Quickshell.Io
import Quickshell.Wayland

ShellRoot {
    id: root

    readonly property string palettePath: Quickshell.env("HOME") + "/.cache/ronan-shell/wallswitch-palette.json"
    readonly property string helperPath: Quickshell.env("HOME") + "/.config/ronan-shell/quickshell/bar-popups/bar_helper.py"
    readonly property string cmdPath: (Quickshell.env("XDG_RUNTIME_DIR") || "/tmp") + "/ronan-shell/qs-bar-popup.cmd"

    FileView {
        id: paletteFile
        path: root.palettePath
        watchChanges: true
        blockLoading: true
        printErrors: false
        onFileChanged: reload()
    }

    FileView {
        id: cmdFile
        path: root.cmdPath
        watchChanges: true
        blockLoading: true
        printErrors: false
        onFileChanged: {
            reload()
            root.handleCommand(text().trim())
        }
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

    function withAlpha(c, alpha) {
        return Qt.rgba(c.r, c.g, c.b, alpha)
    }

    readonly property color cBgDeep: palColor("surface", "#141210")
    readonly property color cBgCard: palColor("surface_container", "#1d1a16")
    readonly property color cBgSoft: palColor("surface_container_high", "#2a251e")
    readonly property color cText: palColor("on_surface", "#f5f1e6")
    readonly property color cSub: palColor("on_surface_variant", "#c4bba8")
    readonly property color cAccent: palColor("primary", "#f5bf56")
    readonly property color cOnAccent: palColor("on_primary", "#141210")
    readonly property color cOutline: palColor("outline", "#524738")
    readonly property color cGreen: "#8db580"
    readonly property color cRed: "#e07a6f"

    readonly property string fSans: "Departure Mono"
    readonly property string fMono: "Departure Mono"

    // ---- Popup visibility & animation states ----
    property string mode: ""    // "" | "volume" | "wifi"
    property real volAnim: 0.0
    property bool volClosing: false
    property real wifiAnim: 0.0
    property bool wifiClosing: false

    property int volPct: 100
    property bool volMuted: false

    property bool wifiEnabled: true
    property string wifiActive: ""
    property var wifiList: []
    property bool wifiScanning: false
    property string wifiError: ""
    property string wifiView: "wireless" // "wireless" | "qr" | "password" | "limiter"
    property string wifiIface: ""
    property string wifiIp: ""
    property string wifiGateway: ""
    property bool wifiIsHotspot: false
    property var pwTargetNet: null
    property bool showPwChars: false
    property string connectingSsid: ""
    property string qrSsid: ""
    property string qrSvg: ""
    property string qrPass: ""
    property bool qrCopied: false

    property real netRxKbps: 0.0
    property real netTxKbps: 0.0
    property bool lanScanning: false
    property var lanDevices: []
    property string lanSubnet: ""
    property bool limiterBusy: false
    property string limiterError: ""
    property real localDownMbps: 0.0
    property real localUpMbps: 0.0
    property bool localLimitActive: false
    property string expandedClientIp: ""

    Behavior on volAnim {
        NumberAnimation {
            duration: root.volClosing ? 140 : 190
            easing.type: root.volClosing ? Easing.InCubic : Easing.OutCubic
        }
    }
    onVolAnimChanged: {
        if (volClosing && volAnim <= 0.01) volClosing = false
    }

    Behavior on wifiAnim {
        NumberAnimation {
            duration: root.wifiClosing ? 140 : 200
            easing.type: root.wifiClosing ? Easing.InCubic : Easing.OutCubic
        }
    }
    onWifiAnimChanged: {
        if (wifiClosing && wifiAnim <= 0.01) wifiClosing = false
    }

    function closeMode(which) {
        if (which === "volume" || (which === "all" && mode === "volume")) {
            volClosing = true
            volAnim = 0.0
        }
        if (which === "wifi" || (which === "all" && mode === "wifi")) {
            wifiClosing = true
            wifiAnim = 0.0
        }
        if (which === "all" || which === mode) {
            mode = ""
            qrSvg = ""
            qrSsid = ""
            pwTargetNet = null
            showPwChars = false
            connectingSsid = ""
            limiterError = ""
            expandedClientIp = ""
        }
    }

    function handleCommand(raw) {
        if (!raw) return
        const parts = raw.split("|")
        const target = parts[0] || ""
        if (target === "close" || target === root.mode) {
            closeMode("all")
            return
        }
        if (root.mode === "volume" && target !== "volume") {
            volClosing = true
            volAnim = 0.0
        } else if (root.mode === "wifi" && target !== "wifi") {
            wifiClosing = true
            wifiAnim = 0.0
        }

        root.mode = target
        root.qrSvg = ""
        root.wifiError = ""
        root.limiterError = ""
        if (target === "volume") {
            volClosing = false
            volAnim = 1.0
            runVol(["volume-state"])
        } else if (target === "wifi") {
            wifiClosing = false
            wifiAnim = 1.0
            root.wifiView = "wireless"
            root.pwTargetNet = null
            runWifi(["wifi-state"])
            runLimiter(["limiter-state"])
        }
    }

    function runVol(args) {
        volProc.command = ["python3", root.helperPath].concat(args)
        volProc.running = false
        volProc.running = true
    }

    function runWifi(args) {
        wifiProc.command = ["python3", root.helperPath].concat(args)
        wifiProc.running = false
        wifiProc.running = true
    }

    function showQr(ssid) {
        root.qrSsid = ssid
        root.qrSvg = ""
        root.qrPass = ""
        root.qrCopied = false
        root.wifiView = "qr"
        qrProc.command = ["python3", root.helperPath, "wifi-qr", ssid]
        qrProc.running = false
        qrProc.running = true
    }

    function runLanScan() {
        root.lanScanning = true
        root.limiterError = ""
        lanProc.command = ["python3", root.helperPath, "lan-scan"]
        lanProc.running = false
        lanProc.running = true
    }

    function runLimiter(args) {
        root.limiterBusy = true
        root.limiterError = ""
        limiterProc.command = ["python3", root.helperPath].concat(args)
        limiterProc.running = false
        limiterProc.running = true
    }

    function runNetSpeed() {
        if (speedProc.running) return
        speedProc.command = ["python3", root.helperPath, "net-speed"]
        speedProc.running = true
    }

    function openWifiView(viewName) {
        root.wifiView = viewName
        root.wifiError = ""
        if (viewName === "limiter") {
            root.runNetSpeed()
            root.runLanScan()
        }
    }

    function copyQrPassword() {
        if (!root.qrPass) return
        Quickshell.execDetached(["sh", "-c", "printf '%s' \"$1\" | wl-copy", "sh", root.qrPass])
        root.qrCopied = true
        copyResetTimer.restart()
    }

    function formatSpeed(kbps) {
        if (kbps >= 1000.0) return (kbps / 1000.0).toFixed(1) + "M"
        if (kbps >= 1.0) return Math.round(kbps) + "K"
        return "0K"
    }

    Timer {
        id: copyResetTimer
        interval: 1500
        onTriggered: root.qrCopied = false
    }

    Timer {
        id: speedTimer
        interval: 2000
        repeat: true
        triggeredOnStart: true
        running: (root.mode === "wifi" && !root.wifiClosing) && root.wifiEnabled && root.wifiIface.length > 0 && (root.wifiView === "wireless" || root.wifiView === "limiter")
        onTriggered: root.runNetSpeed()
    }

    readonly property var activeNetworkObj: {
        for (let i = 0; i < wifiList.length; i++) {
            if (wifiList[i].in_use) return wifiList[i]
        }
        return null
    }

    readonly property var otherNetworks: {
        return wifiList.filter(n => !n.in_use)
    }

    Process {
        id: volProc
        property string buf: ""
        onStarted: buf = ""
        stdout: SplitParser {
            splitMarker: ""
            onRead: data => { volProc.buf += data }
        }
        onExited: {
            try {
                const obj = JSON.parse(buf)
                if (typeof obj.vol === "number") root.volPct = obj.vol
                if (typeof obj.muted === "boolean") root.volMuted = obj.muted
            } catch (e) {}
        }
    }

    Process {
        id: wifiProc
        property string buf: ""
        onStarted: buf = ""
        stdout: SplitParser {
            splitMarker: ""
            onRead: data => { wifiProc.buf += data }
        }
        onExited: {
            root.wifiScanning = false
            const prevConnecting = root.connectingSsid
            root.connectingSsid = ""
            try {
                const obj = JSON.parse(buf)
                root.wifiEnabled = !!obj.enabled
                root.wifiActive = obj.active_ssid || ""
                root.wifiIface = obj.iface || ""
                root.wifiIp = obj.ip || ""
                root.wifiGateway = obj.gateway || ""
                root.wifiIsHotspot = !!obj.is_hotspot
                root.wifiList = Array.isArray(obj.networks) ? obj.networks : []
                root.wifiError = obj.error || ""
                if (root.wifiView === "password" && root.wifiError.length === 0 && root.pwTargetNet && root.wifiActive === root.pwTargetNet.ssid) {
                    root.wifiView = "wireless"
                    root.pwTargetNet = null
                } else if (prevConnecting && root.wifiError.length === 0 && root.wifiView === "qr" && root.qrSsid !== root.wifiActive) {
                    root.wifiView = "wireless"
                }
            } catch (e) {}
        }
    }

    Process {
        id: lanProc
        property string buf: ""
        onStarted: buf = ""
        stdout: SplitParser {
            splitMarker: ""
            onRead: data => { lanProc.buf += data }
        }
        onExited: {
            root.lanScanning = false
            try {
                const obj = JSON.parse(buf)
                if (typeof obj.iface === "string") root.wifiIface = obj.iface
                if (typeof obj.self_ip === "string") root.wifiIp = obj.self_ip
                if (typeof obj.gateway === "string") root.wifiGateway = obj.gateway
                root.wifiIsHotspot = !!obj.is_hotspot
                root.lanSubnet = obj.subnet || ""
                root.lanDevices = Array.isArray(obj.devices) ? obj.devices : []
                if (obj.local_limit) {
                    root.localDownMbps = Number(obj.local_limit.down_mbps || 0)
                    root.localUpMbps = Number(obj.local_limit.up_mbps || 0)
                    root.localLimitActive = !!obj.local_limit.active
                }
                if (!obj.ok && obj.error) {
                    root.limiterError = obj.error
                }
            } catch (e) {}
        }
    }

    Process {
        id: limiterProc
        property string buf: ""
        onStarted: buf = ""
        stdout: SplitParser {
            splitMarker: ""
            onRead: data => { limiterProc.buf += data }
        }
        onExited: {
            root.limiterBusy = false
            try {
                const obj = JSON.parse(buf)
                if (typeof obj.iface === "string") root.wifiIface = obj.iface
                if (typeof obj.ip === "string") root.wifiIp = obj.ip
                if (typeof obj.gateway === "string") root.wifiGateway = obj.gateway
                root.wifiIsHotspot = !!obj.is_hotspot
                if (obj.local_limit) {
                    root.localDownMbps = Number(obj.local_limit.down_mbps || 0)
                    root.localUpMbps = Number(obj.local_limit.up_mbps || 0)
                    root.localLimitActive = !!obj.local_limit.active
                }
                if (obj.ok === false && obj.error) {
                    root.limiterError = obj.error
                } else if (obj.ok === true) {
                    root.limiterError = ""
                    root.runLanScan()
                }
            } catch (e) {}
        }
    }

    Process {
        id: speedProc
        property string buf: ""
        onStarted: buf = ""
        stdout: SplitParser {
            splitMarker: ""
            onRead: data => { speedProc.buf += data }
        }
        onExited: {
            try {
                const obj = JSON.parse(buf)
                if (typeof obj.rx_kbps === "number") root.netRxKbps = obj.rx_kbps
                if (typeof obj.tx_kbps === "number") root.netTxKbps = obj.tx_kbps
            } catch (e) {}
        }
    }

    Process {
        id: qrProc
        property string buf: ""
        onStarted: buf = ""
        stdout: SplitParser {
            splitMarker: ""
            onRead: data => { qrProc.buf += data }
        }
        onExited: {
            try {
                const obj = JSON.parse(buf)
                if (obj.ok) {
                    root.qrSsid = obj.ssid || ""
                    root.qrSvg = obj.svg || ""
                    root.qrPass = obj.password || ""
                } else {
                    root.wifiError = obj.error || "QR gagal dibuat"
                }
            } catch (e) {}
        }
    }

    // ==================== VERTICAL VOLUME POPUP (MAX 200%) ====================
    PanelWindow {
        id: volWin
        visible: root.mode === "volume" || root.volClosing
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.namespace: "ronan-qs-volume-popup"
        exclusionMode: ExclusionMode.Ignore
        WlrLayershell.keyboardFocus: root.mode === "volume" ? WlrKeyboardFocus.OnDemand : WlrKeyboardFocus.None
        color: "transparent"

        anchors {
            top: true
            bottom: true
            left: true
            right: true
        }

        MouseArea {
            anchors.fill: parent
            acceptedButtons: Qt.AllButtons
            onClicked: root.closeMode("volume")
        }

        Rectangle {
            width: 96
            height: 288
            anchors {
                top: parent.top
                right: parent.right
                topMargin: 34
                rightMargin: 176
            }
            radius: 18
            color: root.withAlpha(root.cBgDeep, 0.90)
            border.width: 1
            border.color: root.withAlpha(root.cAccent, 0.28)
            opacity: root.volAnim
            scale: 0.93 + 0.07 * root.volAnim
            transformOrigin: Item.Top
            transform: Translate { y: (1.0 - root.volAnim) * -14 }

            MouseArea {
                anchors.fill: parent
                acceptedButtons: Qt.AllButtons
            }

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 12
                spacing: 8

                Text {
                    Layout.alignment: Qt.AlignHCenter
                    text: root.volMuted ? "MUTED" : (root.volPct + "%")
                    color: root.volMuted ? root.cRed : (root.volPct > 100 ? root.cRed : root.cAccent)
                    font.family: root.fMono
                    font.pixelSize: 12
                    font.weight: Font.Bold
                }

                // Vertical 0..200% slider track
                Item {
                    Layout.alignment: Qt.AlignHCenter
                    Layout.fillHeight: true
                    width: 34

                    Rectangle {
                        id: vTrack
                        anchors.horizontalCenter: parent.horizontalCenter
                        anchors.top: parent.top
                        anchors.bottom: parent.bottom
                        width: 12
                        radius: 6
                        color: root.withAlpha(root.cText, 0.12)

                        // 100% mark line
                        Rectangle {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            y: parent.height * 0.5 - 1
                            height: 2
                            color: root.withAlpha(root.cText, 0.35)
                        }

                        // Active fill
                        Rectangle {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom
                            radius: 6
                            height: Math.max(8, parent.height * (Math.min(200, Math.max(0, root.volPct)) / 200.0))
                            color: root.volMuted ? root.cSub : (root.volPct > 100 ? root.cRed : root.cAccent)
                            Behavior on height { NumberAnimation { duration: 60 } }
                        }
                    }

                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        function applyY(my) {
                            const frac = 1.0 - Math.max(0, Math.min(1, my / height))
                            const pct = Math.round(frac * 200)
                            root.volPct = pct
                            root.runVol(["volume-set", String(pct)])
                        }
                        onPressed: mouse => applyY(mouse.y)
                        onPositionChanged: mouse => { if (pressed) applyY(mouse.y) }
                    }
                }

                // Quick 200% / 100% presets + Mute button
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 4
                    Rectangle {
                        Layout.fillWidth: true
                        implicitHeight: 22
                        radius: 7
                        color: root.cBgSoft
                        Text { anchors.centerIn: parent; text: "100"; color: root.cSub; font.family: root.fMono; font.pixelSize: 9 }
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.runVol(["volume-set", "100"]) }
                    }
                    Rectangle {
                        Layout.fillWidth: true
                        implicitHeight: 22
                        radius: 7
                        color: root.cBgSoft
                        Text { anchors.centerIn: parent; text: "200"; color: root.cAccent; font.family: root.fMono; font.pixelSize: 9 }
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.runVol(["volume-set", "200"]) }
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: 28
                    radius: 9
                    color: root.volMuted ? root.withAlpha(root.cRed, 0.24) : root.cBgSoft
                    Text {
                        anchors.centerIn: parent
                        text: root.volMuted ? "󰝟" : "󰕾"
                        color: root.volMuted ? root.cRed : root.cText
                        font.family: root.fMono
                        font.pixelSize: 15
                    }
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.runVol(["volume-mute"])
                    }
                }
            }
        }
    }

    // ==================== WI-FI POPOUT (CAELESTIA STYLE + DEVICES & LIMITER) ====================
    PanelWindow {
        id: wifiWin
        visible: root.mode === "wifi" || root.wifiClosing
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.namespace: "ronan-qs-wifi-popup"
        exclusionMode: ExclusionMode.Ignore
        WlrLayershell.keyboardFocus: root.mode === "wifi" ? WlrKeyboardFocus.OnDemand : WlrKeyboardFocus.None
        color: "transparent"

        anchors {
            top: true
            bottom: true
            left: true
            right: true
        }

        MouseArea {
            anchors.fill: parent
            acceptedButtons: Qt.AllButtons
            onClicked: root.closeMode("wifi")
        }

        Rectangle {
            id: wifiCard
            width: root.wifiView === "limiter" ? 416 : 368
            height: Math.min(580, Math.max(196, wifiMainCol.implicitHeight + 28))
            anchors {
                top: parent.top
                right: parent.right
                topMargin: 34
                rightMargin: 48
            }
            radius: 22
            color: root.withAlpha(root.cBgDeep, 0.92)
            border.width: 1
            border.color: root.withAlpha(root.cAccent, 0.28)
            opacity: root.wifiAnim
            scale: 0.94 + 0.06 * root.wifiAnim
            transformOrigin: Item.TopRight
            transform: Translate { y: (1.0 - root.wifiAnim) * -14 }

            Behavior on width {
                NumberAnimation { duration: 200; easing.type: Easing.OutCubic }
            }
            Behavior on height {
                NumberAnimation { duration: 200; easing.type: Easing.OutCubic }
            }

            MouseArea {
                anchors.fill: parent
                acceptedButtons: Qt.AllButtons
            }

            FocusScope {
                id: wifiFocus
                anchors.fill: parent
                focus: root.mode === "wifi"

                Keys.onEscapePressed: {
                    if (root.wifiView === "qr" || root.wifiView === "password") {
                        root.openWifiView("wireless")
                    } else {
                        root.closeMode("wifi")
                    }
                }

                ColumnLayout {
                    id: wifiMainCol
                    anchors {
                        top: parent.top
                        left: parent.left
                        right: parent.right
                        margins: 14
                    }
                    spacing: 10

                    // ---- Top Navigation Bar ----
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8

                        // Back button for QR / Password sub-views
                        Rectangle {
                            visible: root.wifiView === "qr" || root.wifiView === "password"
                            implicitWidth: 28
                            implicitHeight: 28
                            radius: 14
                            color: backHover.containsMouse ? root.withAlpha(root.cAccent, 0.20) : root.cBgSoft
                            border.width: 1
                            border.color: root.withAlpha(root.cOutline, 0.45)
                            Text {
                                anchors.centerIn: parent
                                text: "←"
                                color: root.cText
                                font.family: root.fMono
                                font.pixelSize: 13
                                font.weight: Font.Bold
                            }
                            MouseArea {
                                id: backHover
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    root.pwTargetNet = null
                                    root.openWifiView("wireless")
                                }
                            }
                        }

                        // Sub-view title when inside QR / Password
                        Text {
                            visible: root.wifiView === "qr" || root.wifiView === "password"
                            Layout.fillWidth: true
                            text: root.wifiView === "qr" ? "QR & Network Info" : "Connect to Wi-Fi"
                            color: root.cText
                            font.family: root.fSans
                            font.pixelSize: 13
                            font.weight: Font.Bold
                            elide: Text.ElideRight
                        }

                        // Caelestia-style Segmented Pill Tabs when in main views
                        Rectangle {
                            visible: root.wifiView === "wireless" || root.wifiView === "limiter"
                            Layout.fillWidth: true
                            implicitHeight: 32
                            radius: 16
                            color: root.cBgCard
                            border.width: 1
                            border.color: root.withAlpha(root.cOutline, 0.38)

                            RowLayout {
                                anchors.fill: parent
                                anchors.margins: 3
                                spacing: 4

                                Rectangle {
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    radius: 13
                                    color: root.wifiView === "wireless" ? root.withAlpha(root.cAccent, 0.22) : "transparent"
                                    border.width: root.wifiView === "wireless" ? 1 : 0
                                    border.color: root.withAlpha(root.cAccent, 0.45)
                                    RowLayout {
                                        anchors.centerIn: parent
                                        spacing: 5
                                        Text {
                                            text: "󰤨"
                                            color: root.wifiView === "wireless" ? root.cAccent : root.cSub
                                            font.family: root.fMono
                                            font.pixelSize: 13
                                        }
                                        Text {
                                            text: "Wi-Fi"
                                            color: root.wifiView === "wireless" ? root.cAccent : root.cSub
                                            font.family: root.fSans
                                            font.pixelSize: 11
                                            font.weight: root.wifiView === "wireless" ? Font.Bold : Font.Medium
                                        }
                                    }
                                    MouseArea {
                                        anchors.fill: parent
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: root.openWifiView("wireless")
                                    }
                                }

                                Rectangle {
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    radius: 13
                                    color: root.wifiView === "limiter" ? root.withAlpha(root.cAccent, 0.22) : "transparent"
                                    border.width: root.wifiView === "limiter" ? 1 : 0
                                    border.color: root.withAlpha(root.cAccent, 0.45)
                                    RowLayout {
                                        anchors.centerIn: parent
                                        spacing: 5
                                        Text {
                                            text: "󰓅"
                                            color: root.wifiView === "limiter" ? root.cAccent : root.cSub
                                            font.family: root.fMono
                                            font.pixelSize: 13
                                        }
                                        Text {
                                            text: root.localLimitActive ? "Limiter • ON" : "Devices & Limit"
                                            color: root.wifiView === "limiter" ? root.cAccent : root.cSub
                                            font.family: root.fSans
                                            font.pixelSize: 11
                                            font.weight: root.wifiView === "limiter" ? Font.Bold : Font.Medium
                                        }
                                    }
                                    MouseArea {
                                        anchors.fill: parent
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: root.openWifiView("limiter")
                                    }
                                }
                            }
                        }

                        // Close button
                        Rectangle {
                            implicitWidth: 28
                            implicitHeight: 28
                            radius: 14
                            color: closeWifiHover.containsMouse ? root.withAlpha(root.cRed, 0.20) : root.cBgSoft
                            border.width: 1
                            border.color: root.withAlpha(root.cOutline, 0.40)
                            Text {
                                anchors.centerIn: parent
                                text: "✕"
                                color: closeWifiHover.containsMouse ? root.cRed : root.cSub
                                font.family: root.fSans
                                font.pixelSize: 11
                            }
                            MouseArea {
                                id: closeWifiHover
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: root.closeMode("wifi")
                            }
                        }
                    }

                    // ==================== VIEW 1: WIRELESS (CAELESTIA NETWORK POPOUT) ====================
                    ColumnLayout {
                        visible: root.wifiView === "wireless"
                        Layout.fillWidth: true
                        spacing: 8

                        // Section title + Live speed + Caelestia Animated Switch
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8

                            Text {
                                text: "Wireless"
                                color: root.cText
                                font.family: root.fSans
                                font.pixelSize: 15
                                font.weight: Font.DemiBold
                                Layout.fillWidth: true
                            }

                            Rectangle {
                                visible: root.wifiEnabled && root.wifiActive.length > 0
                                implicitHeight: 22
                                implicitWidth: speedPillText.implicitWidth + 14
                                radius: 11
                                color: root.cBgCard
                                border.width: 1
                                border.color: root.withAlpha(root.cOutline, 0.35)
                                Text {
                                    id: speedPillText
                                    anchors.centerIn: parent
                                    text: "↓" + root.formatSpeed(root.netRxKbps) + " ↑" + root.formatSpeed(root.netTxKbps)
                                    color: root.cSub
                                    font.family: root.fMono
                                    font.pixelSize: 9
                                }
                            }

                            // Caelestia-style StyledSwitch toggle
                            Rectangle {
                                implicitWidth: 46
                                implicitHeight: 24
                                radius: 12
                                color: root.wifiEnabled ? root.cAccent : root.cBgSoft
                                border.width: 1
                                border.color: root.wifiEnabled ? root.cAccent : root.withAlpha(root.cOutline, 0.6)
                                Behavior on color { ColorAnimation { duration: 150 } }

                                Rectangle {
                                    width: 18
                                    height: 18
                                    radius: 9
                                    y: 2
                                    x: root.wifiEnabled ? 24 : 3
                                    color: root.wifiEnabled ? root.cOnAccent : root.cSub
                                    Behavior on x { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: root.runWifi(["wifi-toggle"])
                                }
                            }
                        }

                        // Available networks subtitle
                        Text {
                            Layout.fillWidth: true
                            text: root.wifiEnabled
                                ? (root.wifiList.length + (root.wifiList.length === 1 ? " network available" : " networks available"))
                                : "Wi-Fi is disabled"
                            color: root.cSub
                            font.family: root.fMono
                            font.pixelSize: 10
                        }

                        // Error banner
                        Text {
                            Layout.fillWidth: true
                            visible: root.wifiError.length > 0
                            text: root.wifiError
                            color: root.cRed
                            font.family: root.fSans
                            font.pixelSize: 10
                            wrapMode: Text.WordWrap
                        }

                        // Clean Caelestia-style scrollable network list (Active + Available together, generous space!)
                        ListView {
                            id: wifiListView
                            visible: root.wifiEnabled
                            Layout.fillWidth: true
                            Layout.preferredHeight: root.wifiEnabled ? Math.min(350, Math.max(54, contentHeight)) : 0
                            clip: true
                            spacing: 4
                            model: root.wifiEnabled ? root.wifiList : []

                            delegate: Rectangle {
                                required property var modelData
                                readonly property bool isActive: !!modelData.in_use
                                readonly property bool isBusy: root.connectingSsid === modelData.ssid
                                width: ListView.view.width
                                height: 48
                                radius: 14
                                color: isActive
                                    ? root.withAlpha(root.cAccent, 0.12)
                                    : (netRowHover.containsMouse ? root.withAlpha(root.cText, 0.05) : root.cBgCard)
                                border.width: 1
                                border.color: isActive ? root.withAlpha(root.cAccent, 0.36) : root.withAlpha(root.cOutline, 0.24)

                                MouseArea {
                                    id: netRowHover
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    acceptedButtons: Qt.NoButton
                                }

                                RowLayout {
                                    anchors.fill: parent
                                    anchors.leftMargin: 10
                                    anchors.rightMargin: 8
                                    spacing: 8

                                    // Signal strength icon
                                    Text {
                                        text: modelData.signal >= 70 ? "󰤨" : (modelData.signal >= 40 ? "󰤥" : "󰤟")
                                        color: isActive ? root.cAccent : root.cSub
                                        font.family: root.fMono
                                        font.pixelSize: 16
                                    }

                                    // Lock icon
                                    Text {
                                        visible: (modelData.security || "").length > 0
                                        text: "󰌾"
                                        color: isActive ? root.cAccent : root.cSub
                                        font.family: root.fMono
                                        font.pixelSize: 11
                                    }

                                    // SSID + Metadata
                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 1
                                        Text {
                                            Layout.fillWidth: true
                                            text: modelData.ssid
                                            color: isActive ? root.cAccent : root.cText
                                            font.family: root.fSans
                                            font.pixelSize: 12
                                            font.weight: isActive ? Font.Bold : Font.Medium
                                            elide: Text.ElideRight
                                        }
                                        Text {
                                            Layout.fillWidth: true
                                            text: isActive
                                                ? ("Connected · " + modelData.signal + "% · " + (modelData.security || "Open"))
                                                : ((modelData.saved ? "Saved" : (modelData.security || "Open")) + " · " + modelData.signal + "%")
                                            color: isActive ? root.cGreen : (modelData.saved ? root.cAccent : root.cSub)
                                            font.family: root.fMono
                                            font.pixelSize: 9
                                            elide: Text.ElideRight
                                        }
                                    }

                                    // QR sub-view button (shown on active or saved network -> opens full QR sub-view without shrinking list)
                                    Rectangle {
                                        visible: isActive || !!modelData.saved
                                        implicitWidth: 28
                                        implicitHeight: 28
                                        radius: 14
                                        color: qrBtnHover.containsMouse ? root.withAlpha(root.cAccent, 0.25) : root.cBgSoft
                                        border.width: 1
                                        border.color: root.withAlpha(root.cAccent, isActive ? 0.45 : 0.25)
                                        Text {
                                            anchors.centerIn: parent
                                            text: "󰐲"
                                            color: root.cAccent
                                            font.family: root.fMono
                                            font.pixelSize: 13
                                        }
                                        MouseArea {
                                            id: qrBtnHover
                                            anchors.fill: parent
                                            hoverEnabled: true
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: root.showQr(modelData.ssid)
                                        }
                                    }

                                    // Quick Forget circle (saved non-active networks)
                                    Rectangle {
                                        visible: !isActive && !!modelData.saved
                                        implicitWidth: 28
                                        implicitHeight: 28
                                        radius: 14
                                        color: forgetBtnHover.containsMouse ? root.withAlpha(root.cRed, 0.22) : root.cBgSoft
                                        border.width: 1
                                        border.color: root.withAlpha(root.cOutline, 0.30)
                                        Text {
                                            anchors.centerIn: parent
                                            text: "󰆴"
                                            color: forgetBtnHover.containsMouse ? root.cRed : root.cSub
                                            font.family: root.fMono
                                            font.pixelSize: 12
                                        }
                                        MouseArea {
                                            id: forgetBtnHover
                                            anchors.fill: parent
                                            hoverEnabled: true
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: root.runWifi(["wifi-forget", modelData.ssid])
                                        }
                                    }

                                    // Caelestia circular Connect / Disconnect button
                                    Rectangle {
                                        implicitWidth: 30
                                        implicitHeight: 30
                                        radius: 15
                                        color: isActive
                                            ? root.cAccent
                                            : (connBtnHover.containsMouse ? root.withAlpha(root.cAccent, 0.22) : root.cBgSoft)
                                        border.width: isActive ? 0 : 1
                                        border.color: root.withAlpha(root.cAccent, 0.35)
                                        Text {
                                            anchors.centerIn: parent
                                            text: isBusy ? "…" : (isActive ? "󰌺" : "󰌹")
                                            color: isActive ? root.cOnAccent : root.cText
                                            font.family: root.fMono
                                            font.pixelSize: 14
                                            font.weight: Font.Bold
                                        }
                                        MouseArea {
                                            id: connBtnHover
                                            anchors.fill: parent
                                            hoverEnabled: true
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: {
                                                if (isBusy) return
                                                if (isActive) {
                                                    root.runWifi(["wifi-disconnect", modelData.ssid])
                                                } else if (modelData.saved || (modelData.security || "").length === 0) {
                                                    root.connectingSsid = modelData.ssid
                                                    root.runWifi(["wifi-connect", modelData.ssid, ""])
                                                } else {
                                                    root.pwTargetNet = modelData
                                                    root.showPwChars = false
                                                    pwDialogField.text = ""
                                                    root.openWifiView("password")
                                                    pwFocusTimer.restart()
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }

                        // Caelestia-style Full-Width Rounded Rescan Networks CTA Button
                        Rectangle {
                            visible: root.wifiEnabled
                            Layout.fillWidth: true
                            implicitHeight: 38
                            radius: 19
                            color: rescanBtnHover.containsMouse
                                ? root.withAlpha(root.cAccent, 0.30)
                                : root.withAlpha(root.cAccent, 0.18)
                            border.width: 1
                            border.color: root.withAlpha(root.cAccent, 0.42)

                            RowLayout {
                                anchors.centerIn: parent
                                spacing: 7
                                Text {
                                    text: root.wifiScanning ? "󰔟" : "󰍉"
                                    color: root.cAccent
                                    font.family: root.fMono
                                    font.pixelSize: 14
                                }
                                Text {
                                    text: root.wifiScanning ? "Scanning networks..." : "Rescan networks"
                                    color: root.cAccent
                                    font.family: root.fSans
                                    font.pixelSize: 12
                                    font.weight: Font.DemiBold
                                }
                            }

                            MouseArea {
                                id: rescanBtnHover
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    if (!root.wifiScanning) {
                                        root.wifiScanning = true
                                        root.runWifi(["wifi-scan"])
                                    }
                                }
                            }
                        }
                    }

                    // ==================== VIEW 2: DEDICATED QR & NETWORK INFO SUB-VIEW ====================
                    ColumnLayout {
                        visible: root.wifiView === "qr"
                        Layout.fillWidth: true
                        spacing: 10

                        // Network header summary card
                        Rectangle {
                            Layout.fillWidth: true
                            radius: 14
                            color: root.cBgCard
                            border.width: 1
                            border.color: root.withAlpha(root.cAccent, 0.30)
                            implicitHeight: qrHeadCol.implicitHeight + 16

                            ColumnLayout {
                                id: qrHeadCol
                                anchors.fill: parent
                                anchors.margins: 8
                                spacing: 4
                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 6
                                    Text { text: "󰤨"; color: root.cAccent; font.family: root.fMono; font.pixelSize: 15 }
                                    Text {
                                        Layout.fillWidth: true
                                        text: root.qrSsid
                                        color: root.cText
                                        font.family: root.fSans
                                        font.pixelSize: 14
                                        font.weight: Font.Bold
                                        elide: Text.ElideRight
                                    }
                                    Rectangle {
                                        visible: root.wifiActive === root.qrSsid
                                        implicitWidth: 66
                                        implicitHeight: 20
                                        radius: 10
                                        color: root.withAlpha(root.cGreen, 0.18)
                                        Text { anchors.centerIn: parent; text: "Connected"; color: root.cGreen; font.family: root.fMono; font.pixelSize: 9; font.weight: Font.Bold }
                                    }
                                }
                                Text {
                                    visible: root.wifiActive === root.qrSsid && root.wifiIp.length > 0
                                    Layout.fillWidth: true
                                    text: "IP: " + root.wifiIp + (root.wifiGateway.length > 0 ? ("  ·  GW: " + root.wifiGateway) : "")
                                    color: root.cSub
                                    font.family: root.fMono
                                    font.pixelSize: 10
                                    elide: Text.ElideRight
                                }
                            }
                        }

                        // Large Centered QR Code
                        Rectangle {
                            Layout.alignment: Qt.AlignHCenter
                            width: 184
                            height: 184
                            radius: 16
                            color: "#ffffff"
                            Image {
                                anchors.fill: parent
                                anchors.margins: 8
                                source: root.qrSvg
                                fillMode: Image.PreserveAspectFit
                            }
                            Text {
                                anchors.centerIn: parent
                                visible: root.qrSvg.length === 0
                                text: "Generating QR..."
                                color: "#333333"
                                font.family: root.fMono
                                font.pixelSize: 10
                            }
                        }

                        // Password row + Copy
                        Rectangle {
                            Layout.fillWidth: true
                            radius: 12
                            color: root.cBgCard
                            border.width: 1
                            border.color: root.withAlpha(root.cOutline, 0.35)
                            implicitHeight: 38

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 10
                                anchors.rightMargin: 6
                                spacing: 8
                                Text {
                                    Layout.fillWidth: true
                                    text: root.qrPass.length > 0 ? ("Pass: " + root.qrPass) : "Open network (no password)"
                                    color: root.qrPass.length > 0 ? root.cText : root.cSub
                                    font.family: root.fMono
                                    font.pixelSize: 11
                                    elide: Text.ElideRight
                                }
                                Rectangle {
                                    visible: root.qrPass.length > 0
                                    implicitWidth: 64
                                    implicitHeight: 26
                                    radius: 9
                                    color: root.qrCopied ? root.withAlpha(root.cGreen, 0.25) : root.withAlpha(root.cAccent, 0.20)
                                    border.width: 1
                                    border.color: root.qrCopied ? root.withAlpha(root.cGreen, 0.45) : root.withAlpha(root.cAccent, 0.45)
                                    Text {
                                        anchors.centerIn: parent
                                        text: root.qrCopied ? "Copied!" : "Copy"
                                        color: root.qrCopied ? root.cGreen : root.cAccent
                                        font.family: root.fSans
                                        font.pixelSize: 10
                                        font.weight: Font.Bold
                                    }
                                    MouseArea {
                                        anchors.fill: parent
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: root.copyQrPassword()
                                    }
                                }
                            }
                        }

                        // Action Buttons (Forget / Disconnect)
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8

                            Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: 34
                                radius: 12
                                color: root.withAlpha(root.cRed, 0.16)
                                border.width: 1
                                border.color: root.withAlpha(root.cRed, 0.36)
                                Text {
                                    anchors.centerIn: parent
                                    text: "Forget Network"
                                    color: root.cRed
                                    font.family: root.fSans
                                    font.pixelSize: 11
                                    font.weight: Font.DemiBold
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: {
                                        root.runWifi(["wifi-forget", root.qrSsid])
                                        root.openWifiView("wireless")
                                    }
                                }
                            }

                            Rectangle {
                                visible: root.wifiActive === root.qrSsid
                                Layout.fillWidth: true
                                implicitHeight: 34
                                radius: 12
                                color: root.withAlpha(root.cAccent, 0.20)
                                border.width: 1
                                border.color: root.withAlpha(root.cAccent, 0.42)
                                Text {
                                    anchors.centerIn: parent
                                    text: "Disconnect"
                                    color: root.cAccent
                                    font.family: root.fSans
                                    font.pixelSize: 11
                                    font.weight: Font.DemiBold
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: {
                                        root.runWifi(["wifi-disconnect", root.qrSsid])
                                        root.openWifiView("wireless")
                                    }
                                }
                            }
                        }
                    }

                    // ==================== VIEW 3: DEDICATED PASSWORD DIALOG (CAELESTIA WIRELESSPASSWORD) ====================
                    ColumnLayout {
                        visible: root.wifiView === "password"
                        Layout.fillWidth: true
                        spacing: 10

                        Timer {
                            id: pwFocusTimer
                            interval: 80
                            onTriggered: pwDialogField.forceActiveFocus()
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            radius: 14
                            color: root.cBgCard
                            border.width: 1
                            border.color: root.withAlpha(root.cAccent, 0.30)
                            implicitHeight: pwCardHead.implicitHeight + 16
                            ColumnLayout {
                                id: pwCardHead
                                anchors.fill: parent
                                anchors.margins: 8
                                spacing: 2
                                Text {
                                    Layout.fillWidth: true
                                    text: root.pwTargetNet ? root.pwTargetNet.ssid : ""
                                    color: root.cText
                                    font.family: root.fSans
                                    font.pixelSize: 14
                                    font.weight: Font.Bold
                                    elide: Text.ElideRight
                                }
                                Text {
                                    text: root.pwTargetNet ? ((root.pwTargetNet.security || "WPA2") + " · Signal " + root.pwTargetNet.signal + "%") : ""
                                    color: root.cSub
                                    font.family: root.fMono
                                    font.pixelSize: 10
                                }
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 6

                            TextField {
                                id: pwDialogField
                                Layout.fillWidth: true
                                implicitHeight: 38
                                placeholderText: "Enter Wi-Fi password..."
                                placeholderTextColor: root.cSub
                                echoMode: root.showPwChars ? TextInput.Normal : TextInput.Password
                                color: root.cText
                                font.family: root.fMono
                                font.pixelSize: 12
                                onAccepted: {
                                    if (root.pwTargetNet) {
                                        root.connectingSsid = root.pwTargetNet.ssid
                                        root.runWifi(["wifi-connect", root.pwTargetNet.ssid, pwDialogField.text || ""])
                                    }
                                }
                                background: Rectangle {
                                    radius: 12
                                    color: root.cBgCard
                                    border.width: 1
                                    border.color: pwDialogField.activeFocus ? root.cAccent : root.withAlpha(root.cOutline, 0.45)
                                }
                            }

                            Rectangle {
                                implicitWidth: 38
                                implicitHeight: 38
                                radius: 12
                                color: root.cBgCard
                                border.width: 1
                                border.color: root.withAlpha(root.cOutline, 0.45)
                                Text {
                                    anchors.centerIn: parent
                                    text: root.showPwChars ? "󰈉" : "󰈈"
                                    color: root.cSub
                                    font.family: root.fMono
                                    font.pixelSize: 15
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: root.showPwChars = !root.showPwChars
                                }
                            }
                        }

                        Text {
                            Layout.fillWidth: true
                            visible: root.wifiError.length > 0
                            text: root.wifiError
                            color: root.cRed
                            font.family: root.fSans
                            font.pixelSize: 10
                            wrapMode: Text.WordWrap
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8

                            Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: 36
                                radius: 12
                                color: root.cBgSoft
                                Text {
                                    anchors.centerIn: parent
                                    text: "Cancel"
                                    color: root.cSub
                                    font.family: root.fSans
                                    font.pixelSize: 12
                                    font.weight: Font.Medium
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: {
                                        root.pwTargetNet = null
                                        root.openWifiView("wireless")
                                    }
                                }
                            }

                            Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: 36
                                radius: 12
                                color: root.cAccent
                                Text {
                                    anchors.centerIn: parent
                                    text: root.connectingSsid.length > 0 ? "Connecting..." : "Connect"
                                    color: root.cOnAccent
                                    font.family: root.fSans
                                    font.pixelSize: 12
                                    font.weight: Font.Bold
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: {
                                        if (root.pwTargetNet) {
                                            root.connectingSsid = root.pwTargetNet.ssid
                                            root.runWifi(["wifi-connect", root.pwTargetNet.ssid, pwDialogField.text || ""])
                                        }
                                    }
                                }
                            }
                        }
                    }

                    // ==================== VIEW 4: DEVICES MONITOR & BANDWIDTH LIMITER ====================
                    ColumnLayout {
                        visible: root.wifiView === "limiter"
                        Layout.fillWidth: true
                        spacing: 9

                        // Section 1: This PC Traffic Shaper (tc HTB + ifb0)
                        Rectangle {
                            Layout.fillWidth: true
                            radius: 14
                            color: root.cBgCard
                            border.width: 1
                            border.color: root.localLimitActive
                                ? root.withAlpha(root.cAccent, 0.45)
                                : root.withAlpha(root.cOutline, 0.32)
                            implicitHeight: pcLimitCol.implicitHeight + 16

                            ColumnLayout {
                                id: pcLimitCol
                                anchors.fill: parent
                                anchors.margins: 8
                                spacing: 7

                                // Title row: This PC + Mode Pill + Live Speed
                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 6
                                    Text { text: "󰌢"; color: root.cAccent; font.family: root.fMono; font.pixelSize: 14 }
                                    Text {
                                        text: "This PC"
                                        color: root.cText
                                        font.family: root.fSans
                                        font.pixelSize: 12
                                        font.weight: Font.Bold
                                    }
                                    Text {
                                        text: root.wifiIp.length > 0 ? ("(" + root.wifiIp + ")") : ""
                                        color: root.cSub
                                        font.family: root.fMono
                                        font.pixelSize: 10
                                        Layout.fillWidth: true
                                        elide: Text.ElideRight
                                    }
                                    Rectangle {
                                        implicitWidth: modeBadgeTxt.implicitWidth + 12
                                        implicitHeight: 18
                                        radius: 9
                                        color: root.wifiIsHotspot ? root.withAlpha(root.cGreen, 0.20) : root.withAlpha(root.cAccent, 0.14)
                                        Text {
                                            id: modeBadgeTxt
                                            anchors.centerIn: parent
                                            text: root.wifiIsHotspot ? "Hotspot AP" : "Client"
                                            color: root.wifiIsHotspot ? root.cGreen : root.cAccent
                                            font.family: root.fMono
                                            font.pixelSize: 9
                                            font.weight: Font.Bold
                                        }
                                    }
                                }

                                // Live speed & active cap status
                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 8
                                    Text {
                                        Layout.fillWidth: true
                                        text: root.localLimitActive
                                            ? ("Limit: ↓ " + root.localDownMbps + "M  ·  ↑ " + root.localUpMbps + "M")
                                            : "Limit: Unlimited"
                                        color: root.localLimitActive ? root.cAccent : root.cGreen
                                        font.family: root.fMono
                                        font.pixelSize: 10
                                        font.weight: Font.Bold
                                    }
                                    Text {
                                        text: "↓" + root.formatSpeed(root.netRxKbps) + " ↑" + root.formatSpeed(root.netTxKbps)
                                        color: root.cSub
                                        font.family: root.fMono
                                        font.pixelSize: 10
                                    }
                                }

                                // Quick Preset Pills
                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 4
                                    Repeater {
                                        model: [
                                            { label: "Off", down: 0, up: 0 },
                                            { label: "2M", down: 2, up: 2 },
                                            { label: "5M", down: 5, up: 5 },
                                            { label: "10M", down: 10, up: 10 },
                                            { label: "25M", down: 25, up: 15 },
                                            { label: "50M", down: 50, up: 25 }
                                        ]
                                        delegate: Rectangle {
                                            required property var modelData
                                            readonly property bool selected: modelData.down === 0
                                                ? !root.localLimitActive
                                                : (root.localLimitActive && root.localDownMbps === modelData.down && root.localUpMbps === modelData.up)
                                            Layout.fillWidth: true
                                            implicitHeight: 24
                                            radius: 8
                                            color: selected ? root.cAccent : root.cBgSoft
                                            border.width: 1
                                            border.color: selected ? root.cAccent : root.withAlpha(root.cOutline, 0.35)
                                            Text {
                                                anchors.centerIn: parent
                                                text: modelData.label
                                                color: selected ? root.cOnAccent : root.cText
                                                font.family: root.fMono
                                                font.pixelSize: 10
                                                font.weight: selected ? Font.Bold : Font.Medium
                                            }
                                            MouseArea {
                                                anchors.fill: parent
                                                cursorShape: Qt.PointingHandCursor
                                                onClicked: {
                                                    if (root.limiterBusy) return
                                                    downMbpsField.text = String(modelData.down)
                                                    upMbpsField.text = String(modelData.up)
                                                    if (modelData.down === 0 && modelData.up === 0) {
                                                        root.runLimiter(["limiter-clear"])
                                                    } else {
                                                        root.runLimiter(["limiter-set-local", String(modelData.down), String(modelData.up)])
                                                    }
                                                }
                                            }
                                        }
                                    }
                                }

                                // Custom Down / Up Mbps inputs + Apply / Reset
                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 6

                                    Text { text: "↓"; color: root.cAccent; font.family: root.fMono; font.pixelSize: 11 }
                                    TextField {
                                        id: downMbpsField
                                        Layout.preferredWidth: 64
                                        implicitHeight: 28
                                        text: String(root.localDownMbps || 0)
                                        placeholderText: "Mbps"
                                        color: root.cText
                                        font.family: root.fMono
                                        font.pixelSize: 10
                                        horizontalAlignment: Text.AlignHCenter
                                        inputMethodHints: Qt.ImhFormattedNumbersOnly
                                        background: Rectangle {
                                            radius: 8
                                            color: root.cBgDeep
                                            border.width: 1
                                            border.color: downMbpsField.activeFocus ? root.cAccent : root.withAlpha(root.cOutline, 0.4)
                                        }
                                    }

                                    Text { text: "↑"; color: root.cGreen; font.family: root.fMono; font.pixelSize: 11 }
                                    TextField {
                                        id: upMbpsField
                                        Layout.preferredWidth: 64
                                        implicitHeight: 28
                                        text: String(root.localUpMbps || 0)
                                        placeholderText: "Mbps"
                                        color: root.cText
                                        font.family: root.fMono
                                        font.pixelSize: 10
                                        horizontalAlignment: Text.AlignHCenter
                                        inputMethodHints: Qt.ImhFormattedNumbersOnly
                                        background: Rectangle {
                                            radius: 8
                                            color: root.cBgDeep
                                            border.width: 1
                                            border.color: upMbpsField.activeFocus ? root.cAccent : root.withAlpha(root.cOutline, 0.4)
                                        }
                                    }

                                    Rectangle {
                                        Layout.fillWidth: true
                                        implicitHeight: 28
                                        radius: 8
                                        color: root.cAccent
                                        Text {
                                            anchors.centerIn: parent
                                            text: root.limiterBusy ? "..." : "Apply"
                                            color: root.cOnAccent
                                            font.family: root.fSans
                                            font.pixelSize: 10
                                            font.weight: Font.Bold
                                        }
                                        MouseArea {
                                            anchors.fill: parent
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: {
                                                if (root.limiterBusy) return
                                                const d = parseFloat(downMbpsField.text || "0") || 0
                                                const u = parseFloat(upMbpsField.text || "0") || 0
                                                root.runLimiter(["limiter-set-local", String(Math.max(0, d)), String(Math.max(0, u))])
                                            }
                                        }
                                    }

                                    Rectangle {
                                        implicitWidth: 52
                                        implicitHeight: 28
                                        radius: 8
                                        color: root.cBgSoft
                                        border.width: 1
                                        border.color: root.withAlpha(root.cOutline, 0.4)
                                        Text {
                                            anchors.centerIn: parent
                                            text: "Reset"
                                            color: root.cSub
                                            font.family: root.fSans
                                            font.pixelSize: 10
                                        }
                                        MouseArea {
                                            anchors.fill: parent
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: {
                                                if (root.limiterBusy) return
                                                downMbpsField.text = "0"
                                                upMbpsField.text = "0"
                                                root.runLimiter(["limiter-clear"])
                                            }
                                        }
                                    }
                                }
                            }
                        }

                        // Error banner
                        Text {
                            Layout.fillWidth: true
                            visible: root.limiterError.length > 0
                            text: root.limiterError
                            color: root.cRed
                            font.family: root.fSans
                            font.pixelSize: 10
                            wrapMode: Text.WordWrap
                        }

                        // Client mode informational banner + Router Admin button
                        Rectangle {
                            visible: !root.wifiIsHotspot && root.wifiIp.length > 0
                            Layout.fillWidth: true
                            radius: 10
                            color: root.withAlpha(root.cAccent, 0.08)
                            border.width: 1
                            border.color: root.withAlpha(root.cAccent, 0.24)
                            implicitHeight: clientHintRow.implicitHeight + 10

                            RowLayout {
                                id: clientHintRow
                                anchors.fill: parent
                                anchors.margins: 5
                                anchors.leftMargin: 8
                                anchors.rightMargin: 6
                                spacing: 6
                                Text {
                                    Layout.fillWidth: true
                                    text: "Limit device lain butuh mode Hotspot AP atau QoS Router."
                                    color: root.cSub
                                    font.family: root.fSans
                                    font.pixelSize: 9
                                    wrapMode: Text.WordWrap
                                }
                                Rectangle {
                                    visible: root.wifiGateway.length > 0
                                    implicitWidth: 84
                                    implicitHeight: 22
                                    radius: 8
                                    color: root.withAlpha(root.cAccent, 0.20)
                                    border.width: 1
                                    border.color: root.withAlpha(root.cAccent, 0.42)
                                    Text {
                                        anchors.centerIn: parent
                                        text: "Router QoS ↗"
                                        color: root.cAccent
                                        font.family: root.fSans
                                        font.pixelSize: 9
                                        font.weight: Font.Bold
                                    }
                                    MouseArea {
                                        anchors.fill: parent
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: Quickshell.execDetached(["xdg-open", "http://" + root.wifiGateway])
                                    }
                                }
                            }
                        }

                        // Section 2 Header: Connected LAN Devices
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 6
                            Text {
                                Layout.fillWidth: true
                                text: "DEVICES ON WI-FI (" + root.lanDevices.length + ")" + (root.lanSubnet ? ("  ·  " + root.lanSubnet) : "")
                                color: root.cSub
                                font.family: root.fMono
                                font.pixelSize: 9
                                font.weight: Font.Bold
                                elide: Text.ElideRight
                            }
                            Rectangle {
                                implicitWidth: 56
                                implicitHeight: 22
                                radius: 8
                                color: root.cBgSoft
                                border.width: 1
                                border.color: root.withAlpha(root.cOutline, 0.4)
                                Text {
                                    anchors.centerIn: parent
                                    text: root.lanScanning ? "..." : "↻ Scan"
                                    color: root.cAccent
                                    font.family: root.fSans
                                    font.pixelSize: 9
                                    font.weight: Font.DemiBold
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: {
                                        if (!root.lanScanning) root.runLanScan()
                                    }
                                }
                            }
                        }

                        // Connected Devices List
                        ListView {
                            id: devListView
                            Layout.fillWidth: true
                            Layout.preferredHeight: Math.min(210, Math.max(58, contentHeight))
                            clip: true
                            spacing: 4
                            model: root.lanDevices

                            delegate: Rectangle {
                                required property var modelData
                                readonly property bool isExpanded: root.expandedClientIp === modelData.ip
                                readonly property bool hasClientLimit: (modelData.limit_down_mbps || 0) > 0 || (modelData.limit_up_mbps || 0) > 0
                                width: ListView.view.width
                                implicitHeight: devItemCol.implicitHeight + 12
                                radius: 12
                                color: modelData.is_self
                                    ? root.withAlpha(root.cAccent, 0.10)
                                    : root.cBgCard
                                border.width: 1
                                border.color: hasClientLimit
                                    ? root.withAlpha(root.cAccent, 0.42)
                                    : root.withAlpha(root.cOutline, 0.28)

                                ColumnLayout {
                                    id: devItemCol
                                    anchors {
                                        left: parent.left
                                        right: parent.right
                                        top: parent.top
                                        margins: 6
                                        leftMargin: 9
                                        rightMargin: 9
                                    }
                                    spacing: 5

                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: 8

                                        Text {
                                            text: modelData.is_self ? "󰌢" : (modelData.is_gateway ? "󰑩" : "󰢾")
                                            color: modelData.is_self ? root.cAccent : (modelData.is_gateway ? root.cGreen : root.cSub)
                                            font.family: root.fMono
                                            font.pixelSize: 15
                                        }

                                        ColumnLayout {
                                            Layout.fillWidth: true
                                            spacing: 1
                                            RowLayout {
                                                Layout.fillWidth: true
                                                spacing: 5
                                                Text {
                                                    Layout.fillWidth: true
                                                    text: modelData.hostname || modelData.vendor || modelData.ip
                                                    color: root.cText
                                                    font.family: root.fSans
                                                    font.pixelSize: 11
                                                    font.weight: Font.DemiBold
                                                    elide: Text.ElideRight
                                                }
                                                Rectangle {
                                                    visible: modelData.is_self || modelData.is_gateway || hasClientLimit
                                                    implicitWidth: roleBadgeTxt.implicitWidth + 10
                                                    implicitHeight: 16
                                                    radius: 8
                                                    color: hasClientLimit
                                                        ? root.withAlpha(root.cAccent, 0.24)
                                                        : (modelData.is_self ? root.withAlpha(root.cAccent, 0.18) : root.withAlpha(root.cGreen, 0.18))
                                                    Text {
                                                        id: roleBadgeTxt
                                                        anchors.centerIn: parent
                                                        text: hasClientLimit
                                                            ? ("↓" + modelData.limit_down_mbps + "M ↑" + modelData.limit_up_mbps + "M")
                                                            : (modelData.is_self ? "THIS PC" : "ROUTER")
                                                        color: (modelData.is_self || hasClientLimit) ? root.cAccent : root.cGreen
                                                        font.family: root.fMono
                                                        font.pixelSize: 8
                                                        font.weight: Font.Bold
                                                    }
                                                }
                                            }
                                            Text {
                                                Layout.fillWidth: true
                                                text: modelData.ip
                                                    + (modelData.mac ? (" · " + modelData.mac) : "")
                                                    + (modelData.vendor && modelData.hostname ? (" · " + modelData.vendor) : "")
                                                color: root.cSub
                                                font.family: root.fMono
                                                font.pixelSize: 9
                                                elide: Text.ElideRight
                                            }
                                        }

                                        // Per-client Limit button (active only in Hotspot AP mode)
                                        Rectangle {
                                            visible: root.wifiIsHotspot && !modelData.is_self
                                            implicitWidth: 48
                                            implicitHeight: 24
                                            radius: 8
                                            color: isExpanded ? root.cAccent : root.cBgSoft
                                            border.width: 1
                                            border.color: root.withAlpha(root.cAccent, 0.35)
                                            Text {
                                                anchors.centerIn: parent
                                                text: isExpanded ? "Close" : "Limit"
                                                color: isExpanded ? root.cOnAccent : root.cAccent
                                                font.family: root.fSans
                                                font.pixelSize: 9
                                                font.weight: Font.Bold
                                            }
                                            MouseArea {
                                                anchors.fill: parent
                                                cursorShape: Qt.PointingHandCursor
                                                onClicked: root.expandedClientIp = isExpanded ? "" : modelData.ip
                                            }
                                        }
                                    }

                                    // Expanded per-client limiter controls (Hotspot AP mode)
                                    RowLayout {
                                        visible: root.wifiIsHotspot && isExpanded
                                        Layout.fillWidth: true
                                        spacing: 5
                                        Text { text: "↓"; color: root.cAccent; font.family: root.fMono; font.pixelSize: 10 }
                                        TextField {
                                            id: cDownField
                                            Layout.preferredWidth: 52
                                            implicitHeight: 24
                                            text: String(modelData.limit_down_mbps || 0)
                                            color: root.cText
                                            font.family: root.fMono
                                            font.pixelSize: 9
                                            horizontalAlignment: Text.AlignHCenter
                                            background: Rectangle { radius: 6; color: root.cBgDeep; border.width: 1; border.color: root.withAlpha(root.cOutline, 0.4) }
                                        }
                                        Text { text: "↑"; color: root.cGreen; font.family: root.fMono; font.pixelSize: 10 }
                                        TextField {
                                            id: cUpField
                                            Layout.preferredWidth: 52
                                            implicitHeight: 24
                                            text: String(modelData.limit_up_mbps || 0)
                                            color: root.cText
                                            font.family: root.fMono
                                            font.pixelSize: 9
                                            horizontalAlignment: Text.AlignHCenter
                                            background: Rectangle { radius: 6; color: root.cBgDeep; border.width: 1; border.color: root.withAlpha(root.cOutline, 0.4) }
                                        }
                                        Rectangle {
                                            Layout.fillWidth: true
                                            implicitHeight: 24
                                            radius: 6
                                            color: root.cAccent
                                            Text { anchors.centerIn: parent; text: "Apply"; color: root.cOnAccent; font.family: root.fSans; font.pixelSize: 9; font.weight: Font.Bold }
                                            MouseArea {
                                                anchors.fill: parent
                                                cursorShape: Qt.PointingHandCursor
                                                onClicked: {
                                                    const d = parseFloat(cDownField.text || "0") || 0
                                                    const u = parseFloat(cUpField.text || "0") || 0
                                                    root.runLimiter(["limiter-set-client", modelData.ip, String(Math.max(0, d)), String(Math.max(0, u))])
                                                }
                                            }
                                        }
                                        Rectangle {
                                            implicitWidth: 40
                                            implicitHeight: 24
                                            radius: 6
                                            color: root.cBgSoft
                                            Text { anchors.centerIn: parent; text: "Off"; color: root.cSub; font.family: root.fSans; font.pixelSize: 9 }
                                            MouseArea {
                                                anchors.fill: parent
                                                cursorShape: Qt.PointingHandCursor
                                                onClicked: root.runLimiter(["limiter-set-client", modelData.ip, "0", "0"])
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
    }
}
