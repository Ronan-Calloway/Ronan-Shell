// Ronan Shell Modern Hierarchical Popup Menus (Quickshell / QtQuick)
// Unified cascading menus for: Apps, DB (Distrobox), Nix, BSD, Kali
// - Exact XDG/GMenu & container hierarchies with real app/category icons
// - Pure cascading floating boxes: NO empty placeholder columns!
// - Supports up to 3 cascading submenu levels + live search + user/power footer

import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Widgets

Scope {
    id: root

    readonly property string homeDir: Quickshell.env("HOME") || ""
    readonly property string cacheDir: homeDir + "/.cache/ronan-shell"
    readonly property string palettePath: homeDir + "/.cache/ronan-shell/wallswitch-palette.json"
    readonly property string avatarPath: homeDir + "/.cache/ronan-shell/avatar-circle.png"
    readonly property string lockscriptPath: homeDir + "/.config/ronan-shell/scripts/lockscreen.sh"
    readonly property string userName: "Ronan Calloway"
    readonly property string menuScriptPath: Qt.resolvedUrl("menu_data.py").toString().replace(/^file:\/\//, "")

    FileView { id: cfLauncher; path: root.cacheDir + "/menu-cache-launcher.json"; watchChanges: false; blockLoading: true; printErrors: false }
    FileView { id: cfKali;     path: root.cacheDir + "/menu-cache-kali-launcher.json"; watchChanges: false; blockLoading: true; printErrors: false }
    FileView { id: cfDb;       path: root.cacheDir + "/menu-cache-db-launcher.json"; watchChanges: false; blockLoading: true; printErrors: false }
    FileView { id: cfNix;      path: root.cacheDir + "/menu-cache-nix-launcher.json"; watchChanges: false; blockLoading: true; printErrors: false }
    FileView { id: cfBsd;      path: root.cacheDir + "/menu-cache-bsd-launcher.json"; watchChanges: false; blockLoading: true; printErrors: false }

    FileView {
        id: paletteFile
        path: root.palettePath
        watchChanges: true
        blockLoading: true
        printErrors: false
        onFileChanged: reload()
    }

    FileView {
        id: dockPinsFile
        path: root.homeDir + "/.config/ronan-shell/dock-pins.json"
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
            // Keep existing menuCache intact while verifying disk caches so menu never flashes (0) empty!
            root._lastEnsureMs = ({})
            root.prewarmStep = 0
            prewarmTimer.restart()
        }
    }

    readonly property var dockPins: {
        const raw = dockPinsFile.text()
        if (!raw || raw.length === 0) return []
        try {
            const arr = JSON.parse(raw)
            return Array.isArray(arr) ? arr : []
        } catch (e) { return [] }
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

    function withAlpha(c, a) {
        return Qt.rgba(c.r, c.g, c.b, a)
    }

    // ---- Wallpaper-adaptive dynamic palette (matches Wallswitch / Theme) ----
    readonly property color cBgDeep: palColor("surface", "#141210")
    readonly property color cBgCard: palColor("surface_container", "#1d1a16")
    readonly property color cBgSoft: palColor("surface_container_high", "#2a251e")
    readonly property color cHover: withAlpha(cBgSoft, 0.62)
    readonly property color cText: palColor("on_surface", "#f5f1e6")
    readonly property color cSub: palColor("on_surface_variant", "#c4bba8")
    readonly property color cMuted: mixColor(cSub, cBgDeep, 0.30)
    readonly property color cAccent: palColor("primary", "#f5bf56")
    readonly property color cOnAccent: palColor("on_primary", "#141210")
    readonly property color cOutline: palColor("outline", "#524738")
    readonly property color cRed: "#d46a5f"

    readonly property string fSans: "Departure Mono"
    readonly property string fMono: "Departure Mono"

    // ---- Menu state ----
    property bool opened: false
    property string activeKind: "launcher"
    property string menuTitle: "Applications"
    property string menuGlyph: "󰣇"
    property string menuIconPath: ""
    property bool loadingMenu: false
    property var menuCache: ({})
    property var _lastEnsureMs: ({})
    property var rootItems: []

    property var sub1Items: []
    property string sub1Title: ""
    property string sub1IconPath: ""
    property int sub1ParentIdx: -1
    property int sub1AnchorY: 0

    property var sub2Items: []
    property string sub2Title: ""
    property string sub2IconPath: ""
    property int sub2ParentIdx: -1
    property int sub2AnchorY: 0

    property var sub3Items: []
    property string sub3Title: ""
    property string sub3IconPath: ""
    property int sub3ParentIdx: -1
    property int sub3AnchorY: 0

    property string searchQuery: ""

    // Right-click context menu state (Pin/Unpin to Dock)
    property bool ctxVisible: false
    property var ctxItem: null
    property real ctxX: 0
    property real ctxY: 0

    function isPinnedToDock(item) {
        if (!item) return false
        const pid = item.pin_id || item.desktop_id || ""
        return pid.length > 0 && dockPins.indexOf(pid) !== -1
    }

    function openCtxMenu(item, gx, gy) {
        if (!item || item.type === "dir") return
        ctxItem = item
        ctxX = Math.max(8, Math.min(overlay.width - 196, gx + 4))
        ctxY = Math.max(30, Math.min(overlay.height - 96, gy))
        ctxVisible = true
    }

    function toggleDockPin(item) {
        if (!item || !item.exec) return
        const payload = JSON.stringify({
            desktop_id: item.desktop_id || "",
            pin_id: item.pin_id || "",
            name: item.label || "",
            exec: item.exec || "",
            icon: item.icon_path || "",
            terminal: !!item.terminal
        })
        dockPinProc.command = ["python3", root.homeDir + "/.config/ronan-shell/quickshell/dock/dock_data.py", "--toggle-pin-item", payload]
        dockPinProc.running = false
        dockPinProc.running = true
    }

    function defaultMetaFor(kind) {
        if (kind === "kali-launcher") return { title: "Kali Linux Tools", glyph: "" }
        if (kind === "db-launcher") return { title: "Distrobox Containers", glyph: "󰆦" }
        if (kind === "nix-launcher") return { title: "NixOS", glyph: "" }
        if (kind === "bsd-launcher") return { title: "FreeBSD VMs", glyph: "" }
        return { title: "Applications", glyph: "󰣇" }
    }

    readonly property var filteredRoot: {
        const q = searchQuery.trim().toLowerCase()
        if (!q) return rootItems
        const hits = []
        function walk(list, prefix) {
            for (let i = 0; i < list.length; i++) {
                const it = list[i]
                if (it.type === "dir") {
                    walk(it.children || [], prefix ? (prefix + " › " + it.label) : it.label)
                } else {
                    const hay = ((it.label || "") + " " + (it.sub || "") + " " + prefix).toLowerCase()
                    if (hay.indexOf(q) !== -1) {
                        hits.push({
                            type: "app",
                            label: it.label,
                            sub: prefix || it.sub || "",
                            icon_path: it.icon_path || "",
                            glyph: it.glyph || "󰣆",
                            exec: it.exec || "",
                            terminal: !!it.terminal,
                            desktop_id: it.desktop_id || "",
                            pin_id: it.pin_id || ""
                        })
                    }
                }
            }
        }
        walk(rootItems, "")
        return hits.slice(0, 80)
    }

    function cacheFileFor(kind) {
        if (kind === "kali-launcher") return cfKali
        if (kind === "db-launcher") return cfDb
        if (kind === "nix-launcher") return cfNix
        if (kind === "bsd-launcher") return cfBsd
        return cfLauncher
    }

    function readDiskCache(kind, doReload) {
        const fv = root.cacheFileFor(kind)
        if (!fv) return null
        if (doReload) fv.reload()
        const raw = fv.text()
        if (!raw || raw.length === 0) return null
        try {
            const parsed = JSON.parse(raw)
            const obj = (parsed && parsed.data && typeof parsed.data === "object") ? parsed.data : parsed
            if (!obj || typeof obj !== "object") return null
            const items = Array.isArray(obj.items) ? obj.items : []
            if (items.length === 0 && kind !== "bsd-launcher") return null
            const nextCache = Object.assign({}, root.menuCache)
            nextCache[kind] = obj
            root.menuCache = nextCache
            return obj
        } catch (e) {
            return null
        }
    }

    function applyMenuPayload(kind, obj, preserveSub) {
        if (!obj) return
        const items = Array.isArray(obj.items) ? obj.items : []
        if (items.length === 0 && kind !== "bsd-launcher" && root.rootItems.length > 0 && root.activeKind === kind) {
            root.loadingMenu = false
            return
        }
        if (root.activeKind === kind) {
            root.menuTitle = obj.title || root.defaultMetaFor(kind).title
            root.menuGlyph = obj.glyph || root.defaultMetaFor(kind).glyph
            root.menuIconPath = obj.icon_path || ""
            root.rootItems = items
            root.loadingMenu = false
            if (!preserveSub) root.clearSub1()
        }
    }

    function ensureKind(kind, backgroundOnly) {
        const k = kind || "launcher"
        root._lastEnsureMs[k] = Date.now()
        if (backgroundOnly) {
            if (bgProc.running) return
            bgProc.targetKind = k
            bgProc.command = ["python3", root.menuScriptPath, k, "--ensure"]
            bgProc.running = true
        } else {
            if (dataProc.running && dataProc.targetKind === k) return
            dataProc.targetKind = k
            dataProc.command = ["python3", root.menuScriptPath, k, "--ensure"]
            dataProc.running = false
            dataProc.running = true
        }
    }

    function openMenu(kind) {
        const k = kind || "launcher"
        if (opened && activeKind === k) {
            closeMenu()
            return
        }
        activeKind = k
        searchQuery = ""
        clearSub1()

        let cached = root.menuCache[k]
        if (!cached || ((cached.items || []).length === 0 && k !== "bsd-launcher")) {
            cached = root.readDiskCache(k, true)
        }
        if (cached) {
            applyMenuPayload(k, cached, false)
        } else {
            const meta = defaultMetaFor(k)
            menuTitle = meta.title
            menuGlyph = meta.glyph
            menuIconPath = ""
            rootItems = []
            loadingMenu = true
        }
        opened = true

        // Instant zero-reload open: only check desktop-dir signature if cache is missing,
        // BSD live VM state, or >=30s elapsed (if unchanged, touches NOTHING in UI!)
        const nowMs = Date.now()
        const lastCheck = root._lastEnsureMs[k] || 0
        if (!cached) {
            root.ensureKind(k, false)
        } else if (k === "bsd-launcher" || (nowMs - lastCheck) >= 30000) {
            root.ensureKind(k, true)
        }
    }

    function closeMenu() {
        opened = false
        ctxVisible = false
        clearSub1()
        searchQuery = ""
    }

    function clearSub1() {
        sub1Items = []
        sub1Title = ""
        sub1IconPath = ""
        sub1ParentIdx = -1
        clearSub2()
    }

    function clearSub2() {
        sub2Items = []
        sub2Title = ""
        sub2IconPath = ""
        sub2ParentIdx = -1
        clearSub3()
    }

    function clearSub3() {
        sub3Items = []
        sub3Title = ""
        sub3IconPath = ""
        sub3ParentIdx = -1
    }

    function launchItem(item) {
        if (!item || !item.exec) return
        const cmd = item.terminal
            ? ["kitty", "-e", "sh", "-c", item.exec]
            : ["sh", "-c", "nohup " + item.exec + " >/dev/null 2>&1 &"]
        launchProc.command = cmd
        launchProc.running = false
        launchProc.running = true
        closeMenu()
    }

    function runPowerAction(cmdArr) {
        launchProc.command = cmdArr
        launchProc.running = false
        launchProc.running = true
        closeMenu()
    }

    IpcHandler {
        target: "menus"
        function toggle(kind: string): void {
            root.openMenu(kind || "launcher")
        }
        function showMenu(kind: string): void {
            if (root.opened && root.activeKind === kind) return
            root.openMenu(kind || "launcher")
        }
        function hide(): void {
            root.closeMenu()
        }
        function isOpen(): string {
            return root.opened ? "1" : "0"
        }
    }

    // Pre-hydrate all 5 menu caches synchronously from disk on startup, then verify desktop mtimes lazily
    Component.onCompleted: {
        const order = ["launcher", "kali-launcher", "db-launcher", "nix-launcher", "bsd-launcher"]
        for (let i = 0; i < order.length; i++) {
            root.readDiskCache(order[i], false)
        }
    }

    property int prewarmStep: 0
    Timer {
        id: prewarmTimer
        interval: 250
        running: true
        repeat: true
        onTriggered: {
            const order = ["launcher", "kali-launcher", "db-launcher", "nix-launcher", "bsd-launcher"]
            if (root.prewarmStep >= order.length) {
                running = false
                return
            }
            if (!bgProc.running) {
                root.ensureKind(order[root.prewarmStep], true)
                root.prewarmStep++
            }
        }
    }

    Process {
        id: dataProc
        property string targetKind: "launcher"
        stdout: StdioCollector {
            onStreamFinished: {
                const status = (text || "").trim()
                const k = dataProc.targetKind
                if (status === "UPDATED" || !root.menuCache[k]) {
                    const obj = root.readDiskCache(k, true)
                    if (obj) {
                        root.applyMenuPayload(k, obj, false)
                        return
                    }
                }
                if (k === root.activeKind) {
                    root.loadingMenu = false
                }
            }
        }
    }

    Process {
        id: bgProc
        property string targetKind: "launcher"
        stdout: StdioCollector {
            onStreamFinished: {
                const status = (text || "").trim()
                const k = bgProc.targetKind
                // Only re-read disk JSON and update UI when desktop files ACTUALLY changed!
                if (status === "UPDATED" || !root.menuCache[k]) {
                    const obj = root.readDiskCache(k, true)
                    if (obj && root.opened && root.activeKind === k) {
                        root.applyMenuPayload(k, obj, true)
                    }
                }
            }
        }
    }

    Process {
        id: launchProc
    }

    Process {
        id: dockPinProc
        stdout: StdioCollector {
            onStreamFinished: {
                dockPinsFile.reload()
            }
        }
    }

    component PowerBtn: Rectangle {
        id: pbtn
        property string glyph: ""
        property bool danger: false
        signal triggered()

        width: 34
        height: 34
        radius: 10
        color: pMouse.containsMouse
            ? (danger ? root.withAlpha(root.cRed, 0.24) : root.cHover)
            : root.cBgSoft
        border.width: 1
        border.color: pMouse.containsMouse
            ? (danger ? root.withAlpha(root.cRed, 0.65) : root.withAlpha(root.cAccent, 0.50))
            : root.withAlpha(root.cOutline, 0.35)

        Behavior on color { ColorAnimation { duration: 120 } }
        Behavior on border.color { ColorAnimation { duration: 120 } }

        Text {
            anchors.centerIn: parent
            text: pbtn.glyph
            color: pMouse.containsMouse ? (pbtn.danger ? root.cRed : root.cAccent) : root.cSub
            font.family: root.fMono
            font.pixelSize: 15
        }

        MouseArea {
            id: pMouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: pbtn.triggered()
        }
    }

    // ---- Reusable modern cascading menu card ----
    component MenuBox: Rectangle {
        id: box
        property string headerTitle: ""
        property string headerGlyph: ""
        property string headerIconPath: ""
        property var items: []
        property int activeIdx: -1
        property bool showSearch: false
        property bool showFooter: false
        property bool isLoading: false
        property bool shown: false
        property bool keepVisible: false
        signal itemHovered(int idx, var item, real rowY)
        signal itemClicked(int idx, var item, real rowY)
        signal itemRightClicked(int idx, var item, real gx, real gy)

        width: showFooter ? 324 : 258
        height: Math.max(showFooter ? 426 : 0, Math.min(showFooter ? 520 : 500, mainRow.implicitHeight + 16))
        radius: 15
        color: root.withAlpha(root.cBgDeep, 0.62)
        border.width: 1
        border.color: root.withAlpha(root.cAccent, 0.28)
        clip: true
        visible: keepVisible || opacity > 0.01

        opacity: shown ? 1 : 0
        scale: shown ? 1 : 0.96
        transformOrigin: Item.TopLeft

        Behavior on opacity { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
        Behavior on scale { NumberAnimation { duration: 165; easing.type: Easing.OutCubic } }

        // Subtle top gold sheen
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.leftMargin: 16
            anchors.rightMargin: 16
            anchors.topMargin: 1
            height: 1
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0.0; color: root.withAlpha(root.cAccent, 0.0) }
                GradientStop { position: 0.5; color: root.withAlpha(root.cAccent, 0.40) }
                GradientStop { position: 1.0; color: root.withAlpha(root.cAccent, 0.0) }
            }
        }

        RowLayout {
            id: mainRow
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 8
            spacing: 8

            // ---- Left vertical rail (emblem + quick tools + power buttons + crisp circular avatar) ----
            Rectangle {
                Layout.preferredWidth: 50
                Layout.fillHeight: true
                Layout.minimumHeight: 410
                radius: 12
                color: root.withAlpha(root.cBgCard, 0.45)
                border.width: 1
                border.color: root.withAlpha(root.cOutline, 0.32)
                visible: box.showFooter

                ColumnLayout {
                    anchors.fill: parent
                    anchors.topMargin: 10
                    anchors.bottomMargin: 10
                    spacing: 7

                    // Top menu emblem (BlackArch / Kali / DB / Nix / BSD)
                    Item {
                        Layout.alignment: Qt.AlignHCenter
                        Layout.preferredWidth: 26
                        Layout.preferredHeight: 26
                        Image {
                            id: railImg
                            anchors.fill: parent
                            source: box.headerIconPath
                            sourceSize: Qt.size(52, 52)
                            mipmap: true
                            smooth: true
                            asynchronous: true
                            visible: status === Image.Ready
                        }
                        Text {
                            anchors.centerIn: parent
                            text: box.headerGlyph
                            color: root.cAccent
                            font.family: root.fMono
                            font.pixelSize: 18
                            visible: railImg.status !== Image.Ready
                        }
                    }

                    Rectangle {
                        Layout.alignment: Qt.AlignHCenter
                        width: 26
                        height: 1
                        color: root.withAlpha(root.cOutline, 0.35)
                    }

                    // Quick utility shortcuts
                    PowerBtn {
                        Layout.alignment: Qt.AlignHCenter
                        glyph: "󰆍"
                        onTriggered: root.runPowerAction(["kitty"])
                    }
                    PowerBtn {
                        Layout.alignment: Qt.AlignHCenter
                        glyph: "󰉋"
                        onTriggered: root.runPowerAction(["sh", "-c", "xdg-open ~ >/dev/null 2>&1 &"])
                    }
                    PowerBtn {
                        Layout.alignment: Qt.AlignHCenter
                        glyph: "󰒓"
                        onTriggered: root.runPowerAction([root.homeDir + "/.config/ronan-shell/scripts/ronan-ctl", "toggle", "ronan-settings"])
                    }

                    Item { Layout.fillHeight: true }

                    // Vertical power stack
                    PowerBtn {
                        Layout.alignment: Qt.AlignHCenter
                        glyph: "󰐥"
                        danger: true
                        onTriggered: root.runPowerAction(["systemctl", "poweroff"])
                    }
                    PowerBtn {
                        Layout.alignment: Qt.AlignHCenter
                        glyph: "󰜉"
                        onTriggered: root.runPowerAction(["systemctl", "reboot"])
                    }
                    PowerBtn {
                        Layout.alignment: Qt.AlignHCenter
                        glyph: "󰍃"
                        onTriggered: root.runPowerAction(["niri", "msg", "action", "quit", "--skip-confirmation"])
                    }
                    PowerBtn {
                        Layout.alignment: Qt.AlignHCenter
                        glyph: "󰌾"
                        onTriggered: root.runPowerAction(["sh", "-c", root.lockscriptPath])
                    }

                    Rectangle {
                        Layout.alignment: Qt.AlignHCenter
                        width: 26
                        height: 1
                        color: root.withAlpha(root.cOutline, 0.35)
                    }

                    // Crisp high-res circular user avatar (512px source, mipmap downscale without blur)
                    Rectangle {
                        Layout.alignment: Qt.AlignHCenter
                        Layout.preferredWidth: 38
                        Layout.preferredHeight: 38
                        radius: 19
                        color: root.cBgSoft
                        antialiasing: true
                        border.width: 1
                        border.color: root.withAlpha(root.cAccent, 0.78)
                        Image {
                            anchors.fill: parent
                            anchors.margins: 1
                            source: "file://" + root.avatarPath
                            fillMode: Image.PreserveAspectCrop
                            mipmap: true
                            smooth: true
                            antialiasing: true
                            asynchronous: true
                        }
                    }
                }
            }

            ColumnLayout {
                id: col
                Layout.fillWidth: true
                Layout.alignment: Qt.AlignTop
                spacing: 5

            // Header
            RowLayout {
                Layout.fillWidth: true
                Layout.leftMargin: 6
                Layout.rightMargin: 6
                Layout.topMargin: 2
                Layout.bottomMargin: 2
                spacing: 8
                visible: box.headerTitle.length > 0

                Item {
                    Layout.preferredWidth: 17
                    Layout.preferredHeight: 17
                    Image {
                        id: hdrImg
                        anchors.fill: parent
                        source: box.headerIconPath
                        sourceSize: Qt.size(17, 17)
                        smooth: true
                        asynchronous: true
                        visible: status === Image.Ready
                    }
                    Text {
                        anchors.centerIn: parent
                        text: box.headerGlyph
                        color: root.cAccent
                        font.family: root.fMono
                        font.pixelSize: 13
                        visible: hdrImg.status !== Image.Ready
                    }
                }
                Text {
                    Layout.fillWidth: true
                    text: box.headerTitle
                    color: root.cText
                    font.family: root.fSans
                    font.pixelSize: 12
                    font.bold: true
                    elide: Text.ElideRight
                }
                Rectangle {
                    width: countLbl.implicitWidth + 12
                    height: 18
                    radius: 9
                    color: root.withAlpha(root.cBgCard, 0.45)
                    border.width: 1
                    border.color: root.withAlpha(root.cOutline, 0.35)
                    Text {
                        id: countLbl
                        anchors.centerIn: parent
                        text: box.isLoading ? "..." : box.items.length
                        color: root.cSub
                        font.family: root.fMono
                        font.pixelSize: 9
                        font.bold: true
                    }
                }
            }

            // Optional search box (root only)
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 32
                radius: 9
                color: root.withAlpha(root.cBgCard, 0.45)
                border.width: 1
                border.color: searchInput.activeFocus ? root.withAlpha(root.cAccent, 0.65) : root.withAlpha(root.cOutline, 0.35)
                visible: box.showSearch

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 9
                    anchors.rightMargin: 9
                    spacing: 6
                    Text {
                        text: "󰍉"
                        color: searchInput.activeFocus ? root.cAccent : root.cMuted
                        font.family: root.fMono
                        font.pixelSize: 12
                    }
                    TextInput {
                        id: searchInput
                        Layout.fillWidth: true
                        color: root.cText
                        font.family: root.fSans
                        font.pixelSize: 11
                        clip: true
                        selectByMouse: true
                        onTextChanged: {
                            root.searchQuery = text
                            if (text.trim().length > 0) root.clearSub1()
                        }
                        Connections {
                            target: root
                            function onOpenedChanged() {
                                if (root.opened && box.showSearch) {
                                    searchInput.text = ""
                                    searchInput.forceActiveFocus()
                                }
                            }
                            function onActiveKindChanged() {
                                if (box.showSearch) searchInput.text = ""
                            }
                        }
                        Text {
                            anchors.fill: parent
                            text: "Cari aplikasi atau perintah..."
                            color: root.cMuted
                            font: parent.font
                            visible: parent.text.length === 0
                        }
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 1
                color: root.withAlpha(root.cOutline, 0.25)
                visible: box.headerTitle.length > 0
            }

            // Loading / Empty hint when waiting for first load
            Text {
                Layout.fillWidth: true
                Layout.topMargin: 10
                Layout.bottomMargin: 10
                horizontalAlignment: Text.AlignHCenter
                text: box.isLoading ? "Memuat daftar..." : "Tidak ada item"
                color: root.cMuted
                font.family: root.fSans
                font.pixelSize: 11
                visible: box.items.length === 0
            }

            ListView {
                id: listView
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(box.showFooter ? 420 : 420, contentHeight)
                model: box.items
                spacing: 2
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                visible: box.items.length > 0

                delegate: Rectangle {
                    id: row
                    required property int index
                    required property var modelData
                    readonly property bool isDir: modelData.type === "dir"
                    readonly property bool isActive: box.activeIdx === index

                    width: listView.width
                    height: (modelData.sub && !isDir) ? 36 : 30
                    radius: 8
                    color: (rowMouse.containsMouse || isActive) ? root.cHover : "transparent"

                    Behavior on color { ColorAnimation { duration: 100 } }

                    // Left active gold indicator bar
                    Rectangle {
                        anchors.left: parent.left
                        anchors.verticalCenter: parent.verticalCenter
                        width: 3
                        height: parent.height - 12
                        radius: 2
                        color: root.cAccent
                        visible: row.isActive
                    }

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 10
                        anchors.rightMargin: 8
                        spacing: 8

                        Item {
                            Layout.preferredWidth: 18
                            Layout.preferredHeight: 18
                            Image {
                                id: iconImg
                                anchors.fill: parent
                                source: row.modelData.icon_path || ""
                                sourceSize: Qt.size(18, 18)
                                fillMode: Image.PreserveAspectFit
                                smooth: true
                                asynchronous: true
                                visible: status === Image.Ready
                            }
                            Text {
                                anchors.centerIn: parent
                                text: row.modelData.glyph || (row.isDir ? "󰉋" : "󰣆")
                                color: (row.isActive || rowMouse.containsMouse) ? root.cAccent : (row.isDir ? root.cSub : root.cMuted)
                                font.family: root.fMono
                                font.pixelSize: 13
                                horizontalAlignment: Text.AlignHCenter
                                visible: iconImg.status !== Image.Ready
                            }
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 0
                            Text {
                                Layout.fillWidth: true
                                text: row.modelData.label || ""
                                color: root.cText
                                font.family: root.fSans
                                font.pixelSize: 11
                                font.weight: row.isDir ? Font.DemiBold : Font.Normal
                                elide: Text.ElideRight
                            }
                            Text {
                                Layout.fillWidth: true
                                text: row.modelData.sub || ""
                                color: root.cMuted
                                font.family: root.fSans
                                font.pixelSize: 9
                                elide: Text.ElideRight
                                visible: !row.isDir && (row.modelData.sub || "").length > 0
                            }
                        }

                        Text {
                            text: row.isDir ? "›" : ""
                            color: (row.isActive || rowMouse.containsMouse) ? root.cAccent : root.cMuted
                            font.family: root.fSans
                            font.pixelSize: 14
                            font.bold: true
                            visible: row.isDir
                        }
                    }

                    MouseArea {
                        id: rowMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        acceptedButtons: Qt.LeftButton | Qt.RightButton
                        cursorShape: Qt.PointingHandCursor
                        onEntered: {
                            if (root.ctxVisible) return
                            const pt = row.mapToItem(overlay, 0, 0)
                            box.itemHovered(row.index, row.modelData, pt.y)
                        }
                        onClicked: mouse => {
                            const pt = row.mapToItem(overlay, 0, 0)
                            if (mouse.button === Qt.RightButton) {
                                if (!row.isDir) box.itemRightClicked(row.index, row.modelData, pt.x + mouse.x, pt.y + mouse.y)
                            } else {
                                root.ctxVisible = false
                                box.itemClicked(row.index, row.modelData, pt.y)
                            }
                        }
                    }
                }
            }

            }
        }
    }

    // ---- Full-screen transparent overlay to catch outside clicks & flyout submenus ----
    PanelWindow {
        id: win
        visible: root.opened || rootBox.opacity > 0.01
        anchors { top: true; left: true; right: true; bottom: true }
        color: "transparent"
        exclusionMode: ExclusionMode.Ignore
        WlrLayershell.namespace: "ronan-qs-menus"
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.keyboardFocus: root.opened ? WlrKeyboardFocus.OnDemand : WlrKeyboardFocus.None
        BackgroundEffect.blurRegion: Region {
            x: Math.round(rootBox.x)
            y: Math.round(rootBox.y)
            width: Math.max(1, Math.round(rootBox.width))
            height: Math.max(1, Math.round(rootBox.height))
            radius: rootBox.radius
            regions: [
                Region { item: sub1Box.visible ? sub1Box : null; radius: sub1Box.radius; intersection: Intersection.Combine },
                Region { item: sub2Box.visible ? sub2Box : null; radius: sub2Box.radius; intersection: Intersection.Combine },
                Region { item: sub3Box.visible ? sub3Box : null; radius: sub3Box.radius; intersection: Intersection.Combine },
                Region { item: ctxMenu.visible ? ctxMenu : null; radius: ctxMenu.radius; intersection: Intersection.Combine }
            ]
        }

        Item {
            id: overlay
            anchors.fill: parent
            focus: true
            Keys.onEscapePressed: {
                if (root.ctxVisible) root.ctxVisible = false
                else root.closeMenu()
            }

            // Click outside closes menu (or closes open right-click popover first)
            MouseArea {
                anchors.fill: parent
                onClicked: {
                    if (root.ctxVisible) root.ctxVisible = false
                    else root.closeMenu()
                }
            }

            // Root cascading box (anchored cleanly under the Waybar top-left buttons)
            MenuBox {
                id: rootBox
                x: {
                    if (root.activeKind === "db-launcher") return 84
                    if (root.activeKind === "nix-launcher") return 145
                    if (root.activeKind === "bsd-launcher") return 195
                    if (root.activeKind === "kali-launcher") return 245
                    return 8
                }
                y: root.opened ? 30 : 20
                shown: root.opened
                keepVisible: true
                headerTitle: root.menuTitle
                headerGlyph: root.menuGlyph
                headerIconPath: root.menuIconPath
                items: root.filteredRoot
                activeIdx: root.sub1ParentIdx
                showSearch: true
                showFooter: true
                isLoading: root.loadingMenu

                Behavior on y { NumberAnimation { duration: 170; easing.type: Easing.OutCubic } }

                onItemHovered: function(idx, item, rowY) {
                    if (item.type === "dir" && item.children && item.children.length > 0) {
                        if (root.sub1ParentIdx !== idx) {
                            root.sub1ParentIdx = idx
                            root.sub1Title = item.label
                            root.sub1IconPath = item.icon_path || ""
                            root.sub1Items = item.children
                            root.sub1AnchorY = Math.max(30, Math.min(overlay.height - 420, rowY - 8))
                            root.clearSub2()
                        }
                    } else if (!root.searchQuery) {
                        root.clearSub1()
                    }
                }
                onItemClicked: function(idx, item, rowY) {
                    if (item.type === "dir" && item.children && item.children.length > 0) {
                        root.sub1ParentIdx = idx
                        root.sub1Title = item.label
                        root.sub1IconPath = item.icon_path || ""
                        root.sub1Items = item.children
                        root.sub1AnchorY = Math.max(30, Math.min(overlay.height - 420, rowY - 8))
                        root.clearSub2()
                    } else {
                        root.launchItem(item)
                    }
                }
                onItemRightClicked: function(idx, item, gx, gy) {
                    root.openCtxMenu(item, gx, gy)
                }
            }

            // Level-1 submenu box (ONLY appears when hovering/clicking a folder with items!)
            MenuBox {
                id: sub1Box
                x: Math.min(rootBox.x + rootBox.width + 6, Math.max(12, overlay.width - width - 12))
                y: Math.min(Math.max(30, root.sub1AnchorY), Math.max(30, overlay.height - height - 12))
                shown: root.opened && root.sub1Items.length > 0
                headerTitle: root.sub1Title
                headerGlyph: "󰉋"
                headerIconPath: root.sub1IconPath
                items: root.sub1Items
                activeIdx: root.sub2ParentIdx

                onItemHovered: function(idx, item, rowY) {
                    if (item.type === "dir" && item.children && item.children.length > 0) {
                        if (root.sub2ParentIdx !== idx) {
                            root.sub2ParentIdx = idx
                            root.sub2Title = item.label
                            root.sub2IconPath = item.icon_path || ""
                            root.sub2Items = item.children
                            root.sub2AnchorY = Math.max(30, Math.min(overlay.height - 420, rowY - 8))
                            root.clearSub3()
                        }
                    } else {
                        root.clearSub2()
                    }
                }
                onItemClicked: function(idx, item, rowY) {
                    if (item.type === "dir" && item.children && item.children.length > 0) {
                        root.sub2ParentIdx = idx
                        root.sub2Title = item.label
                        root.sub2IconPath = item.icon_path || ""
                        root.sub2Items = item.children
                        root.sub2AnchorY = Math.max(30, Math.min(overlay.height - 420, rowY - 8))
                        root.clearSub3()
                    } else {
                        root.launchItem(item)
                    }
                }
                onItemRightClicked: function(idx, item, gx, gy) {
                    root.openCtxMenu(item, gx, gy)
                }
            }

            // Level-2 submenu box (ONLY appears when hovering/clicking a nested folder!)
            MenuBox {
                id: sub2Box
                x: Math.min(sub1Box.x + sub1Box.width + 6, Math.max(12, overlay.width - width - 12))
                y: Math.min(Math.max(30, root.sub2AnchorY), Math.max(30, overlay.height - height - 12))
                shown: root.opened && root.sub2Items.length > 0
                headerTitle: root.sub2Title
                headerGlyph: "󰉋"
                headerIconPath: root.sub2IconPath
                items: root.sub2Items
                activeIdx: root.sub3ParentIdx

                onItemHovered: function(idx, item, rowY) {
                    if (item.type === "dir" && item.children && item.children.length > 0) {
                        if (root.sub3ParentIdx !== idx) {
                            root.sub3ParentIdx = idx
                            root.sub3Title = item.label
                            root.sub3IconPath = item.icon_path || ""
                            root.sub3Items = item.children
                            root.sub3AnchorY = Math.max(30, Math.min(overlay.height - 420, rowY - 8))
                        }
                    } else {
                        root.clearSub3()
                    }
                }
                onItemClicked: function(idx, item, rowY) {
                    if (item.type === "dir" && item.children && item.children.length > 0) {
                        root.sub3ParentIdx = idx
                        root.sub3Title = item.label
                        root.sub3IconPath = item.icon_path || ""
                        root.sub3Items = item.children
                        root.sub3AnchorY = Math.max(30, Math.min(overlay.height - 420, rowY - 8))
                    } else {
                        root.launchItem(item)
                    }
                }
                onItemRightClicked: function(idx, item, gx, gy) {
                    root.openCtxMenu(item, gx, gy)
                }
            }

            // Level-3 submenu box (deep hierarchies like Apps -> Kali Linux -> 01 - Info Gathering -> tool)
            MenuBox {
                id: sub3Box
                x: Math.min(sub2Box.x + sub2Box.width + 6, Math.max(12, overlay.width - width - 12))
                y: Math.min(Math.max(30, root.sub3AnchorY), Math.max(30, overlay.height - height - 12))
                shown: root.opened && root.sub3Items.length > 0
                headerTitle: root.sub3Title
                headerGlyph: "󰉋"
                headerIconPath: root.sub3IconPath
                items: root.sub3Items

                onItemClicked: function(idx, item, rowY) {
                    if (item.type !== "dir") root.launchItem(item)
                }
                onItemRightClicked: function(idx, item, gx, gy) {
                    root.openCtxMenu(item, gx, gy)
                }
            }

            // ---- Right-Click Pin to Dock Context Popover ----
            Rectangle {
                id: ctxMenu
                visible: root.opened && root.ctxVisible && root.ctxItem !== null
                x: root.ctxX
                y: root.ctxY
                width: 188
                height: 76
                radius: 12
                color: root.withAlpha(root.cBgDeep, 0.68)
                border.width: 1
                border.color: root.withAlpha(root.cAccent, 0.50)
                z: 80

                Column {
                    anchors.fill: parent
                    anchors.margins: 6
                    spacing: 4

                    Rectangle {
                        width: parent.width
                        height: 30
                        radius: 8
                        color: ctxLaunchMa.containsMouse ? root.withAlpha(root.cAccent, 0.16) : "transparent"
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.left: parent.left
                            anchors.leftMargin: 10
                            text: "󰀻  Launch"
                            color: root.cText
                            font.family: root.fSans
                            font.pixelSize: 11
                        }
                        MouseArea {
                            id: ctxLaunchMa
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                const it = root.ctxItem
                                root.ctxVisible = false
                                root.launchItem(it)
                            }
                        }
                    }

                    Rectangle {
                        width: parent.width
                        height: 30
                        radius: 8
                        color: ctxDockPinMa.containsMouse ? root.withAlpha(root.cAccent, 0.16) : "transparent"
                        readonly property bool pinnedNow: root.ctxItem ? root.isPinnedToDock(root.ctxItem) : false
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.left: parent.left
                            anchors.leftMargin: 10
                            text: parent.pinnedNow ? "󰐄  Unpin from Dock" : "󰐃  Pin to Dock"
                            color: parent.pinnedNow ? root.cRed : root.cAccent
                            font.family: root.fSans
                            font.pixelSize: 11
                            font.weight: Font.DemiBold
                        }
                        MouseArea {
                            id: ctxDockPinMa
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                const it = root.ctxItem
                                root.ctxVisible = false
                                root.toggleDockPin(it)
                            }
                        }
                    }
                }
            }
        }
    }
}
