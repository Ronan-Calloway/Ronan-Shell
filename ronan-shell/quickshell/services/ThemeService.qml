import QtQuick
import Quickshell
import Quickshell.Io

Scope {
    id: root

    readonly property string homeDir: Quickshell.env("HOME") || ""
    readonly property string configDir: homeDir + "/.config/ronan-shell"
    readonly property string cacheDir: homeDir + "/.cache/ronan-shell"
    readonly property string runtimeDir: (Quickshell.env("XDG_RUNTIME_DIR") || "/tmp") + "/ronan-shell"

    FileView {
        id: paletteFile
        path: root.cacheDir + "/wallswitch-palette.json"
        watchChanges: true
        blockLoading: true
        printErrors: false
        onFileChanged: reload()
    }

    FileView {
        id: activeThemeFile
        path: root.cacheDir + "/active-theme.json"
        watchChanges: true
        blockLoading: true
        printErrors: false
        onFileChanged: reload()
    }

    FileView {
        id: settingsFile
        path: root.configDir + "/shell-settings.json"
        watchChanges: true
        blockLoading: true
        printErrors: false
        onFileChanged: reload()
    }

    FileView {
        id: avatarWatch
        path: root.cacheDir + "/avatar-circle.png"
        watchChanges: true
        blockLoading: false
        printErrors: false
        onFileChanged: root.avatarRev++
    }

    property int avatarRev: 0
    readonly property string avatarCircleUrl: "file://" + root.cacheDir + "/avatar-circle.png"
    readonly property string avatarUrl: {
        const av = settings && settings.avatar
        if (av && typeof av.source_path === "string" && av.source_path.trim().length > 0) {
            const p = av.source_path.trim()
            return p.indexOf("file://") === 0 ? p : ("file://" + p)
        }
        return "file://" + root.homeDir + "/.face"
    }

    readonly property var pal: {
        const raw = paletteFile.text()
        if (!raw || raw.length === 0) return ({})
        try {
            const obj = JSON.parse(raw)
            return (obj && typeof obj === "object") ? obj : ({})
        } catch (e) { return ({}) }
    }

    readonly property var activeTheme: {
        const raw = activeThemeFile.text()
        if (!raw || raw.length === 0) return ({})
        try {
            const obj = JSON.parse(raw)
            return (obj && typeof obj === "object") ? obj : ({})
        } catch (e) { return ({}) }
    }

    readonly property var settings: {
        const raw = settingsFile.text()
        if (!raw || raw.length === 0) return ({})
        try {
            const obj = JSON.parse(raw)
            return (obj && typeof obj === "object") ? obj : ({})
        } catch (e) { return ({}) }
    }

    function themeVal(key, palKey, fallback) {
        if (activeTheme && typeof activeTheme[key] === "string" && activeTheme[key].length > 0)
            return activeTheme[key]
        if (palKey && pal && typeof pal[palKey] === "string" && pal[palKey].length > 0)
            return pal[palKey]
        return fallback
    }

    function withAlpha(c, a) {
        const col = (typeof c === "string") ? Qt.color(c) : c
        return Qt.rgba(col.r, col.g, col.b, a)
    }

    function mixColor(a, b, t) {
        const ca = (typeof a === "string") ? Qt.color(a) : a
        const cb = (typeof b === "string") ? Qt.color(b) : b
        return Qt.rgba(
            ca.r + (cb.r - ca.r) * t,
            ca.g + (cb.g - ca.g) * t,
            ca.b + (cb.b - ca.b) * t,
            ca.a + (cb.a - ca.a) * t
        )
    }

    // ---- Theme metadata (all 14 themes) ----
    readonly property string themeId: (activeTheme && activeTheme.id) ? String(activeTheme.id) : "alpine-mechanic"
    readonly property string uiStyle: (activeTheme && activeTheme.ui_style) ? String(activeTheme.ui_style) : "rpg"
    readonly property string barStyle: (activeTheme && activeTheme.bar_style) ? String(activeTheme.bar_style) : "golden-glass"
    readonly property bool isSplitToneBar: Boolean((activeTheme && activeTheme.waybar_split_tone) || barStyle === "vector-hud")
    readonly property string widgetLayout: (activeTheme && activeTheme.widget_layout) ? String(activeTheme.widget_layout) : ""

    // ---- Core colors (animated transitions across all 14 themes) ----
    property color bgDeep: themeVal("bg_deep", "surface", "#141524")
    property color bgSurface: themeVal("bg_surface", "surface_container", "#1b1d30")
    property color bgCard: themeVal("bg_card", "surface_container_high", "#24273e")
    property color bgCardAlt: themeVal("bg_card_alt", "surface_container_highest", "#2f334f")
    property color text: themeVal("text", "on_surface", "#f6ece4")
    property color textBright: themeVal("text_bright", "on_surface", "#fff7f0")
    property color subtext: themeVal("subtext", "on_surface_variant", "#c4b5b3")
    property color subtextHi: themeVal("subtext_hi", "on_surface", "#e3d6cf")
    property color muted: themeVal("muted", "outline", "#968d9e")
    property color dim: themeVal("dim", "outline", "#6d687d")
    property color accent: {
        const app = settings && settings.appearance
        if (activeTheme && typeof activeTheme.accent === "string" && activeTheme.accent.length > 0)
            return activeTheme.accent
        if (app && typeof app.accent === "string" && app.accent.length > 0)
            return app.accent
        return themeVal("accent", "primary", "#f07c56")
    }
    property color accentDark: themeVal("accent_dark", "primary", "#c45839")
    property color onAccent: themeVal("bg_deep", "on_primary", "#141524")
    property color secondary: themeVal("secondary", "secondary", "#898fd9")
    property color tertiary: themeVal("tertiary", "tertiary", "#f7c09a")
    property color aqua: themeVal("aqua", "tertiary", "#68c4d9")
    property color green: themeVal("green", "", "#88c9a1")
    property color blue: themeVal("blue", "", "#729ef2")
    property color red: themeVal("red", "", "#e05a58")

    Behavior on bgDeep { ColorAnimation { duration: 180 } }
    Behavior on bgSurface { ColorAnimation { duration: 180 } }
    Behavior on bgCard { ColorAnimation { duration: 180 } }
    Behavior on accent { ColorAnimation { duration: 180 } }
    Behavior on secondary { ColorAnimation { duration: 180 } }
    Behavior on tertiary { ColorAnimation { duration: 180 } }

    readonly property string fontSans: "Departure Mono, Adwaita Sans, Noto Sans, JetBrainsMono Nerd Font"
    readonly property string fontMono: "Departure Mono, JetBrainsMono Nerd Font"

    // ---- Bar layout preferences (live synced from shell-settings.json) ----
    readonly property var barCfg: (settings && settings.bar && typeof settings.bar === "object") ? settings.bar : ({})
    readonly property var appearanceCfg: (settings && settings.appearance && typeof settings.appearance === "object") ? settings.appearance : ({})

    readonly property bool barEnabled: barCfg.enabled !== undefined ? Boolean(barCfg.enabled) : true
    readonly property string barPosition: (barCfg.position === "bottom") ? "bottom" : "top"
    readonly property int barHeight: {
        const raw = Number(barCfg.size || 24)
        // Keep compact crisp 24px default matching Waybar slanted bar, honor explicit resize
        return Math.max(24, Math.min(36, raw <= 34 ? 24 : raw))
    }
    readonly property real barOpacity: {
        const v = Number(appearanceCfg.bar_opacity)
        return (isFinite(v) && v >= 0.25 && v <= 1.0) ? v : 0.94
    }
    readonly property bool showBsdApps: barCfg.show_bsd_apps !== undefined ? Boolean(barCfg.show_bsd_apps) : true
    readonly property bool showWorkspaces: barCfg.show_workspaces !== undefined ? Boolean(barCfg.show_workspaces) : true
    readonly property bool showSysmon: barCfg.show_sysmon !== undefined ? Boolean(barCfg.show_sysmon) : true
    readonly property bool showClock: barCfg.show_clock !== undefined ? Boolean(barCfg.show_clock) : true

    function reloadAll() {
        paletteFile.reload()
        activeThemeFile.reload()
        settingsFile.reload()
        avatarRev++
    }

    IpcHandler {
        target: "theme"
        function reload(): void { root.reloadAll() }
        function current(): string {
            return JSON.stringify({
                id: root.themeId,
                ui_style: root.uiStyle,
                bar_style: root.barStyle,
                split_tone: root.isSplitToneBar,
                accent: root.accent.toString()
            })
        }
    }
}

