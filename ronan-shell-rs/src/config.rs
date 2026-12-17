use serde::Deserialize;
use std::collections::HashMap;
use std::fs;
use std::path::{Path, PathBuf};

#[derive(Debug, Clone, Deserialize)]
pub struct Theme {
    pub id: String,
    pub name: String,
    #[serde(default)]
    pub ui_style: Option<String>,
    pub wallpaper: String,
    pub bg_deep: String,
    pub bg_surface: String,
    pub bg_card: String,
    pub bg_card_alt: String,
    pub bg_hover: String,
    pub bg_muted: String,
    pub text: String,
    pub text_bright: String,
    pub subtext_hi: String,
    pub subtext: String,
    pub muted: String,
    pub dim: String,
    pub accent: String,
    pub accent_dark: String,
    pub secondary: String,
    pub tertiary: String,
    pub aqua: String,
    pub green: String,
    pub blue: String,
    pub red: String,
}

impl Default for Theme {
    fn default() -> Self {
        Self {
            id: "skybound-duo".into(),
            name: "Skybound Duo".into(),
            ui_style: Some("cyber-hud".into()),
            wallpaper: home_dir().join("Pictures/Wallpapers/07-skybound-duo.png").to_string_lossy().into_owned(),
            bg_deep: "#111520".into(),
            bg_surface: "#171d2b".into(),
            bg_card: "#1f2738".into(),
            bg_card_alt: "#2a344a".into(),
            bg_hover: "#384561".into(),
            bg_muted: "#4f5f82".into(),
            text: "#ebf1f8".into(),
            text_bright: "#fff6ed".into(),
            subtext_hi: "#cad6e8".into(),
            subtext: "#9eb0cc".into(),
            muted: "#7c8fab".into(),
            dim: "#60718c".into(),
            accent: "#4ca6ff".into(),
            accent_dark: "#2680db".into(),
            secondary: "#f2a649".into(),
            tertiary: "#e85d63".into(),
            aqua: "#5ad4c8".into(),
            green: "#75d98e".into(),
            blue: "#6fb8ff".into(),
            red: "#f05a65".into(),
        }
    }
}

#[derive(Debug, Clone, Deserialize)]
pub struct AppearanceSettings {
    #[serde(default = "default_theme_id")]
    pub theme: String,
    #[serde(default = "default_bar_opacity")]
    pub bar_opacity: f32,
    #[serde(default = "default_dock_opacity")]
    pub dock_opacity: f32,
    #[serde(default = "default_widget_opacity")]
    pub widget_opacity: f32,
}

fn default_theme_id() -> String {
    "skybound-duo".into()
}
fn default_bar_opacity() -> f32 {
    0.78
}
fn default_dock_opacity() -> f32 {
    0.76
}
fn default_widget_opacity() -> f32 {
    0.44
}

impl Default for AppearanceSettings {
    fn default() -> Self {
        Self {
            theme: default_theme_id(),
            bar_opacity: default_bar_opacity(),
            dock_opacity: default_dock_opacity(),
            widget_opacity: default_widget_opacity(),
        }
    }
}

#[derive(Debug, Clone, Deserialize)]
pub struct BarSettings {
    #[serde(default = "yes")]
    pub enabled: bool,
    #[serde(default = "default_bar_size")]
    pub size: u32,
    #[serde(default = "yes")]
    pub show_db_apps: bool,
    #[serde(default = "yes")]
    pub show_nix_apps: bool,
    #[serde(default = "yes")]
    pub show_bsd_apps: bool,
    #[serde(default = "yes")]
    pub show_kali_apps: bool,
    #[serde(default = "yes")]
    pub show_workspaces: bool,
    #[serde(default = "yes")]
    pub show_sysmon: bool,
    #[serde(default = "yes")]
    pub show_hermes: bool,
    #[serde(default = "yes")]
    pub show_clock: bool,
}

fn default_bar_size() -> u32 {
    30
}

impl Default for BarSettings {
    fn default() -> Self {
        Self {
            enabled: true,
            size: 30,
            show_db_apps: true,
            show_nix_apps: true,
            show_bsd_apps: true,
            show_kali_apps: true,
            show_workspaces: true,
            show_sysmon: true,
            show_hermes: true,
            show_clock: true,
        }
    }
}

#[derive(Debug, Clone, Deserialize)]
pub struct DockSettings {
    #[serde(default = "yes")]
    pub enabled: bool,
    #[serde(default = "default_icon_size")]
    pub icon_size: u32,
    #[serde(default = "default_zoom_max")]
    pub zoom_max: u32,
    #[serde(default = "yes")]
    pub magnification: bool,
    #[serde(default = "yes")]
    pub show_nav_pill: bool,
}

fn default_icon_size() -> u32 {
    30
}
fn default_zoom_max() -> u32 {
    42
}

impl Default for DockSettings {
    fn default() -> Self {
        Self {
            enabled: true,
            icon_size: 30,
            zoom_max: 42,
            magnification: true,
            show_nav_pill: true,
        }
    }
}

