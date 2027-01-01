// Ronan Shell Settings — Native Quickshell Control Center
// Expanded 19-page modular rebuild with smooth open/close animations,
// dynamic native Niri blur (BackgroundEffect.blurRegion), and live
// wallpaper/theme-reactive colors synced via wallswitch-palette.json.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import "components"
import "pages"

Scope {
    id: root

    // ---- Paths ----
    readonly property string homeDir: Quickshell.env("HOME") || ""
    readonly property string palettePath: homeDir + "/.cache/ronan-shell/wallswitch-palette.json"
    readonly property string backendScript: Qt.resolvedUrl("settings_backend.py").toString().replace(/^file:\/\//, "")

    // ---- Live wallpaper / theme palette ----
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
    function withAlpha(c, alpha) {
        return Qt.rgba(c.r, c.g, c.b, alpha)
    }

    property color cBgDeep: palColor("surface", "#141210")
    property color cBgCard: palColor("surface_container", "#1d1a16")
    property color cBgCardSoft: palColor("surface_container_high", "#2a251e")
    property color cBgHover: mixColor(cBgCardSoft, cText, 0.08)
    property color cText: palColor("on_surface", "#f5f1e6")
    property color cTextBright: mixColor(cText, "#ffffff", 0.35)
    property color cSub: palColor("on_surface_variant", "#c4bba8")
    property color cMuted: mixColor(cSub, cBgDeep, 0.35)
    property color cAccent: palColor("primary", "#f5bf56")
    property color cOnAccent: palColor("on_primary", "#141210")
    property color cAccentHi: palColor("tertiary", "#ffe084")
    property color cSecondary: palColor("secondary", "#c9944a")
    property color cOutline: palColor("outline", "#524738")
    readonly property color cBorder: withAlpha(cOutline, 0.56)
    readonly property color cDivider: Qt.rgba(cText.r, cText.g, cText.b, 0.09)
    readonly property color cGreen: "#88c9a1"
    readonly property color cRed: "#e05a58"
    readonly property color cBlue: "#7a89c2"
    readonly property string fTitle: "Adwaita Sans, Noto Sans"
    readonly property string fMono: "Departure Mono"

    Behavior on cBgDeep { ColorAnimation { duration: 220 } }
    Behavior on cBgCard { ColorAnimation { duration: 220 } }
    Behavior on cBgCardSoft { ColorAnimation { duration: 220 } }
    Behavior on cAccent { ColorAnimation { duration: 220 } }
    Behavior on cAccentHi { ColorAnimation { duration: 220 } }
    Behavior on cSecondary { ColorAnimation { duration: 220 } }

    // ---- Open / close animation state ----
    property bool opened: false
    property bool animClosing: false
    property real animProgress: 0.0
    property bool authPassthrough: false
    property real settingsGlassAlpha: 0.78

    // Page switching transition
    property string activeTab: "wallpaper"
    property real pageOpacity: 1.0
    property real pageOffsetY: 0.0
    property string navSearch: ""

    // ---- Data stores ----
    property var settingsData: ({})
    property string activeTheme: "rayin-rpg"
    property var themes: []
    property var accentPresets: []
    property string currentWallpaper: ""
    property var wallpaperDirs: []
    property var wallpapers: []
    property bool wallpapersLoaded: false
    property bool applyingTheme: false
    property string cursorTheme: "Ronan-Fursona-Pixel"
    property int cursorSize: 64
    property string iconTheme: ""
    property string papirusColor: "deeporange"
    property var papirusColors: []
    property var cursorThemes: []
    property var iconThemes: []
    property var fontFamilies: []
    property bool cursorsLoaded: false
    property var avatarData: ({ source_path: "", format: "portrait", anchor: "top", preview: "" })
    property int avatarCacheBust: 0
    property var plasmalogin: ({ active: "minimal", writable: true, presets: [] })
    property var niriCfg: ({ gaps: 10, corner_radius: 14, focus_ring_width: 2, shadow_on: true, animations_on: true, anim_slowdown: 0.9, center_focused_column: "never", window_opacity: 0.92, layer_blurs: [] })
    property bool niriValidateOk: true
    property bool dndOn: false
    property string fontName: "Adwaita Sans 11"
    property string monoFontName: "Departure Mono 10"
    property string colorScheme: "prefer-dark"
    property var powerBundle: ({ power_status: {}, tdp_status: {}, cpu_temp: "--°C", power_profile: "" })
    property var liveBg: ({ daemon_online: false, enabled: false, paused: false, reason: "—", workspace_id: "—", live_stat: "Stopped", sway_stat: "Stopped" })
    property var displays: []
    property var aboutInfo: ({})
    property var dockPins: []
    property var availablePinApps: []
    property var plugins: []
    property var diagServices: []
    property var diagRollbacks: []
    property var keybinds: []
    property bool keybindsLoaded: false

    // ---- Toast banner ----
    property string toastText: ""
    property bool toastVisible: false
    Timer {
        id: toastTimer
        interval: 2600
        repeat: false
        onTriggered: root.toastVisible = false
    }
    function flashStatus(msg) {
        if (!msg) return
        root.toastText = msg
        root.toastVisible = true
        toastTimer.restart()
    }

    // ---- Modal overlay (Confirm / Plugin Install / Plugin Scaffold) ----
    property bool modalVisible: false
    property string modalMode: "" // confirm | install-plugin | scaffold-plugin
    property string modalTitle: ""
    property string modalMessage: ""
    property string modalConfirmLabel: "Confirm"
    property bool modalDanger: false
    property var modalCallback: null
    property string modalInput1: ""
    property string modalInput2: ""
    property string modalInput3: "bar-module"
    property string modalInput4: ""

    function askConfirm(title, message, btnLabel, danger, cb) {
        modalMode = "confirm"
        modalTitle = title
        modalMessage = message
        modalConfirmLabel = btnLabel || "Confirm"
        modalDanger = Boolean(danger)
        modalCallback = cb
        modalVisible = true
    }
    function openInstallPluginModal() {
        modalMode = "install-plugin"
        modalTitle = "Install Plugin"
        modalMessage = "Paste a local folder path, .zip archive, or Git URL."
        modalInput1 = ""
        modalVisible = true
    }
    function openScaffoldPluginModal() {
        modalMode = "scaffold-plugin"
        modalTitle = "Create New Plugin"
        modalMessage = "Scaffold a starter plugin in ~/.config/ronan-shell/plugins/"
        modalInput1 = ""
        modalInput2 = ""
        modalInput3 = "bar-module"
        modalInput4 = ""
        modalVisible = true
    }
    function closeModal() {
        modalVisible = false
        modalCallback = null
    }

    // ---- Page Registry (19 pages across 4 categories) ----
    readonly property var pageRegistry: [
        // Appearance
        { key: "wallpaper", title: "Wallpaper", nav: "Wallpaper", icon: "󰸉", cat: "Appearance", sub: "Choose backdrop or register a wallpaper folder", kw: "wallpaper backdrop image folder pictures" },
        { key: "themes", title: "Shell Themes", nav: "Themes", icon: "󰔎", cat: "Appearance", sub: "Switch full color palette, terminal, compositor, and wallpaper in one click", kw: "theme palette gruvbox catppuccin cyber alpine skybound sunset" },
        { key: "cursor", title: "Cursor & Icons", nav: "Cursor & Icons", icon: "󰇀", cat: "Appearance", sub: "Preview installed XCursor themes, adjust pointer scale, and switch multi-color icon packs", kw: "cursor mouse pointer icon theme size pixel dragon papirus folder color warna" },
        { key: "avatar", title: "Avatar & PlasmaLogin", nav: "Avatar", icon: "󰀄", cat: "Appearance", sub: "Set Portrait (70:88) or Square (1:1) user avatar for Ronan Shell & PlasmaLogin", kw: "avatar face portrait plasmalogin profile" },
        { key: "live_bg", title: "Live Wallpaper", nav: "Live Wallpaper", icon: "󰐌", cat: "Appearance", sub: "Control GLES3 shader backdrop, eye-tracking, and Smart Auto-Pause telemetry", kw: "live wallpaper shader particles gpu auto-pause animation eye mata melirik gaze tracker snow salju winter live2d blink scarf ear telinga syal kedip" },
        { key: "plasmalogin", title: "Login & Lock Screen", nav: "Login Screen", icon: "󰍂", cat: "Appearance", sub: "Switch between Minimal Dragon and Classic RPG (Beast / Ranger) for Lockscreen & PlasmaLogin", kw: "plasmalogin lockscreen hyprlock login greeter minimal dragon beast rayin ranger rollback" },
        { key: "appearance", title: "Appearance & Fonts", nav: "Appearance", icon: "󰏘", cat: "Appearance", sub: "Accent tokens, surface glass opacity, fonts, and color scheme", kw: "accent opacity transparency color alpha font mono dark light" },
        // Shell Layout
        { key: "bar", title: "Bar Layout", nav: "Bar Layout", icon: "󰘔", cat: "Shell Layout", sub: "Move the system bar edge and control active modules", kw: "bar waybar top bottom left right clock hermes" },
        { key: "dock", title: "Dock", nav: "Dock", icon: "󰀻", cat: "Shell Layout", sub: "Configure dock placement, icon scale, zoom, and pinned apps", kw: "dock pin magnification zoom icon add app" },
        { key: "widgets", title: "Desktop Widgets", nav: "Widgets", icon: "󰕮", cat: "Shell Layout", sub: "Toggle desktop cards, visualizer, synced lyrics, notes & actions", kw: "widget clock calendar visualizer lyrics media notes todo actions" },
        { key: "launcher", title: "Launchers & Fly-Pie", nav: "Launchers", icon: "󰀻", cat: "Shell Layout", sub: "Configure Quickshell menus, Fly-Pie, and Nix/Distrobox/BSD/Kali bar pills", kw: "launcher fly-pie app-grid menu distrobox nix bsd kali" },
        // Compositor & System
        { key: "niri", title: "Compositor & Blur", nav: "Compositor & Blur", icon: "󱂬", cat: "Compositor & System", sub: "Configure Niri layout, corners, animations, shadows & per-layer frosted blur", kw: "niri blur compositor window gaps corner radius shadow animation opacity" },
        { key: "display", title: "Display & Monitor", nav: "Display", icon: "󰍹", cat: "Compositor & System", sub: "Inspect connected monitors, refresh rate, VRR, and adjust display scale", kw: "display monitor screen resolution scale hz vrr output" },
        { key: "idle_dnd", title: "Idle, Lock & DND", nav: "Idle & DND", icon: "󰒲", cat: "Compositor & System", sub: "Configure auto-lock, display power-off timers, and Do Not Disturb", kw: "idle lock hyprlock sleep dpms swayidle dnd notifications" },
        { key: "power", title: "Power & Performance", nav: "Power & Perf", icon: "󰔏", cat: "Compositor & System", sub: "System power profiles, hardware telemetry, and Ryzen 15W TDP limit", kw: "power thermal tdp ryzen cpu gpu watts temperature limit15 battery saver" },
        { key: "shortcuts", title: "Keyboard Shortcuts", nav: "Shortcuts", icon: "󰌌", cat: "Compositor & System", sub: "Searchable live reference of all Niri keybindings", kw: "shortcut keybind hotkey mod key bindings" },
        // Recovery & Extensions
        { key: "plugins", title: "Community Plugins", nav: "Plugins", icon: "󰐱", cat: "Recovery & Extensions", sub: "Install, enable, run, or scaffold third-party modules", kw: "plugin extension community install scaffold" },
        { key: "backup", title: "Backup & Recovery", nav: "Backup & Recovery", icon: "󰆓", cat: "Recovery & Extensions", sub: "Create config snapshots, trigger rollbacks, and inspect live daemon health", kw: "backup rollback restore snapshot service diagnostics restart cache" },
        { key: "about", title: "System & About", nav: "About", icon: "󰋼", cat: "Recovery & Extensions", sub: "OS, kernel, compositor, hardware specs & quick config paths", kw: "about system info os kernel cpu gpu ram uptime version" }
    ]

    readonly property var categoryOrder: ["Appearance", "Shell Layout", "Compositor & System", "Recovery & Extensions"]

    readonly property var filteredNavPages: {
        const q = navSearch.trim().toLowerCase()
        if (!q) return pageRegistry
        return pageRegistry.filter(p =>
            p.title.toLowerCase().indexOf(q) !== -1 ||
            p.nav.toLowerCase().indexOf(q) !== -1 ||
            p.sub.toLowerCase().indexOf(q) !== -1 ||
            p.kw.toLowerCase().indexOf(q) !== -1
        )
    }

    readonly property var currentPageMeta: {
        for (let i = 0; i < pageRegistry.length; i++) {
            if (pageRegistry[i].key === activeTab) return pageRegistry[i]
        }
        return pageRegistry[0]
    }

    function pagesInCategory(cat) {
        return filteredNavPages.filter(p => p.cat === cat)
    }

    // ---- Config accessors ----
    function cfgAppearance(k, fb) {
        const s = settingsData && settingsData.appearance
        return (s && s[k] !== undefined) ? s[k] : fb
    }
    function cfgBar(k, fb) {
        const s = settingsData && settingsData.bar
        return (s && s[k] !== undefined) ? s[k] : fb
    }
    function cfgDock(k, fb) {
        const s = settingsData && settingsData.dock
        return (s && s[k] !== undefined) ? s[k] : fb
    }
    function cfgWidgets(k, fb) {
        const s = settingsData && settingsData.widgets
        return (s && s[k] !== undefined) ? s[k] : fb
    }
    function cfgIdle(k, fb) {
        const s = settingsData && settingsData.idle
        return (s && s[k] !== undefined) ? s[k] : fb
    }

    // ---- Dynamic Process Runner ----
    property bool powerRefreshing: false
    property bool liveBgRefreshing: false

    Component {
        id: procComponent
        Process {
            id: dynProc
            property var callback: null
            property bool _handled: false
            property int _exitCode: 0
            function _finish(parsed) {
                if (_handled) return
                _handled = true
                _exitFallbackTimer.stop()
                const cb = dynProc.callback
                dynProc.callback = null
                if (cb) cb(parsed)
                dynProc.destroy()
            }
            property Timer _exitFallbackTimer: Timer {
                interval: 500
                repeat: false
                onTriggered: dynProc._finish({ ok: false, error: "Process exited (" + dynProc._exitCode + ")" })
            }
            stdout: StdioCollector {
                onStreamFinished: {
                    let parsed = null
                    try { parsed = JSON.parse(text) } catch (e) { parsed = { ok: false, error: text || "Invalid JSON" } }
                    dynProc._finish(parsed)
                }
            }
            onExited: (code) => {
                dynProc._exitCode = code
                if (!dynProc._handled) _exitFallbackTimer.start()
            }
        }
    }

    function runBackend(args, callback) {
        const fullCmd = ["/usr/bin/python3", root.backendScript].concat(args)
        const p = procComponent.createObject(root, { command: fullCmd, callback: callback || null })
        if (p) p.running = true
    }

    function runAction(args, toastMsg) {
        runBackend(args, function(res) {
            if (res && res.ok) {
                if (toastMsg) root.flashStatus(toastMsg)
            } else if (res && res.error) {
                root.flashStatus("Error: " + res.error)
            }
        })
    }

    // ---- Data loaders ----
    function loadBootstrap() {
        runBackend(["bootstrap"], function(res) {
            if (!res || !res.ok) return
            root.settingsData = res.settings || {}
            const savedGlass = res.settings && res.settings.appearance && res.settings.appearance.settings_opacity
            if (savedGlass !== undefined && Number(savedGlass) >= 0.45 && Number(savedGlass) <= 0.96) {
                root.settingsGlassAlpha = Number(savedGlass)
            }
            root.activeTheme = res.active_theme || "rayin-rpg"
            root.themes = res.themes || []
            root.accentPresets = res.accent_presets || []
            root.currentWallpaper = res.current_wallpaper || ""
            root.wallpaperDirs = res.wallpaper_dirs || []
            root.cursorTheme = res.cursor_theme || "Ronan-Fursona-Pixel"
            root.cursorSize = Number(res.cursor_size || 64)
            root.iconTheme = res.icon_theme || ""
            if (res.papirus_color) root.papirusColor = res.papirus_color
            if (res.papirus_colors) root.papirusColors = res.papirus_colors
            root.avatarData = res.avatar || root.avatarData
            root.plasmalogin = res.plasmalogin || root.plasmalogin
            root.niriCfg = res.niri || root.niriCfg
            root.dndOn = Boolean(res.dnd)
            root.fontName = res.font_name || "Adwaita Sans 11"
            root.monoFontName = res.mono_font_name || "Departure Mono 10"
            root.colorScheme = res.color_scheme || "prefer-dark"
            root.powerBundle = res.power || root.powerBundle
            root.liveBg = res.live_bg || root.liveBg
            root.displays = res.displays || []
            root.aboutInfo = res.about || {}
            onTabActivated(root.activeTab)
        })
    }

    function loadWallpapers() {
        runBackend(["wallpapers"], function(res) {
            if (!res || !res.ok) return
            root.wallpaperDirs = res.dirs || []
            root.wallpapers = res.items || []
            root.wallpapersLoaded = true
        })
    }

    function loadCursors() {
        runBackend(["cursors"], function(res) {
            if (!res || !res.ok) return
            root.cursorTheme = res.active_theme || root.cursorTheme
            root.cursorSize = Number(res.active_size || root.cursorSize)
            root.iconTheme = res.active_icon || root.iconTheme
            if (res.papirus_color) root.papirusColor = res.papirus_color
            if (res.papirus_colors) root.papirusColors = res.papirus_colors
            root.cursorThemes = res.cursors || []
            root.iconThemes = res.icons || []
            root.fontFamilies = res.fonts || []
            root.cursorsLoaded = true
        })
    }

    function loadPins() {
        runBackend(["pins"], function(res) {
            if (!res || !res.ok) return
            root.dockPins = res.pins || []
            root.availablePinApps = res.available || []
        })
    }

    function loadPlugins() {
        runBackend(["plugins"], function(res) {
            if (!res || !res.ok) return
            root.plugins = res.plugins || []
        })
    }

    function loadDiagnostics() {
        runBackend(["diagnostics"], function(res) {
            if (!res || !res.ok) return
            root.diagServices = res.services || []
            root.diagRollbacks = res.rollbacks || []
        })
    }

    function loadKeybinds() {
        runBackend(["keybinds"], function(res) {
            if (!res || !res.ok) return
            root.keybinds = res.binds || []
            root.keybindsLoaded = true
        })
    }

    function refreshLiveBg() {
        if (root.liveBgRefreshing) return
        root.liveBgRefreshing = true
        runBackend(["live-bg-status"], function(res) {
            root.liveBgRefreshing = false
            if (res && res.ok && res.live_bg) root.liveBg = res.live_bg
        })
    }

    function refreshPower() {
        if (root.powerRefreshing) return
        root.powerRefreshing = true
        runBackend(["power-status"], function(res) {
            root.powerRefreshing = false
            if (res && res.ok) root.powerBundle = res
        })
    }

    function refreshDisplays() {
        runBackend(["displays"], function(res) {
            if (res && res.ok) root.displays = res.displays || []
        })
    }

    function onTabActivated(key) {
        if (key === "wallpaper" && !wallpapersLoaded) loadWallpapers()
        if ((key === "cursor" || key === "appearance") && !cursorsLoaded) loadCursors()
        if (key === "dock") loadPins()
        if (key === "plugins") loadPlugins()
        if (key === "backup") loadDiagnostics()
        if (key === "shortcuts" && !keybindsLoaded) loadKeybinds()
        if (key === "live_bg") refreshLiveBg()
        if (key === "power") refreshPower()
        if (key === "display") refreshDisplays()
    }

    // ---- Live polling when on telemetry tabs ----
    Timer {
        interval: 2500
        running: root.opened && !root.animClosing && (root.activeTab === "live_bg" || root.activeTab === "power")
        repeat: true
        onTriggered: {
            if (root.activeTab === "live_bg") root.refreshLiveBg()
            else if (root.activeTab === "power") root.refreshPower()
        }
    }

    // ---- Mutations ----
    function setSetting(section, key, val) {
        // Optimistic update
        const copy = JSON.parse(JSON.stringify(root.settingsData || {}))
        if (!copy[section]) copy[section] = {}
        copy[section][key] = val
        root.settingsData = copy
        runBackend(["set-setting", section, key, JSON.stringify(val)], function(res) {
            if (res && res.ok) {
                if (res.settings) root.settingsData = res.settings
                root.flashStatus("Saved " + key.replace(/_/g, " "))
            } else {
                root.flashStatus("Error: " + ((res && res.error) || "failed"))
            }
        })
    }

    function applyWallpaper(path) {
        root.currentWallpaper = path
        const fname = path.split("/").pop()
        root.flashStatus("Applying " + fname + "...")
        runBackend(["apply-wallpaper", path], function(res) {
            if (res && res.ok) {
                paletteFile.reload()
                root.flashStatus("Applied " + fname)
            } else {
                root.flashStatus("Wallpaper error: " + ((res && res.error) || "failed"))
            }
        })
    }

    function randomWallpaper() {
        root.flashStatus("Picking random wallpaper...")
        runBackend(["random-wallpaper"], function(res) {
            if (res && res.ok) {
                root.currentWallpaper = res.path
                paletteFile.reload()
                root.flashStatus("Applied " + res.name)
            } else {
                root.flashStatus("Error: " + ((res && res.error) || "failed"))
            }
        })
    }

    function addWallpaperFolder() {
        root.authPassthrough = true
        runBackend(["add-wp-folder"], function(res) {
            root.authPassthrough = false
            if (res && res.ok) {
                root.wallpaperDirs = res.dirs || []
                root.wallpapers = res.items || []
                root.flashStatus("Added folder: " + res.added)
            }
        })
    }

    function applyTheme(tid) {
        if (root.applyingTheme) return
        root.applyingTheme = true
        root.flashStatus("Applying theme " + tid + "...")
        runBackend(["apply-theme", tid], function(res) {
            root.applyingTheme = false
            if (res && res.ok) {
                root.activeTheme = res.active_theme || tid
                if (res.settings) root.settingsData = res.settings
                if (res.accent_presets) root.accentPresets = res.accent_presets
                paletteFile.reload()
                root.flashStatus("Theme switched to " + (res.theme_name || tid))
            } else {
                root.flashStatus("Theme error: " + ((res && res.error) || "failed"))
            }
        })
    }

    function nextTheme() {
        if (root.applyingTheme) return
        root.applyingTheme = true
        root.flashStatus("Switching to next theme...")
        runBackend(["next-theme"], function(res) {
            root.applyingTheme = false
            if (res && res.ok) {
                root.activeTheme = res.active_theme
                if (res.settings) root.settingsData = res.settings
                if (res.accent_presets) root.accentPresets = res.accent_presets
                paletteFile.reload()
                root.flashStatus("Theme switched to " + res.theme_name)
            }
        })
    }

    function setAccent(name, hx) {
        runBackend(["set-accent", name, hx], function(res) {
            if (res && res.ok) {
                if (res.settings) root.settingsData = res.settings
                root.flashStatus("Accent set to " + name)
            }
        })
    }

    function resetDefaults() {
        root.flashStatus("Restoring defaults...")
        runBackend(["reset-defaults"], function(res) {
            if (res && res.ok) {
                if (res.settings) root.settingsData = res.settings
                paletteFile.reload()
                root.loadBootstrap()
                root.flashStatus("Restored default settings")
            }
        })
    }

    function applyCursor(name, size) {
        root.cursorTheme = name
        root.cursorSize = size
        runBackend(["apply-cursor", name, String(size)], function(res) {
            if (res && res.ok) root.flashStatus("Cursor: " + name + " (" + size + "px)")
            else root.flashStatus("Cursor warning: " + ((res && res.message) || "failed"))
        })
    }

    function applyIconTheme(name) {
        root.iconTheme = name
        runBackend(["apply-icon-theme", name], function(res) {
            if (res && res.ok) root.flashStatus("Icons set to " + name)
        })
    }

    function setPapirusColor(colorId, label) {
        root.iconTheme = "Papirus-Dark-Ronan"
        root.papirusColor = colorId
        root.flashStatus("Applying " + (label || colorId) + " folder icons...")
        runBackend(["set-papirus-color", colorId], function(res) {
            if (res && res.ok) {
                root.iconTheme = res.icon_theme || "Papirus-Dark-Ronan"
                root.papirusColor = res.color || colorId
                if (res.settings) root.settingsData = res.settings
                root.flashStatus("Papirus Icons: " + (label || colorId))
            } else {
                root.flashStatus("Icon color error: " + ((res && res.error) || "failed"))
            }
        })
    }

    function setSystemFont(val) {
        root.fontName = val
        runBackend(["system-font", val], function(res) {
            if (res && res.ok) root.flashStatus("UI font: " + val)
        })
    }

    function setSystemMonoFont(val) {
        root.monoFontName = val
        runBackend(["system-mono-font", val], function(res) {
            if (res && res.ok) root.flashStatus("Mono font: " + val)
        })
    }

    function setColorScheme(val) {
        root.colorScheme = val
        runBackend(["color-scheme", val], function(res) {
            if (res && res.ok) root.flashStatus("Color scheme updated")
        })
    }

    function pickAvatar() {
        root.authPassthrough = true
        runBackend(["avatar-pick"], function(res) {
            root.authPassthrough = false
            if (res && res.ok) {
                root.avatarData = {
                    source_path: res.source_path,
                    format: root.avatarData.format || "portrait",
                    anchor: root.avatarData.anchor || "top",
                    preview: res.preview
                }
                root.avatarCacheBust++
                root.flashStatus("Selected avatar image")
            }
        })
    }

    function setAvatarFormat(fmt, anchor) {
        root.avatarData = {
            source_path: root.avatarData.source_path,
            format: fmt,
            anchor: anchor,
            preview: root.avatarData.preview
        }
        runBackend(["avatar-set", fmt, anchor], function(res) {
            if (res && res.ok) root.flashStatus("Avatar format saved")
        })
    }

    function applyAvatar() {
        root.authPassthrough = true
        root.flashStatus("Applying avatar (may prompt auth)...")
        runBackend(["avatar-apply"], function(res) {
            root.authPassthrough = false
            if (res && res.ok) {
                root.avatarCacheBust++
                root.flashStatus(res.system_synced ? "Avatar synced to ~/.face & PlasmaLogin" : "Updated ~/.face")
            } else {
                root.flashStatus("Avatar error: " + ((res && res.error) || "failed"))
            }
        })
    }

    function setPlasmaloginPreset(key) {
        runBackend(["plasmalogin-set", key], function(res) {
            if (res && res.ok && res.plasmalogin) {
                root.plasmalogin = res.plasmalogin
                root.flashStatus("Login screen preset: " + (key === "beast" ? "Beast (Rayin)" : "Ranger (Ronan)"))
            } else {
                root.flashStatus("Error: " + ((res && res.error) || "failed"))
            }
        })
    }

    function toggleLiveBg(on) {
        const copy = JSON.parse(JSON.stringify(root.settingsData || {}))
        if (!copy.appearance) copy.appearance = {}
        copy.appearance.live_wallpaper = Boolean(on)
        root.settingsData = copy
        runBackend(["live-bg-toggle", on ? "1" : "0"], function(res) {
            if (res && res.ok && res.live_bg) {
                root.liveBg = res.live_bg
                root.flashStatus(on ? "Live wallpaper enabled" : "Live wallpaper disabled")
            }
        })
    }

    function restartLiveBg() {
        runBackend(["live-bg-restart"], function(res) {
            if (res && res.ok) {
                root.refreshLiveBg()
                root.flashStatus("Live renderer restarted")
            }
        })
    }

    function pinMove(idx, delta) {
        runBackend(["pin-move", String(idx), String(delta)], function(res) {
            if (res && res.ok) {
                root.dockPins = res.pins || []
                root.availablePinApps = res.available || []
                root.flashStatus("Dock order updated")
            }
        })
    }

    function pinRemove(did) {
        runBackend(["pin-remove", did], function(res) {
            if (res && res.ok) {
                root.dockPins = res.pins || []
                root.availablePinApps = res.available || []
                root.flashStatus("Unpinned " + did)
            }
        })
    }

    function pinAdd(did) {
        runBackend(["pin-add", did], function(res) {
            if (res && res.ok) {
                root.dockPins = res.pins || []
                root.availablePinApps = res.available || []
                root.flashStatus("Pinned " + did)
            }
        })
    }

    function setNiri(param, val) {
        runBackend(["niri-set", param, String(val)], function(res) {
            if (res && res.ok) {
                if (res.niri) root.niriCfg = res.niri
                root.niriValidateOk = true
                root.flashStatus("Niri updated: " + param)
            } else {
                root.niriValidateOk = false
                root.flashStatus("Niri rollback: " + ((res && res.message) || "error"))
            }
        })
    }

    function validateNiri() {
        runBackend(["validate-niri"], function(res) {
            root.niriValidateOk = Boolean(res && res.ok)
            root.flashStatus(root.niriValidateOk ? "Niri config valid ✓" : ("Error: " + ((res && res.message) || "invalid")))
        })
    }

    function setDisplayScale(name, scale) {
        runBackend(["display-scale", name, scale], function(res) {
            if (res && res.ok) {
                root.displays = res.displays || []
                root.flashStatus(name + " scale → " + scale + "x")
            } else {
                root.flashStatus("Scale error: " + ((res && res.message) || "failed"))
            }
        })
    }

    function setDnd(on) {
        root.dndOn = Boolean(on)
        runBackend(["dnd-set", on ? "1" : "0"], function(res) {
            if (res && res.ok) root.flashStatus(on ? "Do Not Disturb ON" : "Do Not Disturb OFF")
        })
    }

    function setPowerProfile(prof) {
        runBackend(["power-profile", prof], function(res) {
            if (res && res.ok) {
                root.powerBundle = res
                root.flashStatus("Power profile: " + prof)
            } else {
                root.flashStatus("Error: " + ((res && res.message) || "failed"))
            }
        })
    }

    function installPowerService() {
        root.authPassthrough = true
        root.flashStatus("Installing power service (polkit)...")
        runBackend(["install-power-service"], function(res) {
            root.authPassthrough = false
            if (res && res.ok) {
                root.powerBundle = res
                root.flashStatus("Power service active")
            } else {
                root.flashStatus("Power service install cancelled/failed")
            }
        })
    }

    function toggleTdp(on) {
        root.authPassthrough = on
        runBackend(["tdp-toggle", on ? "1" : "0"], function(res) {
            root.authPassthrough = false
            if (res && res.ok) {
                root.powerBundle = res
                root.flashStatus(on ? "15W TDP limit enabled" : "15W TDP limit stopped")
            }
        })
    }

    function togglePlugin(pid, on) {
        runBackend(["plugin-toggle", pid, on ? "1" : "0"], function(res) {
            if (res && res.ok) {
                root.plugins = res.plugins || []
                root.flashStatus(pid + (on ? " enabled" : " disabled"))
            }
        })
    }

    function removePlugin(pid) {
        runBackend(["plugin-remove", pid], function(res) {
            if (res && res.ok) {
                root.plugins = res.plugins || []
                root.flashStatus("Removed " + pid)
            }
        })
    }

    function createSnapshot() {
        runBackend(["create-snapshot"], function(res) {
            if (res && res.ok) {
                root.loadDiagnostics()
                root.flashStatus("Snapshot saved")
            } else {
                root.flashStatus("Snapshot error: " + ((res && res.error) || "failed"))
            }
        })
    }

    function runRollback(path, label) {
        runBackend(["run-rollback", path], function(res) {
            if (res && res.ok) root.flashStatus("Rollback complete: " + label)
            else root.flashStatus("Rollback error: " + ((res && res.message) || "failed"))
        })
    }

    function clearCaches() {
        runBackend(["clear-caches"], function(res) {
            if (res && res.ok) {
                root.cursorsLoaded = false
                root.flashStatus("Cleared " + (res.removed || 0) + " cached previews")
            }
        })
    }

    // ---- Tab switch with smooth fade+slide ----
    function switchTab(key) {
        if (key === activeTab) {
            onTabActivated(key)
            return
        }
        pageSwapAnim.stop()
        activeTab = key
        pageOpacity = 0.0
        pageOffsetY = 12.0
        onTabActivated(key)
        pageSwapAnim.start()
    }

    ParallelAnimation {
        id: pageSwapAnim
        NumberAnimation { target: root; property: "pageOpacity"; to: 1.0; duration: 210; easing.type: Easing.OutCubic }
        NumberAnimation { target: root; property: "pageOffsetY"; to: 0.0; duration: 210; easing.type: Easing.OutCubic }
    }

    // ---- Open / Close animations ----
    NumberAnimation {
        id: openAnim
        target: root
        property: "animProgress"
        to: 1.0
        duration: 280
        easing.type: Easing.OutCubic
    }
    NumberAnimation {
        id: closeAnim
        target: root
        property: "animProgress"
        to: 0.0
        duration: 200
        easing.type: Easing.InCubic
        onStopped: {
            if (!root.opened) root.animClosing = false
        }
    }

    function openSettings(tab) {
        if (tab && tab.length > 0) {
            activeTab = tab
        }
        closeAnim.stop()
        animClosing = false
        opened = true
        loadBootstrap()
        openAnim.restart()
    }

    function closeSettings() {
        if (!opened) return
        modalVisible = false
        authPassthrough = false
        openAnim.stop()
        animClosing = true
        opened = false
        closeAnim.restart()
    }

    function toggleSettings(tab) {
        if (opened) {
            if (tab && tab.length > 0 && tab !== activeTab) {
                switchTab(tab)
            } else {
                closeSettings()
            }
        } else {
            openSettings(tab)
        }
    }

    // ---- IPC Handler ----
    IpcHandler {
        target: "settings"
        function toggle(): void { root.toggleSettings("") }
        function toggleTab(tab: string): void { root.toggleSettings(tab) }
        function show(): void { root.openSettings("") }
        function showTab(tab: string): void { root.openSettings(tab) }
        function hide(): void { root.closeSettings() }
        function isOpen(): string { return root.opened ? "1" : "0" }
    }

    // =========================================================================
    // Layer-Shell Overlay Surface + Dynamic Native Niri Blur
    // =========================================================================
    PanelWindow {
        id: win
        visible: root.opened || root.animClosing
        screen: Quickshell.screens.length > 0 ? Quickshell.screens[0] : null
        anchors.top: true
        anchors.bottom: true
        anchors.left: true
        anchors.right: true
        color: "transparent"
        exclusiveZone: 0
        WlrLayershell.namespace: "ronan-qs-settings"
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.exclusionMode: ExclusionMode.Ignore
        WlrLayershell.keyboardFocus: (root.opened && !root.authPassthrough) ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        BackgroundEffect.blurRegion: Region {
            item: settingsCard
            radius: settingsCard.radius
        }

        // Scrim backdrop
        Rectangle {
            anchors.fill: parent
            color: Qt.rgba(0.03, 0.025, 0.02, 0.24 * root.animProgress)
            MouseArea {
                anchors.fill: parent
                onClicked: root.closeSettings()
            }
        }

        // Main frosted glass Settings card
        Rectangle {
            id: settingsCard
            width: Math.min(parent.width - 64, 1120)
            height: Math.min(parent.height - 84, 730)
            anchors.centerIn: parent
            radius: 22
            color: root.withAlpha(root.cBgDeep, root.settingsGlassAlpha)
            border.width: 1
            border.color: root.withAlpha(root.cAccent, 0.34)
            opacity: root.animProgress
            scale: 0.93 + 0.07 * root.animProgress
            transform: Translate { y: (1.0 - root.animProgress) * 26 }
            clip: true
            focus: true

            Behavior on color { ColorAnimation { duration: 220 } }
            Behavior on border.color { ColorAnimation { duration: 220 } }

            Keys.onEscapePressed: {
                if (root.modalVisible) root.closeModal()
                else root.closeSettings()
            }
            Keys.onPressed: (event) => {
                if ((event.modifiers & Qt.ControlModifier) && event.key === Qt.Key_F) {
                    searchInput.forceActiveFocus()
                    event.accepted = true
                }
            }

            // Swallow clicks inside the card
            MouseArea { anchors.fill: parent }

            RowLayout {
                anchors.fill: parent
                spacing: 0

                // ==================== LEFT SIDEBAR ====================
                Rectangle {
                    Layout.preferredWidth: 248
                    Layout.fillHeight: true
                    color: root.withAlpha(root.cBgCard, 0.48)

                    Rectangle {
                        anchors.right: parent.right
                        anchors.top: parent.top
                        anchors.bottom: parent.bottom
                        width: 1
                        color: root.cDivider
                    }

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 14
                        spacing: 10

                        // Brand header
                        ColumnLayout {
                            Layout.fillWidth: true
                            Layout.leftMargin: 4
                            spacing: 2
                            Text {
                                text: "RONAN SHELL"
                                color: root.cAccent
                                font.family: root.fMono
                                font.pixelSize: 15
                                font.weight: Font.Bold
                                font.letterSpacing: 1.4
                            }
                            Text {
                                text: "Quickshell Control Center"
                                color: root.cSub
                                font.family: root.fMono
                                font.pixelSize: 10
                            }
                        }

                        // Search bar
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 34
                            radius: 10
                            color: root.withAlpha(root.cBgDeep, 0.65)
                            border.width: 1
                            border.color: searchInput.activeFocus ? root.cAccent : root.cBorder

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 10
                                anchors.rightMargin: 10
                                spacing: 6
                                Text {
                                    text: "󰍉"
                                    color: root.cMuted
                                    font.family: "JetBrainsMono Nerd Font"
                                    font.pixelSize: 13
                                }
                                TextInput {
                                    id: searchInput
                                    Layout.fillWidth: true
                                    color: root.cText
                                    font.family: root.fMono
                                    font.pixelSize: 11
                                    clip: true
                                    onTextChanged: root.navSearch = text
                                    onAccepted: {
                                        if (root.filteredNavPages.length > 0) {
                                            root.switchTab(root.filteredNavPages[0].key)
                                        }
                                    }
                                    Text {
                                        visible: !searchInput.text
                                        text: "Search settings... (^F)"
                                        color: root.cMuted
                                        font: searchInput.font
                                        anchors.verticalCenter: parent.verticalCenter
                                    }
                                }
                                Text {
                                    visible: searchInput.text.length > 0
                                    text: "✕"
                                    color: root.cSub
                                    font.pixelSize: 10
                                    MouseArea {
                                        anchors.fill: parent
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: searchInput.text = ""
                                    }
                                }
                            }
                        }

                        // Categorized Navigation
                        Flickable {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            contentHeight: navCol.implicitHeight + 12
                            clip: true
                            boundsBehavior: Flickable.StopAtBounds
                            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

                            ColumnLayout {
                                id: navCol
                                width: parent.width - 4
                                spacing: 2

                                Repeater {
                                    model: root.categoryOrder
                                    delegate: ColumnLayout {
                                        required property string modelData
                                        readonly property var catPages: root.pagesInCategory(modelData)
                                        visible: catPages.length > 0
                                        Layout.fillWidth: true
                                        Layout.topMargin: 8
                                        spacing: 3

                                        Text {
                                            text: modelData.toUpperCase()
                                            color: root.cMuted
                                            font.family: root.fMono
                                            font.pixelSize: 9
                                            font.weight: Font.Bold
                                            font.letterSpacing: 1.2
                                            Layout.leftMargin: 8
                                            Layout.bottomMargin: 2
                                        }

                                        Repeater {
                                            model: catPages
                                            delegate: Rectangle {
                                                required property var modelData
                                                readonly property bool isAct: modelData.key === root.activeTab
                                                Layout.fillWidth: true
                                                Layout.preferredHeight: 34
                                                radius: 10
                                                color: isAct
                                                    ? root.withAlpha(root.cAccent, 0.20)
                                                    : (navMa.containsMouse ? root.withAlpha(root.cText, 0.07) : "transparent")
                                                border.width: isAct ? 1 : 0
                                                border.color: root.withAlpha(root.cAccent, 0.55)

                                                Behavior on color { ColorAnimation { duration: 140 } }

                                                Rectangle {
                                                    visible: isAct
                                                    width: 3
                                                    height: 18
                                                    radius: 2
                                                    color: root.cAccent
                                                    anchors.left: parent.left
                                                    anchors.leftMargin: 4
                                                    anchors.verticalCenter: parent.verticalCenter
                                                }

                                                RowLayout {
                                                    anchors.fill: parent
                                                    anchors.leftMargin: 13
                                                    anchors.rightMargin: 10
                                                    spacing: 10

                                                    Text {
                                                        text: modelData.icon
                                                        color: isAct ? root.cAccentHi : root.cSub
                                                        font.family: "JetBrainsMono Nerd Font"
                                                        font.pixelSize: 15
                                                    }
                                                    Text {
                                                        text: modelData.nav
                                                        color: isAct ? root.cTextBright : root.cText
                                                        font.family: root.fMono
                                                        font.pixelSize: 11
                                                        font.weight: isAct ? Font.Bold : Font.Normal
                                                        elide: Text.ElideRight
                                                        Layout.fillWidth: true
                                                    }
                                                }

                                                MouseArea {
                                                    id: navMa
                                                    anchors.fill: parent
                                                    hoverEnabled: true
                                                    cursorShape: Qt.PointingHandCursor
                                                    onClicked: root.switchTab(modelData.key)
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }

                        // Sidebar footer actions
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 6
                            ActionButton {
                                Layout.fillWidth: true
                                text: "Reload Shell"
                                icon: "󰑐"
                                accentColor: root.cAccent; accentTextColor: root.cOnAccent
                                textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.72); borderColor: root.cBorder
                                onClicked: root.runAction(["restart-quickshell"], "Reloading Quickshell host...")
                            }
                            ActionButton {
                                Layout.fillWidth: true
                                text: "Config Folder"
                                icon: "󰉋"
                                accentColor: root.cAccent; accentTextColor: root.cOnAccent
                                textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.72); borderColor: root.cBorder
                                onClicked: root.runAction(["open-path", root.homeDir + "/.config/ronan-shell"], "Opened config folder")
                            }
                        }
                    }
                }

                // ==================== RIGHT CONTENT AREA ====================
                Item {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 22
                        spacing: 16

                        // Page header
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 12

                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 2
                                Text {
                                    text: root.currentPageMeta.title.toUpperCase()
                                    color: root.cAccentHi
                                    font.family: root.fMono
                                    font.pixelSize: 19
                                    font.weight: Font.Bold
                                    font.letterSpacing: 1.0
                                }
                                Text {
                                    text: root.currentPageMeta.sub
                                    color: root.cSub
                                    font.family: root.fMono
                                    font.pixelSize: 11
                                    elide: Text.ElideRight
                                    Layout.fillWidth: true
                                }
                            }

                            // Contextual header actions
                            ActionButton {
                                visible: root.activeTab === "wallpaper"
                                text: "Random"
                                icon: "󰒟"
                                textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.78); borderColor: root.cBorder
                                onClicked: root.randomWallpaper()
                            }
                            ActionButton {
                                visible: root.activeTab === "wallpaper"
                                text: "+ Add Folder"
                                variant: "primary"
                                accentColor: root.cAccent; accentTextColor: root.cOnAccent
                                onClicked: root.addWallpaperFolder()
                            }
                            ActionButton {
                                visible: root.activeTab === "plugins"
                                text: "+ Install"
                                variant: "primary"
                                accentColor: root.cAccent; accentTextColor: root.cOnAccent
                                onClicked: root.openInstallPluginModal()
                            }
                            ActionButton {
                                visible: root.activeTab === "plugins"
                                text: "+ New Plugin"
                                textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.78); borderColor: root.cBorder
                                onClicked: root.openScaffoldPluginModal()
                            }
                            ActionButton {
                                visible: root.activeTab === "backup" || root.activeTab === "live_bg" || root.activeTab === "display" || root.activeTab === "power"
                                icon: "󰑐"
                                text: "Refresh"
                                textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.78); borderColor: root.cBorder
                                onClicked: {
                                    if (root.activeTab === "backup") root.loadDiagnostics()
                                    else if (root.activeTab === "live_bg") root.refreshLiveBg()
                                    else if (root.activeTab === "display") root.refreshDisplays()
                                    else if (root.activeTab === "power") root.refreshPower()
                                }
                            }

                            // Close button
                            ActionButton {
                                text: "✕"
                                btnHeight: 32
                                hPad: 11
                                textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.78); borderColor: root.cBorder
                                onClicked: root.closeSettings()
                            }
                        }

                        // Animated Page Host
                        Item {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            opacity: root.pageOpacity
                            transform: Translate { y: root.pageOffsetY }
                            clip: true

                            AppearancePages {
                                anchors.fill: parent
                                root: root
                                activeTab: root.activeTab
                                visible: ["wallpaper", "themes", "cursor", "avatar", "live_bg", "plasmalogin", "appearance"].indexOf(root.activeTab) !== -1
                            }
                            LayoutPages {
                                anchors.fill: parent
                                root: root
                                activeTab: root.activeTab
                                visible: ["bar", "dock", "widgets", "launcher"].indexOf(root.activeTab) !== -1
                            }
                            SystemPages {
                                anchors.fill: parent
                                root: root
                                activeTab: root.activeTab
                                visible: ["niri", "display", "idle_dnd", "power", "shortcuts"].indexOf(root.activeTab) !== -1
                            }
                            RecoveryPages {
                                anchors.fill: parent
                                root: root
                                activeTab: root.activeTab
                                visible: ["plugins", "backup", "about"].indexOf(root.activeTab) !== -1
                            }
                        }
                    }

                    // Toast Notification Banner
                    Rectangle {
                        id: toastBanner
                        anchors.right: parent.right
                        anchors.bottom: parent.bottom
                        anchors.rightMargin: 22
                        anchors.bottomMargin: root.toastVisible ? 20 : 4
                        height: 36
                        width: Math.min(420, toastLbl.implicitWidth + 28)
                        radius: 12
                        color: root.withAlpha(root.cBgCard, 0.94)
                        border.width: 1
                        border.color: root.withAlpha(root.cAccent, 0.65)
                        opacity: root.toastVisible ? 1.0 : 0.0
                        visible: opacity > 0.01

                        Behavior on opacity { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                        Behavior on anchors.bottomMargin { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }

                        Text {
                            id: toastLbl
                            anchors.centerIn: parent
                            text: root.toastText
                            color: root.cAccentHi
                            font.family: root.fMono
                            font.pixelSize: 11
                            elide: Text.ElideRight
                            width: Math.min(implicitWidth, 392)
                        }
                    }
                }
            }

            // ==================== MODAL OVERLAY ====================
            Rectangle {
                anchors.fill: parent
                color: Qt.rgba(0, 0, 0, 0.54)
                visible: root.modalVisible
                MouseArea {
                    anchors.fill: parent
                    onClicked: root.closeModal()
                }

                Rectangle {
                    width: 440
                    implicitHeight: modalCol.implicitHeight + 36
                    anchors.centerIn: parent
                    radius: 18
                    color: root.withAlpha(root.cBgCard, 0.96)
                    border.width: 1
                    border.color: root.modalDanger ? root.withAlpha(root.cRed, 0.65) : root.withAlpha(root.cAccent, 0.55)
                    MouseArea { anchors.fill: parent }

                    ColumnLayout {
                        id: modalCol
                        anchors.fill: parent
                        anchors.margins: 18
                        spacing: 12

                        Text {
                            text: root.modalTitle
                            color: root.cTextBright
                            font.family: root.fTitle
                            font.pixelSize: 16
                            font.weight: Font.Bold
                        }
                        Text {
                            text: root.modalMessage
                            color: root.cSub
                            font.family: root.fTitle
                            font.pixelSize: 12
                            wrapMode: Text.WordWrap
                            Layout.fillWidth: true
                        }

                        // Install Plugin input
                        RowLayout {
                            visible: root.modalMode === "install-plugin"
                            Layout.fillWidth: true
                            spacing: 8
                            Rectangle {
                                Layout.fillWidth: true; Layout.preferredHeight: 34; radius: 9
                                color: root.withAlpha(root.cBgDeep, 0.8); border.width: 1; border.color: root.cBorder
                                TextInput {
                                    anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10
                                    verticalAlignment: TextInput.AlignVCenter
                                    color: root.cText; font.family: root.fMono; font.pixelSize: 11; clip: true
                                    text: root.modalInput1
                                    onTextEdited: root.modalInput1 = text
                                }
                            }
                            ActionButton {
                                text: "Browse"
                                textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.9); borderColor: root.cBorder
                                onClicked: {
                                    root.authPassthrough = true
                                    root.runBackend(["plugin-browse"], function(res) {
                                        root.authPassthrough = false
                                        if (res && res.ok && res.path) root.modalInput1 = res.path
                                    })
                                }
                            }
                        }

                        // Scaffold Plugin inputs
                        ColumnLayout {
                            visible: root.modalMode === "scaffold-plugin"
                            Layout.fillWidth: true
                            spacing: 8
                            Rectangle {
                                Layout.fillWidth: true; Layout.preferredHeight: 34; radius: 9
                                color: root.withAlpha(root.cBgDeep, 0.8); border.width: 1; border.color: root.cBorder
                                TextInput {
                                    anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10
                                    verticalAlignment: TextInput.AlignVCenter
                                    color: root.cText; font.family: root.fMono; font.pixelSize: 11; clip: true
                                    text: root.modalInput2
                                    onTextEdited: root.modalInput2 = text
                                    Text { visible: !parent.text; text: "Plugin name (e.g. Pomodoro)"; color: root.cMuted; font: parent.font; anchors.verticalCenter: parent.verticalCenter }
                                }
                            }
                            SegmentedControl {
                                options: [
                                    { value: "bar-module", label: "Bar Module" },
                                    { value: "launcher", label: "Launcher" },
                                    { value: "daemon", label: "Daemon" }
                                ]
                                currentValue: root.modalInput3
                                activeColor: root.cAccent; activeTextColor: root.cOnAccent; textColor: root.cSub
                                onSelected: (v) => root.modalInput3 = String(v)
                            }
                            Rectangle {
                                Layout.fillWidth: true; Layout.preferredHeight: 34; radius: 9
                                color: root.withAlpha(root.cBgDeep, 0.8); border.width: 1; border.color: root.cBorder
                                TextInput {
                                    anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10
                                    verticalAlignment: TextInput.AlignVCenter
                                    color: root.cText; font.family: root.fMono; font.pixelSize: 11; clip: true
                                    text: root.modalInput4
                                    onTextEdited: root.modalInput4 = text
                                    Text { visible: !parent.text; text: "Short description..."; color: root.cMuted; font: parent.font; anchors.verticalCenter: parent.verticalCenter }
                                }
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            Item { Layout.fillWidth: true }
                            ActionButton {
                                text: "Cancel"
                                textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.85); borderColor: root.cBorder
                                onClicked: root.closeModal()
                            }
                            ActionButton {
                                text: root.modalMode === "install-plugin" ? "Install"
                                    : (root.modalMode === "scaffold-plugin" ? "Create" : root.modalConfirmLabel)
                                variant: root.modalDanger ? "danger" : "primary"
                                accentColor: root.cAccent; accentTextColor: root.cOnAccent; dangerColor: root.cRed
                                onClicked: {
                                    if (root.modalMode === "confirm") {
                                        const cb = root.modalCallback
                                        root.closeModal()
                                        if (cb) cb()
                                    } else if (root.modalMode === "install-plugin") {
                                        const src = root.modalInput1.trim()
                                        root.closeModal()
                                        if (src) {
                                            root.runBackend(["plugin-install", src], function(res) {
                                                if (res && res.ok) {
                                                    root.plugins = res.plugins || []
                                                    root.flashStatus("Installed " + (res.installed || src))
                                                } else {
                                                    root.flashStatus("Install error: " + ((res && res.error) || "failed"))
                                                }
                                            })
                                        }
                                    } else if (root.modalMode === "scaffold-plugin") {
                                        const name = root.modalInput2.trim()
                                        const ptype = root.modalInput3
                                        const desc = root.modalInput4.trim()
                                        root.closeModal()
                                        if (name) {
                                            root.runBackend(["plugin-scaffold", name, ptype, desc], function(res) {
                                                if (res && res.ok) {
                                                    root.plugins = res.plugins || []
                                                    root.flashStatus("Created plugin: " + name)
                                                } else {
                                                    root.flashStatus("Scaffold error: " + ((res && res.error) || "failed"))
                                                }
                                            })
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
