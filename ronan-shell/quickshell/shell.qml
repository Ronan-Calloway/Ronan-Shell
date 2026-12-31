// Ronan Shell Unified Quickshell Host
// Runs all Ronan Shell QML components inside ONE Quickshell process
// to eliminate duplicate Qt/QML runtime overhead.

import QtQuick
import Quickshell
import "dock" as DockMod
import "widgets" as WidgetsMod
import "live2d-alpine" as Live2dMod
import "eye-tracker" as EyeTrackerMod
import "snow-fx" as SnowFxMod
import "wp-transition" as WpTransitionMod
import "dashboard" as DashboardMod
import "bar-popups" as BarPopupsMod
import "menus" as MenusMod
import "quick-settings" as QuickSettingsMod
import "app-grid" as AppGridMod
import "mini-launcher" as MiniLauncherMod
import "settings" as SettingsMod

ShellRoot {
    id: host

    // Shared Wayland desktop pointer bus so full-screen bottom overlays (VectorHud)
    // can forward cursor coordinates and ear drag presses without stealing HUD clicks.
    property real desktopMouseX: -1
    property real desktopMouseY: -1
    property bool desktopMouseActive: false
    property bool desktopInteractive: live2dMod.isActive
    property bool desktopMousePressed: false
    property real desktopPressX: -1
    property real desktopPressY: -1

    readonly property bool enableDashboard: (Quickshell.env("RONAN_QS_ENABLE_DASHBOARD") || "1") !== "0"
    readonly property bool enableWidgets: (Quickshell.env("RONAN_QS_ENABLE_WIDGETS") || "1") !== "0"
    readonly property bool enableDock: (Quickshell.env("RONAN_QS_ENABLE_DOCK") || "1") !== "0"

    Live2dMod.Module {
        id: live2dMod
        pointerBus: host
    }

    EyeTrackerMod.Module {
        pointerBus: host
        // Keep eye-tracker suppressed on the Live2D wallpaper so disabling Live2D
        // falls back cleanly to the plain 8K theme wallpaper with no extra character overlay.
        suppressed: live2dMod.wallpaperMatches
    }

    SnowFxMod.Module {
        suppressed: live2dMod.isActive
    }

    WpTransitionMod.Module {}

    LazyLoader {
        active: host.enableDock
        component: DockMod.Module {}
    }
    LazyLoader {
        active: host.enableWidgets
        component: WidgetsMod.Module {
            pointerBus: host
        }
    }
    LazyLoader {
        active: host.enableDashboard
        component: DashboardMod.Module {}
    }

    BarPopupsMod.Module {}
    MenusMod.Module {}
    QuickSettingsMod.Module {}
    AppGridMod.Module {}
    MiniLauncherMod.Module {}
    SettingsMod.Module {}
}