#[derive(Debug, Clone, Deserialize)]
pub struct WidgetSettings {
    #[serde(default = "yes")]
    pub enabled: bool,
    #[serde(default = "yes")]
    pub show_clock: bool,
    #[serde(default = "yes")]
    pub show_calendar: bool,
    #[serde(default = "yes")]
    pub show_storage: bool,
    #[serde(default = "yes")]
    pub show_containers: bool,
    #[serde(default = "yes")]
    pub show_sysmon: bool,
    #[serde(default = "yes")]
    pub show_media: bool,
    #[serde(default = "yes")]
    pub show_visualizer: bool,
    #[serde(default = "yes")]
    pub show_lyrics: bool,
    #[serde(default = "yes")]
    pub show_processes: bool,
    #[serde(default = "yes")]
    pub show_actions: bool,
}

impl Default for WidgetSettings {
    fn default() -> Self {
        Self {
            enabled: true,
            show_clock: true,
            show_calendar: true,
            show_storage: true,
            show_containers: true,
            show_sysmon: true,
            show_media: true,
            show_visualizer: true,
            show_lyrics: true,
            show_processes: true,
            show_actions: true,
        }
    }
}

fn yes() -> bool {
    true
}

#[derive(Debug, Clone, Default, Deserialize)]
pub struct ShellSettings {
    #[serde(default)]
    pub appearance: AppearanceSettings,
    #[serde(default)]
    pub bar: BarSettings,
    #[serde(default)]
    pub dock: DockSettings,
    #[serde(default)]
    pub widgets: WidgetSettings,
}

#[derive(Debug, Clone)]
pub struct DockPinItem {
    pub desktop_id: String,
    pub name: String,
    pub exec: String,
    pub icon_path: Option<PathBuf>,
    pub wm_class: String,
}

#[derive(Debug, Clone)]
pub struct LoadedConfig {
    pub host_home: PathBuf,
    pub theme: Theme,
    pub settings: ShellSettings,
    pub wallpaper_path: PathBuf,
    pub avatar_path: Option<PathBuf>,
    pub dock_pins: Vec<DockPinItem>,
    pub app_grid_icon: Option<PathBuf>,
    pub icon_index: HashMap<String, PathBuf>,
}

pub fn resolve_host_home() -> PathBuf {
    let candidate = PathBuf::from("/home/ronancalloway");
    if candidate.join(".config/ronan-shell").is_dir() {
        return candidate;
    }
    std::env::var_os("HOME")
        .map(PathBuf::from)
        .unwrap_or(candidate)
}

pub fn load_all() -> LoadedConfig {
    let host_home = resolve_host_home();
    let cfg_dir = host_home.join(".config/ronan-shell");
    let cache_dir = host_home.join(".cache/ronan-shell");

    let theme: Theme = fs::read_to_string(cache_dir.join("active-theme.json"))
        .ok()
        .and_then(|s| serde_json::from_str(&s).ok())
        .unwrap_or_default();

    let settings: ShellSettings = fs::read_to_string(cfg_dir.join("shell-settings.json"))
        .ok()
        .and_then(|s| serde_json::from_str(&s).ok())
        .unwrap_or_default();

    let wallpaper_path = fs::read_to_string(cfg_dir.join("current-wallpaper"))
        .ok()
        .map(|s| PathBuf::from(s.trim()))
        .filter(|p| p.is_file())
        .unwrap_or_else(|| PathBuf::from(&theme.wallpaper));

    let avatar_path = [
        cache_dir.join("avatar-circle.png"),
        cache_dir.join("avatar"),
        host_home.join("Pictures/pfpronan.png"),
    ]
    .into_iter()
    .find(|p| p.is_file());

    let pin_ids: Vec<String> = fs::read_to_string(cfg_dir.join("dock-pins.json"))
        .ok()
        .and_then(|s| serde_json::from_str(&s).ok())
        .unwrap_or_default();

    let desktop_dirs = [
        host_home.join(".local/share/applications"),
        host_home.join(".local/share/flatpak/exports/share/applications"),
        PathBuf::from("/run/host/usr/share/applications"),
        PathBuf::from("/run/host/var/lib/flatpak/exports/share/applications"),
        PathBuf::from("/usr/share/applications"),
    ];

    let icon_index = build_icon_index(&host_home);
    let mut dock_pins = Vec::new();
    for id in pin_ids {
        if let Some(item) = load_desktop_entry(&id, &desktop_dirs, &icon_index) {
            dock_pins.push(item);
        }
    }

    let app_grid_icon = [
        PathBuf::from("/usr/share/icons/hicolor/scalable/apps/view-app-grid-symbolic.svg"),
        PathBuf::from("/run/host/usr/share/icons/hicolor/scalable/apps/view-app-grid-symbolic.svg"),
    ]
    .into_iter()
    .find(|p| p.is_file());

    LoadedConfig {
        host_home,
        theme,
        settings,
        wallpaper_path,
        avatar_path,
        dock_pins,
        app_grid_icon,
        icon_index,
    }
}

