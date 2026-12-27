// Ronan Shell Floating Bento App Grid (Quickshell / QtQuick)
// Tabs: Home (Bento Photo Widgets + Pinned + Horizontal Pages) | Hacking (Kali/BlackArch) | Distrobox | BSD
// Warm Obsidian & Amber Glass theme synchronized with wallswitch-palette.json.

import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Widgets

Scope {
    id: root

    readonly property string homeDir: Quickshell.env("HOME") || ""
    readonly property string palettePath: homeDir + "/.cache/ronan-shell/wallswitch-palette.json"
    readonly property string avatarPath: homeDir + "/.cache/ronan-shell/avatar-circle.png"
    readonly property string lockscriptPath: homeDir + "/.config/ronan-shell/scripts/lockscreen.sh"
    readonly property string userName: "Ronan Calloway"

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
            root.reloadData()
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

    function withAlpha(c, a) {
        return Qt.rgba(c.r, c.g, c.b, a)
    }

    // ---- Palette (Warm Obsidian & Amber Glass) ----
    readonly property color cBgDeep: palColor("surface", "#141210")
    readonly property color cBgCard: palColor("surface_container", "#1d1a16")
    readonly property color cBgSoft: palColor("surface_container_high", "#2a251e")
    readonly property color cHover: "#2f2920"
    readonly property color cText: palColor("on_surface", "#f5f1e6")
    readonly property color cSub: palColor("on_surface_variant", "#c4bba8")
    readonly property color cMuted: "#968c7a"
    readonly property color cAccent: palColor("primary", "#f5bf56")
    readonly property color cOnAccent: palColor("on_primary", "#141210")
    readonly property color cOutline: palColor("outline", "#524738")
    readonly property color cRed: "#e06c5a"
    readonly property color cGreen: "#8ec07c"

    readonly property string fSans: "Departure Mono"
    readonly property string fMono: "Departure Mono"

    // ---- Drawer & Animation State ----
    property bool opened: false
    property bool animClosing: false
    property real animProgress: 0.0
    property string activeTab: "home" // home | hacking | distrobox | bsd
    property string searchQuery: ""

    // Sub-filters
    property string hackingCategory: "All"
    property string dbContainer: "All"
    property string bsdVm: "default"
    property string bsdCategory: "All"

    // Data payload
    property bool dataLoaded: false
    property bool bsdRefreshing: false
    property bool bsdPowerBusy: false
    property var photoSlots: ["", "", ""]
    property var pinnedIds: []
    property var homeApps: []
    property var hackingCategories: ["All"]
    property var hackingApps: []
    property var dbContainers: []
    property var dbApps: []
    property var bsdInstances: []
    property var bsdCategories: ["All"]
    property var bsdApps: []

    // Context menu for Pin / Unpin
    property bool ctxVisible: false
    property real ctxX: 0
    property real ctxY: 0
    property var ctxApp: null

    // Reopen drawer after Zenity photo picker completes
    property string resumeTabAfterPick: ""

    Behavior on animProgress {
        NumberAnimation {
            duration: root.animClosing ? 160 : 230
            easing.type: root.animClosing ? Easing.InCubic : Easing.OutCubic
        }
    }

    onAnimProgressChanged: {
        if (animClosing && animProgress <= 0.01) {
            animClosing = false
        }
    }

    function openDrawer(tab) {
        const target = (tab && (tab === "home" || tab === "hacking" || tab === "distrobox" || tab === "bsd")) ? tab : "home"
        if (opened && !animClosing && activeTab === target) {
            closeDrawer()
            return
        }
        ctxVisible = false
        activeTab = target
        searchQuery = ""
        animClosing = false
        opened = true
        animProgress = 1.0
        resetPageToZero()
        focusTimer.restart()
        if (!dataLoaded) {
            reloadData()
        } else if (target === "bsd" && bsdInstances.length === 0) {
            refreshBsd()
        }
    }

    function closeDrawer() {
        if (!opened && !animClosing) return
        ctxVisible = false
        opened = false
        animClosing = true
        animProgress = 0.0
        searchQuery = ""
    }

    function switchTab(tab) {
        ctxVisible = false
        activeTab = tab
        resetPageToZero()
        focusTimer.restart()
    }

    function resetPageToZero() {
        pagePager.currentIndex = 0
        pagePager.positionViewAtIndex(0, ListView.Beginning)
    }

    function reloadData() {
        if (dumpProc.running) return
        dumpProc.command = ["python3", Qt.resolvedUrl("grid_data.py").toString().replace(/^file:\/\//, ""), "--dump"]
        dumpProc.running = true
    }

    function refreshBsd() {
        if (bsdProc.running) return
        bsdRefreshing = true
        bsdProc.command = ["python3", Qt.resolvedUrl("grid_data.py").toString().replace(/^file:\/\//, ""), "--refresh-bsd"]
        bsdProc.running = true
    }

    function toggleBsdPower(vmName, runningNow) {
        if (bsdPowerProc.running || !vmName) return
        bsdPowerBusy = true
        bsdPowerProc.command = ["python3", Qt.resolvedUrl("grid_data.py").toString().replace(/^file:\/\//, ""), "--bsd-power", vmName, runningNow ? "stop" : "start"]
        bsdPowerProc.running = true
    }

    function togglePin(app) {
        if (!app || !app.id) return
        pinProc.command = ["python3", Qt.resolvedUrl("grid_data.py").toString().replace(/^file:\/\//, ""), "--toggle-pin", app.id]
        pinProc.running = false
        pinProc.running = true
    }

    function clearPhoto(idx) {
        photoProc.command = ["python3", Qt.resolvedUrl("grid_data.py").toString().replace(/^file:\/\//, ""), "--set-photo", String(idx), ""]
        photoProc.running = false
        photoProc.running = true
    }

    function pickPhoto(idx) {
        if (pickProc.running) return
        resumeTabAfterPick = activeTab
        closeDrawer()
        pickDelayTimer.slotIdx = idx
        pickDelayTimer.restart()
    }

    function isPinned(appId) {
        return appId && pinnedIds.indexOf(appId) !== -1
    }

    function isPinnedToDock(app) {
        if (!app) return false
        const pid = app.pin_id || app.id || ""
        return pid.length > 0 && dockPins.indexOf(pid) !== -1
    }

    function toggleDockPin(app) {
        if (!app || !app.exec) return
        const payload = JSON.stringify({
            desktop_id: (app.id && app.id.endsWith(".desktop")) ? app.id : "",
            pin_id: app.pin_id || "",
            id: app.id || "",
            name: app.name || "",
            exec: app.exec || "",
            icon: app.icon_path || "",
            terminal: !!app.terminal
        })
        dockPinProc.command = ["python3", root.homeDir + "/.config/ronan-shell/quickshell/dock/dock_data.py", "--toggle-pin-item", payload]
        dockPinProc.running = false
        dockPinProc.running = true
    }

    function launchApp(app) {
        if (!app || !app.exec) return
        const cmd = app.terminal
            ? ["kitty", "-e", "sh", "-c", app.exec]
            : ["sh", "-c", "nohup " + app.exec + " >/dev/null 2>&1 &"]
        launchProc.command = cmd
        launchProc.running = false
        launchProc.running = true
        closeDrawer()
    }

    function runRawExec(execStr) {
        if (!execStr) return
        launchProc.command = ["sh", "-c", "nohup " + execStr + " >/dev/null 2>&1 &"]
        launchProc.running = false
        launchProc.running = true
        closeDrawer()
    }

    function runAction(cmdArr) {
        launchProc.command = cmdArr
        launchProc.running = false
        launchProc.running = true
        closeDrawer()
    }

    function openContextMenu(app, item, mouseX, mouseY) {
        if (!app || !item) return
        const pt = item.mapToItem(drawerCard, mouseX, mouseY)
        ctxApp = app
        ctxX = Math.max(14, Math.min(pt.x, drawerCard.width - 210))
        ctxY = Math.max(60, Math.min(pt.y, drawerCard.height - 130))
        ctxVisible = true
    }

    function sourceAccent(src) {
        const s = (src || "").toLowerCase()
        if (s.indexOf("kali") !== -1 || s.indexOf("blackarch") !== -1 || s.indexOf("bsd") !== -1 || s === "default") return root.cRed
        if (s.indexOf("blue") !== -1) return "#7aa2f7"
        if (s.indexOf("suse") !== -1 || s.indexOf("nix") !== -1 || s.indexOf("ubuntu") !== -1 || s.indexOf("alma") !== -1) return root.cGreen
        return root.cAccent
    }

    // ---- Computed Lists & Pagination ----
    readonly property var allAppsLookup: {
        const map = {}
        const groups = [homeApps, hackingApps, dbApps, bsdApps]
        for (let g = 0; g < groups.length; g++) {
            const arr = groups[g] || []
            for (let i = 0; i < arr.length; i++) {
                const a = arr[i]
                if (a && a.id && !map[a.id]) map[a.id] = a
            }
        }
        return map
    }

    readonly property var pinnedApps: {
        const out = []
        const map = allAppsLookup
        for (let i = 0; i < pinnedIds.length; i++) {
            const a = map[pinnedIds[i]]
            if (a) out.push(a)
        }
        return out.slice(0, 12)
    }

    readonly property var searchResults: {
        const q = searchQuery.trim().toLowerCase()
        if (!q) return []
        const all = [].concat(homeApps || [], hackingApps || [], dbApps || [], bsdApps || [])
        const exact = []
        const starts = []
        const partial = []
        for (let i = 0; i < all.length; i++) {
            const a = all[i]
            const nm = (a.name || "").toLowerCase()
            const sub = (a.sub || "").toLowerCase()
            const cat = (a.category || "").toLowerCase()
            const src = (a.source || "").toLowerCase()
            if (nm === q) exact.push(a)
            else if (nm.indexOf(q) === 0) starts.push(a)
            else if (nm.indexOf(q) !== -1 || sub.indexOf(q) !== -1 || cat.indexOf(q) !== -1 || src.indexOf(q) !== -1) partial.push(a)
        }
        return exact.concat(starts, partial).slice(0, 96)
    }

    readonly property var filteredHackingApps: {
        if (hackingCategory === "All") return hackingApps || []
        return (hackingApps || []).filter(a => a.category === hackingCategory || a.source === hackingCategory)
    }

    readonly property var filteredDbApps: {
        if (dbContainer === "All") return dbApps || []
        return (dbApps || []).filter(a => a.source === dbContainer)
    }

    readonly property var filteredBsdApps: {
        return (bsdApps || []).filter(a => {
            if (bsdVm && a.vm && a.vm !== bsdVm) return false
            if (bsdCategory !== "All" && a.category !== bsdCategory) return false
            return true
        })
    }

    readonly property var currentBsdInstance: {
        for (let i = 0; i < bsdInstances.length; i++) {
            if (bsdInstances[i].name === bsdVm) return bsdInstances[i]
        }
        return bsdInstances.length > 0 ? bsdInstances[0] : null
    }

    readonly property var currentDbMeta: {
        if (dbContainer === "All") return null
        for (let i = 0; i < dbContainers.length; i++) {
            if (dbContainers[i].name === dbContainer) return dbContainers[i]
        }
        return null
    }

    function chunkArray(arr, size) {
        const pages = []
        for (let i = 0; i < arr.length; i += size) {
            pages.push(arr.slice(i, i + size))
        }
        return pages
    }

    // Build array of 4x3 (12 items/page) descriptors for the RIGHT apps panel
    // Left Bento Photo Widgets stay permanently visible across all tabs & pages!
    readonly property var pagesModel: {
        const q = searchQuery.trim()
        if (q.length > 0) {
            const chunks = chunkArray(searchResults, 12)
            if (chunks.length === 0) return [{ kind: "empty", title: "No matching apps or tools for \"" + q + "\"", section: "SEARCH RESULTS" }]
            return chunks.map(ch => ({ kind: "grid", apps: ch, showBadge: true, section: "SEARCH RESULTS (" + searchResults.length + ")" }))
        }
        if (activeTab === "home") {
            const pages = [{ kind: "grid", apps: pinnedApps, showBadge: true, section: "PINNED APPS" }]
            const hostChunks = chunkArray(homeApps || [], 12)
            for (let i = 0; i < hostChunks.length; i++) {
                pages.push({ kind: "grid", apps: hostChunks[i], showBadge: false, section: "ALL HOST APPS (" + homeApps.length + ")" })
            }
            return pages
        }
        if (activeTab === "hacking") {
            const chunks = chunkArray(filteredHackingApps, 12)
            if (chunks.length === 0) return [{ kind: "empty", title: "No hacking tools in this category", section: "HACKING TOOLS" }]
            return chunks.map(ch => ({ kind: "grid", apps: ch, showBadge: true, section: "HACKING TOOLS (" + filteredHackingApps.length + ")" }))
        }
        if (activeTab === "distrobox") {
            const chunks = chunkArray(filteredDbApps, 12)
            if (chunks.length === 0) return [{ kind: "empty", title: "No container apps cached yet", section: "DISTROBOX APPS" }]
            return chunks.map(ch => ({ kind: "grid", apps: ch, showBadge: true, section: "DISTROBOX APPS (" + filteredDbApps.length + ")" }))
        }
        // bsd
        const chunks = chunkArray(filteredBsdApps, 12)
        if (chunks.length === 0) return [{ kind: "empty", title: bsdRefreshing ? "Scanning FreeBSD VM..." : "No FreeBSD apps found (click Rescan)", section: "FREEBSD APPS" }]
        return chunks.map(ch => ({ kind: "grid", apps: ch, showBadge: false, section: "FREEBSD APPS (" + filteredBsdApps.length + ")" }))
    }

    IpcHandler {
        target: "appgrid"
        function toggle(tab: string): void {
            root.openDrawer(tab || "home")
        }
        function showTab(tab: string): void {
            if (root.opened && !root.animClosing && root.activeTab === (tab || "home")) return
            root.openDrawer(tab || "home")
        }
        function hide(): void {
            root.closeDrawer()
        }
        function isOpen(): string {
            return root.opened ? "1" : "0"
        }
        function reload(): void {
            root.reloadData()
        }
    }

    // Preload data right after shell startup so first Mod+A / BSD click opens instantaneously
    Timer {
        interval: 250
        running: true
        repeat: false
        onTriggered: root.reloadData()
    }

    Timer {
        id: focusTimer
        interval: 35
        repeat: false
        onTriggered: {
            if (root.opened) searchInput.forceActiveFocus()
        }
    }

    Timer {
        id: pickDelayTimer
        property int slotIdx: 0
        interval: 180
        repeat: false
        onTriggered: {
            pickProc.command = ["python3", Qt.resolvedUrl("grid_data.py").toString().replace(/^file:\/\//, ""), "--pick-photo", String(slotIdx)]
            pickProc.running = false
            pickProc.running = true
        }
    }

    Process {
        id: dumpProc
        property string buf: ""
        onStarted: buf = ""
        stdout: SplitParser {
            splitMarker: ""
            onRead: chunk => { dumpProc.buf += chunk }
        }
        onExited: code => {
            if (code !== 0 || !dumpProc.buf) return
            try {
                const d = JSON.parse(dumpProc.buf)
                root.photoSlots = d.photos || ["", "", ""]
                root.pinnedIds = d.pinned_ids || []
                root.homeApps = d.home_apps || []
                if (d.hacking) {
                    root.hackingCategories = d.hacking.categories || ["All"]
                    root.hackingApps = d.hacking.apps || []
                }
                if (d.distrobox) {
                    root.dbContainers = d.distrobox.containers || []
                    root.dbApps = d.distrobox.apps || []
                }
                if (d.bsd) {
                    root.bsdInstances = d.bsd.instances || []
                    root.bsdCategories = d.bsd.categories || ["All"]
                    root.bsdApps = d.bsd.apps || []
                    if (root.bsdInstances.length > 0) {
                        const defVm = root.bsdInstances.find(v => v.default)
                        root.bsdVm = defVm ? defVm.name : root.bsdInstances[0].name
                    }
                }
                root.dataLoaded = true
            } catch (e) {}
        }
    }

    Process {
        id: bsdProc
        property string buf: ""
        onStarted: buf = ""
        stdout: SplitParser {
            splitMarker: ""
            onRead: chunk => { bsdProc.buf += chunk }
        }
        onExited: code => {
            root.bsdRefreshing = false
            if (code !== 0 || !bsdProc.buf) return
            try {
                const b = JSON.parse(bsdProc.buf)
                root.bsdInstances = b.instances || []
                root.bsdCategories = b.categories || ["All"]
                root.bsdApps = b.apps || []
            } catch (e) {}
        }
    }

    Process {
        id: bsdPowerProc
        property string buf: ""
        onStarted: buf = ""
        stdout: SplitParser {
            splitMarker: ""
            onRead: chunk => { bsdPowerProc.buf += chunk }
        }
        onExited: code => {
            root.bsdPowerBusy = false
            if (code !== 0 || !bsdPowerProc.buf) return
            try {
                const b = JSON.parse(bsdPowerProc.buf)
                root.bsdInstances = b.instances || []
                root.bsdCategories = b.categories || ["All"]
                root.bsdApps = b.apps || []
            } catch (e) {}
        }
    }

    Process {
        id: pinProc
        property string buf: ""
        onStarted: buf = ""
        stdout: SplitParser {
            splitMarker: ""
            onRead: chunk => { pinProc.buf += chunk }
        }
        onExited: code => {
            if (code !== 0 || !pinProc.buf) return
            try {
                const res = JSON.parse(pinProc.buf)
                if (res && res.pinned_ids) root.pinnedIds = res.pinned_ids
            } catch (e) {}
        }
    }

    Process {
        id: dockPinProc
        stdout: StdioCollector {
            onStreamFinished: {
                dockPinsFile.reload()
            }
        }
    }

    Process {
        id: photoProc
        property string buf: ""
        onStarted: buf = ""
        stdout: SplitParser {
            splitMarker: ""
            onRead: chunk => { photoProc.buf += chunk }
        }
        onExited: code => {
            if (code !== 0 || !photoProc.buf) return
            try {
                const res = JSON.parse(photoProc.buf)
                if (res && res.photos) root.photoSlots = res.photos
            } catch (e) {}
        }
    }

    Process {
        id: pickProc
        property string buf: ""
        onStarted: buf = ""
        stdout: SplitParser {
            splitMarker: ""
            onRead: chunk => { pickProc.buf += chunk }
        }
        onExited: code => {
            if (code === 0 && pickProc.buf) {
                try {
                    const res = JSON.parse(pickProc.buf)
                    if (res && res.photos) root.photoSlots = res.photos
                } catch (e) {}
            }
            if (root.resumeTabAfterPick) {
                const t = root.resumeTabAfterPick
                root.resumeTabAfterPick = ""
                root.openDrawer(t)
            }
        }
    }

    Process { id: launchProc }

    // ---- Reusable Components ----
    Component {
        id: appTileComp
        Item {
            id: tileRoot
            property var appData: null
            property bool showSourceBadge: false
            property int tileHeight: 96
            width: 120
            height: tileHeight

            readonly property color badgeCol: root.sourceAccent(appData ? appData.source : "")
            readonly property bool pinned: appData ? root.isPinned(appData.id) : false

            Rectangle {
                id: tileBg
                anchors.fill: parent
                anchors.margins: 3
                radius: 16
                color: tileMa.containsMouse ? root.withAlpha(root.cAccent, 0.12) : "transparent"
                border.width: 1
                border.color: tileMa.containsMouse ? root.withAlpha(root.cAccent, 0.36) : "transparent"
                scale: tileMa.pressed ? 0.94 : (tileMa.containsMouse ? 1.04 : 1.0)

                Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
                Behavior on color { ColorAnimation { duration: 120 } }
                Behavior on border.color { ColorAnimation { duration: 120 } }

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 8
                    spacing: 6

                    Item {
                        Layout.alignment: Qt.AlignHCenter
                        width: 46
                        height: 46

                        Image {
                            id: icoImg
                            anchors.centerIn: parent
                            width: 42
                            height: 42
                            source: (tileRoot.appData && tileRoot.appData.icon_path) ? tileRoot.appData.icon_path : ""
                            sourceSize.width: 64
                            sourceSize.height: 64
                            fillMode: Image.PreserveAspectFit
                            smooth: true
                            asynchronous: true
                            visible: status === Image.Ready
                        }

                        Text {
                            anchors.centerIn: parent
                            text: (tileRoot.appData && tileRoot.appData.glyph) ? tileRoot.appData.glyph : "󰣆"
                            color: root.cAccent
                            font.family: root.fMono
                            font.pixelSize: 28
                            visible: !icoImg.visible
                        }

                        // Subtle pin dot when shown on non-home or pinned badge
                        Rectangle {
                            visible: tileRoot.showSourceBadge && tileRoot.appData && tileRoot.appData.source !== "Host"
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom
                            anchors.rightMargin: -4
                            anchors.bottomMargin: -2
                            height: 14
                            width: Math.min(48, srcLbl.implicitWidth + 8)
                            radius: 7
                            color: root.cBgDeep
                            border.width: 1
                            border.color: root.withAlpha(tileRoot.badgeCol, 0.65)
                            Text {
                                id: srcLbl
                                anchors.centerIn: parent
                                text: {
                                    const s = (tileRoot.appData && tileRoot.appData.source) ? tileRoot.appData.source : ""
                                    if (s === "Kali Linux") return "Kali"
                                    if (s === "BlackArch") return "Black"
                                    if (s === "Blue Team") return "Blue"
                                    return s.slice(0, 7)
                                }
                                color: tileRoot.badgeCol
                                font.family: root.fSans
                                font.pixelSize: 8
                                font.weight: Font.Bold
                            }
                        }
                    }

                    Text {
                        Layout.fillWidth: true
                        text: tileRoot.appData ? (tileRoot.appData.name || "") : ""
                        color: tileMa.containsMouse ? root.cText : root.withAlpha(root.cText, 0.92)
                        font.family: root.fSans
                        font.pixelSize: 12
                        font.weight: tileMa.containsMouse ? Font.DemiBold : Font.Medium
                        horizontalAlignment: Text.AlignHCenter
                        elide: Text.ElideRight
                        maximumLineCount: 2
                        wrapMode: Text.Wrap
                        lineHeight: 1.05
                    }
                }
            }

            MouseArea {
                id: tileMa
                anchors.fill: parent
                hoverEnabled: true
                acceptedButtons: Qt.LeftButton | Qt.RightButton
                cursorShape: Qt.PointingHandCursor
                onClicked: mouse => {
                    if (mouse.button === Qt.RightButton) {
                        root.openContextMenu(tileRoot.appData, tileRoot, mouse.x, mouse.y)
                    } else {
                        root.ctxVisible = false
                        root.launchApp(tileRoot.appData)
                    }
                }
            }
        }
    }

    Component {
        id: bentoPhotoComp
        Item {
            id: photoRoot
            property int slotIdx: 0
            property string caption: ""
            property bool largeHint: false
            readonly property string imgUrl: (root.photoSlots && slotIdx < root.photoSlots.length) ? (root.photoSlots[slotIdx] || "") : ""
            readonly property bool hasPhoto: imgUrl.length > 0

            Rectangle {
                anchors.fill: parent
                radius: 18
                color: photoRoot.hasPhoto ? root.cBgCard : root.withAlpha(root.cBgSoft, 0.42)
                border.width: 1
                border.color: photoMa.containsMouse
                    ? root.withAlpha(root.cAccent, 0.55)
                    : (photoRoot.hasPhoto ? root.withAlpha(root.cAccent, 0.22) : root.withAlpha(root.cOutline, 0.55))
                scale: photoMa.containsMouse ? 1.012 : 1.0
                Behavior on scale { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
                Behavior on border.color { ColorAnimation { duration: 140 } }

                ClippingWrapperRectangle {
                    anchors.fill: parent
                    anchors.margins: 1
                    radius: 17
                    color: "transparent"
                    visible: photoRoot.hasPhoto

                    Item {
                        implicitWidth: Math.max(40, photoRoot.width - 2)
                        implicitHeight: Math.max(40, photoRoot.height - 2)
                        Image {
                            anchors.fill: parent
                            source: photoRoot.imgUrl
                            sourceSize.width: 640
                            sourceSize.height: 640
                            fillMode: Image.PreserveAspectCrop
                            horizontalAlignment: Image.AlignHCenter
                            verticalAlignment: Image.AlignVCenter
                            smooth: true
                            asynchronous: true
                        }
                        // Subtle bottom gradient vignette so border & overlay buttons stay crisp
                        Rectangle {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom
                            height: 38
                            gradient: Gradient {
                                GradientStop { position: 0.0; color: "transparent" }
                                GradientStop { position: 1.0; color: "#88141210" }
                            }
                        }
                    }
                }

                // Clean Empty Placeholder when no photo is assigned
                Column {
                    visible: !photoRoot.hasPhoto
                    anchors.centerIn: parent
                    spacing: 5

                    Rectangle {
                        anchors.horizontalCenter: parent.horizontalCenter
                        width: 30
                        height: 30
                        radius: 15
                        color: root.withAlpha(root.cAccent, photoMa.containsMouse ? 0.22 : 0.10)
                        border.width: 1
                        border.color: root.withAlpha(root.cAccent, 0.32)
                        Text {
                            anchors.centerIn: parent
                            text: "+"
                            color: root.cAccent
                            font.family: root.fSans
                            font.pixelSize: 16
                            font.weight: Font.Bold
                        }
                    }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: "Slot Foto"
                        color: root.cMuted
                        font.family: root.fSans
                        font.pixelSize: 11
                        font.weight: Font.Medium
                    }
                }

                MouseArea {
                    id: photoMa
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.pickPhoto(photoRoot.slotIdx)
                }

                // Hover toolbar (Edit / Clear)
                Row {
                    visible: photoRoot.hasPhoto && (photoMa.containsMouse || editBtnMa.containsMouse || clrBtnMa.containsMouse)
                    anchors.top: parent.top
                    anchors.right: parent.right
                    anchors.margins: 8
                    spacing: 5

                    Rectangle {
                        width: 26
                        height: 26
                        radius: 13
                        color: editBtnMa.containsMouse ? root.cAccent : "#cc141210"
                        border.width: 1
                        border.color: root.withAlpha(root.cAccent, 0.45)
                        Text {
                            anchors.centerIn: parent
                            text: "󰏫"
                            color: editBtnMa.containsMouse ? root.cOnAccent : root.cText
                            font.family: root.fMono
                            font.pixelSize: 12
                        }
                        MouseArea {
                            id: editBtnMa
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.pickPhoto(photoRoot.slotIdx)
                        }
                    }

                    Rectangle {
                        width: 26
                        height: 26
                        radius: 13
                        color: clrBtnMa.containsMouse ? root.cRed : "#cc141210"
                        border.width: 1
                        border.color: root.withAlpha(root.cRed, 0.45)
                        Text {
                            anchors.centerIn: parent
                            text: "✕"
                            color: clrBtnMa.containsMouse ? root.cBgDeep : root.cText
                            font.family: root.fSans
                            font.pixelSize: 11
                            font.weight: Font.Bold
                        }
                        MouseArea {
                            id: clrBtnMa
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.clearPhoto(photoRoot.slotIdx)
                        }
                    }
                }
            }
        }
    }

    // ---- Main Overlay Window ----
    PanelWindow {
        id: drawerWin
        visible: root.opened || root.animClosing
        anchors { top: true; bottom: true; left: true; right: true }
        color: "transparent"
        WlrLayershell.namespace: "ronan-qs-app-grid"
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.exclusionMode: ExclusionMode.Ignore
        WlrLayershell.keyboardFocus: root.opened ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        BackgroundEffect.blurRegion: Region {
            item: drawerCard
            radius: drawerCard.radius
        }

        // Subtle scrim backdrop
        Rectangle {
            anchors.fill: parent
            color: Qt.rgba(0.04, 0.035, 0.03, 0.16 * root.animProgress)
            MouseArea {
                anchors.fill: parent
                onClicked: root.closeDrawer()
            }
        }

        // Windows-style Start Drawer anchored directly above the bottom Dock
        Rectangle {
            id: drawerCard
            width: Math.min(parent.width - 72, 1020)
            height: Math.min(parent.height - 130, 648)
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 74
            radius: 24
            color: root.withAlpha(root.cBgDeep, 0.56)
            border.width: 1
            border.color: root.withAlpha(
                (root.activeTab === "hacking" || root.activeTab === "bsd") ? root.cRed : root.cAccent,
                0.34
            )
            opacity: root.animProgress
            scale: 0.96 + 0.04 * root.animProgress
            transform: Translate { y: (1.0 - root.animProgress) * 28 }
            clip: true

            Behavior on border.color { ColorAnimation { duration: 180 } }

            // Absorb clicks inside card (and close context menu if open)
            MouseArea {
                anchors.fill: parent
                onClicked: root.ctxVisible = false
            }

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 20
                spacing: 12

                // ---- Top Header: Tab Switcher + Global Search ----
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10

                    // Compact Tab Filter Pills
                    Rectangle {
                        height: 40
                        radius: 20
                        color: root.withAlpha(root.cBgSoft, 0.52)
                        border.width: 1
                        border.color: root.withAlpha(root.cOutline, 0.45)
                        Layout.preferredWidth: tabRow.implicitWidth + 10

                        Row {
                            id: tabRow
                            anchors.centerIn: parent
                            spacing: 4

                            Repeater {
                                model: [
                                    { key: "home", label: "Home", glyph: "󰀻", accent: root.cAccent, count: root.homeApps.length },
                                    { key: "hacking", label: "Hacking", glyph: "", accent: root.cRed, count: root.hackingApps.length },
                                    { key: "distrobox", label: "Distrobox", glyph: "󰆦", accent: root.cGreen, count: root.dbContainers.length },
                                    { key: "bsd", label: "BSD", glyph: "", accent: root.cRed, count: root.bsdApps.length }
                                ]
                                delegate: Rectangle {
                                    required property var modelData
                                    readonly property bool isActive: root.activeTab === modelData.key && root.searchQuery.trim().length === 0
                                    height: 32
                                    width: tRow.implicitWidth + 22
                                    radius: 16
                                    color: isActive ? modelData.accent : (tabMa.containsMouse ? root.withAlpha(root.cText, 0.08) : "transparent")
                                    scale: tabMa.pressed ? 0.96 : 1.0

                                    Behavior on color { ColorAnimation { duration: 150 } }
                                    Behavior on scale { NumberAnimation { duration: 100 } }

                                    Row {
                                        id: tRow
                                        anchors.centerIn: parent
                                        spacing: 6
                                        Text {
                                            anchors.verticalCenter: parent.verticalCenter
                                            text: modelData.glyph
                                            color: isActive ? root.cBgDeep : modelData.accent
                                            font.family: root.fMono
                                            font.pixelSize: 14
                                        }
                                        Text {
                                            anchors.verticalCenter: parent.verticalCenter
                                            text: modelData.label
                                            color: isActive ? root.cBgDeep : root.cText
                                            font.family: root.fSans
                                            font.pixelSize: 13
                                            font.weight: isActive ? Font.Bold : Font.DemiBold
                                        }
                                        Text {
                                            anchors.verticalCenter: parent.verticalCenter
                                            text: modelData.count > 0 ? String(modelData.count) : ""
                                            visible: modelData.count > 0
                                            color: isActive ? root.withAlpha(root.cBgDeep, 0.78) : root.cMuted
                                            font.family: root.fMono
                                            font.pixelSize: 11
                                        }
                                    }

                                    MouseArea {
                                        id: tabMa
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: {
                                            root.searchQuery = ""
                                            root.switchTab(modelData.key)
                                        }
                                    }
                                }
                            }
                        }
                    }

                    Item { Layout.fillWidth: true }

                    // Global Search Input
                    Rectangle {
                        Layout.preferredWidth: 320
                        height: 40
                        radius: 20
                        color: root.withAlpha(root.cBgSoft, 0.58)
                        border.width: 1
                        border.color: searchInput.activeFocus ? root.cAccent : root.withAlpha(root.cOutline, 0.55)
                        Behavior on border.color { ColorAnimation { duration: 140 } }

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
                                        root.resetPageToZero()
                                    }
                                }
                                Keys.onEscapePressed: {
                                    if (root.searchQuery.length > 0) {
                                        root.searchQuery = ""
                                    } else {
                                        root.closeDrawer()
                                    }
                                }
                                Keys.onReturnPressed: {
                                    if (root.searchQuery.trim().length > 0 && root.searchResults.length > 0) {
                                        root.launchApp(root.searchResults[0])
                                    }
                                }
                                Keys.onLeftPressed: event => {
                                    if (text.length === 0 && pagePager.currentIndex > 0) {
                                        pagePager.decrementCurrentIndex()
                                        event.accepted = true
                                    }
                                }
                                Keys.onRightPressed: event => {
                                    if (text.length === 0 && pagePager.currentIndex < pagePager.count - 1) {
                                        pagePager.incrementCurrentIndex()
                                        event.accepted = true
                                    }
                                }

                                Text {
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: "Search Host, Kali, Distrobox, BSD..."
                                    color: root.cMuted
                                    font.family: root.fSans
                                    font.pixelSize: 13
                                    visible: searchInput.text.length === 0
                                }
                            }

                            Rectangle {
                                visible: root.searchQuery.length > 0
                                width: 20
                                height: 20
                                radius: 10
                                color: clearSearchMa.containsMouse ? root.withAlpha(root.cAccent, 0.25) : "transparent"
                                Text {
                                    anchors.centerIn: parent
                                    text: "✕"
                                    color: root.cSub
                                    font.family: root.fSans
                                    font.pixelSize: 11
                                }
                                MouseArea {
                                    id: clearSearchMa
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: {
                                        root.searchQuery = ""
                                        searchInput.forceActiveFocus()
                                    }
                                }
                            }
                        }
                    }
                }

                // ---- Sub-Filter Bar (Hacking categories / Distrobox containers / BSD controls) ----
                Item {
                    Layout.fillWidth: true
                    visible: root.searchQuery.trim().length === 0 && root.activeTab !== "home"
                    height: visible ? 34 : 0

                    // Hacking Categories
                    RowLayout {
                        anchors.fill: parent
                        visible: root.activeTab === "hacking"
                        spacing: 8

                        Flickable {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            contentWidth: hackCatRow.implicitWidth
                            clip: true
                            interactive: contentWidth > width
                            flickableDirection: Flickable.HorizontalFlick

                            Row {
                                id: hackCatRow
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 6
                                Repeater {
                                    model: root.hackingCategories
                                    delegate: Rectangle {
                                        required property string modelData
                                        readonly property bool sel: root.hackingCategory === modelData
                                        height: 28
                                        width: hcLbl.implicitWidth + 20
                                        radius: 14
                                        color: sel ? root.cRed : (hcMa.containsMouse ? root.withAlpha(root.cRed, 0.18) : root.withAlpha(root.cBgSoft, 0.65))
                                        border.width: 1
                                        border.color: sel ? root.cRed : root.withAlpha(root.cOutline, 0.4)
                                        Text {
                                            id: hcLbl
                                            anchors.centerIn: parent
                                            text: modelData
                                            color: sel ? root.cBgDeep : root.cText
                                            font.family: root.fSans
                                            font.pixelSize: 12
                                            font.weight: sel ? Font.Bold : Font.Medium
                                        }
                                        MouseArea {
                                            id: hcMa
                                            anchors.fill: parent
                                            hoverEnabled: true
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: {
                                                root.hackingCategory = modelData
                                                root.resetPageToZero()
                                            }
                                        }
                                    }
                                }
                            }
                        }

                        Text {
                            text: root.filteredHackingApps.length + " tools"
                            color: root.cMuted
                            font.family: root.fMono
                            font.pixelSize: 11
                        }
                    }

                    // Distrobox Containers Bar
                    RowLayout {
                        anchors.fill: parent
                        visible: root.activeTab === "distrobox"
                        spacing: 8

                        Flickable {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            contentWidth: dbRow.implicitWidth
                            clip: true
                            Row {
                                id: dbRow
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 6

                                Rectangle {
                                    id: dbAllPill
                                    readonly property bool sel: root.dbContainer === "All"
                                    height: 28
                                    width: 58
                                    radius: 14
                                    color: dbAllPill.sel ? root.cGreen : (dbAllMa.containsMouse ? root.withAlpha(root.cGreen, 0.18) : root.withAlpha(root.cBgSoft, 0.65))
                                    border.width: 1
                                    border.color: dbAllPill.sel ? root.cGreen : root.withAlpha(root.cOutline, 0.4)
                                    Text {
                                        anchors.centerIn: parent
                                        text: "All"
                                        color: dbAllPill.sel ? root.cBgDeep : root.cText
                                        font.family: root.fSans
                                        font.pixelSize: 12
                                        font.weight: dbAllPill.sel ? Font.Bold : Font.Medium
                                    }
                                    MouseArea {
                                        id: dbAllMa
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: { root.dbContainer = "All"; root.resetPageToZero() }
                                    }
                                }

                                Repeater {
                                    model: root.dbContainers
                                    delegate: Rectangle {
                                        required property var modelData
                                        readonly property bool sel: root.dbContainer === modelData.name
                                        height: 28
                                        width: dbItemRow.implicitWidth + 18
                                        radius: 14
                                        color: sel ? root.cGreen : (dbItMa.containsMouse ? root.withAlpha(root.cGreen, 0.18) : root.withAlpha(root.cBgSoft, 0.65))
                                        border.width: 1
                                        border.color: sel ? root.cGreen : root.withAlpha(root.cOutline, 0.4)

                                        Row {
                                            id: dbItemRow
                                            anchors.centerIn: parent
                                            spacing: 5
                                            Rectangle {
                                                anchors.verticalCenter: parent.verticalCenter
                                                width: 6; height: 6; radius: 3
                                                color: sel ? root.cBgDeep : (modelData.up ? root.cGreen : root.cMuted)
                                            }
                                            Text {
                                                anchors.verticalCenter: parent.verticalCenter
                                                text: modelData.name + " (" + modelData.count + ")"
                                                color: sel ? root.cBgDeep : root.cText
                                                font.family: root.fSans
                                                font.pixelSize: 12
                                                font.weight: sel ? Font.Bold : Font.Medium
                                            }
                                        }
                                        MouseArea {
                                            id: dbItMa
                                            anchors.fill: parent
                                            hoverEnabled: true
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: { root.dbContainer = modelData.name; root.resetPageToZero() }
                                        }
                                    }
                                }
                            }
                        }

                        // Open Terminal button when specific container selected
                        Rectangle {
                            visible: root.currentDbMeta && root.currentDbMeta.terminal_exec && root.currentDbMeta.terminal_exec.length > 0
                            height: 28
                            width: dbTermTxt.implicitWidth + 20
                            radius: 14
                            color: dbTermMa.containsMouse ? root.withAlpha(root.cGreen, 0.25) : root.withAlpha(root.cBgSoft, 0.8)
                            border.width: 1
                            border.color: root.withAlpha(root.cGreen, 0.5)
                            Text {
                                id: dbTermTxt
                                anchors.centerIn: parent
                                text: "󰞷 Shell"
                                color: root.cGreen
                                font.family: root.fMono
                                font.pixelSize: 12
                                font.weight: Font.Bold
                            }
                            MouseArea {
                                id: dbTermMa
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: root.runRawExec(root.currentDbMeta.terminal_exec)
                            }
                        }
                    }

                    // FreeBSD Controls & Category Bar
                    RowLayout {
                        anchors.fill: parent
                        visible: root.activeTab === "bsd"
                        spacing: 8

                        Flickable {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            contentWidth: bsdCatRow.implicitWidth
                            clip: true

                            Row {
                                id: bsdCatRow
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 6

                                Repeater {
                                    model: root.bsdInstances.length > 1 ? root.bsdInstances : []
                                    delegate: Rectangle {
                                        required property var modelData
                                        readonly property bool sel: root.bsdVm === modelData.name
                                        height: 28
                                        width: bvmTxt.implicitWidth + 18
                                        radius: 14
                                        color: sel ? root.cAccent : root.withAlpha(root.cBgSoft, 0.65)
                                        Text {
                                            id: bvmTxt
                                            anchors.centerIn: parent
                                            text: " " + modelData.name
                                            color: sel ? root.cBgDeep : root.cText
                                            font.family: root.fSans
                                            font.pixelSize: 12
                                            font.weight: Font.DemiBold
                                        }
                                        MouseArea {
                                            anchors.fill: parent
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: { root.bsdVm = modelData.name; root.bsdCategory = "All"; root.resetPageToZero() }
                                        }
                                    }
                                }

                                Repeater {
                                    model: root.bsdCategories
                                    delegate: Rectangle {
                                        required property string modelData
                                        readonly property bool sel: root.bsdCategory === modelData
                                        height: 28
                                        width: bcLbl.implicitWidth + 20
                                        radius: 14
                                        color: sel ? root.cRed : (bcMa.containsMouse ? root.withAlpha(root.cRed, 0.18) : root.withAlpha(root.cBgSoft, 0.65))
                                        border.width: 1
                                        border.color: sel ? root.cRed : root.withAlpha(root.cOutline, 0.4)
                                        Text {
                                            id: bcLbl
                                            anchors.centerIn: parent
                                            text: modelData
                                            color: sel ? root.cBgDeep : root.cText
                                            font.family: root.fSans
                                            font.pixelSize: 12
                                            font.weight: sel ? Font.Bold : Font.Medium
                                        }
                                        MouseArea {
                                            id: bcMa
                                            anchors.fill: parent
                                            hoverEnabled: true
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: { root.bsdCategory = modelData; root.resetPageToZero() }
                                        }
                                    }
                                }
                            }
                        }

                        // VM Status Pill
                        Rectangle {
                            visible: root.currentBsdInstance !== null
                            height: 28
                            width: bsdStLbl.implicitWidth + 18
                            radius: 14
                            color: (root.currentBsdInstance && root.currentBsdInstance.running) ? root.withAlpha(root.cGreen, 0.16) : root.withAlpha(root.cBgSoft, 0.7)
                            border.width: 1
                            border.color: (root.currentBsdInstance && root.currentBsdInstance.running) ? root.withAlpha(root.cGreen, 0.45) : root.withAlpha(root.cOutline, 0.45)
                            Text {
                                id: bsdStLbl
                                anchors.centerIn: parent
                                text: root.currentBsdInstance
                                    ? ((root.currentBsdInstance.running ? "● " : "○ ") + root.currentBsdInstance.name + " · " + root.currentBsdInstance.state)
                                    : ""
                                color: (root.currentBsdInstance && root.currentBsdInstance.running) ? root.cGreen : root.cSub
                                font.family: root.fMono
                                font.pixelSize: 11
                            }
                        }

                        // Start / Stop VM
                        Rectangle {
                            visible: root.currentBsdInstance !== null
                            height: 28
                            width: bsdPwrTxt.implicitWidth + 18
                            radius: 14
                            color: bsdPwrMa.containsMouse ? root.withAlpha(root.cAccent, 0.24) : root.withAlpha(root.cBgSoft, 0.8)
                            border.width: 1
                            border.color: root.withAlpha(root.cAccent, 0.4)
                            Text {
                                id: bsdPwrTxt
                                anchors.centerIn: parent
                                text: root.bsdPowerBusy ? "..." : ((root.currentBsdInstance && root.currentBsdInstance.running) ? "󰓛 Stop" : "󰐊 Start")
                                color: root.cAccent
                                font.family: root.fMono
                                font.pixelSize: 11
                                font.weight: Font.Bold
                            }
                            MouseArea {
                                id: bsdPwrMa
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    if (root.currentBsdInstance) root.toggleBsdPower(root.currentBsdInstance.name, root.currentBsdInstance.running)
                                }
                            }
                        }

                        // Rescan BSD Apps
                        Rectangle {
                            height: 28
                            width: bsdRescanTxt.implicitWidth + 18
                            radius: 14
                            color: bsdRescanMa.containsMouse ? root.withAlpha(root.cText, 0.12) : root.withAlpha(root.cBgSoft, 0.8)
                            border.width: 1
                            border.color: root.withAlpha(root.cOutline, 0.5)
                            Text {
                                id: bsdRescanTxt
                                anchors.centerIn: parent
                                text: root.bsdRefreshing ? "↻ ..." : "↻ Rescan"
                                color: root.cText
                                font.family: root.fSans
                                font.pixelSize: 11
                                font.weight: Font.DemiBold
                            }
                            MouseArea {
                                id: bsdRescanMa
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: root.refreshBsd()
                            }
                        }

                        // FreeBSD Shell
                        Rectangle {
                            visible: root.currentBsdInstance !== null
                            height: 28
                            width: bsdShTxt.implicitWidth + 18
                            radius: 14
                            color: bsdShMa.containsMouse ? root.withAlpha(root.cRed, 0.24) : root.withAlpha(root.cBgSoft, 0.8)
                            border.width: 1
                            border.color: root.withAlpha(root.cRed, 0.45)
                            Text {
                                id: bsdShTxt
                                anchors.centerIn: parent
                                text: "󰞷 Shell"
                                color: root.cRed
                                font.family: root.fMono
                                font.pixelSize: 11
                                font.weight: Font.Bold
                            }
                            MouseArea {
                                id: bsdShMa
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    if (root.currentBsdInstance) root.runRawExec(root.currentBsdInstance.shell_exec)
                                }
                            }
                        }
                    }
                }

                // ---- Main Persistent Split: Left Fixed Bento Photos + Right Swipeable Apps Card ----
                RowLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    spacing: 18

                    // Left Column: 3 Mixed-Size Photo Widgets + Quick Jump Badges (PERMANENT across all tabs & pages!)
                    ColumnLayout {
                        Layout.preferredWidth: 336
                        Layout.minimumWidth: 336
                        Layout.maximumWidth: 336
                        Layout.fillWidth: false
                        Layout.fillHeight: true
                        spacing: 10

                        // Slot 0: Large Square-ish Photo Card
                        Loader {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Layout.minimumHeight: 205
                            sourceComponent: bentoPhotoComp
                            onLoaded: { item.slotIdx = 0; item.largeHint = true }
                        }

                        // Row of 2 Mixed Slots (Medium + Small)
                        RowLayout {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 142
                            Layout.minimumHeight: 142
                            Layout.maximumHeight: 142
                            spacing: 10

                            Loader {
                                Layout.preferredWidth: 208
                                Layout.minimumWidth: 208
                                Layout.maximumWidth: 208
                                Layout.fillHeight: true
                                sourceComponent: bentoPhotoComp
                                onLoaded: { item.slotIdx = 1 }
                            }

                            Loader {
                                Layout.preferredWidth: 118
                                Layout.minimumWidth: 118
                                Layout.maximumWidth: 118
                                Layout.fillHeight: true
                                sourceComponent: bentoPhotoComp
                                onLoaded: { item.slotIdx = 2 }
                            }
                        }

                        // Compact Folder Quick-Jump Strip
                        RowLayout {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 38
                            spacing: 8

                            Repeater {
                                model: [
                                    { tab: "hacking", icon: "", title: "Kali / Sec", accent: root.cRed },
                                    { tab: "distrobox", icon: "󰆦", title: "Distrobox", accent: root.cGreen },
                                    { tab: "bsd", icon: "", title: "BSD", accent: root.cRed }
                                ]
                                delegate: Rectangle {
                                    required property var modelData
                                    readonly property bool qjActive: root.activeTab === modelData.tab && root.searchQuery.trim().length === 0
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    radius: 12
                                    color: qjActive
                                        ? root.withAlpha(modelData.accent, 0.22)
                                        : (qjMa.containsMouse ? root.withAlpha(modelData.accent, 0.14) : root.withAlpha(root.cBgSoft, 0.65))
                                    border.width: 1
                                    border.color: qjActive
                                        ? modelData.accent
                                        : (qjMa.containsMouse ? root.withAlpha(modelData.accent, 0.50) : root.withAlpha(root.cOutline, 0.35))
                                    Behavior on color { ColorAnimation { duration: 130 } }

                                    Row {
                                        anchors.centerIn: parent
                                        spacing: 5
                                        Text {
                                            anchors.verticalCenter: parent.verticalCenter
                                            text: modelData.icon
                                            color: modelData.accent
                                            font.family: root.fMono
                                            font.pixelSize: 13
                                        }
                                        Text {
                                            anchors.verticalCenter: parent.verticalCenter
                                            text: modelData.title
                                            color: root.cText
                                            font.family: root.fSans
                                            font.pixelSize: 11
                                            font.weight: qjActive ? Font.Bold : Font.DemiBold
                                        }
                                    }
                                    MouseArea {
                                        id: qjMa
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: {
                                            root.searchQuery = ""
                                            root.switchTab(qjActive ? "home" : modelData.tab)
                                        }
                                    }
                                }
                            }
                        }
                    }

                    // Right Column: Apps Card with internal horizontal paging & centered < • • • >
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        radius: 20
                        color: root.withAlpha(root.cBgCard, 0.42)
                        border.width: 1
                        border.color: root.withAlpha(root.cOutline, 0.36)

                        ColumnLayout {
                            anchors.fill: parent
                            anchors.margins: 16
                            spacing: 8

                            RowLayout {
                                Layout.fillWidth: true
                                Text {
                                    text: {
                                        const cur = (root.pagesModel && pagePager.currentIndex >= 0 && pagePager.currentIndex < root.pagesModel.length)
                                            ? root.pagesModel[pagePager.currentIndex]
                                            : null
                                        return (cur && cur.section) ? cur.section : "APPLICATIONS"
                                    }
                                    color: (root.activeTab === "hacking" || root.activeTab === "bsd") && root.searchQuery.trim().length === 0
                                        ? root.cRed
                                        : root.cAccent
                                    font.family: root.fMono
                                    font.pixelSize: 11
                                    font.weight: Font.Bold
                                    font.letterSpacing: 1.2
                                }
                                Item { Layout.fillWidth: true }
                                Text {
                                    visible: root.activeTab === "home" && root.searchQuery.trim().length === 0
                                    text: pagePager.currentIndex === 0 ? "› All Host Apps (" + root.homeApps.length + ")" : "‹ Back to Pinned"
                                    color: root.cMuted
                                    font.family: root.fSans
                                    font.pixelSize: 11
                                    MouseArea {
                                        anchors.fill: parent
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: {
                                            if (pagePager.currentIndex === 0 && pagePager.count > 1) pagePager.currentIndex = 1
                                            else pagePager.currentIndex = 0
                                        }
                                    }
                                }
                            }

                            Item {
                                Layout.fillWidth: true
                                Layout.fillHeight: true

                                ListView {
                                    id: pagePager
                                    anchors.fill: parent
                                    orientation: ListView.Horizontal
                                    snapMode: ListView.SnapOneItem
                                    highlightRangeMode: ListView.StrictlyEnforceRange
                                    highlightMoveDuration: 240
                                    boundsBehavior: Flickable.StopAtBounds
                                    clip: true
                                    model: root.pagesModel
                                    onModelChanged: {
                                        if (currentIndex >= count) currentIndex = 0
                                    }

                                    delegate: Item {
                                        required property var modelData
                                        required property int index
                                        width: pagePager.width
                                        height: pagePager.height

                                        GridView {
                                            id: pageGridView
                                            readonly property bool pageShowBadge: !!(modelData && modelData.showBadge)
                                            anchors.fill: parent
                                            visible: modelData.kind === "grid"
                                            cellWidth: Math.floor(width / 4)
                                            cellHeight: Math.floor(height / 3)
                                            interactive: false
                                            clip: true
                                            model: modelData.apps || []
                                            delegate: Item {
                                                required property var modelData
                                                width: GridView.view.cellWidth
                                                height: GridView.view.cellHeight
                                                Loader {
                                                    anchors.fill: parent
                                                    sourceComponent: appTileComp
                                                    onLoaded: {
                                                        item.appData = modelData
                                                        item.showSourceBadge = pageGridView.pageShowBadge
                                                        item.tileHeight = parent.height
                                                    }
                                                }
                                            }
                                        }

                                        Text {
                                            anchors.centerIn: parent
                                            visible: modelData.kind === "empty"
                                            text: modelData.title || ""
                                            color: root.cMuted
                                            font.family: root.fSans
                                            font.pixelSize: 13
                                        }
                                    }
                                }

                                WheelHandler {
                                    property real accum: 0
                                    acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
                                    onWheel: event => {
                                        const delta = Math.abs(event.angleDelta.x) > Math.abs(event.angleDelta.y)
                                            ? event.angleDelta.x
                                            : event.angleDelta.y
                                        if (delta === 0) return
                                        accum += delta
                                        if (accum <= -100) {
                                            accum = 0
                                            if (pagePager.currentIndex < pagePager.count - 1) pagePager.incrementCurrentIndex()
                                        } else if (accum >= 100) {
                                            accum = 0
                                            if (pagePager.currentIndex > 0) pagePager.decrementCurrentIndex()
                                        }
                                    }
                                }
                            }

                            // Centered Page Controls (< • • • >) directly under the Apps Grid
                            Item {
                                Layout.fillWidth: true
                                visible: pagePager.count > 1
                                height: visible ? 28 : 0

                                Row {
                                    anchors.centerIn: parent
                                    spacing: 8

                                    Rectangle {
                                        width: 26; height: 26; radius: 13
                                        color: prevMa.containsMouse ? root.withAlpha(root.cAccent, 0.22) : root.withAlpha(root.cBgSoft, 0.78)
                                        opacity: pagePager.currentIndex > 0 ? 1.0 : 0.35
                                        Text { anchors.centerIn: parent; text: "‹"; color: root.cText; font.family: root.fSans; font.pixelSize: 14; font.weight: Font.Bold }
                                        MouseArea {
                                            id: prevMa
                                            anchors.fill: parent
                                            hoverEnabled: true
                                            cursorShape: pagePager.currentIndex > 0 ? Qt.PointingHandCursor : Qt.ArrowCursor
                                            onClicked: { if (pagePager.currentIndex > 0) pagePager.decrementCurrentIndex() }
                                        }
                                    }

                                    Row {
                                        anchors.verticalCenter: parent.verticalCenter
                                        spacing: 6
                                        visible: pagePager.count <= 12
                                        Repeater {
                                            model: pagePager.count <= 12 ? pagePager.count : 0
                                            delegate: Rectangle {
                                                required property int index
                                                readonly property bool cur: pagePager.currentIndex === index
                                                width: cur ? 20 : 7
                                                height: 7
                                                radius: 3.5
                                                color: cur ? root.cAccent : root.withAlpha(root.cSub, 0.32)
                                                Behavior on width { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                                                Behavior on color { ColorAnimation { duration: 150 } }
                                                MouseArea {
                                                    anchors.fill: parent
                                                    anchors.margins: -3
                                                    cursorShape: Qt.PointingHandCursor
                                                    onClicked: pagePager.currentIndex = index
                                                }
                                            }
                                        }
                                    }

                                    Rectangle {
                                        visible: pagePager.count > 12
                                        anchors.verticalCenter: parent.verticalCenter
                                        height: 24
                                        width: pgCounterTxt.implicitWidth + 20
                                        radius: 12
                                        color: root.withAlpha(root.cBgSoft, 0.85)
                                        border.width: 1
                                        border.color: root.withAlpha(root.cOutline, 0.45)
                                        Text {
                                            id: pgCounterTxt
                                            anchors.centerIn: parent
                                            text: (pagePager.currentIndex + 1) + " / " + pagePager.count
                                            color: root.cAccent
                                            font.family: root.fMono
                                            font.pixelSize: 11
                                            font.weight: Font.Bold
                                        }
                                    }

                                    Rectangle {
                                        width: 26; height: 26; radius: 13
                                        color: nextMa.containsMouse ? root.withAlpha(root.cAccent, 0.22) : root.withAlpha(root.cBgSoft, 0.78)
                                        opacity: pagePager.currentIndex < pagePager.count - 1 ? 1.0 : 0.35
                                        Text { anchors.centerIn: parent; text: "›"; color: root.cText; font.family: root.fSans; font.pixelSize: 14; font.weight: Font.Bold }
                                        MouseArea {
                                            id: nextMa
                                            anchors.fill: parent
                                            hoverEnabled: true
                                            cursorShape: pagePager.currentIndex < pagePager.count - 1 ? Qt.PointingHandCursor : Qt.ArrowCursor
                                            onClicked: { if (pagePager.currentIndex < pagePager.count - 1) pagePager.incrementCurrentIndex() }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                // ---- Footer: User Profile + Power/Close ----
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12

                    // User Badge
                    Row {
                        spacing: 9
                        Rectangle {
                            width: 28
                            height: 28
                            radius: 14
                            color: root.cBgSoft
                            antialiasing: true
                            border.width: 1
                            border.color: root.withAlpha(root.cAccent, 0.5)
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
                        Column {
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 1
                            Text {
                                text: root.userName
                                color: root.cText
                                font.family: root.fSans
                                font.pixelSize: 12
                                font.weight: Font.DemiBold
                            }
                            Text {
                                text: "Right-click app to Pin · Esc to close"
                                color: root.cMuted
                                font.family: root.fSans
                                font.pixelSize: 10
                            }
                        }
                    }

                    Item { Layout.fillWidth: true }

                    // Quick Action Buttons (Power / Settings / Close)
                    Row {
                        spacing: 6

                        Repeater {
                            model: [
                                { icon: "", tip: "Lock", cmd: ["/bin/sh", root.lockscriptPath], danger: false },
                                { icon: "󰤄", tip: "Suspend", cmd: ["systemctl", "suspend"], danger: false },
                                { icon: "󰍃", tip: "Logout", cmd: ["niri", "msg", "action", "quit"], danger: false },
                                { icon: "󰜉", tip: "Restart", cmd: ["systemctl", "reboot"], danger: true },
                                { icon: "⏻", tip: "Shutdown", cmd: ["systemctl", "poweroff"], danger: true },
                                { icon: "⚙", tip: "Settings", cmd: [root.homeDir + "/.config/ronan-shell/scripts/ronan-ctl", "toggle", "ronan-settings"], danger: false }
                            ]
                            delegate: Rectangle {
                                required property var modelData
                                width: 32; height: 32; radius: 16
                                color: actMa.containsMouse
                                    ? root.withAlpha(modelData.danger ? root.cRed : root.cAccent, 0.22)
                                    : root.withAlpha(root.cBgSoft, 0.7)
                                border.width: 1
                                border.color: actMa.containsMouse
                                    ? root.withAlpha(modelData.danger ? root.cRed : root.cAccent, 0.55)
                                    : root.withAlpha(root.cOutline, 0.4)
                                Behavior on color { ColorAnimation { duration: 120 } }

                                Text {
                                    anchors.centerIn: parent
                                    text: modelData.icon
                                    color: actMa.containsMouse ? (modelData.danger ? root.cRed : root.cAccent) : root.cSub
                                    font.family: root.fMono
                                    font.pixelSize: 13
                                }

                                Rectangle {
                                    visible: actMa.containsMouse
                                    z: 50
                                    anchors.bottom: parent.top
                                    anchors.bottomMargin: 6
                                    anchors.horizontalCenter: parent.horizontalCenter
                                    width: tipLbl.implicitWidth + 14
                                    height: 22
                                    radius: 7
                                    color: root.withAlpha(root.cBgDeep, 0.96)
                                    border.width: 1
                                    border.color: root.withAlpha(modelData.danger ? root.cRed : root.cAccent, 0.4)
                                    Text {
                                        id: tipLbl
                                        anchors.centerIn: parent
                                        text: modelData.tip
                                        color: modelData.danger ? root.cRed : root.cText
                                        font.family: root.fSans
                                        font.pixelSize: 10
                                        font.weight: Font.DemiBold
                                    }
                                }

                                MouseArea {
                                    id: actMa
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: root.runAction(modelData.cmd)
                                }
                            }
                        }

                        Rectangle {
                            width: 32; height: 32; radius: 16
                            color: clsMa.containsMouse ? root.withAlpha(root.cRed, 0.25) : root.withAlpha(root.cBgSoft, 0.7)
                            border.width: 1
                            border.color: root.withAlpha(root.cOutline, 0.4)
                            Text {
                                anchors.centerIn: parent
                                text: "✕"
                                color: clsMa.containsMouse ? root.cRed : root.cSub
                                font.family: root.fSans
                                font.pixelSize: 12
                                font.weight: Font.Bold
                            }
                            MouseArea {
                                id: clsMa
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: root.closeDrawer()
                            }
                        }
                    }
                }
            }

            // ---- Right-Click Pin/Unpin Context Popover ----
            Rectangle {
                id: ctxMenu
                visible: root.ctxVisible && root.ctxApp !== null
                x: root.ctxX
                y: root.ctxY
                width: 196
                height: ctxCol.implicitHeight + 12
                radius: 14
                color: root.cBgCard
                border.width: 1
                border.color: root.withAlpha(root.cAccent, 0.45)
                z: 50

                Column {
                    id: ctxCol
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.margins: 6
                    spacing: 4

                    Rectangle {
                        width: parent.width
                        height: 30
                        radius: 8
                        color: ctxLaunchMa.containsMouse ? root.withAlpha(root.cAccent, 0.18) : "transparent"
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.left: parent.left
                            anchors.leftMargin: 10
                            text: "󰀻  Launch App"
                            color: root.cText
                            font.family: root.fSans
                            font.pixelSize: 12
                        }
                        MouseArea {
                            id: ctxLaunchMa
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                const a = root.ctxApp
                                root.ctxVisible = false
                                root.launchApp(a)
                            }
                        }
                    }

                    Rectangle {
                        width: parent.width
                        height: 30
                        radius: 8
                        color: ctxDockPinMa.containsMouse ? root.withAlpha(root.cAccent, 0.18) : "transparent"
                        readonly property bool dockPinnedNow: root.ctxApp ? root.isPinnedToDock(root.ctxApp) : false
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.left: parent.left
                            anchors.leftMargin: 10
                            text: parent.dockPinnedNow ? "󰐄  Unpin from Dock" : "󰐃  Pin to Dock"
                            color: parent.dockPinnedNow ? root.cRed : root.cAccent
                            font.family: root.fSans
                            font.pixelSize: 12
                            font.weight: Font.DemiBold
                        }
                        MouseArea {
                            id: ctxDockPinMa
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                const a = root.ctxApp
                                root.ctxVisible = false
                                root.toggleDockPin(a)
                            }
                        }
                    }

                    Rectangle {
                        width: parent.width
                        height: 30
                        radius: 8
                        color: ctxPinMa.containsMouse ? root.withAlpha(root.cAccent, 0.18) : "transparent"
                        readonly property bool pinnedNow: root.ctxApp ? root.isPinned(root.ctxApp.id) : false
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.left: parent.left
                            anchors.leftMargin: 10
                            text: parent.pinnedNow ? "󰐄  Unpin from Home" : "󰐃  Pin to Home"
                            color: parent.pinnedNow ? root.cRed : root.cSub
                            font.family: root.fSans
                            font.pixelSize: 12
                        }
                        MouseArea {
                            id: ctxPinMa
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                const a = root.ctxApp
                                root.ctxVisible = false
                                root.togglePin(a)
                            }
                        }
                    }
                }
            }
        }
    }
}
