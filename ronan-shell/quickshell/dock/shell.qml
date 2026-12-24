// Ronan Shell Dock (Quickshell / QtQuick)
// Clean, borderless, translucent macOS-style floating dock with drag-reorder and right-click menu.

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
    readonly property color cRed: "#e07a6f"

    // Borderless translucent macOS glass surfaces
    readonly property color cDockGlass: withAlpha(cBgDeep, 0.56)
    readonly property color cMenuGlass: withAlpha(cBgDeep, 0.92)
    readonly property color cTooltipBg: withAlpha(cBgDeep, 0.88)
    readonly property color cDivider: withAlpha(cText, 0.14)
    readonly property color cHoverPill: withAlpha(cText, 0.11)

    readonly property string fSans: "Departure Mono"
    readonly property string fMono: "Departure Mono"

    property var dockItems: []
    property string lastDockJson: ""
    property string hoveredName: ""
    property real hoveredCenterX: 0
    property bool showTooltip: false
    property int hoveredIdx: -99   // -1 = App Grid, 0..N-1 = dockItems

    // Drag-and-drop reorder state (for pinned items)
    property int dragIdx: -1
    property real dragOffsetX: 0
    property int dragTargetIdx: -1
    readonly property int pinnedCount: {
        let c = 0
        for (let i = 0; i < dockItems.length; i++) {
            if (dockItems[i].pinned) c++
        }
        return c
    }

    // Right-click context menu state
    property bool menuOpen: false
    property var menuItem: null
    property real menuAnchorX: 0

    function runCmd(cmd) {
        if (!cmd || cmd.length === 0) return
        execProc.command = ["bash", "-lc", cmd + " >/dev/null 2>&1 &"]
        execProc.running = true
    }

    function refreshDock(args) {
        dockMutateProc.command = ["python3", root.dockDir + "/dock_data.py"].concat(args || [])
        dockMutateProc.running = false
        dockMutateProc.running = true
    }

    Process {
        id: execProc
    }

    // Event-driven long-lived watcher (zero polling CPU)
    Process {
        id: dockWatchProc
        command: ["python3", root.dockDir + "/dock_data.py", "--watch"]
        running: true
        stdout: SplitParser {
            onRead: data => {
                if (root.dragIdx !== -1 || !data || data.trim().length === 0) return
                if (data === root.lastDockJson) return
                try {
                    const obj = JSON.parse(data)
                    if (obj && Array.isArray(obj.items)) {
                        root.lastDockJson = data
                        root.dockItems = obj.items
                    }
                } catch (e) {}
            }
        }
    }

    // One-shot mutator (--move / --pin / --unpin)
    Process {
        id: dockMutateProc
        property string buf: ""
        onStarted: buf = ""
        stdout: SplitParser {
            splitMarker: ""
            onRead: data => { dockMutateProc.buf += data }
        }
        onExited: {
            try {
                const obj = JSON.parse(buf)
                if (obj && Array.isArray(obj.items)) {
                    root.lastDockJson = buf
                    root.dockItems = obj.items
                }
            } catch (e) {}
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
            visible: opacity > 0.01 && !root.menuOpen && root.dragIdx === -1
            opacity: (root.showTooltip && root.hoveredName.length > 0 && !root.menuOpen && root.dragIdx === -1) ? 1.0 : 0.0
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

        // Main macOS-style translucent borderless pill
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
                    readonly property real targetScale: (root.hoveredIdx === -99 || root.dragIdx !== -1) ? 1.0 : (dist === 0 ? 1.28 : (dist === 1 ? 1.12 : 1.0))
                    readonly property real targetLift: (root.hoveredIdx === -99 || root.dragIdx !== -1) ? 0 : (dist === 0 ? -8 : (dist === 1 ? -3 : 0))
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
                        onClicked: {
                            root.menuOpen = false
                            root.runCmd("sh " + root.scriptsDir + "/quickshell-app-grid-toggle.sh home")
                        }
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

                // Pinned + Running Apps with smooth macOS wave magnification + drag reorder
                Repeater {
                    model: root.dockItems
                    delegate: Item {
                        id: appSlot
                        readonly property bool isDragged: root.dragIdx === index
                        readonly property int dist: (root.hoveredIdx === -99 || root.dragIdx !== -1) ? 99 : Math.abs(index - root.hoveredIdx)
                        readonly property real targetScale: isDragged ? 1.12 : (dist === 0 ? 1.32 : (dist === 1 ? 1.14 : (dist === 2 ? 1.05 : 1.0)))
                        readonly property real targetLift: isDragged ? -2 : (dist === 0 ? -9 : (dist === 1 ? -3.5 : (dist === 2 ? -1 : 0)))
                        readonly property real shiftX: {
                            if (root.dragIdx === -1 || isDragged || !modelData.pinned) return 0
                            if (root.dragIdx < root.dragTargetIdx && index > root.dragIdx && index <= root.dragTargetIdx) return -42
                            if (root.dragIdx > root.dragTargetIdx && index >= root.dragTargetIdx && index < root.dragIdx) return 42
                            return 0
                        }

                        z: isDragged ? 100 : 1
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
                            opacity: (appSlot.dist === 0 || appSlot.isDragged) ? 1.0 : 0.0
                            Behavior on opacity { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }
                        }

                        Item {
                            id: iconWrap
                            x: appSlot.isDragged ? (3 + root.dragOffsetX) : (3 + appSlot.shiftX)
                            y: 4 + appSlot.targetLift
                            width: 32
                            height: 32
                            scale: appSlot.targetScale

                            Behavior on x {
                                enabled: !appSlot.isDragged
                                NumberAnimation { duration: 140; easing.type: Easing.OutCubic }
                            }
                            Behavior on scale { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }
                            Behavior on y { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }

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
                            anchors.horizontalCenter: iconWrap.horizontalCenter
                            anchors.bottom: parent.bottom
                            anchors.bottomMargin: 2
                            width: modelData.focused ? 10 : 4
                            height: 4
                            radius: 2
                            visible: modelData.running && !appSlot.isDragged
                            color: modelData.focused ? root.cAccent : root.withAlpha(root.cText, 0.72)
                            Behavior on width { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                        }

                        MouseArea {
                            id: appMa
                            anchors.fill: parent
                            hoverEnabled: true
                            acceptedButtons: Qt.LeftButton | Qt.RightButton
                            cursorShape: appSlot.isDragged ? Qt.ClosedHandCursor : Qt.PointingHandCursor

                            property real pressX: 0
                            property bool dragging: false

                            onEntered: {
                                if (root.dragIdx === -1) {
                                    root.hoveredIdx = index
                                    const p = appSlot.mapToItem(dockWin.contentItem, appSlot.width / 2, 0)
                                    root.hoveredCenterX = p.x
                                    root.hoveredName = modelData.name || ""
                                    root.showTooltip = true
                                }
                            }
                            onExited: {
                                if (root.hoveredIdx === index && root.dragIdx === -1) {
                                    root.hoveredIdx = -99
                                    root.showTooltip = false
                                }
                            }
                            onPressed: mouse => {
                                if (mouse.button === Qt.LeftButton && modelData.pinned) {
                                    pressX = mouse.x
                                    dragging = false
                                }
                            }
                            onPositionChanged: mouse => {
                                if (!(mouse.buttons & Qt.LeftButton) || !modelData.pinned) return
                                const dx = mouse.x - pressX
                                if (!dragging && Math.abs(dx) > 7) {
                                    dragging = true
                                    root.menuOpen = false
                                    root.dragIdx = index
                                    root.dragTargetIdx = index
                                }
                                if (dragging && root.dragIdx === index) {
                                    const minDx = -index * 42
                                    const maxDx = Math.max(0, (root.pinnedCount - 1 - index) * 42)
                                    const clampedDx = Math.max(minDx, Math.min(maxDx, dx))
                                    root.dragOffsetX = clampedDx
                                    const rawTarget = Math.round(index + clampedDx / 42)
                                    root.dragTargetIdx = Math.max(0, Math.min(root.pinnedCount - 1, rawTarget))
                                }
                            }
                            onCanceled: {
                                if (dragging && root.dragIdx === index) {
                                    root.dragIdx = -1
                                    root.dragOffsetX = 0
                                    root.dragTargetIdx = -1
                                }
                                dragging = false
                            }
                            onReleased: mouse => {
                                if (dragging && root.dragIdx === index) {
                                    const src = root.dragIdx
                                    const dst = root.dragTargetIdx
                                    dragging = false
                                    root.dragIdx = -1
                                    root.dragOffsetX = 0
                                    root.dragTargetIdx = -1
                                    if (src !== dst && dst >= 0) {
                                        root.refreshDock(["--move", String(src), String(dst)])
                                    }
                                    return
                                }
                                dragging = false
                                if (mouse.button === Qt.RightButton) {
                                    const p = appSlot.mapToItem(dockWin.contentItem, appSlot.width / 2, 0)
                                    root.menuAnchorX = p.x
                                    root.menuItem = modelData
                                    root.menuOpen = !root.menuOpen || (root.menuItem && root.menuItem.id !== modelData.id)
                                    return
                                }
                                root.menuOpen = false
                                if (mouse.button === Qt.LeftButton) {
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

    // Borderless macOS-style right-click context menu PopupWindow
    PopupWindow {
        id: ctxPopup
        visible: root.menuOpen && root.menuItem !== null
        anchor.window: dockWin
        anchor.rect.x: Math.max(12, Math.min(dockWin.width - implicitWidth - 12, root.menuAnchorX - implicitWidth / 2))
        anchor.rect.y: dockWin.height - 54 - implicitHeight - 10
        implicitWidth: 184
        implicitHeight: ctxCol.implicitHeight + 12
        color: "transparent"

        Rectangle {
            anchors.fill: parent
            radius: 14
            color: root.cMenuGlass
            border.width: 0

            ColumnLayout {
                id: ctxCol
                anchors {
                    left: parent.left
                    right: parent.right
                    verticalCenter: parent.verticalCenter
                    margins: 6
                }
                spacing: 2

                Text {
                    Layout.fillWidth: true
                    Layout.leftMargin: 8
                    Layout.rightMargin: 8
                    Layout.topMargin: 2
                    Layout.bottomMargin: 4
                    text: root.menuItem ? (root.menuItem.name || "") : ""
                    color: root.cSub
                    font.family: root.fSans
                    font.pixelSize: 10
                    font.weight: Font.DemiBold
                    elide: Text.ElideRight
                }

                // New Window
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: 30
                    radius: 9
                    visible: root.menuItem && root.menuItem.exec && root.menuItem.exec.length > 0
                    color: nwMa.containsMouse ? root.cHoverPill : "transparent"
                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 10
                        anchors.rightMargin: 10
                        spacing: 8
                        Text { text: "󰏌"; color: root.cAccent; font.family: root.fMono; font.pixelSize: 13 }
                        Text { text: "New Window"; color: root.cText; font.family: root.fSans; font.pixelSize: 11; Layout.fillWidth: true }
                    }
                    MouseArea {
                        id: nwMa
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            const cmd = root.menuItem ? root.menuItem.exec : ""
                            root.menuOpen = false
                            root.runCmd(cmd)
                        }
                    }
                }

                // Pin / Unpin
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: 30
                    radius: 9
                    color: pinMa.containsMouse ? root.cHoverPill : "transparent"
                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 10
                        anchors.rightMargin: 10
                        spacing: 8
                        Text { text: (root.menuItem && root.menuItem.pinned) ? "󰐃" : "󰐃"; color: root.cSub; font.family: root.fMono; font.pixelSize: 13 }
                        Text {
                            text: (root.menuItem && root.menuItem.pinned) ? "Unpin from Dock" : "Pin to Dock"
                            color: root.cText
                            font.family: root.fSans
                            font.pixelSize: 11
                            Layout.fillWidth: true
                        }
                    }
                    MouseArea {
                        id: pinMa
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            const did = root.menuItem ? root.menuItem.id : ""
                            const isPinned = root.menuItem ? root.menuItem.pinned : false
                            root.menuOpen = false
                            if (did) root.refreshDock([isPinned ? "--unpin" : "--pin", did])
                        }
                    }
                }

                // Close Window
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: 30
                    radius: 9
                    visible: root.menuItem && root.menuItem.running && root.menuItem.win_id > 0
                    color: cwMa.containsMouse ? root.withAlpha(root.cRed, 0.20) : "transparent"
                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 10
                        anchors.rightMargin: 10
                        spacing: 8
                        Text { text: "󰅖"; color: root.cRed; font.family: root.fMono; font.pixelSize: 13 }
                        Text { text: "Close Window"; color: root.cRed; font.family: root.fSans; font.pixelSize: 11; Layout.fillWidth: true }
                    }
                    MouseArea {
                        id: cwMa
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            const wid = root.menuItem ? root.menuItem.win_id : 0
                            root.menuOpen = false
                            if (wid > 0) root.runCmd("niri msg action close-window --id " + wid)
                        }
                    }
                }

                // Dismiss
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: 26
                    radius: 8
                    color: clMa.containsMouse ? root.cHoverPill : "transparent"
                    Text {
                        anchors.centerIn: parent
                        text: "Cancel"
                        color: root.cSub
                        font.family: root.fSans
                        font.pixelSize: 10
                    }
                    MouseArea {
                        id: clMa
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.menuOpen = false
                    }
                }
            }
        }
    }
}
