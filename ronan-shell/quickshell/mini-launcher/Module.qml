// Ronan Shell Minimalist Mod+Space Launcher (Quickshell / QtQuick)
// Clean Warm Obsidian & Amber Glass: Wallpaper photo + Search + App List.

import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Widgets

Scope {
    id: root

    property var desktopAppService: null

    readonly property string homeDir: Quickshell.env("HOME") || ""
    readonly property string palettePath: homeDir + "/.cache/ronan-shell/wallswitch-palette.json"
    readonly property string wallpaperPtrPath: homeDir + "/.config/ronan-shell/current-wallpaper"

    FileView {
        id: paletteFile
        path: root.palettePath
        watchChanges: true
        blockLoading: true
        printErrors: false
        onFileChanged: reload()
    }

    FileView {
        id: wallpaperFile
        path: root.wallpaperPtrPath
        watchChanges: true
        blockLoading: true
        printErrors: false
        onFileChanged: reload()
    }

    FileView {
        id: appsReloadFile
        path: (Quickshell.env("XDG_RUNTIME_DIR") || "/tmp") + "/ronan-shell/qs-apps-reload.stamp"
        watchChanges: true
        blockLoading: false
        printErrors: false
        onFileChanged: {
            reload()
            root.loaded = false
            root.loadApps()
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

    readonly property string wallpaperUrl: {
        const raw = (wallpaperFile.text() || "").trim()
        if (!raw) return ""
        return raw.indexOf("file://") === 0 ? raw : ("file://" + raw)
    }

    function palColor(key, fallback) {
        const v = root.pal ? root.pal[key] : undefined
        return (typeof v === "string" && v.length > 0) ? v : fallback
    }

    function withAlpha(c, a) {
        return Qt.rgba(c.r, c.g, c.b, a)
    }

    readonly property color cBgDeep: palColor("surface", "#141210")
    readonly property color cBgCard: palColor("surface_container", "#1d1a16")
    readonly property color cBgSoft: palColor("surface_container_high", "#2a251e")
    readonly property color cText: palColor("on_surface", "#f5f1e6")
    readonly property color cSub: palColor("on_surface_variant", "#c4bba8")
    readonly property color cMuted: "#968c7a"
    readonly property color cAccent: palColor("primary", "#f5bf56")
    readonly property color cOnAccent: palColor("on_primary", "#141210")
    readonly property color cOutline: palColor("outline", "#524738")

    readonly property string fSans: "Departure Mono"
    readonly property string fMono: "Departure Mono"

    property bool opened: false
    property bool animClosing: false
    property real animProgress: 0.0
    property string searchQuery: ""
    property int selectedIndex: 0
    property var _fallbackApps: []
    readonly property var allApps: desktopAppService ? desktopAppService.allApps : _fallbackApps
    property bool loaded: Boolean(desktopAppService)

    Behavior on animProgress {
        NumberAnimation {
            duration: root.animClosing ? 140 : 190
            easing.type: root.animClosing ? Easing.InCubic : Easing.OutCubic
        }
    }

    onAnimProgressChanged: {
        if (animClosing && animProgress <= 0.01) animClosing = false
    }

    readonly property var filteredApps: {
        const q = searchQuery.trim().toLowerCase()
        if (!q) return allApps
        const exact = []
        const starts = []
        const partial = []
        for (let i = 0; i < allApps.length; i++) {
            const a = allApps[i]
            const nm = (a.name || "").toLowerCase()
            const sub = (a.sub || "").toLowerCase()
            if (nm === q) exact.push(a)
            else if (nm.indexOf(q) === 0) starts.push(a)
            else if (nm.indexOf(q) !== -1 || sub.indexOf(q) !== -1) partial.push(a)
        }
        return exact.concat(starts, partial).slice(0, 80)
    }

    function openLauncher() {
        if (opened && !animClosing) {
            closeLauncher()
            return
        }
        searchQuery = ""
        selectedIndex = 0
        animClosing = false
        opened = true
        animProgress = 1.0
        focusTimer.restart()
        if (!loaded) loadApps()
    }

    function closeLauncher() {
        if (!opened && !animClosing) return
        opened = false
        animClosing = true
        animProgress = 0.0
        searchQuery = ""
    }

    function loadApps() {
        if (root.desktopAppService) {
            root.desktopAppService.ensureAllApps()
            root.loaded = true
            return
        }
        if (appsProc.running) return
        appsProc.command = ["python3", Qt.resolvedUrl("apps_list.py").toString().replace(/^file:\/\//, "")]
        appsProc.running = true
    }

    function launchSelected() {
        if (filteredApps.length === 0) return
        const idx = Math.max(0, Math.min(selectedIndex, filteredApps.length - 1))
        launchApp(filteredApps[idx])
    }

    function launchApp(app) {
        if (!app || !app.exec) return
        const cmd = app.terminal
            ? ["kitty", "-e", "sh", "-c", app.exec]
            : ["sh", "-c", "nohup " + app.exec + " >/dev/null 2>&1 &"]
        launchProc.command = cmd
        launchProc.running = false
        launchProc.running = true
        closeLauncher()
    }

    IpcHandler {
        target: "minilauncher"
        function toggle(): void { root.openLauncher() }
        function hide(): void { root.closeLauncher() }
        function isOpen(): string { return root.opened ? "1" : "0" }
    }

    Timer {
        interval: 300
        running: true
        repeat: false
        onTriggered: root.loadApps()
    }

    Timer {
        id: focusTimer
        interval: 30
        repeat: false
        onTriggered: { if (root.opened) searchInput.forceActiveFocus() }
    }

    Process {
        id: appsProc
        property string buf: ""
        onStarted: buf = ""
        stdout: SplitParser {
            splitMarker: ""
            onRead: chunk => { appsProc.buf += chunk }
        }
        onExited: code => {
            if (code !== 0 || !appsProc.buf) return
            try {
                const parsed = JSON.parse(appsProc.buf)
                if (Array.isArray(parsed)) {
                    root._fallbackApps = parsed
                    root.loaded = true
                }
            } catch (e) {}
        }
    }

    Process { id: launchProc }

    PanelWindow {
        visible: root.opened || root.animClosing
        anchors { top: true; bottom: true; left: true; right: true }
        color: "transparent"
        WlrLayershell.namespace: "ronan-qs-mini-launcher"
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.exclusionMode: ExclusionMode.Ignore
        WlrLayershell.keyboardFocus: root.opened ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        BackgroundEffect.blurRegion: Region {
            item: launcherCard
            radius: launcherCard.radius
        }

        Rectangle {
            anchors.fill: parent
            color: Qt.rgba(0.04, 0.035, 0.03, 0.16 * root.animProgress)
            MouseArea {
                anchors.fill: parent
                onClicked: root.closeLauncher()
            }
        }

        Rectangle {
            id: launcherCard
            width: Math.min(parent.width - 48, 700)
            height: Math.min(parent.height - 96, 430)
            anchors.centerIn: parent
            radius: 22
            color: root.withAlpha(root.cBgDeep, 0.58)
            border.width: 1
            border.color: root.withAlpha(root.cAccent, 0.30)
            opacity: root.animProgress
            scale: 0.95 + 0.05 * root.animProgress
            transform: Translate { y: (1.0 - root.animProgress) * 14 }
            clip: true

            MouseArea { anchors.fill: parent }

            RowLayout {
                anchors.fill: parent
                anchors.margins: 16
                spacing: 14

                // Left: Clean Wallpaper Photo Card
                ClippingWrapperRectangle {
                    Layout.preferredWidth: 228
                    Layout.minimumWidth: 228
                    Layout.maximumWidth: 228
                    Layout.fillHeight: true
                    radius: 16
                    color: root.withAlpha(root.cBgCard, 0.5)
                    border.width: 1
                    border.color: root.withAlpha(root.cAccent, 0.22)

                    Item {
                        implicitWidth: 228
                        implicitHeight: 398
                        Image {
                            anchors.fill: parent
                            source: root.wallpaperUrl
                            sourceSize.width: 560
                            sourceSize.height: 800
                            fillMode: Image.PreserveAspectCrop
                            smooth: true
                            asynchronous: true
                        }
                    }
                }

                // Right: Search Bar + Minimalist App List
                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    spacing: 10

                    Rectangle {
                        Layout.fillWidth: true
                        height: 40
                        radius: 14
                        color: root.withAlpha(root.cBgSoft, 0.62)
                        border.width: 1
                        border.color: searchInput.activeFocus ? root.cAccent : root.withAlpha(root.cOutline, 0.45)

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 14
                            anchors.rightMargin: 12
                            spacing: 8

                            Text {
                                text: ""
                                color: searchInput.activeFocus ? root.cAccent : root.cMuted
                                font.family: root.fMono
                                font.pixelSize: 13
                            }

                            TextInput {
                                id: searchInput
                                Layout.fillWidth: true
                                text: root.searchQuery
                                color: root.cText
                                font.family: root.fSans
                                font.pixelSize: 13
                                clip: true
                                selectByMouse: true
                                onTextChanged: {
                                    if (root.searchQuery !== text) {
                                        root.searchQuery = text
                                        root.selectedIndex = 0
                                        appListView.positionViewAtBeginning()
                                    }
                                }
                                Keys.onEscapePressed: root.closeLauncher()
                                Keys.onReturnPressed: root.launchSelected()
                                Keys.onUpPressed: {
                                    if (root.selectedIndex > 0) {
                                        root.selectedIndex--
                                        appListView.positionViewAtIndex(root.selectedIndex, ListView.Contain)
                                    }
                                }
                                Keys.onDownPressed: {
                                    if (root.selectedIndex < root.filteredApps.length - 1) {
                                        root.selectedIndex++
                                        appListView.positionViewAtIndex(root.selectedIndex, ListView.Contain)
                                    }
                                }

                                Text {
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: "Search applications..."
                                    color: root.cMuted
                                    font.family: root.fSans
                                    font.pixelSize: 13
                                    visible: searchInput.text.length === 0
                                }
                            }
                        }
                    }

                    ListView {
                        id: appListView
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        spacing: 4
                        model: root.filteredApps

                        delegate: Rectangle {
                            required property var modelData
                            required property int index
                            readonly property bool isSel: index === root.selectedIndex
                            width: appListView.width
                            height: 44
                            radius: 12
                            color: isSel
                                ? root.withAlpha(root.cAccent, 0.16)
                                : (rowMa.containsMouse ? root.withAlpha(root.cText, 0.06) : "transparent")
                            border.width: 1
                            border.color: isSel ? root.withAlpha(root.cAccent, 0.42) : "transparent"

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 10
                                anchors.rightMargin: 10
                                spacing: 10

                                Image {
                                    id: appIco
                                    Layout.preferredWidth: 26
                                    Layout.preferredHeight: 26
                                    source: modelData.icon_path || ""
                                    sourceSize.width: 48
                                    sourceSize.height: 48
                                    fillMode: Image.PreserveAspectFit
                                    smooth: true
                                    asynchronous: true
                                    visible: status === Image.Ready
                                }

                                Text {
                                    Layout.preferredWidth: 26
                                    text: modelData.glyph || "󰣆"
                                    color: root.cAccent
                                    font.family: root.fMono
                                    font.pixelSize: 18
                                    horizontalAlignment: Text.AlignHCenter
                                    visible: !appIco.visible
                                }

                                Column {
                                    Layout.fillWidth: true
                                    spacing: 1
                                    Text {
                                        width: parent.width
                                        text: modelData.name || ""
                                        color: isSel ? root.cAccent : root.cText
                                        font.family: root.fSans
                                        font.pixelSize: 13
                                        font.weight: isSel ? Font.DemiBold : Font.Medium
                                        elide: Text.ElideRight
                                    }
                                    Text {
                                        width: parent.width
                                        visible: (modelData.sub || "").length > 0
                                        text: modelData.sub || ""
                                        color: root.cMuted
                                        font.family: root.fSans
                                        font.pixelSize: 10
                                        elide: Text.ElideRight
                                    }
                                }
                            }

                            MouseArea {
                                id: rowMa
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onEntered: root.selectedIndex = index
                                onClicked: root.launchApp(modelData)
                            }
                        }
                    }
                }
            }
        }
    }
}

