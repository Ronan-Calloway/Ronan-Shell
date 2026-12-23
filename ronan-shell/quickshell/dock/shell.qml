// Ronan Shell Dock (Quickshell / QtQuick)
// Clean, borderless, translucent macOS-style floating dock aligned with Warm Obsidian & Amber Glass.

import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Io
import Quickshell.Wayland

ShellRoot {
    id: root

    readonly property string palettePath: Quickshell.env("HOME") + "/.cache/ronan-shell/wallswitch-palette.json"
    readonly property string dockDir: Quickshell.env("HOME") + "/.config/ronan-shell/quickshell/dock"
    readonly property string scriptsDir: Quickshell.env("HOME") + "/.config/ronan-shell/scripts"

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
        } catch (e) {
            return ({})
        }
    }

    function palColor(key, fallback) {
        const v = root.pal ? root.pal[key] : undefined
        return (typeof v === "string" && v.length > 0) ? v : fallback
    }

    function withAlpha(c, alpha) {
        return Qt.rgba(c.r, c.g, c.b, alpha)
    }

    readonly property color cBgDeep: palColor("surface", "#141210")
    readonly property color cText: palColor("on_surface", "#f5f1e6")
    readonly property color cSub: palColor("on_surface_variant", "#c4bba8")
    readonly property color cAccent: palColor("primary", "#f5bf56")
    readonly property color cOnAccent: palColor("on_primary", "#141210")

    // Borderless translucent macOS glass surface
    readonly property color cDockGlass: withAlpha(cBgDeep, 0.56)
    readonly property color cTooltipBg: withAlpha(cBgDeep, 0.88)
    readonly property color cDivider: withAlpha(cText, 0.14)
    readonly property color cHoverPill: withAlpha(cText, 0.10)

    readonly property string fSans: "Adwaita Sans"
    readonly property string fMono: "JetBrainsMono Nerd Font Mono"

    property var dockItems: []
    property string lastDockJson: ""
    property string hoveredName: ""
    property real hoveredCenterX: 0
    property bool showTooltip: false
    property int hoveredIdx: -99   // -1 = App Grid, 0..N-1 = dockItems

    function runCmd(cmd) {
        if (!cmd || cmd.length === 0) return
        execProc.command = ["bash", "-lc", cmd + " >/dev/null 2>&1 &"]
        execProc.running = true
    }

    Process {
        id: execProc
    }

    Process {
        id: dockDataProc
        command: ["python3", root.dockDir + "/dock_data.py"]
        property string buf: ""
        onStarted: buf = ""
        stdout: SplitParser {
            splitMarker: ""
            onRead: data => { dockDataProc.buf += data }
        }
        onExited: (code, status) => {
            if (buf === root.lastDockJson) return
            try {
                const obj = JSON.parse(buf)
                if (obj && Array.isArray(obj.items)) {
                    root.lastDockJson = buf
                    root.dockItems = obj.items
                }
            } catch (e) {}
        }
    }

    Timer {
        interval: 900
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: {
            if (!dockDataProc.running) {
                dockDataProc.running = true
            }
        }
    }

    PanelWindow {
        id: dockWin
        WlrLayershell.layer: WlrLayer.Top
        WlrLayershell.namespace: "ronan-qs-dock"
        WlrLayershell.exclusionMode: ExclusionMode.Normal
        exclusiveZone: 66
        focusable: false
        color: "transparent"

        implicitWidth: Math.min(1500, dockPill.implicitWidth + 48)
        implicitHeight: 108

        anchors {
            bottom: true
        }
        margins {
            bottom: 8
        }

        // Floating macOS-style tooltip above hovered icon (borderless)
        Rectangle {
            id: tooltipPill
            visible: opacity > 0.01
            opacity: (root.showTooltip && root.hoveredName.length > 0) ? 1.0 : 0.0
            radius: 10
            color: root.cTooltipBg
            implicitWidth: tipText.implicitWidth + 18
            implicitHeight: 26
            x: Math.max(8, Math.min(parent.width - width - 8, root.hoveredCenterX - width / 2))
            y: (root.showTooltip && root.hoveredName.length > 0) ? 4 : 12

            Behavior on opacity { NumberAnimation { duration: 130; easing.type: Easing.OutCubic } }
            Behavior on x { NumberAnimation { duration: 110; easing.type: Easing.OutCubic } }
            Behavior on y { NumberAnimation { duration: 130; easing.type: Easing.OutCubic } }

            Text {
                id: tipText
                anchors.centerIn: parent
                text: root.hoveredName
                color: root.cText
                font.family: root.fSans
                font.pixelSize: 11
                font.weight: Font.Medium
            }
        }

        // Main macOS-style translucent borderless pill (fixed width during hover -> zero jitter)
        Rectangle {
            id: dockPill
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            radius: 22
            color: root.cDockGlass
            border.width: 0

            implicitWidth: dockRow.implicitWidth + 24
            implicitHeight: 54

            RowLayout {
                id: dockRow
                anchors.centerIn: parent
                spacing: 4

                // App Grid launcher icon
                Item {
                    id: gridBtn
                    readonly property int dist: Math.abs(-1 - root.hoveredIdx)
                    readonly property real targetScale: root.hoveredIdx === -99 ? 1.0 : (dist === 0 ? 1.28 : (dist === 1 ? 1.12 : 1.0))
                    readonly property real targetLift: root.hoveredIdx === -99 ? 0 : (dist === 0 ? -8 : (dist === 1 ? -3 : 0))
                    implicitWidth: 38
                    implicitHeight: 44

                    Rectangle {
                        anchors.centerIn: parent
                        anchors.verticalCenterOffset: gridBtn.targetLift
                        width: 34
                        height: 34
                        radius: 11
                        color: gridMa.containsMouse ? root.withAlpha(root.cAccent, 0.22) : "transparent"
                        scale: gridBtn.targetScale
                        Behavior on scale { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }
                        Behavior on anchors.verticalCenterOffset { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }
                        Behavior on color { ColorAnimation { duration: 140 } }

                        Text {
                            anchors.centerIn: parent
                            text: "󰀻"
                            color: gridMa.containsMouse ? root.cAccent : root.cText
                            font.family: root.fMono
                            font.pixelSize: 19
                        }
                    }

                    MouseArea {
                        id: gridMa
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onEntered: {
                            root.hoveredIdx = -1
                            const p = gridBtn.mapToItem(dockWin.contentItem, gridBtn.width / 2, 0)
                            root.hoveredCenterX = p.x
                            root.hoveredName = "Applications"
                            root.showTooltip = true
                        }
                        onExited: {
                            if (root.hoveredIdx === -1) {
                                root.hoveredIdx = -99
                                root.showTooltip = false
                            }
                        }
                        onClicked: root.runCmd("python3 " + root.scriptsDir + "/app-grid.py")
                    }
                }

                // Hairline divider
                Rectangle {
                    width: 1
                    height: 24
                    color: root.cDivider
                    Layout.leftMargin: 3
                    Layout.rightMargin: 3
                }

                // Pinned + Running Apps with smooth macOS wave magnification (no layout shift)
                Repeater {
                    model: root.dockItems
                    delegate: Item {
                        id: appSlot
                        readonly property int dist: root.hoveredIdx === -99 ? 99 : Math.abs(index - root.hoveredIdx)
                        readonly property real targetScale: dist === 0 ? 1.32 : (dist === 1 ? 1.14 : (dist === 2 ? 1.05 : 1.0))
                        readonly property real targetLift: dist === 0 ? -9 : (dist === 1 ? -3.5 : (dist === 2 ? -1 : 0))

                        implicitWidth: 38
                        implicitHeight: 46

                        // Subtle ambient glow under hovered icon
                        Rectangle {
                            anchors.horizontalCenter: parent.horizontalCenter
                            anchors.bottom: parent.bottom
                            anchors.bottomMargin: 6
                            width: 28
                            height: 12
                            radius: 6
                            color: root.withAlpha(root.cAccent, 0.28)
                            opacity: appSlot.dist === 0 ? 1.0 : 0.0
                            Behavior on opacity { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }
                        }

                        Item {
                            anchors.horizontalCenter: parent.horizontalCenter
                            anchors.top: parent.top
                            anchors.topMargin: 4 + appSlot.targetLift
                            width: 32
                            height: 32
                            scale: appSlot.targetScale

                            Behavior on scale { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }
                            Behavior on anchors.topMargin { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }

                            Image {
                                anchors.fill: parent
                                source: modelData.icon || ""
                                sourceSize.width: 96
                                sourceSize.height: 96
                                smooth: true
                                visible: (modelData.icon || "").length > 0
                            }

                            Rectangle {
                                anchors.fill: parent
                                radius: 9
                                color: root.cHoverPill
                                visible: !(modelData.icon || "").length > 0
                                Text {
                                    anchors.centerIn: parent
                                    text: "󰣆"
                                    color: root.cText
                                    font.family: root.fMono
                                    font.pixelSize: 16
                                }
                            }
                        }

                        // macOS-style running indicator dot
                        Rectangle {
                            anchors.horizontalCenter: parent.horizontalCenter
                            anchors.bottom: parent.bottom
                            anchors.bottomMargin: 2
                            width: modelData.focused ? 10 : 4
                            height: 4
                            radius: 2
                            visible: modelData.running
                            color: modelData.focused ? root.cAccent : root.withAlpha(root.cText, 0.72)
                            Behavior on width { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                        }

                        MouseArea {
                            id: appMa
                            anchors.fill: parent
                            hoverEnabled: true
                            acceptedButtons: Qt.LeftButton | Qt.RightButton
                            cursorShape: Qt.PointingHandCursor
                            onEntered: {
                                root.hoveredIdx = index
                                const p = appSlot.mapToItem(dockWin.contentItem, appSlot.width / 2, 0)
                                root.hoveredCenterX = p.x
                                root.hoveredName = modelData.name || ""
                                root.showTooltip = true
                            }
                            onExited: {
                                if (root.hoveredIdx === index) {
                                    root.hoveredIdx = -99
                                    root.showTooltip = false
                                }
                            }
                            onClicked: mouse => {
                                if (mouse.button === Qt.RightButton) {
                                    if (modelData.exec) root.runCmd(modelData.exec)
                                    return
                                }
                                if (modelData.running && modelData.win_id > 0) {
                                    root.runCmd("niri msg action focus-window --id " + modelData.win_id)
                                } else if (modelData.exec) {
                                    root.runCmd(modelData.exec)
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

