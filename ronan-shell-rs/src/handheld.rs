use crate::commands::UiCommand;
use crate::config::LoadedConfig;
use crate::gfx::{self, Rgba, TextAlign, TextEngine};
use crate::telemetry::TelemetryState;
use chrono::Local;
use std::fs;
use std::path::Path;
use std::process::Command;
use tiny_skia::Pixmap;

pub const HUD_W: u32 = 430;
pub const HUD_H: u32 = 34;

#[derive(Debug, Clone)]
pub struct GameEntry {
    pub title: String,
    pub platform: String,
    pub launch_args: Vec<String>,
}

#[derive(Debug, Clone)]
pub struct HandheldHit {
    pub x: f32,
    pub y: f32,
    pub w: f32,
    pub h: f32,
    pub cmd: UiCommand,
}

pub struct HandheldState {
    pub games: Vec<GameEntry>,
    pub selected_idx: usize,
    pub active_tab: usize, // 0 = LIBRARY, 1 = QUICK ACTIONS
    pub hud_hits: Vec<HandheldHit>,
    pub home_hits: Vec<HandheldHit>,
}

impl HandheldState {
    pub fn new(cfg: &LoadedConfig) -> Self {
        let games = discover_games(&cfg.host_home);
        Self {
            games,
            selected_idx: 0,
            active_tab: 0,
            hud_hits: Vec::new(),
            home_hits: Vec::new(),
        }
    }

    pub fn launch_game(&self, idx: usize) {
        let Some(g) = self.games.get(idx) else { return };
        if let Some((prog, args)) = g.launch_args.split_first() {
            let _ = Command::new(prog).args(args).spawn();
        }
    }

    pub fn render_hud(
        &mut self,
        pixmap: &mut Pixmap,
        text: &mut TextEngine,
        cfg: &LoadedConfig,
        st: &TelemetryState,
        home_visible: bool,
        hover: Option<(f32, f32)>,
    ) {
        pixmap.fill(tiny_skia::Color::TRANSPARENT);
        self.hud_hits.clear();

        let t = &cfg.theme;
        let deep = Rgba::from_hex(&t.bg_deep, 0.88);
        let aq = Rgba::from_hex(&t.aqua, 1.0);
        let acc = Rgba::from_hex(&t.accent, 1.0);
        let sec = Rgba::from_hex(&t.secondary, 1.0);
        let grn = Rgba::from_hex(&t.green, 1.0);
        let red = Rgba::from_hex(&t.red, 1.0);
        let txt = Rgba::from_hex(&t.text, 0.96);

        let w = HUD_W as f32;
        let h = HUD_H as f32;

        gfx::fill_rounded_rect(pixmap, 2.0, 2.0, w - 4.0, h - 4.0, 15.0, deep);
        gfx::stroke_rounded_rect(
            pixmap,
            2.5,
            2.5,
            w - 5.0,
            h - 5.0,
            15.0,
            grn.with_alpha(0.42),
            1.0,
        );

        // Badge
        gfx::fill_rounded_rect(pixmap, 8.0, 6.0, 88.0, 22.0, 11.0, grn.with_alpha(0.20));
        text.draw_text(
            pixmap,
            "󰺵 HANDHELD",
            52.0,
            10.5,
            10.0,
            true,
            grn,
            TextAlign::Center,
            None,
        );

        let now_str = Local::now().format("%H:%M").to_string();
        let metrics = format!(
            "󰔏 {}°C · {}% · 󰁹 {}% · {}",
            st.temp_c,
            st.cpu_pct.round() as u32,
            st.bat_pct.round() as u32,
            now_str
        );
        text.draw_text(
            pixmap,
            &metrics,
            104.0,
            10.5,
            10.5,
            true,
            txt,
            TextAlign::Left,
            Some(194.0),
        );

        // Home button
        let hx0 = w - 126.0;
        let hov_h = is_hov(hover, hx0, 6.0, 56.0, 22.0);
        gfx::fill_rounded_rect(
            pixmap,
            hx0,
            6.0,
            56.0,
            22.0,
            11.0,
            if home_visible || hov_h {
                acc.with_alpha(0.26)
            } else {
                deep.with_alpha(0.80)
            },
        );
        gfx::stroke_rounded_rect(
            pixmap,
            hx0,
            6.0,
            56.0,
            22.0,
            11.0,
            if home_visible || hov_h {
                sec
            } else {
                aq.with_alpha(0.32)
            },
            1.0,
        );
        text.draw_text(
            pixmap,
            "Home",
            hx0 + 28.0,
            10.5,
            10.0,
            true,
            if home_visible { sec } else { txt },
            TextAlign::Center,
            None,
        );
        self.hud_hits.push(HandheldHit {
            x: hx0,
            y: 4.0,
            w: 56.0,
            h: 26.0,
            cmd: UiCommand::ToggleHandheldHome,
        });

        // Exit PC button
        let ex0 = w - 66.0;
        let hov_e = is_hov(hover, ex0, 6.0, 58.0, 22.0);
        gfx::fill_rounded_rect(
            pixmap,
            ex0,
            6.0,
            58.0,
            22.0,
            11.0,
            if hov_e {
                red.with_alpha(0.32)
            } else {
                red.with_alpha(0.18)
            },
        );
        gfx::stroke_rounded_rect(pixmap, ex0, 6.0, 58.0, 22.0, 11.0, red.with_alpha(0.45), 1.0);
        text.draw_text(
            pixmap,
            "Exit PC",
            ex0 + 29.0,
            10.5,
            10.0,
            true,
            red,
            TextAlign::Center,
            None,
        );
        self.hud_hits.push(HandheldHit {
            x: ex0,
            y: 4.0,
            w: 58.0,
            h: 26.0,
            cmd: UiCommand::SetHandheld(false),
        });
    }

