use crate::config::{LoadedConfig, Theme};
use crate::gfx::{self, Rgba, TextAlign, TextEngine};
use crate::telemetry::{self, TelemetryState};
use chrono::Local;
use std::process::Command;
use tiny_skia::Pixmap;

#[derive(Debug, Clone)]
pub enum BarAction {
    Workspace(u32),
    TogglePopup(&'static str),
    None,
}

#[derive(Debug, Clone)]
pub struct HitRegion {
    pub x: f32,
    pub y: f32,
    pub w: f32,
    pub h: f32,
    pub action: BarAction,
}

pub struct TopBar {
    avatar: Option<Pixmap>,
    pub hits: Vec<HitRegion>,
}

impl TopBar {
    pub fn new(cfg: &LoadedConfig) -> Self {
        let av_px = (20.0 * gfx::ui_scale()).round() as u32;
        let avatar = cfg
            .avatar_path
            .as_ref()
            .and_then(|p| load_circular_avatar(p, av_px));
        Self {
            avatar,
            hits: Vec::new(),
        }
    }

    pub fn render(
        &mut self,
        pixmap: &mut Pixmap,
        text: &mut TextEngine,
        cfg: &LoadedConfig,
        st: &TelemetryState,
        hover_pos: Option<(f32, f32)>,
    ) {
        pixmap.fill(tiny_skia::Color::TRANSPARENT);
        self.hits.clear();

        let w = (pixmap.width() as f32) / gfx::ui_scale();
        let t = &cfg.theme;
        let deep = Rgba::from_hex(&t.bg_deep, 0.84);
        let deep_c = Rgba::from_hex(&t.bg_deep, 0.78);
        let aqua = Rgba::from_hex(&t.aqua, 1.0);
        let acc = Rgba::from_hex(&t.accent, 1.0);
        let sec = Rgba::from_hex(&t.secondary, 1.0);
        let txt = Rgba::from_hex(&t.text, 0.96);
        let sub = Rgba::from_hex(&t.subtext_hi, 0.90);
        let grn = Rgba::from_hex(&t.green, 0.95);
        let red = Rgba::from_hex(&t.red, 0.95);

        let y = 3.0;
        let h = 28.0;

        // 1. LEFT ISLAND
        let mut left_items: Vec<(String, Rgba, BarAction, Option<Rgba>)> = Vec::new();
        left_items.push((
            "󰣇 Apps".into(),
            acc,
            BarAction::TogglePopup("launcher"),
            None,
        ));
        if cfg.settings.bar.show_db_apps {
            let db_icons: Vec<&str> = st.containers.iter().map(|c| c.icon.as_str()).collect();
            let db_lbl = if db_icons.is_empty() {
                "󰆧 DB".to_string()
            } else {
                format!("󰆧 DB ({})", db_icons.join(" "))
            };
            left_items.push((
                db_lbl,
                aqua,
                BarAction::TogglePopup("db-launcher"),
                None,
            ));
        }
        if cfg.settings.bar.show_nix_apps {
            left_items.push((
                "󱄅 Nix".into(),
                txt,
                BarAction::TogglePopup("nix-launcher"),
                None,
            ));
        }
        if cfg.settings.bar.show_bsd_apps {
            left_items.push((
                " BSD".into(),
                sub,
                BarAction::TogglePopup("bsd-launcher"),
                None,
            ));
        }
        if cfg.settings.bar.show_kali_apps {
            left_items.push((
                " Kali".into(),
                acc,
                BarAction::TogglePopup("kali-launcher"),
                None,
            ));
        }

        let pad_x = 8.0;
        let mut item_widths: Vec<f32> = Vec::with_capacity(left_items.len());
        for (lbl, _, _, _) in &left_items {
            item_widths.push(text.measure_width(lbl, 11.5, true) + 18.0);
        }
        let ws_w = if cfg.settings.bar.show_workspaces && !st.workspaces.is_empty() {
            6.0 + (st.workspaces.len() as f32) * 24.0
        } else {
            0.0
        };
        let left_w = pad_x * 2.0 + item_widths.iter().sum::<f32>() + ws_w;
        draw_island(pixmap, 6.0, y, left_w, h, deep, aqua.with_alpha(0.30), acc.with_alpha(0.58));

        let mut cx = 6.0 + pad_x;
        for ((lbl, col, act, _), iw) in left_items.into_iter().zip(item_widths.into_iter()) {
            let hovered = is_hovered(hover_pos, cx, y + 2.0, iw, h - 4.0);
            if hovered {
                gfx::fill_rounded_rect(pixmap, cx, y + 3.0, iw, h - 6.0, 3.0, acc.with_alpha(0.18));
            }
            text.draw_text(
                pixmap,
                &lbl,
                cx + iw * 0.5,
                y + 6.5,
                11.5,
                true,
                col,
                TextAlign::Center,
                None,
            );
            self.hits.push(HitRegion {
                x: cx,
                y: y + 2.0,
                w: iw,
                h: h - 4.0,
                action: act,
            });
            cx += iw;
        }

        if cfg.settings.bar.show_workspaces && !st.workspaces.is_empty() {
            gfx::fill_rect(pixmap, cx + 1.0, y + 6.0, 1.0, h - 12.0, aqua.with_alpha(0.22));
            cx += 6.0;
            for ws in &st.workspaces {
                let bw = 20.0;
                let bh = 18.0;
                let by = y + 5.0;
                let hovered = is_hovered(hover_pos, cx, by, bw, bh);
                if ws.is_focused {
                    gfx::fill_rounded_rect(
                        pixmap,
                        cx,
                        by,
                        bw,
                        bh,
                        2.0,
                        sec.with_alpha(1.0),
                    );
                    text.draw_text(
                        pixmap,
                        &ws.idx.to_string(),
                        cx + bw * 0.5,
                        by + 2.0,
                        11.0,
                        true,
                        Rgba::from_hex(&t.bg_deep, 1.0),
                        TextAlign::Center,
                        None,
                    );
                } else {
                    if hovered || ws.is_active {
                        gfx::fill_rounded_rect(
                            pixmap,
                            cx,
                            by,
                            bw,
                            bh,
                            2.0,
                            acc.with_alpha(if hovered { 0.25 } else { 0.12 }),
                        );
                    }
                    text.draw_text(
                        pixmap,
                        &ws.idx.to_string(),
                        cx + bw * 0.5,
                        by + 2.0,
                        11.0,
                        false,
                        txt,
                        TextAlign::Center,
                        None,
                    );
                }
                self.hits.push(HitRegion {
                    x: cx,
                    y: by,
                    w: bw,
                    h: bh,
                    action: BarAction::Workspace(ws.idx),
                });
                cx += 24.0;
            }
        }

        // 2. CENTER ISLAND (Clock)
        if cfg.settings.bar.show_clock {
            let now_str = Local::now().format("%d %b %H:%M").to_string();
            let cw = text.measure_width(&now_str, 12.0, true) + 26.0;
            let cx0 = (w - cw) * 0.5;
            draw_island(
                pixmap,
                cx0,
                y,
                cw,
                h,
                deep_c,
                sec.with_alpha(0.34),
                sec.with_alpha(0.65),
            );
            if is_hovered(hover_pos, cx0, y, cw, h) {
                gfx::fill_rounded_rect(
                    pixmap,
                    cx0 + 2.0,
                    y + 3.0,
                    cw - 4.0,
                    h - 6.0,
                    3.0,
                    sec.with_alpha(0.14),
                );
            }
            text.draw_text(
                pixmap,
                &now_str,
                w * 0.5,
                y + 6.0,
                12.0,
                true,
                sec,
                TextAlign::Center,
                None,
            );
            self.hits.push(HitRegion {
                x: cx0,
                y,
                w: cw,
                h,
                action: BarAction::TogglePopup("center"),
            });
        }

        // 3. RIGHT ISLAND
        let mut right_items: Vec<(String, Rgba, BarAction)> = Vec::new();
        if cfg.settings.bar.show_sysmon {
            let sys_txt = format!(
                "󰔏 {}°C 󰍛 {}% 󰢮 {}% 󰘚 {}%",
                st.temp_c,
                st.cpu_pct.round() as u32,
                st.gpu_pct.round() as u32,
                st.ram_pct.round() as u32
            );
            right_items.push((sys_txt, grn, BarAction::TogglePopup("center")));
        }
        if cfg.settings.bar.show_hermes {
            right_items.push(("Hermes ○".into(), sub, BarAction::TogglePopup("center")));
        }
        let net_txt = format!("󰖩 {}", telemetry::fmt_rate(st.rx_bps + st.tx_bps));
        right_items.push((net_txt, red, BarAction::TogglePopup("wifi-popup")));
        right_items.push(("󰂯".into(), acc, BarAction::TogglePopup("bluetooth-popup")));
        let vol_txt = if st.muted {
            "󰝟 Mute".into()
        } else {
            format!("󰕾 {}%", st.volume_pct)
        };
        right_items.push((vol_txt, sec, BarAction::TogglePopup("quick-settings")));
        let bat_txt = format!("󰁹 {}%", st.bat_pct.round() as u32);
        right_items.push((bat_txt, txt, BarAction::TogglePopup("quick-settings")));

        let mut r_widths: Vec<f32> = Vec::with_capacity(right_items.len());
        for (lbl, _, _) in &right_items {
            r_widths.push(text.measure_width(lbl, 11.5, true) + 14.0);
        }
        let avatar_w = if self.avatar.is_some() { 26.0 } else { 0.0 };
        let qs_arrow_w = 22.0;
        let right_w = pad_x * 2.0 + r_widths.iter().sum::<f32>() + avatar_w + qs_arrow_w;
        let rx0 = w - 6.0 - right_w;
        draw_island(
            pixmap,
            rx0,
            y,
            right_w,
            h,
            deep,
            aqua.with_alpha(0.30),
            acc.with_alpha(0.58),
        );

        let mut rx = rx0 + pad_x;
        for ((lbl, col, act), iw) in right_items.into_iter().zip(r_widths.into_iter()) {
            if is_hovered(hover_pos, rx, y + 2.0, iw, h - 4.0) {
                gfx::fill_rounded_rect(pixmap, rx, y + 3.0, iw, h - 6.0, 3.0, acc.with_alpha(0.18));
            }
            text.draw_text(
                pixmap,
                &lbl,
                rx + iw * 0.5,
                y + 6.5,
                11.5,
                true,
                col,
                TextAlign::Center,
                None,
            );
            self.hits.push(HitRegion {
                x: rx,
                y: y + 2.0,
                w: iw,
                h: h - 4.0,
                action: act,
            });
            rx += iw;
        }

        if let Some(av) = &self.avatar {
            gfx::draw_pixmap(pixmap, av, (rx + 3.0) as i32, (y + 4.0) as i32);
            self.hits.push(HitRegion {
                x: rx,
                y: y + 2.0,
                w: avatar_w,
                h: h - 4.0,
                action: BarAction::TogglePopup("quick-settings"),
            });
            rx += avatar_w;
        }

        if is_hovered(hover_pos, rx, y + 2.0, qs_arrow_w, h - 4.0) {
            gfx::fill_rounded_rect(pixmap, rx, y + 3.0, qs_arrow_w, h - 6.0, 3.0, acc.with_alpha(0.18));
        }
        text.draw_text(
            pixmap,
            "󰅀",
            rx + qs_arrow_w * 0.5,
            y + 6.5,
            11.5,
            true,
            txt,
            TextAlign::Center,
            None,
        );
        self.hits.push(HitRegion {
            x: rx,
            y: y + 2.0,
            w: qs_arrow_w,
            h: h - 4.0,
            action: BarAction::TogglePopup("quick-settings"),
        });

        let _ = Theme::default();
    }

