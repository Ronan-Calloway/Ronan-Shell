use crate::commands::UiCommand;
use crate::config::LoadedConfig;
use crate::gfx::{self, Rgba, TextAlign, TextEngine};
use crate::telemetry::TelemetryState;
use tiny_skia::Pixmap;

pub const HANDLE_W: u32 = 12;
pub const HANDLE_H: u32 = 96;
pub const DRAWER_W: u32 = 264;
pub const DRAWER_H: u32 = 340;

#[derive(Debug, Clone)]
pub struct DrawerHit {
    pub x: f32,
    pub y: f32,
    pub w: f32,
    pub h: f32,
    pub cmd: UiCommand,
}

pub struct EdgeDrawer {
    pub hits: Vec<DrawerHit>,
}

impl EdgeDrawer {
    pub fn new() -> Self {
        Self { hits: Vec::new() }
    }

    pub fn render_handle(pixmap: &mut Pixmap, cfg: &LoadedConfig, hovered: bool) {
        pixmap.fill(tiny_skia::Color::TRANSPARENT);
        let t = &cfg.theme;
        let aq = Rgba::from_hex(&t.aqua, 1.0);
        let sec = Rgba::from_hex(&t.secondary, 1.0);
        let col = if hovered {
            aq.with_alpha(0.85)
        } else {
            sec.with_alpha(0.45)
        };
        gfx::fill_rounded_rect(pixmap, 4.0, 4.0, 6.0, 88.0, 3.0, col);
        gfx::stroke_rounded_rect(
            pixmap,
            4.0,
            4.0,
            6.0,
            88.0,
            3.0,
            aq.with_alpha(if hovered { 0.95 } else { 0.35 }),
            1.0,
        );
    }

