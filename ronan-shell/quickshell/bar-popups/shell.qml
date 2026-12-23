// Ronan Shell Bar Popups (Quickshell / QtQuick)
// Compact vertical Volume (0-200%) & Wi-Fi (scan, connect, forget, QR) popups.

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
    readonly property color cBgSoft: palColor("surface_container_high", "#2a251e")
    readonly property color cText: palColor("on_surface", "#f5f1e6")
    readonly property color cSub: palColor("on_surface_variant", "#c4bba8")
    readonly property color cAccent: palColor("primary", "#f5bf56")
    readonly property color cOnAccent: palColor("on_primary", "#141210")
    readonly property color cGreen: "#8db580"
    readonly property color cRed: "#e07a6f"

    readonly property string fSans: "Adwaita Sans"
    readonly property string fMono: "JetBrainsMono Nerd Font Mono"

    property string mode: ""    // "" | "volume" | "wifi"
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

    function handleCommand(raw) {
        if (!raw) return
        const parts = raw.split("|")
        const target = parts[0] || ""
        if (target === "close" || target === root.mode) {
            root.mode = ""
            root.qrSvg = ""
            root.expandedSsid = ""
            return
        }
        root.mode = target
        root.qrSvg = ""
        root.wifiError = ""
        if (target === "volume") {
            runVol(["volume-state"])
        } else if (target === "wifi") {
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
        visible: root.mode === "volume"
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.namespace: "ronan-qs-volume-popup"
        exclusionMode: ExclusionMode.Ignore
        focusable: true
        color: "transparent"

        implicitWidth: 96
        implicitHeight: 288

        anchors {
            top: true
            right: true
        }
        margins {
            top: 34
            right: 176
        }

        Rectangle {
            anchors.fill: parent
            radius: 18
            color: root.withAlpha(root.cBgDeep, 0.94)
            border.width: 1
            border.color: root.withAlpha(root.cAccent, 0.24)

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

    // ==================== WI-FI POPUP (SCAN, CONNECT, FORGET, QR) ====================
    PanelWindow {
        id: wifiWin
        visible: root.mode === "wifi"
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.namespace: "ronan-qs-wifi-popup"
        exclusionMode: ExclusionMode.Ignore
        focusable: true
        color: "transparent"

        implicitWidth: 320
        implicitHeight: 420

        anchors {
            top: true
            right: true
        }
        margins {
            top: 34
            right: 48
        }

        Rectangle {
            anchors.fill: parent
            radius: 18
            color: root.withAlpha(root.cBgDeep, 0.95)
            border.width: 1
            border.color: root.withAlpha(root.cAccent, 0.24)

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 14
                spacing: 8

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
                        text: "Wi-Fi"
                        color: root.cText
                        font.family: root.fSans
                        font.pixelSize: 13
                        font.weight: Font.DemiBold
                        Layout.fillWidth: true
                    }

                    // Scan button
                    Rectangle {
                        implicitWidth: 56
                        implicitHeight: 24
                        radius: 8
                        color: root.cBgSoft
                        Text {
                            anchors.centerIn: parent
                            text: root.wifiScanning ? "..." : "Scan"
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
                        implicitWidth: 38
                        implicitHeight: 24
                        radius: 8
                        color: root.wifiEnabled ? root.cAccent : root.cBgSoft
                        Text {
                            anchors.centerIn: parent
                            text: root.wifiEnabled ? "ON" : "OFF"
                            color: root.wifiEnabled ? root.cOnAccent : root.cSub
                            font.family: root.fMono
                            font.pixelSize: 9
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
                        implicitWidth: 24
                        implicitHeight: 24
                        radius: 8
                        color: root.cBgSoft
                        Text { anchors.centerIn: parent; text: "󰅖"; color: root.cSub; font.family: root.fMono; font.pixelSize: 11 }
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.mode = ""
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

                // QR Code View (when requested)
                Rectangle {
                    Layout.fillWidth: true
                    visible: root.qrSvg.length > 0
                    radius: 12
                    color: root.cBgSoft
                    implicitHeight: qrCol.implicitHeight + 16

                    ColumnLayout {
                        id: qrCol
                        anchors.centerIn: parent
                        spacing: 6
                        Text {
                            Layout.alignment: Qt.AlignHCenter
                            text: "Wi-Fi QR: " + root.qrSsid
                            color: root.cAccent
                            font.family: root.fSans
                            font.pixelSize: 11
                            font.weight: Font.DemiBold
                        }
                        Rectangle {
                            Layout.alignment: Qt.AlignHCenter
                            width: 148
                            height: 148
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
                            font.pixelSize: 10
                        }
                        Rectangle {
                            Layout.alignment: Qt.AlignHCenter
                            implicitWidth: 72
                            implicitHeight: 24
                            radius: 8
                            color: root.withAlpha(root.cAccent, 0.20)
                            Text { anchors.centerIn: parent; text: "Tutup QR"; color: root.cAccent; font.family: root.fSans; font.pixelSize: 10 }
                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.qrSvg = "" }
                        }
                    }
                }

                // Network List
                ListView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    spacing: 5
                    model: root.wifiList

                    delegate: Rectangle {
                        width: ListView.view.width
                        readonly property bool expanded: root.expandedSsid === modelData.ssid
                        implicitHeight: netCol.implicitHeight + 12
                        radius: 11
                        color: modelData.in_use ? root.withAlpha(root.cAccent, 0.14) : root.cBgSoft
                        border.width: 1
                        border.color: modelData.in_use ? root.withAlpha(root.cAccent, 0.45) : "transparent"

                        ColumnLayout {
                            id: netCol
                            anchors {
                                left: parent.left
                                right: parent.right
                                verticalCenter: parent.verticalCenter
                                margins: 8
                            }
                            spacing: 6

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8
                                Text {
                                    text: modelData.signal >= 70 ? "󰤨" : (modelData.signal >= 40 ? "󰤥" : "󰤟")
                                    color: modelData.in_use ? root.cAccent : root.cSub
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
                                        font.pixelSize: 11
                                        font.weight: modelData.in_use ? Font.Bold : Font.Medium
                                        elide: Text.ElideRight
                                    }
                                    Text {
                                        text: (modelData.in_use ? "Connected" : (modelData.saved ? "Saved" : (modelData.security || "Open"))) + "  •  " + modelData.signal + "%"
                                        color: modelData.in_use ? root.cGreen : root.cSub
                                        font.family: root.fMono
                                        font.pixelSize: 9
                                    }
                                }

                                MouseArea {
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    cursorShape: Qt.PointingHandCursor
                                }
                            }

                            // Clickable header area
                            MouseArea {
                                Layout.fillWidth: true
                                implicitHeight: 2
                                visible: false
                            }

                            // Expanded actions: Connect / Password / Forget / QR
                            ColumnLayout {
                                Layout.fillWidth: true
                                visible: expanded
                                spacing: 6

                                TextField {
                                    id: pwInput
                                    Layout.fillWidth: true
                                    visible: !modelData.saved && !modelData.in_use && (modelData.security || "").length > 0
                                    placeholderText: "Password Wi-Fi..."
                                    echoMode: TextInput.Password
                                    color: root.cText
                                    font.family: root.fSans
                                    font.pixelSize: 11
                                    background: Rectangle {
                                        radius: 7
                                        color: root.cBgDeep
                                        border.width: 1
                                        border.color: root.withAlpha(root.cAccent, 0.35)
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 6

                                    Rectangle {
                                        Layout.fillWidth: true
                                        implicitHeight: 26
                                        radius: 7
                                        visible: !modelData.in_use
                                        color: root.cAccent
                                        Text { anchors.centerIn: parent; text: "Connect"; color: root.cOnAccent; font.family: root.fSans; font.pixelSize: 10; font.weight: Font.Bold }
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
                                        visible: modelData.saved || modelData.in_use
                                        color: root.withAlpha(root.cAccent, 0.18)
                                        Text { anchors.centerIn: parent; text: "QR Code"; color: root.cAccent; font.family: root.fSans; font.pixelSize: 10; font.weight: Font.DemiBold }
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
                                        visible: modelData.saved || modelData.in_use
                                        color: root.withAlpha(root.cRed, 0.20)
                                        Text { anchors.centerIn: parent; text: "Lupakan"; color: root.cRed; font.family: root.fSans; font.pixelSize: 10; font.weight: Font.DemiBold }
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
                            height: 40
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.expandedSsid = (root.expandedSsid === modelData.ssid) ? "" : modelData.ssid
                        }
                    }
                }
            }
        }
    }
}

