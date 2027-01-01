// Ronan Shell Unified Quickshell Host (100% Native Architecture)
// Runs ALL Ronan Shell components in ONE supervised Quickshell process:
//   - Core Services: ThemeService, NiriService, MediaService, SystemService, NotificationService, DesktopAppService
//   - Native Surfaces: TopBar (replaces Waybar), Notifications (replaces ronan-notify.py), OSD (replaces osd.py)
//   - Desktop & Panels: Dock, Widgets, Dashboard, BarPopups, Menus, QuickSettings, AppGrid, MiniLauncher, Settings,
//                       plus optional Live2D / EyeTracker / SnowFX / WpTransition.

import QtQuick
import Quickshell
import "services" as Services
import "topbar" as TopBarMod
import "notifications" as NotificationsMod
import "osd" as OsdMod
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

    readonly property bool enableBar: (Quickshell.env("RONAN_QS_ENABLE_BAR") || "1") !== "0"
    readonly property bool enableNotifications: (Quickshell.env("RONAN_QS_ENABLE_NOTIFICATIONS") || "1") !== "0"
    readonly property bool enableOsd: (Quickshell.env("RONAN_QS_ENABLE_OSD") || "1") !== "0"
    readonly property bool enableDashboard: (Quickshell.env("RONAN_QS_ENABLE_DASHBOARD") || "1") !== "0"
    readonly property bool enableWidgets: (Quickshell.env("RONAN_QS_ENABLE_WIDGETS") || "1") !== "0"
    readonly property bool enableDock: (Quickshell.env("RONAN_QS_ENABLE_DOCK") || "1") !== "0"

    // ---- Native Shared Core Services (distinct IDs to prevent QML property shadowing!) ----
    Services.ThemeService {
        id: themeSvc
    }

    Services.NiriService {
        id: niriSvc
    }

    Services.MediaService {
        id: mediaSvc
    }

    Services.SystemService {
        id: systemSvc
    }

    Services.NotificationService {
        id: notifSvc
    }

    Services.DesktopAppService {
        id: appSvc
    }

    // ---- Optional Wallpaper Effects (OFF by default, toggleable in Settings) ----
    Live2dMod.Module {
        id: live2dMod
        pointerBus: host
    }

    EyeTrackerMod.Module {
        pointerBus: host
        suppressed: live2dMod.wallpaperMatches
    }

    SnowFxMod.Module {
        suppressed: live2dMod.isActive
    }

    WpTransitionMod.Module {}

    // ---- Native Top Bar (Replaces Waybar + all *-waybar.py) ----
    LazyLoader {
        active: host.enableBar
        component: TopBarMod.Module {
            themeService: themeSvc
            niriService: niriSvc
            mediaService: mediaSvc
            systemService: systemSvc
            desktopAppService: appSvc
            notificationService: notifSvc
            onToggleDashboard: function() {
                if (dashboardLoader.item) dashboardLoader.item.toggle()
            }
            onToggleQuickSettings: function() {
                quickSettingsMod.toggle()
            }
            onToggleBarPopup: function(mode) {
                barPopupsMod.handleCommand((mode || "volume") + "|" + Date.now())
            }
            onToggleMenu: function(kind) {
                menusMod.openMenu(kind || "launcher")
            }
        }
    }

    // ---- Native Notifications & OSD (Replaces ronan-daemon.py / ronan-notify.py / osd.py) ----
    LazyLoader {
        active: host.enableNotifications
        component: NotificationsMod.Module {
            themeService: themeSvc
            notificationService: notifSvc
        }
    }

    LazyLoader {
        active: host.enableOsd
        component: OsdMod.Module {
            themeService: themeSvc
            systemService: systemSvc
        }
    }

    // ---- Dock, Desktop Widgets, & Dashboard ----
    LazyLoader {
        active: host.enableDock
        component: DockMod.Module {
            niriService: niriSvc
            desktopAppService: appSvc
        }
    }

    LazyLoader {
        active: host.enableWidgets
        component: WidgetsMod.Module {
            pointerBus: host
            niriService: niriSvc
            mediaService: mediaSvc
            systemService: systemSvc
        }
    }

    LazyLoader {
        id: dashboardLoader
        active: host.enableDashboard
        component: DashboardMod.Module {
            mediaService: mediaSvc
            systemService: systemSvc
        }
    }

    // ---- Interactive Panels ----
    BarPopupsMod.Module {
        id: barPopupsMod
    }
    MenusMod.Module {
        id: menusMod
    }
    QuickSettingsMod.Module {
        id: quickSettingsMod
        mediaService: mediaSvc
        notificationService: notifSvc
        systemService: systemSvc
        onOpenSettings: function(tab) {
            settingsMod.toggleSettings(tab || "")
        }
        onOpenWifiPopup: function() {
            barPopupsMod.handleCommand("wifi|" + Date.now())
        }
    }
    AppGridMod.Module {
        id: appGridMod
    }
    MiniLauncherMod.Module {
        id: miniLauncherMod
        desktopAppService: appSvc
    }
    SettingsMod.Module {
        id: settingsMod
    }
}