    pub fn render_drawer(
        &mut self,
        pixmap: &mut Pixmap,
        text: &mut TextEngine,
        cfg: &LoadedConfig,
        st: &TelemetryState,
        handheld_active: bool,
        hover: Option<(f32, f32)>,
    ) {
        pixmap.fill(tiny_skia::Color::TRANSPARENT);
        self.hits.clear();

        let t = &cfg.theme;
        let deep = Rgba::from_hex(&t.bg_deep, 1.0);
        let aq = Rgba::from_hex(&t.aqua, 1.0);
        let acc = Rgba::from_hex(&t.accent, 1.0);
        let sec = Rgba::from_hex(&t.secondary, 1.0);
        let grn = Rgba::from_hex(&t.green, 1.0);
        let txt = Rgba::from_hex(&t.text, 0.96);
        let sub = Rgba::from_hex(&t.subtext_hi, 0.90);
        let dim = Rgba::from_hex(&t.muted, 0.85);

        let w = DRAWER_W as f32;
        let h = DRAWER_H as f32;

        // Cyber-HUD chamfered left panel
        gfx::fill_stroke_chamfer(
            pixmap,
            2.0,
            2.0,
            w - 2.0,
            h - 4.0,
            (18.0, 0.0, 0.0, 18.0),
            Some(deep.with_alpha(0.90)),
            Some((aq.with_alpha(0.55), 1.2)),
        );
        gfx::draw_line(pixmap, 20.0, 2.8, w - 4.0, 2.8, 1.8, sec.with_alpha(0.75));

        text.draw_text(
            pixmap,
            "SESSION MODE",
            18.0,
            16.0,
            12.5,
            true,
            aq,
            TextAlign::Left,
            None,
        );
        text.draw_text(
            pixmap,
            "Switch desktop / console",
            18.0,
            34.0,
            9.5,
            false,
            dim,
            TextAlign::Left,
            None,
        );

        // Close button
        let cx = w - 34.0;
        let cy = 14.0;
        let hov_close = is_hov(hover, cx, cy, 22.0, 22.0);
        gfx::fill_rounded_rect(
            pixmap,
            cx,
            cy,
            22.0,
            22.0,
            4.0,
            if hov_close {
                acc.with_alpha(0.28)
            } else {
                deep.with_alpha(0.60)
            },
        );
        gfx::stroke_rounded_rect(
            pixmap,
            cx,
            cy,
            22.0,
            22.0,
            4.0,
            if hov_close { sec } else { aq.with_alpha(0.32) },
            1.0,
        );
        text.draw_text(pixmap, "✕", cx + 11.0, cy + 4.5, 11.0, true, txt, TextAlign::Center, None);
        self.hits.push(DrawerHit {
            x: cx,
            y: cy,
            w: 22.0,
            h: 22.0,
            cmd: UiCommand::CloseEdgeDrawer,
        });

        // Card 1: PC Desktop Mode
        let cards: [(&str, &str, &str, bool, UiCommand, f32); 2] = [
            (
                "󰍹",
                "PC Desktop Mode",
                "Bar · Widgets · Dock",
                !handheld_active,
                UiCommand::SetHandheld(false),
                66.0,
            ),
            (
                "󰺵",
                "Handheld Console",
                "Fullscreen Library · Game HUD",
                handheld_active,
                UiCommand::SetHandheld(true),
                166.0,
            ),
        ];

        for (ico, title, sub_lbl, is_act, cmd, y0) in cards {
            let cw = w - 32.0;
            let ch = 84.0;
            let x0 = 16.0;
            let hov = is_hov(hover, x0, y0, cw, ch);
            let fill = if is_act {
                acc.with_alpha(0.20)
            } else if hov {
                acc.with_alpha(0.12)
            } else {
                deep.with_alpha(0.56)
            };
            let brd = if is_act {
                if handheld_active {
                    grn.with_alpha(0.85)
                } else {
                    sec.with_alpha(0.85)
                }
            } else if hov {
                aq.with_alpha(0.65)
            } else {
                aq.with_alpha(0.24)
            };
            gfx::fill_stroke_chamfer(
                pixmap,
                x0,
                y0,
                cw,
                ch,
                (6.0, 12.0, 6.0, 12.0),
                Some(fill),
                Some((brd, 1.2)),
            );

            text.draw_text(
                pixmap,
                ico,
                x0 + 26.0,
                y0 + 24.0,
                26.0,
                true,
                if is_act { sec } else { aq },
                TextAlign::Center,
                None,
            );
            text.draw_text(
                pixmap,
                title,
                x0 + 52.0,
                y0 + 18.0,
                12.5,
                true,
                txt,
                TextAlign::Left,
                Some(cw - 64.0),
            );
            text.draw_text(
                pixmap,
                sub_lbl,
                x0 + 52.0,
                y0 + 38.0,
                9.5,
                false,
                sub,
                TextAlign::Left,
                Some(cw - 64.0),
            );
            if is_act {
                text.draw_text(
                    pixmap,
                    "● ACTIVE",
                    x0 + 52.0,
                    y0 + 57.0,
                    9.0,
                    true,
                    if handheld_active { grn } else { sec },
                    TextAlign::Left,
                    None,
                );
            }
            self.hits.push(DrawerHit {
                x: x0,
                y: y0,
                w: cw,
                h: ch,
                cmd,
            });
        }

        // Gamepad Status Footer
        let fy = 274.0;
        gfx::fill_rounded_rect(pixmap, 16.0, fy, w - 32.0, 40.0, 6.0, deep.with_alpha(0.64));
        gfx::stroke_rounded_rect(
            pixmap,
            16.0,
            fy,
            w - 32.0,
            40.0,
            6.0,
            aq.with_alpha(0.22),
            1.0,
        );
        let (gp_txt, gp_col) = if st.gamepad_connected {
            ("󰊴 Controller Connected", grn)
        } else {
            ("󰊴 No Gamepad Detected", dim)
        };
        text.draw_text(
            pixmap,
            gp_txt,
            28.0,
            fy + 13.0,
            10.5,
            true,
            gp_col,
            TextAlign::Left,
            Some(w - 54.0),
        );
    }

    pub fn handle_click(&self, x: f32, y: f32) -> Option<UiCommand> {
        for hit in &self.hits {
            if x >= hit.x && x <= hit.x + hit.w && y >= hit.y && y <= hit.y + hit.h {
                return Some(hit.cmd.clone());
            }
        }
        None
    }
}

fn is_hov(hover: Option<(f32, f32)>, x: f32, y: f32, w: f32, h: f32) -> bool {
    if let Some((hx, hy)) = hover {
        hx >= x && hx <= x + w && hy >= y && hy <= y + h
    } else {
        false
    }
}