fn load_desktop_entry(
    desktop_id: &str,
    dirs: &[PathBuf],
    icon_index: &HashMap<String, PathBuf>,
) -> Option<DockPinItem> {
    let mut found = None;
    for dir in dirs {
        let p = dir.join(desktop_id);
        if p.is_file() {
            found = Some(p);
            break;
        }
    }
    let path = found?;
    let text = fs::read_to_string(&path).ok()?;
    let mut in_entry = false;
    let mut name = None;
    let mut exec = None;
    let mut icon = None;
    let mut wm_class = None;

    for raw in text.lines() {
        let line = raw.trim();
        if line.is_empty() || line.starts_with('#') {
            continue;
        }
        if line.starts_with('[') {
            in_entry = line == "[Desktop Entry]";
            continue;
        }
        if !in_entry {
            continue;
        }
        if let Some((k, v)) = line.split_once('=') {
            match k.trim() {
                "Name" if name.is_none() => name = Some(v.trim().to_string()),
                "Exec" if exec.is_none() => exec = Some(v.trim().to_string()),
                "Icon" if icon.is_none() => icon = Some(v.trim().to_string()),
                "StartupWMClass" if wm_class.is_none() => wm_class = Some(v.trim().to_string()),
                _ => {}
            }
        }
    }

    let icon_path = icon.as_deref().and_then(|ic| resolve_icon(ic, icon_index));
    let stem = desktop_id.trim_end_matches(".desktop").to_string();
    Some(DockPinItem {
        desktop_id: desktop_id.to_string(),
        name: name.unwrap_or_else(|| stem.clone()),
        exec: exec.unwrap_or_else(|| stem.clone()),
        icon_path,
        wm_class: wm_class.unwrap_or(stem),
    })
}

pub fn resolve_icon(icon_name: &str, index: &HashMap<String, PathBuf>) -> Option<PathBuf> {
    let p = Path::new(icon_name);
    if p.is_absolute() && p.is_file() {
        return Some(p.to_path_buf());
    }
    let key = icon_name.to_lowercase();
    if let Some(hit) = index.get(&key) {
        return Some(hit.clone());
    }
    let stem = p
        .file_stem()
        .and_then(|s| s.to_str())
        .unwrap_or(icon_name)
        .to_lowercase();
    index.get(&stem).cloned()
}

fn build_icon_index(host_home: &Path) -> HashMap<String, PathBuf> {
    let mut map: HashMap<String, (u8, PathBuf)> = HashMap::new();
    let roots = [
        host_home.join(".config/ronan-shell/assets"),
        host_home.join(".local/share/icons"),
        host_home.join(".local/share/flatpak/exports/share/icons"),
        PathBuf::from("/run/host/usr/share/icons/Sours-Full-Color"),
        PathBuf::from("/run/host/usr/share/icons/Papirus"),
        PathBuf::from("/run/host/usr/share/icons/hicolor"),
        PathBuf::from("/run/host/usr/share/pixmaps"),
        PathBuf::from("/run/host/var/lib/flatpak/exports/share/icons"),
        PathBuf::from("/usr/share/icons/hicolor"),
        PathBuf::from("/usr/share/pixmaps"),
    ];

    for (root_idx, root) in roots.iter().enumerate() {
        if !root.exists() {
            continue;
        }
        walk_icons(root, root_idx as u8, 0, &mut map);
    }

    map.into_iter().map(|(k, (_, v))| (k, v)).collect()
}

fn walk_icons(dir: &Path, root_prio: u8, depth: usize, map: &mut HashMap<String, (u8, PathBuf)>) {
    if depth > 5 {
        return;
    }
    let Ok(entries) = fs::read_dir(dir) else {
        return;
    };
    for ent in entries.flatten() {
        let path = ent.path();
        if path.is_dir() {
            walk_icons(&path, root_prio, depth + 1, map);
            continue;
        }
        let Some(ext) = path.extension().and_then(|e| e.to_str()) else {
            continue;
        };
        let ext_l = ext.to_ascii_lowercase();
        let size_prio: u8 = match ext_l.as_str() {
            "svg" => 1,
            "png" => {
                let s = path.to_string_lossy();
                if s.contains("256") || s.contains("128") || s.contains("scalable") {
                    0
                } else if s.contains("64") || s.contains("48") {
                    2
                } else {
                    4
                }
            }
            _ => continue,
        };
        let score = root_prio.saturating_mul(10).saturating_add(size_prio);
        if let Some(stem) = path.file_stem().and_then(|s| s.to_str()) {
            let key = stem.to_lowercase();
            match map.get(&key) {
                Some((prev, _)) if *prev <= score => {}
                _ => {
                    map.insert(key, (score, path));
                }
            }
        }
    }
}
