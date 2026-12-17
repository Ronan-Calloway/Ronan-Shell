use crate::config::LoadedConfig;
use crate::gfx::{self, Rgba, TextAlign, TextEngine};
use crate::telemetry::{self, TelemetryState};
use chrono::{Datelike, Local, NaiveDate, Timelike};
use std::f32::consts::{FRAC_PI_2, TAU};
use tiny_skia::Pixmap;

pub const LEFT_W: u32 = 336;
pub const LEFT_H: u32 = 824;

pub struct LeftWidgets;

impl LeftWidgets {
    pub fn render(
        pixmap: &mut Pixmap,
        text: &mut TextEngine,
        cfg: &LoadedConfig,
        st: &TelemetryState,
    ) {
        pixmap.fill(tiny_skia::Color::TRANSPARENT);
        let t = &cfg.theme;
        let deep = Rgba::from_hex(&t.bg_deep, 1.0);
        let aq = Rgba::from_hex(&t.aqua, 1.0);
        let sec = Rgba::from_hex(&t.secondary, 1.0);
        let grn = Rgba::from_hex(&t.green, 1.0);
        let txt = Rgba::from_hex(&t.text, 1.0);
        let sub = Rgba::from_hex(&t.subtext_hi, 1.0);
        let dim = Rgba::from_hex(&t.muted, 1.0);

        // Subtle chamfered dark translucent HUD panel (zero blur)
        gfx::fill_stroke_chamfer(
            pixmap,
            2.0,
            6.0,
            330.0,
            806.0,
            (10.0, 10.0, 10.0, 10.0),
            Some(deep.with_alpha(0.44)),
            Some((aq.with_alpha(0.22), 1.0)),
        );

        // Vertical glowing HUD spine + nodes
        let sx = 13.0;
        gfx::draw_line(pixmap, sx, 24.0, sx, 792.0, 3.4, aq.with_alpha(0.16));
        gfx::draw_line(pixmap, sx, 24.0, sx, 792.0, 1.2, aq.with_alpha(0.65));
        for ny in [84.0f32, 224.0, 424.0, 578.0, 704.0] {
            gfx::stroke_circle(pixmap, sx, ny, 5.5, 1.0, aq.with_alpha(0.45));
            gfx::fill_circle(pixmap, sx, ny, 2.5, sec.with_alpha(0.95));
        }

        let now = Local::now();

        // 1. Module 1: Concentric Date/Time Arc Reactor
        if cfg.settings.widgets.show_clock {
            let cx = 88.0;
            let cy = 84.0;
            gfx::draw_line(pixmap, sx + 6.0, cy, cx - 58.0, cy, 1.1, aq.with_alpha(0.55));
            gfx::draw_radial_vignette(pixmap, cx, cy, 68.0, deep, 0.36);

            for s in 0..60 {
                let ang = -FRAC_PI_2 + (s as f32) * TAU / 60.0;
                let r0 = if s % 5 == 0 { 54.0 } else { 56.5 };
                let r1 = 60.0;
                let a = if s % 5 == 0 { 0.55 } else { 0.22 };
                gfx::draw_line(
                    pixmap,
                    cx + ang.cos() * r0,
                    cy + ang.sin() * r0,
                    cx + ang.cos() * r1,
                    cy + ang.sin() * r1,
                    1.0,
                    aq.with_alpha(a),
                );
            }

            let sec_frac = (now.second() as f32) / 60.0;
            gfx::draw_arc(pixmap, cx, cy, 48.0, 0.0, TAU, 3.5, aq.with_alpha(0.14));
            gfx::draw_glow_arc(
                pixmap,
                cx,
                cy,
                48.0,
                -FRAC_PI_2,
                -FRAC_PI_2 + (sec_frac * TAU).max(0.06),
                3.5,
                aq.with_alpha(0.95),
            );

            let mon_abbr = now.format("%b").to_string().to_uppercase();
            let day_num = now.format("%d").to_string();
            let weekday = now.format("%A").to_string().to_uppercase();
            let wd_short: String = weekday.chars().take(9).collect();

            text.draw_text(
                pixmap,
                &mon_abbr,
                cx,
                cy - 30.0,
                9.5,
                true,
                aq.with_alpha(0.92),
                TextAlign::Center,
                None,
            );
            text.draw_text(
                pixmap,
                &day_num,
                cx,
                cy - 16.0,
                24.0,
                true,
                sec.with_alpha(0.98),
                TextAlign::Center,
                None,
            );
            text.draw_text(
                pixmap,
                &wd_short,
                cx,
                cy + 15.0,
                8.5,
                true,
                sub.with_alpha(0.88),
                TextAlign::Center,
                None,
            );

            gfx::draw_polyline(
                pixmap,
                &[(cx + 56.0, 56.0), (cx + 76.0, 42.0), (318.0, 42.0)],
                1.2,
                aq.with_alpha(0.65),
            );

            let hhmm = now.format("%H:%M").to_string();
            let ss_str = format!(":{:02}", now.second());
            let tw = text.draw_text(
                pixmap,
                &hhmm,
                166.0,
                48.0,
                32.0,
                true,
                sec.with_alpha(0.98),
                TextAlign::Left,
                None,
            );
            text.draw_text(
                pixmap,
                &ss_str,
                166.0 + tw + 3.0,
                63.0,
                14.0,
                true,
                aq.with_alpha(0.92),
                TextAlign::Left,
                None,
            );

            let hr = now.hour();
            let greet = if hr < 12 {
                "GOOD MORNING, RONAN"
            } else if hr < 17 {
                "GOOD AFTERNOON, RONAN"
            } else {
                "GOOD EVENING, RONAN"
            };
            text.draw_text(
                pixmap,
                greet,
                166.0,
                94.0,
                10.5,
                true,
                txt.with_alpha(0.95),
                TextAlign::Left,
                Some(152.0),
            );
            let sys_line = format!("󰣇 ARCH · {} · {}", st.kernel_ver, st.uptime_str.to_uppercase());
            text.draw_text(
                pixmap,
                &sys_line,
                166.0,
                112.0,
                8.5,
                false,
                aq.with_alpha(0.88),
                TextAlign::Left,
                Some(150.0),
            );
        }

        // 2. Module 2: Calendar
        if cfg.settings.widgets.show_calendar {
            let cx0 = 32.0;
            let cy0 = 184.0;
            gfx::draw_polyline(
                pixmap,
                &[(sx + 6.0, 224.0), (cx0, 194.0), (324.0, 194.0)],
                1.1,
                aq.with_alpha(0.60),
            );
            let mon_title = format!(
                "CAL.00 // {}",
                now.format("%B %Y").to_string().to_uppercase()
            );
            text.draw_text(
                pixmap,
                &mon_title,
                cx0 + 4.0,
                177.0,
                10.5,
                true,
                aq.with_alpha(0.96),
                TextAlign::Left,
                None,
            );

            let col_w = 40.0;
            for (idx, d) in ["SU", "MO", "TU", "WE", "TH", "FR", "SA"].iter().enumerate() {
                let dc = if idx == 0 {
                    sec.with_alpha(0.92)
                } else {
                    aq.with_alpha(0.85)
                };
                text.draw_text(
                    pixmap,
                    d,
                    cx0 + 18.0 + (idx as f32) * col_w,
                    cy0 + 16.0,
                    9.5,
                    true,
                    dc,
                    TextAlign::Center,
                    None,
                );
            }

            let year = now.year();
            let month = now.month();
            let today = now.day();
            if let Some(first) = NaiveDate::from_ymd_opt(year, month, 1) {
                let start_col = first.weekday().num_days_from_sunday() as usize;
                let days_in_month = days_in_mon(year, month);
                let mut col = start_col;
                let mut row = 0usize;
                for day in 1..=days_in_month {
                    let ry = cy0 + 34.0 + (row as f32) * 17.5;
                    let dx = cx0 + 18.0 + (col as f32) * col_w;
                    if day == today {
                        gfx::fill_stroke_chamfer(
                            pixmap,
                            dx - 12.0,
                            ry - 1.0,
                            24.0,
                            15.5,
                            (4.0, 4.0, 4.0, 4.0),
                            Some(aq.with_alpha(0.24)),
                            Some((aq.with_alpha(0.95), 1.3)),
                        );
                        text.draw_text(
                            pixmap,
                            &day.to_string(),
                            dx,
                            ry + 0.5,
                            10.5,
                            true,
                            sec.with_alpha(1.0),
                            TextAlign::Center,
                            None,
                        );
                    } else {
                        let col_d = if col == 0 {
                            sec.with_alpha(0.82)
                        } else {
                            txt.with_alpha(0.88)
                        };
                        text.draw_text(
                            pixmap,
                            &day.to_string(),
                            dx,
                            ry + 0.5,
                            10.5,
                            false,
                            col_d,
                            TextAlign::Center,
                            None,
                        );
                    }
                    col += 1;
                    if col >= 7 {
                        col = 0;
                        row += 1;
                    }
                }
            }
        }

        // 3. Module 3: Storage & Power Dual Arc Reactor
        if cfg.settings.widgets.show_storage {
            let cx3 = 78.0;
            let cy3 = 424.0;
            gfx::draw_line(pixmap, sx + 6.0, cy3, cx3 - 46.0, cy3, 1.2, aq.with_alpha(0.80));
            gfx::draw_radial_vignette(pixmap, cx3, cy3, 52.0, deep, 0.34);

            gfx::draw_arc(pixmap, cx3, cy3, 43.0, 0.0, TAU, 4.5, aq.with_alpha(0.14));
            gfx::draw_glow_arc(
                pixmap,
                cx3,
                cy3,
                43.0,
                -FRAC_PI_2,
                -FRAC_PI_2 + (st.disk_pct * TAU).max(0.1),
                4.5,
                aq.with_alpha(1.0),
            );

            let bat_f = (st.bat_pct / 100.0).clamp(0.05, 1.0);
            gfx::draw_arc(pixmap, cx3, cy3, 33.5, 0.0, TAU, 3.5, grn.with_alpha(0.18));
            gfx::draw_glow_arc(
                pixmap,
                cx3,
                cy3,
                33.5,
                -FRAC_PI_2,
                -FRAC_PI_2 + bat_f * TAU,
                3.5,
                grn.with_alpha(0.98),
            );

            text.draw_text(
                pixmap,
                &format!("{}%", (st.disk_pct * 100.0).round() as u32),
                cx3,
                cy3 - 13.0,
                14.0,
                true,
                sec.with_alpha(1.0),
                TextAlign::Center,
                None,
            );
            text.draw_text(
                pixmap,
                "DISK",
                cx3,
                cy3 + 4.0,
                8.5,
                true,
                aq.with_alpha(1.0),
                TextAlign::Center,
                None,
            );

            gfx::draw_polyline(
                pixmap,
                &[
                    (cx3 + 42.0, cy3 - 26.0),
                    (cx3 + 56.0, cy3 - 38.0),
                    (318.0, cy3 - 38.0),
                ],
                1.2,
                aq.with_alpha(0.80),
            );

            let free_g = (st.disk_total_gb - st.disk_used_gb).max(0.0);
            text.draw_text(
                pixmap,
                "STORAGE // ROOT",
                138.0,
                cy3 - 34.0,
                10.0,
                true,
                aq.with_alpha(1.0),
                TextAlign::Left,
                None,
            );
            text.draw_text(
                pixmap,
                &format!("USED {:.0}G  FREE {:.0}G", st.disk_used_gb, free_g),
                138.0,
                cy3 - 19.0,
                10.0,
                false,
                txt.with_alpha(1.0),
                TextAlign::Left,
                None,
            );
            gfx::draw_seg_bar(pixmap, 138.0, cy3 - 3.0, 174.0, 5.5, st.disk_pct, aq, 14);
            text.draw_text(
                pixmap,
                &format!("POWER // {}% {}", st.bat_pct.round() as u32, st.bat_status),
                138.0,
                cy3 + 12.0,
                10.0,
                true,
                grn.with_alpha(1.0),
                TextAlign::Left,
                None,
            );
            gfx::draw_seg_bar(pixmap, 138.0, cy3 + 28.0, 174.0, 5.0, bat_f, grn, 14);
        }

        // 4. Module 4: Network Uplink Arc Dial
        if cfg.settings.widgets.show_storage {
            let cx4 = 258.0;
            let cy4 = 578.0;
            gfx::draw_line(pixmap, sx + 6.0, cy4, cx4 - 48.0, cy4, 1.2, aq.with_alpha(0.78));
            gfx::draw_radial_vignette(pixmap, cx4, cy4, 52.0, deep, 0.34);

            let rx_f = ((st.rx_bps + 16.0).log10() as f32 / 7.2).clamp(0.06, 1.0);
            let tx_f = ((st.tx_bps + 16.0).log10() as f32 / 7.2).clamp(0.06, 1.0);

            gfx::draw_arc(pixmap, cx4, cy4, 43.0, 0.0, TAU, 4.2, aq.with_alpha(0.14));
            gfx::draw_glow_arc(
                pixmap,
                cx4,
                cy4,
                43.0,
                -FRAC_PI_2,
                -FRAC_PI_2 + rx_f * TAU,
                4.2,
                aq.with_alpha(1.0),
            );
            gfx::draw_arc(pixmap, cx4, cy4, 34.0, 0.0, TAU, 3.0, sec.with_alpha(0.18));
            gfx::draw_glow_arc(
                pixmap,
                cx4,
                cy4,
                34.0,
                -FRAC_PI_2,
                -FRAC_PI_2 + tx_f * TAU,
                3.0,
                sec.with_alpha(0.98),
            );

            text.draw_text(
                pixmap,
                &format!("↓{}", telemetry::fmt_rate_compact(st.rx_bps)),
                cx4,
                cy4 - 13.0,
                8.8,
                true,
                aq.with_alpha(1.0),
                TextAlign::Center,
                Some(62.0),
            );
            text.draw_text(
                pixmap,
                &format!("↑{}", telemetry::fmt_rate_compact(st.tx_bps)),
                cx4,
                cy4 + 2.0,
                8.3,
                false,
                sec.with_alpha(1.0),
                TextAlign::Center,
                Some(62.0),
            );

            text.draw_text(
                pixmap,
                "NET.02 // UPLINK",
                30.0,
                cy4 - 38.0,
                10.0,
                true,
                aq.with_alpha(1.0),
                TextAlign::Left,
                None,
            );
            text.draw_text(
                pixmap,
                &format!("󰖩 {}", st.net_iface),
                30.0,
                cy4 - 22.0,
                11.0,
                true,
                txt.with_alpha(1.0),
                TextAlign::Left,
                Some(166.0),
            );
            text.draw_text(
                pixmap,
                &st.net_ip,
                30.0,
                cy4 + 8.0,
                11.0,
                true,
                aq.with_alpha(1.0),
                TextAlign::Left,
                Some(166.0),
            );
            text.draw_text(
                pixmap,
                &format!("{} TCP SOCKS LISTEN", st.tcp_listen),
                30.0,
                cy4 + 24.0,
                9.5,
                false,
                sub.with_alpha(0.95),
                TextAlign::Left,
                None,
            );
        }

        // 5. Module 5: Distrobox Node Topology
        if cfg.settings.widgets.show_containers {
            gfx::draw_polyline(
                pixmap,
                &[(sx + 6.0, 704.0), (32.0, 678.0), (324.0, 678.0)],
                1.2,
                aq.with_alpha(0.80),
            );
            text.draw_text(
                pixmap,
                "NODES // DISTROBOX TOPOLOGY",
                34.0,
                660.0,
                10.0,
                true,
                aq.with_alpha(1.0),
                TextAlign::Left,
                None,
            );

            for (idx, node) in st.containers.iter().take(6).enumerate() {
                let col_i = (idx % 2) as f32;
                let row_i = (idx / 2) as f32;
                let nx = 46.0 + col_i * 144.0;
                let ny = 694.0 + row_i * 28.0;
                let dot_c = if node.running {
                    grn.with_alpha(0.98)
                } else {
                    dim.with_alpha(0.65)
                };
                gfx::fill_circle(pixmap, nx, ny + 6.0, 3.0, dot_c);
                let lbl = format!("{} {}", node.icon, node.name);
                text.draw_text(
                    pixmap,
                    &lbl,
                    nx + 9.0,
                    ny,
                    10.5,
                    node.running,
                    if node.running {
                        txt.with_alpha(1.0)
                    } else {
                        sub.with_alpha(0.92)
                    },
                    TextAlign::Left,
                    Some(124.0),
                );
            }

            text.draw_text(
                pixmap,
                &format!("SYS // tctl={}°C · ● LIVE", st.temp_c),
                34.0,
                784.0,
                10.0,
                true,
                grn.with_alpha(1.0),
                TextAlign::Left,
                None,
            );
        }
    }
}

fn days_in_mon(y: i32, m: u32) -> u32 {
    let (ny, nm) = if m == 12 { (y + 1, 1) } else { (y, m + 1) };
    NaiveDate::from_ymd_opt(ny, nm, 1)
        .and_then(|d| d.pred_opt())
        .map(|d| d.day())
        .unwrap_or(30)
}