    pub fn render_home(
        &mut self,
        pixmap: &mut Pixmap,
        text: &mut TextEngine,
        cfg: &LoadedConfig,
        st: &TelemetryState,
        hover: Option<(f32, f32)>,
    ) {
        self.home_hits.clear();
        let t = &cfg.theme;
        let deep = Rgba::from_hex(&t.bg_deep, 1.0);
        let card = Rgba::from_hex(&t.bg_card, 0.88);
        let aq = Rgba::from_hex(&t.aqua, 1.0);
        let acc = Rgba::from_hex(&t.accent, 1.0);
        let sec = Rgba::from_hex(&t.secondary, 1.0);
        let grn = Rgba::from_hex(&t.green, 1.0);
        let red = Rgba::from_hex(&t.red, 1.0);
        let txt = Rgba::from_hex(&t.text, 0.96);
        let sub = Rgba::from_hex(&t.subtext_hi, 0.90);
        let dim = Rgba::from_hex(&t.muted, 0.85);

        let w = (pixmap.width() as f32) / gfx::ui_scale();
        let h = (pixmap.height() as f32) / gfx::ui_scale();

        pixmap.fill(deep.with_alpha(0.92).to_skia());

        // Top Bar
        let tabs = [("LIBRARY", 0usize), ("QUICK ACTIONS", 1usize)];
        let mut tx = 40.0f32;
        for (lbl, tidx) in tabs {
            let tw = text.measure_width(lbl, 13.0, true) + 28.0;
            let is_act = self.active_tab == tidx;
            let hov = is_hov(hover, tx, 20.0, tw, 32.0);
            if is_act || hov {
                gfx::fill_rounded_rect(
                    pixmap,
                    tx,
                    20.0,
                    tw,
                    32.0,
                    16.0,
                    acc.with_alpha(if is_act { 0.22 } else { 0.12 }),
                );
                gfx::stroke_rounded_rect(
                    pixmap,
                    tx,
                    20.0,
                    tw,
                    32.0,
                    16.0,
                    if is_act { sec } else { aq.with_alpha(0.35) },
                    1.0,
                );
            }
            text.draw_text(
                pixmap,
                lbl,
                tx + tw * 0.5,
                28.0,
                12.5,
                true,
                if is_act { sec } else { dim },
                TextAlign::Center,
                None,
            );
            self.home_hits.push(HandheldHit {
                x: tx,
                y: 20.0,
                w: tw,
                h: 32.0,
                cmd: UiCommand::SelectHandheldTab(tidx),
            });
            tx += tw + 10.0;
        }

        // Right Status & Quick Circle Buttons
        let now_str = Local::now().format("%H:%M").to_string();
        let gp_ico = if st.gamepad_connected { "󰊴 Pad" } else { "󰊴 No Pad" };
        let status_txt = format!(
            "{}  ·  󰔏 {}°C  ·  󰁹 {}%  ·  {}",
            gp_ico,
            st.temp_c,
            st.bat_pct.round() as u32,
            now_str
        );
        text.draw_text(
            pixmap,
            &status_txt,
            w - 260.0,
            28.0,
            11.5,
            true,
            sub,
            TextAlign::Right,
            None,
        );

        let top_btns: [(&str, UiCommand, Rgba); 3] = [
            ("Hide", UiCommand::HideHandheldHome, aq),
            ("PC Mode", UiCommand::SetHandheld(false), sec),
            ("󰤄 Sleep", UiCommand::None, red),
        ];
        let mut bx = w - 246.0;
        for (blbl, bcmd, bcol) in top_btns {
            let bw = 66.0;
            let hov = is_hov(hover, bx, 20.0, bw, 32.0);
            gfx::fill_rounded_rect(
                pixmap,
                bx,
                20.0,
                bw,
                32.0,
                16.0,
                if hov { acc.with_alpha(0.24) } else { card },
            );
            gfx::stroke_rounded_rect(
                pixmap,
                bx,
                20.0,
                bw,
                32.0,
                16.0,
                if hov { bcol } else { aq.with_alpha(0.26) },
                1.0,
            );
            text.draw_text(
                pixmap,
                blbl,
                bx + bw * 0.5,
                29.0,
                10.5,
                true,
                bcol,
                TextAlign::Center,
                None,
            );
            self.home_hits.push(HandheldHit {
                x: bx,
                y: 20.0,
                w: bw,
                h: 32.0,
                cmd: bcmd,
            });
            bx += bw + 8.0;
        }

        if self.active_tab == 1 {
            // Quick Actions Tab
            let qa_x = 40.0;
            let qa_y = 84.0;
            let qa_w = (w - 110.0) / 3.0;
            let qa_h = 110.0;
            let actions = [
                ("󰓇 Launch Steam Big Picture", "Fullscreen Steam Console UI", 0usize),
                ("󰍹 Return to PC Desktop", "Restore Waybar, Widgets & Dock", 1usize),
                ("󰂯 Open Quick Settings", "Audio, WiFi, Bluetooth & Display", 2usize),
            ];
            for (idx, (t_str, s_str, act_i)) in actions.into_iter().enumerate() {
                let x0 = qa_x + (idx as f32) * (qa_w + 15.0);
                let hov = is_hov(hover, x0, qa_y, qa_w, qa_h);
                gfx::fill_stroke_chamfer(
                    pixmap,
                    x0,
                    qa_y,
                    qa_w,
                    qa_h,
                    (12.0, 22.0, 12.0, 22.0),
                    Some(if hov { acc.with_alpha(0.22) } else { card }),
                    Some((if hov { sec } else { aq.with_alpha(0.35) }, 1.3)),
                );
                text.draw_text(pixmap, t_str, x0 + 20.0, qa_y + 28.0, 14.0, true, txt, TextAlign::Left, Some(qa_w - 40.0));
                text.draw_text(pixmap, s_str, x0 + 20.0, qa_y + 56.0, 10.5, false, sub, TextAlign::Left, Some(qa_w - 40.0));
                let cmd = match act_i {
                    1 => UiCommand::SetHandheld(false),
                    _ => UiCommand::HideHandheldHome,
                };
                self.home_hits.push(HandheldHit {
                    x: x0,
                    y: qa_y,
                    w: qa_w,
                    h: qa_h,
                    cmd,
                });
            }
        } else {
            // Library Tab: Hero Featured Card
            let hero_x = 40.0;
            let hero_y = 76.0;
            let hero_w = w - 80.0;
            let hero_h = 220.0;
            gfx::draw_cyber_blueprint_frame(
                pixmap,
                hero_x,
                hero_y,
                hero_w,
                hero_h,
                (14.0, 32.0, 14.0, 24.0),
                card,
                aq,
                sec,
            );

            let sel = self.selected_idx.min(self.games.len().saturating_sub(1));
            if let Some(feat) = self.games.get(sel) {
                gfx::fill_rounded_rect(
                    pixmap,
                    hero_x + 30.0,
                    hero_y + 28.0,
                    96.0,
                    24.0,
                    12.0,
                    grn.with_alpha(0.18),
                );
                text.draw_text(
                    pixmap,
                    &feat.platform.to_uppercase(),
                    hero_x + 78.0,
                    hero_y + 33.5,
                    10.5,
                    true,
                    grn,
                    TextAlign::Center,
                    None,
                );
                text.draw_text(
                    pixmap,
                    &feat.title,
                    hero_x + 30.0,
                    hero_y + 68.0,
                    30.0,
                    true,
                    txt,
                    TextAlign::Left,
                    Some(hero_w - 80.0),
                );
                text.draw_text(
                    pixmap,
                    "Ready to launch in Handheld Console Mode",
                    hero_x + 30.0,
                    hero_y + 114.0,
                    12.0,
                    false,
                    sub,
                    TextAlign::Left,
                    None,
                );

                // Prominent PLAY button
                let px = hero_x + 30.0;
                let py = hero_y + 152.0;
                let pw = 148.0;
                let ph = 42.0;
                let hov_play = is_hov(hover, px, py, pw, ph);
                gfx::fill_rounded_rect(
                    pixmap,
                    px,
                    py,
                    pw,
                    ph,
                    21.0,
                    if hov_play { sec } else { txt },
                );
                text.draw_text(
                    pixmap,
                    "󰐊  PLAY",
                    px + pw * 0.5,
                    py + 12.5,
                    14.0,
                    true,
                    deep,
                    TextAlign::Center,
                    None,
                );
                self.home_hits.push(HandheldHit {
                    x: px,
                    y: py,
                    w: pw,
                    h: ph,
                    cmd: UiCommand::LaunchHandheldGame(sel),
                });
            }

            // Library Game Grid
            text.draw_text(
                pixmap,
                &format!("GAME LIBRARY ({})", self.games.len()),
                44.0,
                318.0,
                11.0,
                true,
                aq,
                TextAlign::Left,
                None,
            );

            let cols = 4usize;
            let gap = 16.0;
            let card_w = (w - 80.0 - ((cols - 1) as f32) * gap) / (cols as f32);
            let card_h = 112.0;
            let start_y = 344.0;

            for (idx, g) in self.games.iter().take(12).enumerate() {
                let col_i = idx % cols;
                let row_i = idx / cols;
                let gx = 40.0 + (col_i as f32) * (card_w + gap);
                let gy = start_y + (row_i as f32) * (card_h + 14.0);
                if gy + card_h > h - 46.0 {
                    break;
                }
                let is_sel = idx == sel;
                let hov = is_hov(hover, gx, gy, card_w, card_h);
                gfx::fill_stroke_chamfer(
                    pixmap,
                    gx,
                    gy,
                    card_w,
                    card_h,
                    (8.0, 16.0, 8.0, 16.0),
                    Some(if is_sel || hov { acc.with_alpha(0.22) } else { card }),
                    Some((
                        if is_sel {
                            sec
                        } else if hov {
                            aq.with_alpha(0.75)
                        } else {
                            aq.with_alpha(0.26)
                        },
                        if is_sel { 1.6 } else { 1.0 },
                    )),
                );
                text.draw_text(
                    pixmap,
                    &g.platform.to_uppercase(),
                    gx + 14.0,
                    gy + 14.0,
                    9.5,
                    true,
                    grn,
                    TextAlign::Left,
                    None,
                );
                text.draw_text(
                    pixmap,
                    &g.title,
                    gx + 14.0,
                    gy + 38.0,
                    14.0,
                    true,
                    txt,
                    TextAlign::Left,
                    Some(card_w - 28.0),
                );
                text.draw_text(
                    pixmap,
                    if is_sel { "Selected · Click to Play" } else { "Click to Select" },
                    gx + 14.0,
                    gy + 78.0,
                    9.5,
                    false,
                    if is_sel { sec } else { dim },
                    TextAlign::Left,
                    Some(card_w - 28.0),
                );

                self.home_hits.push(HandheldHit {
                    x: gx,
                    y: gy,
                    w: card_w,
                    h: card_h,
                    cmd: if is_sel {
                        UiCommand::LaunchHandheldGame(idx)
                    } else {
                        UiCommand::SelectHandheldGame(idx)
                    },
                });
            }
        }

        // Bottom hint bar
        text.draw_text(
            pixmap,
            "RONAN CONSOLE HOME  ·  Click card to select/launch  ·  Top HUD 'Home' toggles overlay  ·  'Exit PC' restores desktop",
            w * 0.5,
            h - 28.0,
            10.0,
            false,
            dim,
            TextAlign::Center,
            None,
        );
    }

