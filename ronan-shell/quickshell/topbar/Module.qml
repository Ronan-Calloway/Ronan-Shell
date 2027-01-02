// Ronan Shell Native Top Bar (Quickshell / QtQuick)
// Full Waybar replacement with visual parity across all 14 themes:
//   - golden-glass (12 themes): slanted 120° segmented trapezoid bar
//   - vector-hud / split-tone (Azure & Crimson Drake 8K): full-transparent frameless adaptive bar

import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Wayland
import Quickshell.Widgets

Scope {
    id: root

    required property var themeService
    required property var niriService
    required property var mediaService
    required property var systemService
    required property var desktopAppService
    required property var notificationService

    // Direct in-process toggles wired from shell.qml (zero process spawn!)
    property var onToggleDashboard: null
    property var onToggleQuickSettings: null
    property var onToggleBarPopup: null
    property var onToggleMenu: null

    readonly property bool splitTone: themeService.isSplitToneBar
    readonly property int barH: themeService.barHeight
    readonly property real segAlpha: Math.max(0.55, Math.min(0.97, themeService.barOpacity + 0.14))
    readonly property color segSurf: themeService.withAlpha(themeService.bgSurface, segAlpha)
    readonly property color segCard: themeService.withAlpha(themeService.bgCard, segAlpha)
    readonly property color chipDark: Qt.rgba(0.039, 0.047, 0.071, 0.74)

    // Clock text updated once per second
    property string clockText: ""
    function updateClock() {
        const d = new Date()
        const days = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
        const mons = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        let h = d.getHours()
        const ampm = h >= 12 ? "PM" : "AM"
        h = h % 12
        if (h === 0) h = 12
        const hh = h < 10 ? ("0" + h) : String(h)
        const mm = d.getMinutes() < 10 ? ("0" + d.getMinutes()) : String(d.getMinutes())
        const dd = d.getDate() < 10 ? ("0" + d.getDate()) : String(d.getDate())
        root.clockText = days[d.getDay()] + " " + dd + " " + mons[d.getMonth()] + " · " + hh + ":" + mm + " " + ampm
    }

    Timer {
        interval: 1000
        running: themeService.barEnabled
        repeat: true
        onTriggered: root.updateClock()
    }
    Component.onCompleted: updateClock()

    // Global media snapshot
    readonly property var mediaSnap: mediaService.snapshot(mediaService.globalPlayer)
    readonly property bool hasMedia: Boolean(mediaSnap && mediaSnap.id && mediaSnap.id.length > 0)
    readonly property bool mediaPlaying: hasMedia && mediaSnap.status === "Playing"

    function fmtMmSs(secs) {
        const s = Math.max(0, Math.floor(Number(secs) || 0))
        const m = Math.floor(s / 60)
        const r = s % 60
        return m + ":" + (r < 10 ? "0" + r : String(r))
    }

    function fmtNetShort(bps) {
        const v = Math.max(0, Number(bps) || 0)
        if (v >= 1073741824) return (v / 1073741824).toFixed(1) + "G/s"
        if (v >= 1048576) return (v / 1048576).toFixed(1) + "M/s"
        if (v >= 1024) return Math.round(v / 1024) + "K/s"
        return Math.round(v) + "B/s"
    }

    function progressBarStr(pos, len) {
        const width = 8
        if (!len || len <= 0) return "────────"
        const filled = Math.max(0, Math.min(width, Math.round(width * (pos / len))))
        let out = ""
        for (let i = 0; i < width; i++) out += (i < filled ? "━" : "─")
        return out
    }

    function triggerDashboard() {
        if (root.onToggleDashboard) root.onToggleDashboard()
    }
    function triggerQuickSettings() {
        if (root.onToggleQuickSettings) root.onToggleQuickSettings()
    }
    function triggerBarPopup(mode) {
        if (root.onToggleBarPopup) root.onToggleBarPopup(mode)
    }
    function triggerMenu(kind) {
        if (root.onToggleMenu) root.onToggleMenu(kind)
    }

    // Slanted 120° vector trapezoid edge cap (exact parity with Waybar linear-gradient 120deg)
    component SlantCap: Canvas {
        property color fillColor: "transparent"
        property bool leading: true  // true = top-right to bottom-left fill (in), false = left fill (out)
        width: root.splitTone ? 4 : 12
        height: root.barH
        onFillColorChanged: requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            const ctx = getContext("2d")
            ctx.clearRect(0, 0, width, height)
            if (root.splitTone || fillColor.a <= 0.001) return
            ctx.fillStyle = fillColor
            ctx.beginPath()
            if (leading) {
                ctx.moveTo(width, 0)
                ctx.lineTo(width, height)
                ctx.lineTo(0, height)
            } else {
                ctx.moveTo(0, 0)
                ctx.lineTo(width, 0)
                ctx.lineTo(0, height)
            }
            ctx.closePath()
            ctx.fill()
        }
    }

    // Hover tooltip banner
    property string hoverTip: ""
    property real hoverTipX: 0

    PanelWindow {
        id: barWin
        visible: themeService.barEnabled
        WlrLayershell.namespace: "ronan-topbar"
        WlrLayershell.layer: WlrLayer.Top
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
        exclusiveZone: visible ? root.barH : 0
        color: "transparent"

        anchors {
            top: themeService.barPosition === "top"
            bottom: themeService.barPosition === "bottom"
            left: true
            right: true
        }
        implicitHeight: root.barH

        Item {
            anchors.fill: parent

            // ==================== LEFT MODULES ====================
            Row {
                id: leftRow
                anchors.left: parent.left
                anchors.verticalCenter: parent.verticalCenter
                height: root.barH
                spacing: 0

                // --- Segment 0: Accent APPS button ---
                Rectangle {
                    height: root.barH
                    width: appsTxt.implicitWidth + 20
                    color: root.splitTone ? "transparent"
                        : (appsMa.containsMouse ? themeService.tertiary : themeService.accent)
                    Behavior on color { ColorAnimation { duration: 120 } }

                    Text {
                        id: appsTxt
                        anchors.centerIn: parent
                        text: "󰣇  APPS"
                        color: root.splitTone
                            ? (appsMa.containsMouse ? themeService.secondary : themeService.accent)
                            : themeService.onAccent
                        font.family: themeService.fontMono
                        font.pixelSize: 10
                        font.weight: Font.ExtraBold
                        font.letterSpacing: 0.5
                    }
                    Rectangle {
                        visible: root.splitTone && appsMa.containsMouse
                        anchors.bottom: parent.bottom
                        anchors.left: parent.left
                        anchors.right: parent.right
                        height: 2
                        color: themeService.accent
                    }
                    MouseArea {
                        id: appsMa
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.triggerMenu("launcher")
                    }
                }
                SlantCap { leading: false; fillColor: appsMa.containsMouse ? themeService.tertiary : themeService.accent }

                Item { width: root.splitTone ? 4 : 2; height: 1 }

                // --- Segment 1: BSD Pill only (no DB / Nix / Kali) ---
                readonly property bool anyContainerPill: themeService.showBsdApps && systemService.bsdAvailable

                SlantCap { visible: leftRow.anyContainerPill; leading: true; fillColor: root.segSurf }
                Rectangle {
                    visible: leftRow.anyContainerPill
                    height: root.barH
                    width: bsdTxt.implicitWidth + 16
                    color: root.splitTone ? "transparent" : root.segSurf

                    Text {
                        id: bsdTxt
                        anchors.centerIn: parent
                        text: systemService.bsdLabel
                        color: bsdMa.containsMouse ? themeService.accent
                            : (systemService.bsdRunning ? themeService.secondary : themeService.muted)
                        font.family: themeService.fontMono
                        font.pixelSize: 10
                        font.weight: Font.DemiBold
                    }
                    MouseArea {
                        id: bsdMa
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.triggerMenu("bsd-launcher")
                    }
                }
                SlantCap { visible: leftRow.anyContainerPill; leading: false; fillColor: root.segSurf }

                Item { visible: leftRow.anyContainerPill; width: 2; height: 1 }

                // --- Segment 2: Niri Workspaces (native NiriService!) ---
                SlantCap { visible: themeService.showWorkspaces; leading: true; fillColor: root.segCard }
                Rectangle {
                    visible: themeService.showWorkspaces
                    height: root.barH
                    width: Math.max(28, wsRow.implicitWidth + 10)
                    color: root.splitTone ? "transparent" : root.segCard

                    MouseArea {
                        anchors.fill: parent
                        acceptedButtons: Qt.NoButton
                        onWheel: (wheel) => {
                            if (wheel.angleDelta.y > 0) niriService.focusWorkspaceUp()
                            else if (wheel.angleDelta.y < 0) niriService.focusWorkspaceDown()
                        }
                    }

                    Row {
                        id: wsRow
                        anchors.centerIn: parent
                        spacing: 4
                        Repeater {
                            model: niriService.workspaces
                            delegate: Rectangle {
                                readonly property bool isFocused: Boolean(modelData.is_focused || modelData.is_active)
                                readonly property bool isUrgent: Boolean(modelData.is_urgent)
                                width: Math.max(20, wsLbl.implicitWidth + 12)
                                height: root.barH - 6
                                radius: root.splitTone ? 3 : 5
                                border.width: root.splitTone ? 1 : 0
                                border.color: isFocused ? themeService.accent : Qt.rgba(1, 1, 1, 0.18)
                                color: isUrgent ? themeService.red
                                    : isFocused ? themeService.accent
                                    : wsMa.containsMouse ? themeService.withAlpha(themeService.accent, 0.28)
                                    : (root.splitTone ? Qt.rgba(0.039, 0.047, 0.071, 0.50) : themeService.withAlpha(themeService.accent, 0.12))
                                Behavior on color { ColorAnimation { duration: 120 } }

                                Text {
                                    id: wsLbl
                                    anchors.centerIn: parent
                                    text: String(modelData.idx || (index + 1))
                                    color: (isFocused || isUrgent) ? themeService.onAccent
                                        : (wsMa.containsMouse ? themeService.textBright : (root.splitTone ? "#eef3fb" : themeService.subtext))
                                    font.family: themeService.fontMono
                                    font.pixelSize: 10
                                    font.weight: Font.Bold
                                }
                                MouseArea {
                                    id: wsMa
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: niriService.focusWorkspace(modelData.idx || (index + 1))
                                }
                            }
                        }
                    }
                }
                SlantCap { visible: themeService.showWorkspaces; leading: false; fillColor: root.segCard }

                Item { width: 2; height: 1 }

                // --- Segment 4: Compact Native Media Player (shared MediaService!) ---
                SlantCap { visible: root.hasMedia; leading: true; fillColor: root.segSurf }
                Rectangle {
                    visible: root.hasMedia
                    height: root.splitTone ? (root.barH - 4) : root.barH
                    anchors.verticalCenter: parent.verticalCenter
                    radius: root.splitTone ? 4 : 0
                    border.width: root.splitTone ? 1 : 0
                    border.color: Qt.rgba(1, 1, 1, 0.15)
                    width: mediaRow.implicitWidth + 12
                    color: root.splitTone ? root.chipDark : root.segSurf

                    Row {
                        id: mediaRow
                        anchors.centerIn: parent
                        spacing: 6

                        Text {
                            text: "󰒮"
                            color: prevMa.containsMouse ? themeService.accent : themeService.text
                            font.family: themeService.fontMono; font.pixelSize: 11
                            anchors.verticalCenter: parent.verticalCenter
                            MouseArea {
                                id: prevMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                onClicked: mediaService.action(mediaService.globalPlayer, "previous")
                            }
                        }
                        Text {
                            text: root.mediaPlaying ? "󰏤" : "󰐊"
                            color: themeService.accent
                            font.family: themeService.fontMono; font.pixelSize: 12; font.weight: Font.Bold
                            anchors.verticalCenter: parent.verticalCenter
                            MouseArea {
                                anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                onClicked: mediaService.action(mediaService.globalPlayer, "play-pause")
                            }
                        }
                        Text {
                            text: "󰒭"
                            color: nextMa.containsMouse ? themeService.accent : themeService.text
                            font.family: themeService.fontMono; font.pixelSize: 11
                            anchors.verticalCenter: parent.verticalCenter
                            MouseArea {
                                id: nextMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                onClicked: mediaService.action(mediaService.globalPlayer, "next")
                            }
                        }
                        Text {
                            readonly property string lm: root.mediaSnap.loop || "None"
                            text: lm === "Track" ? "󰑘" : (lm === "Playlist" ? "󰑖" : "󰑗")
                            color: lm !== "None" ? themeService.tertiary : themeService.dim
                            font.family: themeService.fontMono; font.pixelSize: 11
                            anchors.verticalCenter: parent.verticalCenter
                            MouseArea {
                                anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                onClicked: mediaService.action(mediaService.globalPlayer, "loop")
                            }
                        }
                        Text {
                            text: root.progressBarStr(root.mediaSnap.position, root.mediaSnap.length) + "  " +
                                  root.fmtMmSs(root.mediaSnap.position) +
                                  (root.mediaSnap.length > 0 ? ("/" + root.fmtMmSs(root.mediaSnap.length)) : "")
                            color: root.mediaPlaying ? themeService.accent : themeService.subtextHi
                            font.family: themeService.fontMono; font.pixelSize: 10; font.weight: Font.DemiBold
                            anchors.verticalCenter: parent.verticalCenter
                            MouseArea {
                                anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                onClicked: root.triggerDashboard()
                            }
                        }
                    }
                }
                SlantCap { visible: root.hasMedia; leading: false; fillColor: root.segSurf }
            }

            // ==================== CENTER MODULE: CLOCK ====================
            Row {
                visible: themeService.showClock
                anchors.centerIn: parent
                height: root.barH
                spacing: 0

                SlantCap { leading: true; fillColor: root.segSurf }
                Rectangle {
                    height: root.splitTone ? (root.barH - 4) : root.barH
                    anchors.verticalCenter: parent.verticalCenter
                    radius: root.splitTone ? 4 : 0
                    border.width: root.splitTone ? 1 : 0
                    border.color: Qt.rgba(1, 1, 1, 0.14)
                    width: clockLbl.implicitWidth + 20
                    color: root.splitTone ? root.chipDark : root.segSurf

                    Text {
                        id: clockLbl
                        anchors.centerIn: parent
                        text: root.clockText
                        color: clockMa.containsMouse ? themeService.accent : themeService.textBright
                        font.family: themeService.fontMono
                        font.pixelSize: 10
                        font.weight: Font.DemiBold
                    }
                    MouseArea {
                        id: clockMa
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.triggerDashboard()
                    }
                }
                SlantCap { leading: false; fillColor: root.segSurf }
            }

            // ==================== RIGHT MODULES ====================
            Row {
                id: rightRow
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                height: root.barH
                spacing: 0

                // --- Segment 3: Native Taskbar (NiriService.windows + DesktopAppService icons!) ---
                readonly property bool hasWindows: niriService.windows.length > 0
                SlantCap { visible: rightRow.hasWindows; leading: true; fillColor: root.segCard }
                Rectangle {
                    visible: rightRow.hasWindows
                    height: root.barH
                    width: Math.min(240, taskRow.implicitWidth + 10)
                    color: root.splitTone ? "transparent" : root.segCard
                    clip: true

                    Row {
                        id: taskRow
                        anchors.centerIn: parent
                        spacing: 2
                        Repeater {
                            model: niriService.windows.slice(0, 10)
                            delegate: Rectangle {
                                readonly property bool focused: Boolean(modelData.is_focused)
                                readonly property var entry: desktopAppService.resolveEntry(modelData.app_id)
                                readonly property string ico: desktopAppService.resolveIcon(entry ? entry.icon : "", modelData.app_id)
                                width: 22
                                height: root.barH - 4
                                radius: 4
                                color: focused ? themeService.withAlpha(themeService.accent, 0.28)
                                    : (tbMa.containsMouse ? themeService.withAlpha(themeService.accent, 0.18) : "transparent")

                                Image {
                                    anchors.centerIn: parent
                                    width: 14; height: 14
                                    source: parent.ico
                                    sourceSize: Qt.size(28, 28)
                                    smooth: true
                                    mipmap: true
                                    fillMode: Image.PreserveAspectFit
                                }
                                Rectangle {
                                    visible: parent.focused
                                    anchors.bottom: parent.bottom
                                    anchors.horizontalCenter: parent.horizontalCenter
                                    width: 12; height: 2; radius: 1
                                    color: themeService.accent
                                }
                                MouseArea {
                                    id: tbMa
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    acceptedButtons: Qt.LeftButton | Qt.MiddleButton
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: (m) => {
                                        if (m.button === Qt.MiddleButton) niriService.closeWindow(modelData.id)
                                        else niriService.focusWindow(modelData.id)
                                    }
                                }
                            }
                        }
                    }
                }
                SlantCap { visible: rightRow.hasWindows; leading: false; fillColor: root.segCard }

                Item { visible: rightRow.hasWindows; width: 2; height: 1 }

                // --- Right Segment 1: Sysinfo / Volume / BT / Battery / Network ---
                SlantCap { leading: true; fillColor: root.segSurf }
                Rectangle {
                    height: root.splitTone ? (root.barH - 4) : root.barH
                    anchors.verticalCenter: parent.verticalCenter
                    radius: root.splitTone ? 4 : 0
                    border.width: root.splitTone ? 1 : 0
                    border.color: Qt.rgba(1, 1, 1, 0.14)
                    width: statRow.implicitWidth + 12
                    color: root.splitTone ? root.chipDark : root.segSurf

                    Row {
                        id: statRow
                        anchors.centerIn: parent
                        spacing: 10

                        // Sysinfo (CPU / RAM / Temp)
                        Text {
                            visible: themeService.showSysmon
                            anchors.verticalCenter: parent.verticalCenter
                            text: "󰻠 " + systemService.cpuPct + "% 󰍛 " + systemService.ramPct + "%" +
                                  (systemService.cpuTemp > 0 ? (" 󰔏 " + systemService.cpuTemp + "°C") : "")
                            color: sysMa.containsMouse ? themeService.accent
                                : (systemService.cpuTemp >= 82 ? themeService.red
                                : (systemService.cpuTemp >= 70 ? themeService.accent : themeService.subtextHi))
                            font.family: themeService.fontMono; font.pixelSize: 10; font.weight: Font.DemiBold
                            MouseArea {
                                id: sysMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                onClicked: root.triggerDashboard()
                            }
                        }

                        // Native PipeWire Volume
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            readonly property string volIco: systemService.volumeMuted ? "󰝟"
                                : (systemService.volumePct >= 66 ? "󰕾" : (systemService.volumePct >= 30 ? "󰖀" : "󰕿"))
                            text: systemService.volumeMuted ? "󰝟 Muted" : (volIco + " " + systemService.volumePct + "%")
                            color: systemService.volumeMuted ? themeService.dim : themeService.accent
                            font.family: themeService.fontMono; font.pixelSize: 10; font.weight: Font.DemiBold
                            MouseArea {
                                anchors.fill: parent
                                hoverEnabled: true
                                acceptedButtons: Qt.LeftButton | Qt.RightButton
                                cursorShape: Qt.PointingHandCursor
                                onClicked: (m) => {
                                    if (m.button === Qt.RightButton) systemService.toggleMute()
                                    else root.triggerBarPopup("volume")
                                }
                                onWheel: (wheel) => {
                                    if (wheel.angleDelta.y > 0) systemService.adjustVolume(5)
                                    else if (wheel.angleDelta.y < 0) systemService.adjustVolume(-5)
                                }
                            }
                        }

                        // Native Bluetooth
                        Text {
                            visible: systemService.btAvailable
                            anchors.verticalCenter: parent.verticalCenter
                            text: !systemService.btEnabled ? "󰂲"
                                : (systemService.btConnectedName.length > 0 ? ("󰂱 " + systemService.btConnectedName.slice(0, 12)) : "󰂯")
                            color: btMa.containsMouse ? themeService.accent
                                : (systemService.btConnectedName.length > 0 ? themeService.tertiary : themeService.subtext)
                            font.family: themeService.fontMono; font.pixelSize: 10; font.weight: Font.DemiBold
                            MouseArea {
                                id: btMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                onClicked: root.triggerQuickSettings()
                            }
                        }

                        // Native UPower Battery
                        Text {
                            visible: systemService.hasBattery
                            anchors.verticalCenter: parent.verticalCenter
                            readonly property string batIco: systemService.batteryCharging ? "󰂄"
                                : systemService.batteryPlugged ? "󰚥"
                                : (["󰁺","󰁻","󰁼","󰁽","󰁾","󰁿","󰂀","󰂁","󰂂","󰁹"][Math.min(9, Math.floor(systemService.batteryPct / 10))] || "󰁹")
                            text: batIco + " " + systemService.batteryPct + "%"
                            color: batMa.containsMouse ? themeService.accent
                                : (!systemService.batteryCharging && systemService.batteryPct <= 15 ? themeService.red
                                : (!systemService.batteryCharging && systemService.batteryPct <= 30 ? themeService.accent : themeService.green))
                            font.family: themeService.fontMono; font.pixelSize: 10; font.weight: Font.DemiBold
                            MouseArea {
                                id: batMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                onClicked: root.triggerQuickSettings()
                            }
                        }

                        // Native Networking (Wi-Fi / Wired icon + live speed — no SSID text)
                        Item {
                            anchors.verticalCenter: parent.verticalCenter
                            implicitWidth: netInnerRow.implicitWidth
                            implicitHeight: netInnerRow.implicitHeight

                            Row {
                                id: netInnerRow
                                anchors.centerIn: parent
                                spacing: 5
                                Text {
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: systemService.networkIcon
                                    color: netMa.containsMouse ? themeService.accent
                                        : (systemService.networkOnline ? themeService.green : themeService.red)
                                    font.family: themeService.fontMono; font.pixelSize: 12; font.weight: Font.DemiBold
                                }
                                Text {
                                    visible: systemService.networkOnline
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: "↓" + root.fmtNetShort(systemService.rxBytesPerSec) +
                                          " ↑" + root.fmtNetShort(systemService.txBytesPerSec)
                                    color: netMa.containsMouse ? themeService.accent : themeService.subtextHi
                                    font.family: themeService.fontMono; font.pixelSize: 10; font.weight: Font.DemiBold
                                }
                            }
                            MouseArea {
                                id: netMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                onClicked: root.triggerBarPopup("wifi")
                            }
                        }
                    }
                }
                SlantCap { leading: false; fillColor: root.segSurf }

                Item { width: 2; height: 1 }

                // --- Right Segment 2: Avatar + Quick Settings Chevron (+ Notification badge) ---
                SlantCap { leading: true; fillColor: root.segCard }
                Rectangle {
                    height: root.barH
                    width: qsRow.implicitWidth + 14
                    color: root.splitTone ? "transparent" : root.segCard

                    Row {
                        id: qsRow
                        anchors.centerIn: parent
                        spacing: 6

                        Image {
                            id: barAvatarImg
                            width: 20; height: 20
                            anchors.verticalCenter: parent.verticalCenter
                            readonly property real dpr: (barWin.screen && barWin.screen.devicePixelRatio > 0)
                                ? barWin.screen.devicePixelRatio : 1.25
                            source: themeService.avatarCircleUrl + "?v=" + themeService.avatarRev
                            sourceSize: Qt.size(Math.round(width * dpr), Math.round(height * dpr))
                            fillMode: Image.PreserveAspectFit
                            smooth: true
                            mipmap: false
                            antialiasing: true
                            cache: true
                        }

                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            text: notificationService.dnd ? "󰂛" : "󰅀"
                            color: qsMa.containsMouse ? themeService.tertiary : themeService.accent
                            font.family: themeService.fontMono
                            font.pixelSize: 11
                            font.weight: Font.Bold
                        }
                    }
                    MouseArea {
                        id: qsMa
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.triggerQuickSettings()
                    }
                }
            }
        }
    }
}

