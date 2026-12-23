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

    readonly property string fSans: "Adwaita Sans, Noto Sans"
    readonly property string fMono: "JetBrainsMono Nerd Font Mono"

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
    property string expandedSsid: ""
    property string qrSsid: ""
    property string qrSvg: ""
    property string qrPass: ""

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
            expandedSsid = ""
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
        if (target === "volume") {
            volClosing = false
            volAnim = 1.0
            runVol(["volume-state"])
        } else if (target === "wifi") {
            wifiClosing = false
            wifiAnim = 1.0
            runWifi(["wifi-state"])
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
        qrProc.command = ["python3", root.helperPath, "wifi-qr", ssid]
        qrProc.running = false
        qrProc.running = true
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
            try {
                const obj = JSON.parse(buf)
                root.wifiEnabled = !!obj.enabled
                root.wifiActive = obj.active_ssid || ""
                root.wifiList = Array.isArray(obj.networks) ? obj.networks : []
                root.wifiError = obj.error || ""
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

    // ==================== WI-FI POPUP (SCAN, CONNECT, DISCONNECT, FORGET, QR) ====================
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
            width: 360
            height: 480
            anchors {
                top: parent.top
                right: parent.right
                topMargin: 34
                rightMargin: 48
            }
            radius: 20
            color: root.withAlpha(root.cBgDeep, 0.90)
            border.width: 1
            border.color: root.withAlpha(root.cAccent, 0.28)
            opacity: root.wifiAnim
            scale: 0.94 + 0.06 * root.wifiAnim
            transformOrigin: Item.TopRight
            transform: Translate { y: (1.0 - root.wifiAnim) * -14 }

            MouseArea {
                anchors.fill: parent
                acceptedButtons: Qt.AllButtons
            }

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 14
                spacing: 10

                // Header
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Text {
                        text: "󰤨"
                        color: root.wifiEnabled ? root.cAccent : root.cSub
                        font.family: root.fMono
                        font.pixelSize: 16
                    }
                    Text {
                        text: "Wi-Fi Networks"
                        color: root.cText
                        font.family: root.fSans
                        font.pixelSize: 14
                        font.weight: Font.DemiBold
                        Layout.fillWidth: true
                    }

                    // Scan button
                    Rectangle {
                        implicitWidth: 56
                        implicitHeight: 26
                        radius: 8
                        color: root.cBgSoft
                        border.width: 1
                        border.color: root.withAlpha(root.cOutline, 0.5)
                        Text {
                            anchors.centerIn: parent
                            text: root.wifiScanning ? "..." : "↻ Scan"
                            color: root.cAccent
                            font.family: root.fSans
                            font.pixelSize: 10
                            font.weight: Font.DemiBold
                        }
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                root.wifiScanning = true
                                root.runWifi(["wifi-scan"])
                            }
                        }
                    }

                    // Power toggle
                    Rectangle {
                        implicitWidth: 40
                        implicitHeight: 26
                        radius: 8
                        color: root.wifiEnabled ? root.cAccent : root.cBgSoft
                        Text {
                            anchors.centerIn: parent
                            text: root.wifiEnabled ? "ON" : "OFF"
                            color: root.wifiEnabled ? root.cOnAccent : root.cSub
                            font.family: root.fMono
                            font.pixelSize: 10
                            font.weight: Font.Bold
                        }
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.runWifi(["wifi-toggle"])
                        }
                    }

                    // Close
                    Rectangle {
                        implicitWidth: 26
                        implicitHeight: 26
                        radius: 8
                        color: root.cBgSoft
                        Text { anchors.centerIn: parent; text: "✕"; color: root.cSub; font.family: root.fSans; font.pixelSize: 11 }
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.closeMode("wifi")
                        }
                    }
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

                // Connected Network Highlight Card (Always shows QR & Password / Forget / Disconnect)
                Rectangle {
                    Layout.fillWidth: true
                    visible: root.wifiEnabled && root.activeNetworkObj !== null
                    radius: 14
                    color: root.withAlpha(root.cAccent, 0.10)
                    border.width: 1
                    border.color: root.withAlpha(root.cAccent, 0.36)
                    implicitHeight: activeCol.implicitHeight + 20

                    ColumnLayout {
                        id: activeCol
                        anchors.fill: parent
                        anchors.margins: 10
                        spacing: 8

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8
                            Text {
                                text: "󰤨"
                                color: root.cAccent
                                font.family: root.fMono
                                font.pixelSize: 16
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 1
                                Text {
                                    Layout.fillWidth: true
                                    text: root.activeNetworkObj ? root.activeNetworkObj.ssid : ""
                                    color: root.cText
                                    font.family: root.fSans
                                    font.pixelSize: 13
                                    font.weight: Font.Bold
                                    elide: Text.ElideRight
                                }
                                Text {
                                    text: root.activeNetworkObj
                                        ? ("Connected  ·  " + root.activeNetworkObj.signal + "%  ·  " + (root.activeNetworkObj.security || "Open"))
                                        : ""
                                    color: root.cGreen
                                    font.family: root.fMono
                                    font.pixelSize: 10
                                }
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 6

                            Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: 28
                                radius: 8
                                color: root.withAlpha(root.cAccent, 0.22)
                                border.width: 1
                                border.color: root.withAlpha(root.cAccent, 0.45)
                                Text {
                                    anchors.centerIn: parent
                                    text: "󰐲 QR & Pass"
                                    color: root.cAccent
                                    font.family: root.fSans
                                    font.pixelSize: 11
                                    font.weight: Font.DemiBold
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: {
                                        if (root.activeNetworkObj) root.showQr(root.activeNetworkObj.ssid)
                                    }
                                }
                            }

                            Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: 28
                                radius: 8
                                color: root.withAlpha(root.cRed, 0.16)
                                border.width: 1
                                border.color: root.withAlpha(root.cRed, 0.35)
                                Text {
                                    anchors.centerIn: parent
                                    text: "Forget"
                                    color: root.cRed
                                    font.family: root.fSans
                                    font.pixelSize: 11
                                    font.weight: Font.DemiBold
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: {
                                        if (root.activeNetworkObj) root.runWifi(["wifi-forget", root.activeNetworkObj.ssid])
                                    }
                                }
                            }

                            Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: 28
                                radius: 8
                                color: root.cBgSoft
                                border.width: 1
                                border.color: root.withAlpha(root.cOutline, 0.5)
                                Text {
                                    anchors.centerIn: parent
                                    text: "Disconnect"
                                    color: root.cText
                                    font.family: root.fSans
                                    font.pixelSize: 11
                                    font.weight: Font.DemiBold
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: {
                                        if (root.activeNetworkObj) root.runWifi(["wifi-disconnect", root.activeNetworkObj.ssid])
                                    }
                                }
                            }
                        }
                    }
                }

                // QR Code View (when requested)
                Rectangle {
                    Layout.fillWidth: true
                    visible: root.qrSvg.length > 0
                    radius: 14
                    color: root.cBgCard
                    border.width: 1
                    border.color: root.withAlpha(root.cAccent, 0.35)
                    implicitHeight: qrCol.implicitHeight + 18

                    ColumnLayout {
                        id: qrCol
                        anchors.centerIn: parent
                        spacing: 6
                        Text {
                            Layout.alignment: Qt.AlignHCenter
                            text: "Wi-Fi QR: " + root.qrSsid
                            color: root.cAccent
                            font.family: root.fSans
                            font.pixelSize: 12
                            font.weight: Font.DemiBold
                        }
                        Rectangle {
                            Layout.alignment: Qt.AlignHCenter
                            width: 140
                            height: 140
                            radius: 10
                            color: "#ffffff"
                            Image {
                                anchors.fill: parent
                                anchors.margins: 6
                                source: root.qrSvg
                                fillMode: Image.PreserveAspectFit
                            }
                        }
                        Text {
                            Layout.alignment: Qt.AlignHCenter
                            visible: root.qrPass.length > 0
                            text: "Password: " + root.qrPass
                            color: root.cText
                            font.family: root.fMono
                            font.pixelSize: 11
                        }
                        Rectangle {
                            Layout.alignment: Qt.AlignHCenter
                            implicitWidth: 82
                            implicitHeight: 24
                            radius: 8
                            color: root.withAlpha(root.cAccent, 0.20)
                            Text { anchors.centerIn: parent; text: "Tutup QR"; color: root.cAccent; font.family: root.fSans; font.pixelSize: 10; font.weight: Font.DemiBold }
                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.qrSvg = "" }
                        }
                    }
                }

                // Available Networks Header
                Text {
                    visible: root.wifiEnabled
                    text: "AVAILABLE NETWORKS (" + root.otherNetworks.length + ")"
                    color: root.cSub
                    font.family: root.fMono
                    font.pixelSize: 10
                    font.weight: Font.Bold
                }

                // Network List
                ListView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    spacing: 5
                    model: root.wifiEnabled ? root.otherNetworks : []

                    delegate: Rectangle {
                        required property var modelData
                        readonly property bool expanded: root.expandedSsid === modelData.ssid
                        width: ListView.view.width
                        implicitHeight: netCol.implicitHeight + 14
                        radius: 12
                        color: root.cBgCard
                        border.width: 1
                        border.color: expanded ? root.withAlpha(root.cAccent, 0.4) : root.withAlpha(root.cOutline, 0.35)

                        ColumnLayout {
                            id: netCol
                            anchors {
                                left: parent.left
                                right: parent.right
                                top: parent.top
                                margins: 9
                            }
                            spacing: 6

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8
                                Text {
                                    text: modelData.signal >= 70 ? "󰤨" : (modelData.signal >= 40 ? "󰤥" : "󰤟")
                                    color: root.cSub
                                    font.family: root.fMono
                                    font.pixelSize: 14
                                }
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 1
                                    Text {
                                        Layout.fillWidth: true
                                        text: modelData.ssid
                                        color: root.cText
                                        font.family: root.fSans
                                        font.pixelSize: 12
                                        font.weight: Font.DemiBold
                                        elide: Text.ElideRight
                                    }
                                    Text {
                                        text: (modelData.saved ? "Saved" : (modelData.security || "Open")) + "  ·  " + modelData.signal + "%"
                                        color: modelData.saved ? root.cAccent : root.cSub
                                        font.family: root.fMono
                                        font.pixelSize: 9
                                    }
                                }
                                Rectangle {
                                    implicitWidth: 64
                                    implicitHeight: 24
                                    radius: 8
                                    color: root.withAlpha(root.cAccent, 0.18)
                                    border.width: 1
                                    border.color: root.withAlpha(root.cAccent, 0.35)
                                    Text {
                                        anchors.centerIn: parent
                                        text: modelData.saved ? "Connect" : (expanded ? "Batal" : "Connect")
                                        color: root.cAccent
                                        font.family: root.fSans
                                        font.pixelSize: 10
                                        font.weight: Font.Bold
                                    }
                                    MouseArea {
                                        anchors.fill: parent
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: {
                                            if (modelData.saved || (modelData.security || "").length === 0) {
                                                root.runWifi(["wifi-connect", modelData.ssid, ""])
                                            } else {
                                                root.expandedSsid = expanded ? "" : modelData.ssid
                                            }
                                        }
                                    }
                                }
                            }

                            // Expanded actions: Password / Connect / QR / Forget
                            ColumnLayout {
                                Layout.fillWidth: true
                                visible: expanded
                                spacing: 6

                                TextField {
                                    id: pwInput
                                    Layout.fillWidth: true
                                    visible: !modelData.saved && (modelData.security || "").length > 0
                                    placeholderText: "Masukkan password Wi-Fi..."
                                    echoMode: TextInput.Password
                                    color: root.cText
                                    font.family: root.fSans
                                    font.pixelSize: 11
                                    onAccepted: root.runWifi(["wifi-connect", modelData.ssid, pwInput.text || ""])
                                    background: Rectangle {
                                        radius: 8
                                        color: root.cBgDeep
                                        border.width: 1
                                        border.color: root.withAlpha(root.cAccent, 0.45)
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 6

                                    Rectangle {
                                        Layout.fillWidth: true
                                        implicitHeight: 26
                                        radius: 7
                                        color: root.cAccent
                                        Text { anchors.centerIn: parent; text: "Hubungkan"; color: root.cOnAccent; font.family: root.fSans; font.pixelSize: 10; font.weight: Font.Bold }
                                        MouseArea {
                                            anchors.fill: parent
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: root.runWifi(["wifi-connect", modelData.ssid, pwInput.text || ""])
                                        }
                                    }

                                    Rectangle {
                                        Layout.fillWidth: true
                                        implicitHeight: 26
                                        radius: 7
                                        visible: modelData.saved
                                        color: root.withAlpha(root.cAccent, 0.18)
                                        Text { anchors.centerIn: parent; text: "QR & Pass"; color: root.cAccent; font.family: root.fSans; font.pixelSize: 10; font.weight: Font.DemiBold }
                                        MouseArea {
                                            anchors.fill: parent
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: root.showQr(modelData.ssid)
                                        }
                                    }

                                    Rectangle {
                                        Layout.fillWidth: true
                                        implicitHeight: 26
                                        radius: 7
                                        visible: modelData.saved
                                        color: root.withAlpha(root.cRed, 0.20)
                                        Text { anchors.centerIn: parent; text: "Forget"; color: root.cRed; font.family: root.fSans; font.pixelSize: 10; font.weight: Font.DemiBold }
                                        MouseArea {
                                            anchors.fill: parent
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: {
                                                root.expandedSsid = ""
                                                root.runWifi(["wifi-forget", modelData.ssid])
                                            }
                                        }
                                    }
                                }
                            }
                        }

                        MouseArea {
                            anchors.top: parent.top
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.rightMargin: 72
                            height: 40
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.expandedSsid = expanded ? "" : modelData.ssid
                        }
                    }
                }
            }
        }
    }
}