    pub fn handle_hud_click(&self, x: f32, y: f32) -> Option<UiCommand> {
        for hit in &self.hud_hits {
            if x >= hit.x && x <= hit.x + hit.w && y >= hit.y && y <= hit.y + hit.h {
                return Some(hit.cmd.clone());
            }
        }
        None
    }

    pub fn handle_home_click(&self, x: f32, y: f32) -> Option<UiCommand> {
        for hit in &self.home_hits {
            if x >= hit.x && x <= hit.x + hit.w && y >= hit.y && y <= hit.y + hit.h {
                return Some(hit.cmd.clone());
            }
        }
        None
    }
}

fn discover_games(host_home: &Path) -> Vec<GameEntry> {
    let mut games = Vec::new();
    let skip_terms = ["proton", "steamworks", "steam linux runtime", "redistributable"];

    // 1. Steam appmanifests
    let steam_apps = host_home.join(".local/share/Steam/steamapps");
    if let Ok(entries) = fs::read_dir(&steam_apps) {
        for ent in entries.flatten() {
            let p = ent.path();
            let fname = p.file_name().and_then(|s| s.to_str()).unwrap_or("");
            if !fname.starts_with("appmanifest_") || !fname.ends_with(".acf") {
                continue;
            }
            if let Ok(raw) = fs::read_to_string(&p) {
                let appid = extract_acf_val(&raw, "appid").unwrap_or_default();
                let name = extract_acf_val(&raw, "name").unwrap_or_default();
                let low = name.to_lowercase();
                if !appid.is_empty() && !name.is_empty() && !skip_terms.iter().any(|t| low.contains(t)) {
                    games.push(GameEntry {
                        title: name,
                        platform: "Steam".into(),
                        launch_args: vec!["steam".into(), format!("steam://rungameid/{}", appid)],
                    });
                }
            }
        }
    }

    // 2. Known installed game .desktop entries
    let known = [
        ("org.vinegarhq.Sober.desktop", "Roblox (Sober)", "Flatpak"),
        ("io.mrarm.mcpelauncher.desktop", "Minecraft Bedrock", "Linux"),
        ("glimpseofmemory.desktop", "Glimpse of Memory", "Desktop"),
        ("gradient-descent.desktop", "Gradient Descent", "Desktop"),
        ("steam.desktop", "Steam Big Picture", "Steam"),
    ];
    let app_dirs = [
        host_home.join(".local/share/applications"),
        Path::new("/usr/share/applications").to_path_buf(),
        Path::new("/run/host/usr/share/applications").to_path_buf(),
        host_home.join(".local/share/flatpak/exports/share/applications"),
        Path::new("/var/lib/flatpak/exports/share/applications").to_path_buf(),
        Path::new("/run/host/var/lib/flatpak/exports/share/applications").to_path_buf(),
    ];

    for (did, fallback_name, plat) in known {
        for dir in &app_dirs {
            let p = dir.join(did);
            if !p.is_file() {
                continue;
            }
            if let Ok(raw) = fs::read_to_string(&p) {
                let title = raw
                    .lines()
                    .find(|l| l.starts_with("Name="))
                    .and_then(|l| l.split_once('='))
                    .map(|(_, v)| v.trim().to_string())
                    .unwrap_or_else(|| fallback_name.to_string());
                let exec = raw
                    .lines()
                    .find(|l| l.starts_with("Exec="))
                    .and_then(|l| l.split_once('='))
                    .map(|(_, v)| {
                        v.split_whitespace()
                            .filter(|t| !t.starts_with('%'))
                            .map(str::to_string)
                            .collect::<Vec<_>>()
                    })
                    .unwrap_or_default();
                let args = if did == "steam.desktop" {
                    vec!["steam".into(), "steam://open/bigpicture".into()]
                } else {
                    exec
                };
                if !args.is_empty() {
                    games.push(GameEntry {
                        title: if did == "steam.desktop" {
                            "Steam Big Picture".into()
                        } else {
                            title
                        },
                        platform: plat.into(),
                        launch_args: args,
                    });
                }
            }
            break;
        }
    }

    if games.is_empty() {
        games.push(GameEntry {
            title: "Steam Big Picture".into(),
            platform: "Steam".into(),
            launch_args: vec!["steam".into(), "steam://open/bigpicture".into()],
        });
    }
    games
}

fn extract_acf_val(raw: &str, key: &str) -> Option<String> {
    let needle = format!("\"{}\"", key);
    for line in raw.lines() {
        let t = line.trim();
        if t.starts_with(&needle) {
            let rest = t[needle.len()..].trim();
            if let Some(stripped) = rest.strip_prefix('"') {
                return stripped.strip_suffix('"').map(str::to_string);
            }
        }
    }
    None
}

fn is_hov(hover: Option<(f32, f32)>, x: f32, y: f32, w: f32, h: f32) -> bool {
    if let Some((hx, hy)) = hover {
        hx >= x && hx <= x + w && hy >= y && hy <= y + h
    } else {
        false
    }
}