    pub fn handle_click(&self, x: f32, y: f32, host_home: &std::path::Path) -> bool {
        for hit in &self.hits {
            if x >= hit.x && x <= hit.x + hit.w && y >= hit.y && y <= hit.y + hit.h {
                match &hit.action {
                    BarAction::Workspace(idx) => {
                        telemetry::niri_focus_workspace(*idx);
                        return true;
                    }
                    BarAction::TogglePopup(kind) => {
                        let ctl = host_home.join(".config/ronan-shell/scripts/ronan-ctl");
                        let _ = Command::new(ctl).args(["toggle", kind]).spawn();
                        return true;
                    }
                    BarAction::None => {}
                }
            }
        }
        false
    }
}

fn draw_island(
    pixmap: &mut Pixmap,
    x: f32,
    y: f32,
    w: f32,
    h: f32,
    fill: Rgba,
    border: Rgba,
    bottom_border: Rgba,
) {
    gfx::fill_rounded_rect(pixmap, x, y, w, h, 4.0, fill);
    gfx::stroke_rounded_rect(pixmap, x + 0.5, y + 0.5, w - 1.0, h - 1.0, 4.0, border, 1.0);
    gfx::draw_line(
        pixmap,
        x + 2.0,
        y + h - 0.8,
        x + w - 2.0,
        y + h - 0.8,
        1.5,
        bottom_border,
    );
}

fn is_hovered(hover: Option<(f32, f32)>, x: f32, y: f32, w: f32, h: f32) -> bool {
    if let Some((hx, hy)) = hover {
        hx >= x && hx <= x + w && hy >= y && hy <= y + h
    } else {
        false
    }
}

fn load_circular_avatar(path: &std::path::Path, size: u32) -> Option<Pixmap> {
    let img = image::open(path).ok()?.to_rgba8();
    let resized = image::imageops::resize(
        &img,
        size,
        size,
        image::imageops::FilterType::Lanczos3,
    );
    let mut out = Pixmap::new(size, size)?;
    let data = out.data_mut();
    let half = size as f32 * 0.5;
    let r2 = half * half;
    for y in 0..size {
        for x in 0..size {
            let dx = x as f32 + 0.5 - half;
            let dy = y as f32 + 0.5 - half;
            let d2 = dx * dx + dy * dy;
            if d2 <= r2 {
                let p = resized.get_pixel(x, y);
                let edge_a = ((r2.sqrt() - d2.sqrt()).clamp(0.0, 1.0)) * (p[3] as f32 / 255.0);
                let idx = ((y * size + x) * 4) as usize;
                data[idx] = ((p[0] as f32) * edge_a).round() as u8;
                data[idx + 1] = ((p[1] as f32) * edge_a).round() as u8;
                data[idx + 2] = ((p[2] as f32) * edge_a).round() as u8;
                data[idx + 3] = (edge_a * 255.0).round() as u8;
            }
        }
    }
    Some(out)
}
