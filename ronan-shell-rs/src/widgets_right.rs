use crate::commands::UiCommand;
use crate::config::LoadedConfig;
use crate::gfx::{self, Rgba, TextAlign, TextEngine};
use crate::lyrics;
use crate::telemetry::{MediaCmd, TelemetryState};
use std::f32::consts::{FRAC_PI_2, TAU};
use std::path::{Path, PathBuf};
use std::process::Command;
use tiny_skia::Pixmap;

pub const RIGHT_W: u32 = 348;
pub const RIGHT_H: u32 = 708;

#[derive(Debug, Clone)]
pub enum RightAction {
    Media(&'static str),
    SelectFilter(Option<String>),
    NudgeLyrics(f32),
    RefreshLyrics,
    Shell(&'static [&'static str]),
    ToggleHandheld,
    Lockscreen,
}

#[derive(Debug, Clone)]
pub struct RightHit {
    pub x: f32,
    pub y: f32,
    pub w: f32,
    pub h: f32,
    pub action: RightAction,
}

pub struct RightWidgets {
    pub hits: Vec<RightHit>,
    cached_art_path: Option<PathBuf>,
    cached_art_px: Option<Pixmap>,
}

impl RightWidgets {
    pub fn new() -> Self {
        Self {
            hits: Vec::new(),
            cached_art_path: None,
            cached_art_px: None,
        }
    }

    pub fn render(
        &mut self,
        pixmap: &mut Pixmap,
        text: &mut TextEngine,
        cfg: &LoadedConfig,
        st: &TelemetryState,
        hover: Option<(f32, f32)>,
    ) {
        pixmap.fill(tiny_skia::Color::TRANSPARENT);
        self.hits.clear();

        let t = &cfg.theme;
        let deep = Rgba::from_hex(&t.bg_deep, 1.0);
        let aq = Rgba::from_hex(&t.aqua, 1.0);
        let acc = Rgba::from_hex(&t.accent, 1.0);
        let sec = Rgba::from_hex(&t.secondary, 1.0);
        let ter = Rgba::from_hex(&t.tertiary, 1.0);
        let grn = Rgba::from_hex(&t.green, 1.0);
        let txt = Rgba::from_hex(&t.text, 0.96);
        let sub = Rgba::from_hex(&t.subtext_hi, 0.90);
        let dim = Rgba::from_hex(&t.muted, 0.86);

        let card_x = 2.0;
        let card_w = 344.0;
        let mut cy = 4.0f32;

        // 1. SYS.01 // REACTOR (344x192)
        if cfg.settings.widgets.show_sysmon {
            let h1 = 192.0;
            gfx::draw_cyber_blueprint_frame(
                pixmap,
                card_x,
                cy,
                card_w,
                h1,
                (8.0, 26.0, 8.0, 20.0),
                deep.with_alpha(0.46),
                aq,
                sec,
            );
            let dot = if st.pulse { "●" } else { "○" };
            text.draw_text(
                pixmap,
                &format!("SYS.01 // REACTOR {}", dot),
                card_x + 14.0,
                cy + 9.0,
                10.5,
                true,
                aq.with_alpha(0.96),
                TextAlign::Left,
                None,
            );
            text.draw_text(
                pixmap,
                &format!("󰔏 {}°C · {}", st.temp_c, st.uptime_str),
                card_x + card_w - 34.0,
                cy + 10.0,
                10.0,
                false,
                sub,
                TextAlign::Right,
                None,
            );

            let rcx = card_x + 78.0;
            let rcy = cy + 110.0;
            for (rad, wid, val, col) in [
                (50.0, 4.8, st.cpu_pct / 100.0, aq),
                (38.0, 4.2, st.ram_pct / 100.0, acc),
                (26.5, 3.6, st.gpu_pct / 100.0, grn),
            ] {
                gfx::draw_arc(pixmap, rcx, rcy, rad, 0.0, TAU, wid, col.with_alpha(0.14));
                gfx::draw_glow_arc(
                    pixmap,
                    rcx,
                    rcy,
                    rad,
                    -FRAC_PI_2,
                    -FRAC_PI_2 + (val * TAU).max(0.08),
                    wid,
                    col.with_alpha(0.95),
                );
            }
            text.draw_text(
                pixmap,
                &format!("{}%", st.cpu_pct.round() as u32),
                rcx,
                rcy - 12.0,
                14.0,
                true,
                sec,
                TextAlign::Center,
                None,
            );
            text.draw_text(
                pixmap,
                "CPU",
                rcx,
                rcy + 4.0,
                8.5,
                true,
                aq.with_alpha(0.88),
                TextAlign::Center,
                None,
            );

            let bx = card_x + 148.0;
            let bw = card_w - 164.0;
            for (idx, (lbl, pct, col)) in [
                ("CPU", st.cpu_pct, aq),
                ("RAM", st.ram_pct, acc),
                ("GPU", st.gpu_pct, grn),
                ("BAT", st.bat_pct, sec),
            ]
            .iter()
            .enumerate()
            {
                let ry = cy + 36.0 + (idx as f32) * 14.5;
                text.draw_text(
                    pixmap,
                    lbl,
                    bx,
                    ry,
                    9.5,
                    true,
                    col.with_alpha(0.95),
                    TextAlign::Left,
                    None,
                );
                text.draw_text(
                    pixmap,
                    &format!("{:2}%", pct.round() as u32),
                    bx + bw,
                    ry,
                    9.5,
                    true,
                    sub,
                    TextAlign::Right,
                    None,
                );
                let bar_x = bx + 32.0;
                let bar_w = bw - 62.0;
                gfx::fill_rect(pixmap, bar_x, ry + 4.5, bar_w, 4.0, col.with_alpha(0.16));
                gfx::fill_rect(
                    pixmap,
                    bar_x,
                    ry + 4.5,
                    bar_w * (pct / 100.0).clamp(0.0, 1.0),
                    4.0,
                    col.with_alpha(0.92),
                );
            }

            let gx = card_x + 148.0;
            let gy = cy + 102.0;
            let gw = card_w - 164.0;
            let gh = 74.0;
            for frac in [0.25f32, 0.5, 0.75] {
                gfx::draw_line(
                    pixmap,
                    gx,
                    gy + gh * frac,
                    gx + gw,
                    gy + gh * frac,
                    0.8,
                    aq.with_alpha(0.12),
                );
                gfx::draw_line(
                    pixmap,
                    gx + gw * frac,
                    gy,
                    gx + gw * frac,
                    gy + gh,
                    0.8,
                    aq.with_alpha(0.12),
                );
            }
            for (vals, col) in [(&st.ram_hist, acc), (&st.cpu_hist, aq)] {
                let n = vals.len().max(2);
                let step = gw / ((n - 1) as f32);
                let mut pts = Vec::with_capacity(n);
                for (i, &v) in vals.iter().enumerate() {
                    let px = gx + (i as f32) * step;
                    let py = gy + gh - (v / 100.0).clamp(0.0, 1.0) * (gh - 6.0) - 3.0;
                    pts.push((px, py));
                }
                gfx::draw_polyline(pixmap, &pts, 1.6, col.with_alpha(0.95));
                if let Some(&(lx, ly)) = pts.last() {
                    gfx::fill_circle(pixmap, lx, ly, 2.2, sec.with_alpha(0.98));
                }
            }
            cy += h1 + 10.0;
        }

        // 2. AUDIO.02 // MEDIA (344x292)
        if cfg.settings.widgets.show_media {
            let h2 = 292.0;
            gfx::draw_cyber_blueprint_frame(
                pixmap,
                card_x,
                cy,
                card_w,
                h2,
                (18.0, 6.0, 16.0, 6.0),
                deep.with_alpha(0.56),
                aq,
                sec,
            );
            text.draw_text(
                pixmap,
                "AUDIO.02 // MEDIA",
                card_x + card_w - 14.0,
                cy + 6.0,
                9.0,
                true,
                aq.with_alpha(0.82),
                TextAlign::Right,
                None,
            );

            // Clickable Player Pills
            let mut px = card_x + 14.0;
            let py = cy + 20.0;
            let pills: [(&str, Option<&str>); 3] = [
                ("Auto", None),
                ("󰗃 YouTube", Some("youtube")),
                ("󰓇 Spotify", Some("spotify")),
            ];
            for (pname, filt) in pills {
                let pw = text.measure_width(pname, 9.5, true) + 16.0;
                let is_act = st.media.player_filter.as_deref() == filt;
                let hovered = is_hov(hover, px, py, pw, 22.0);
                let fill = if is_act || hovered {
                    acc.with_alpha(0.22)
                } else {
                    deep.with_alpha(0.35)
                };
                let brd = if is_act || hovered {
                    sec.with_alpha(0.70)
                } else {
                    aq.with_alpha(0.22)
                };
                gfx::fill_rounded_rect(pixmap, px, py, pw, 22.0, 3.0, fill);
                gfx::stroke_rounded_rect(pixmap, px, py, pw, 22.0, 3.0, brd, 1.0);
                text.draw_text(
                    pixmap,
                    pname,
                    px + pw * 0.5,
                    py + 4.5,
                    9.5,
                    true,
                    if is_act { sec } else { sub },
                    TextAlign::Center,
                    None,
                );
                self.hits.push(RightHit {
                    x: px,
                    y: py,
                    w: pw,
                    h: 22.0,
                    action: RightAction::SelectFilter(filt.map(str::to_string)),
                });
                px += pw + 5.0;
            }

            // Album Art + Metadata + Controls
            let ay = cy + 52.0;
            let ax = card_x + 14.0;
            self.sync_art(st.media.art_local_path.as_deref());
            if let Some(art) = &self.cached_art_px {
                gfx::draw_pixmap(pixmap, art, ax as i32, ay as i32);
                gfx::stroke_rounded_rect(pixmap, ax, ay, 50.0, 50.0, 4.0, aq.with_alpha(0.35), 1.0);
            } else {
                gfx::fill_rounded_rect(pixmap, ax, ay, 50.0, 50.0, 4.0, deep.with_alpha(0.65));
                gfx::stroke_rounded_rect(pixmap, ax, ay, 50.0, 50.0, 4.0, aq.with_alpha(0.30), 1.0);
                text.draw_text(
                    pixmap,
                    "󰎇",
                    ax + 25.0,
                    ay + 13.0,
                    22.0,
                    true,
                    aq,
                    TextAlign::Center,
                    None,
                );
            }

            text.draw_text(
                pixmap,
                &st.media.title,
                ax + 60.0,
                ay + 7.0,
                12.5,
                true,
                txt,
                TextAlign::Left,
                Some(164.0),
            );
            text.draw_text(
                pixmap,
                &st.media.artist,
                ax + 60.0,
                ay + 26.0,
                10.5,
                false,
                sub,
                TextAlign::Left,
                Some(164.0),
            );

            let play_ico = if st.media.playing { "󰏤" } else { "󰐊" };
            let mut bx = card_x + card_w - 102.0;
            let by = ay + 11.0;
            for (ico, act) in [("󰒮", "previous"), (play_ico, "play-pause"), ("󰒭", "next")] {
                let hovered = is_hov(hover, bx, by, 28.0, 28.0);
                gfx::fill_rounded_rect(
                    pixmap,
                    bx,
                    by,
                    28.0,
                    28.0,
                    3.0,
                    if hovered {
                        acc.with_alpha(0.24)
                    } else {
                        deep.with_alpha(0.50)
                    },
                );
                gfx::stroke_rounded_rect(
                    pixmap,
                    bx,
                    by,
                    28.0,
                    28.0,
                    3.0,
                    if hovered {
                        sec.with_alpha(0.75)
                    } else {
                        aq.with_alpha(0.26)
                    },
                    1.0,
                );
                text.draw_text(
                    pixmap,
                    ico,
                    bx + 14.0,
                    by + 6.5,
                    13.0,
                    true,
                    txt,
                    TextAlign::Center,
                    None,
                );
                self.hits.push(RightHit {
                    x: bx,
                    y: by,
                    w: 28.0,
                    h: 28.0,
                    action: RightAction::Media(act),
                });
                bx += 31.0;
            }

            // Progress Bar + Live Position
            let live_pos = st.media.live_position_secs();
            let pgy = cy + 114.0;
            let pgw = card_w - 28.0;
            let frac = if st.media.len_secs > 0.5 {
                (live_pos / st.media.len_secs).clamp(0.0, 1.0)
            } else {
                0.0
            };
            gfx::draw_gradient_bar(pixmap, ax, pgy, pgw, 5.0, frac, aq, acc, sec);
            text.draw_text(
                pixmap,
                &format!("{} / {}", fmt_mmss(live_pos), fmt_mmss(st.media.len_secs)),
                card_x + card_w - 14.0,
                pgy + 9.0,
                10.0,
                false,
                sub,
                TextAlign::Right,
                None,
            );

            // Real CAVA 24-Bar Segmented Equalizer + Peak Caps
            if cfg.settings.widgets.show_visualizer {
                let eq_y = cy + 140.0;
                let eq_h = 34.0;
                let bars = 24usize;
                let gap = 3.0;
                let bar_w = (pgw - ((bars - 1) as f32) * gap) / (bars as f32);
                let seg_h = 3.0;
                let seg_step = 4.5;
                let max_segs = (eq_h / seg_step) as usize;
                for i in 0..bars {
                    let level = st.media.eq_bars[i].clamp(0.0, 1.0);
                    let peak = st.media.eq_peaks[i].clamp(0.0, 1.0);
                    let lit = ((level * max_segs as f32).round() as usize).clamp(1, max_segs);
                    let col = if i < 8 {
                        aq
                    } else if i < 16 {
                        ter
                    } else {
                        sec
                    };
                    let bx_eq = ax + (i as f32) * (bar_w + gap);
                    for s in 0..lit {
                        let sy = eq_y + eq_h - ((s + 1) as f32) * seg_step;
                        let alpha = if s == 0 && level < 0.04 { 0.35 } else { 0.92 };
                        gfx::fill_rect(pixmap, bx_eq, sy, bar_w, seg_h, col.with_alpha(alpha));
                    }
                    if peak > 0.08 {
                        let py_pk = (eq_y + eq_h - peak * (eq_h - 3.0) - 2.0).max(eq_y);
                        gfx::fill_rect(pixmap, bx_eq, py_pk, bar_w, 2.0, sec.with_alpha(0.95));
                    }
                }
            }

            // 3-Line Synced Lyrics Panel + Controls (−, +, Refresh)
            if cfg.settings.widgets.show_lyrics {
                let ly = cy + 184.0;
                let lh = 92.0;
                gfx::fill_rounded_rect(pixmap, ax, ly, pgw, lh, 3.0, deep.with_alpha(0.48));
                gfx::stroke_rounded_rect(pixmap, ax, ly, pgw, lh, 3.0, aq.with_alpha(0.18), 1.0);

                let off = st.media.lyric_offset_secs;
                let off_tag = if off.abs() > 0.1 {
                    format!(" ({:+.1}s)", off)
                } else {
                    String::new()
                };
                let src_lbl = if st.media.lyrics_loading {
                    "Fetching lyrics…".into()
                } else if !st.media.lyrics.synced.is_empty() {
                    let kind = if st.media.lyrics.estimated {
                        "Est."
                    } else {
                        "Synced"
                    };
                    format!("{} · {}{}", st.media.lyrics.source, kind, off_tag)
                } else if !st.media.lyrics.source.is_empty() {
                    format!("{} · Plain", st.media.lyrics.source)
                } else {
                    "LRCLIB · Ready".into()
                };

                text.draw_text(
                    pixmap,
                    &src_lbl,
                    ax + 10.0,
                    ly + 7.0,
                    9.0,
                    false,
                    dim,
                    TextAlign::Left,
                    Some(196.0),
                );

                // Mini buttons (−, +, 󰑐)
                let mut mx = ax + pgw - 64.0;
                let my = ly + 5.0;
                let mini_btns: [(&str, RightAction); 3] = [
                    ("−", RightAction::NudgeLyrics(-1.5)),
                    ("+", RightAction::NudgeLyrics(1.5)),
                    ("󰑐", RightAction::RefreshLyrics),
                ];
                for (mlbl, mact) in mini_btns {
                    let hov = is_hov(hover, mx, my, 18.0, 16.0);
                    gfx::fill_rounded_rect(
                        pixmap,
                        mx,
                        my,
                        18.0,
                        16.0,
                        3.0,
                        if hov {
                            acc.with_alpha(0.24)
                        } else {
                            deep.with_alpha(0.55)
                        },
                    );
                    gfx::stroke_rounded_rect(
                        pixmap,
                        mx,
                        my,
                        18.0,
                        16.0,
                        3.0,
                        if hov { sec } else { aq.with_alpha(0.24) },
                        1.0,
                    );
                    text.draw_text(
                        pixmap,
                        mlbl,
                        mx + 9.0,
                        my + 2.0,
                        9.5,
                        true,
                        if hov { sec } else { sub },
                        TextAlign::Center,
                        None,
                    );
                    self.hits.push(RightHit {
                        x: mx,
                        y: my,
                        w: 18.0,
                        h: 16.0,
                        action: mact,
                    });
                    mx += 20.0;
                }

                let (prev_l, cur_l, next_l) = if st.media.lyrics_loading {
                    (
                        String::new(),
                        format!("Searching: {}", st.media.title),
                        st.media.artist.clone(),
                    )
                } else {
                    lyrics::current_triplet(&st.media.lyrics, live_pos + off)
                };

                text.draw_text(
                    pixmap,
                    &prev_l,
                    ax + 10.0,
                    ly + 27.0,
                    9.8,
                    false,
                    dim,
                    TextAlign::Left,
                    Some(pgw - 20.0),
                );
                text.draw_text(
                    pixmap,
                    &cur_l,
                    ax + 10.0,
                    ly + 47.0,
                    11.0,
                    true,
                    aq,
                    TextAlign::Left,
                    Some(pgw - 20.0),
                );
                text.draw_text(
                    pixmap,
                    &next_l,
                    ax + 10.0,
                    ly + 68.0,
                    9.8,
                    false,
                    dim,
                    TextAlign::Left,
                    Some(pgw - 20.0),
                );
            }
            cy += h2 + 10.0;
        }

        // 3. PROC.04 // ACTIVE TASKS (344x134)
        if cfg.settings.widgets.show_processes {
            let h3 = 134.0;
            gfx::draw_cyber_blueprint_frame(
                pixmap,
                card_x,
                cy,
                card_w,
                h3,
                (6.0, 20.0, 6.0, 16.0),
                deep.with_alpha(0.56),
                aq,
                sec,
            );
            text.draw_text(
                pixmap,
                "PROC.04 // ACTIVE TASKS",
                card_x + 14.0,
                cy + 9.0,
                10.0,
                true,
                aq.with_alpha(0.96),
                TextAlign::Left,
                None,
            );
            for (idx, p) in st.procs.iter().take(4).enumerate() {
                let ry = cy + 34.0 + (idx as f32) * 22.5;
                text.draw_text(
                    pixmap,
                    &p.name,
                    card_x + 14.0,
                    ry,
                    10.5,
                    true,
                    txt,
                    TextAlign::Left,
                    Some(102.0),
                );
                let bar_x = card_x + 120.0;
                let bar_w = card_w - 220.0;
                let frac = (p.cpu_pct / 100.0).clamp(0.02, 1.0);
                gfx::fill_rect(pixmap, bar_x, ry + 5.0, bar_w, 4.5, aq.with_alpha(0.16));
                gfx::fill_rect(pixmap, bar_x, ry + 5.0, bar_w * frac, 4.5, aq.with_alpha(0.92));
                text.draw_text(
                    pixmap,
                    &format!("{:4.1}%", p.cpu_pct),
                    card_x + card_w - 54.0,
                    ry,
                    10.5,
                    true,
                    sec,
                    TextAlign::Right,
                    None,
                );
                text.draw_text(
                    pixmap,
                    &format!("{:3.1}%M", p.mem_pct),
                    card_x + card_w - 14.0,
                    ry,
                    10.0,
                    false,
                    sub,
                    TextAlign::Right,
                    None,
                );
            }
            cy += h3 + 10.0;
        }

        // 4. Bottom Quick Actions Strip (5 beveled Cyber-HUD buttons)
        if cfg.settings.widgets.show_actions {
            let ay = cy;
            let btn_w = (card_w - 24.0) / 5.0;
            let btn_h = 34.0;
            let actions: [(&str, RightAction); 5] = [
                ("󰆍", RightAction::Shell(&["kitty"])),
                ("󰄀", RightAction::Shell(&["niri", "msg", "action", "screenshot"])),
                ("󰺵", RightAction::ToggleHandheld),
                ("󰌾", RightAction::Lockscreen),
                ("󰤄", RightAction::Shell(&["systemctl", "suspend"])),
            ];
            for (idx, (ico, act)) in actions.into_iter().enumerate() {
                let bx = card_x + (idx as f32) * (btn_w + 6.0);
                let hovered = is_hov(hover, bx, ay, btn_w, btn_h);
                gfx::fill_stroke_chamfer(
                    pixmap,
                    bx,
                    ay,
                    btn_w,
                    btn_h,
                    (2.0, 9.0, 2.0, 9.0),
                    Some(if hovered {
                        acc.with_alpha(0.28)
                    } else {
                        deep.with_alpha(0.62)
                    }),
                    Some((if hovered { sec } else { aq.with_alpha(0.42) }, 1.0)),
                );
                gfx::draw_line(
                    pixmap,
                    bx + 2.0,
                    ay + 0.8,
                    bx + btn_w - 9.0,
                    ay + 0.8,
                    1.5,
                    sec.with_alpha(0.60),
                );
                text.draw_text(
                    pixmap,
                    ico,
                    bx + btn_w * 0.5,
                    ay + 8.5,
                    15.0,
                    true,
                    if hovered { sec } else { aq },
                    TextAlign::Center,
                    None,
                );
                self.hits.push(RightHit {
                    x: bx,
                    y: ay,
                    w: btn_w,
                    h: btn_h,
                    action: act,
                });
            }
            gfx::draw_line(
                pixmap,
                card_x + 4.0,
                ay + btn_h + 7.0,
                card_x + card_w - 4.0,
                ay + btn_h + 7.0,
                1.5,
                aq.with_alpha(0.55),
            );
        }
    }

    pub fn handle_click(&self, x: f32, y: f32, host_home: &Path) -> Option<UiCommand> {
        for hit in &self.hits {
            if x >= hit.x && x <= hit.x + hit.w && y >= hit.y && y <= hit.y + hit.h {
                match &hit.action {
                    RightAction::Media(act) => {
                        return Some(UiCommand::Media(MediaCmd::PlayerAction(act)));
                    }
                    RightAction::SelectFilter(f) => {
                        return Some(UiCommand::Media(MediaCmd::SelectFilter(f.clone())));
                    }
                    RightAction::NudgeLyrics(d) => {
                        return Some(UiCommand::Media(MediaCmd::NudgeLyrics(*d)));
                    }
                    RightAction::RefreshLyrics => {
                        return Some(UiCommand::Media(MediaCmd::RefreshLyrics));
                    }
                    RightAction::ToggleHandheld => {
                        return Some(UiCommand::ToggleHandheld);
                    }
                    RightAction::Lockscreen => {
                        let _ = Command::new(host_home.join(".config/ronan-shell/scripts/lockscreen.sh")).spawn();
                        return Some(UiCommand::None);
                    }
                    RightAction::Shell(args) => {
                        if let Some((prog, rest)) = args.split_first() {
                            let _ = Command::new(prog).args(rest).spawn();
                        }
                        return Some(UiCommand::None);
                    }
                }
            }
        }
        None
    }

    fn sync_art(&mut self, local_path: Option<&Path>) {
        let next = local_path.map(Path::to_path_buf);
        if self.cached_art_path == next {
            return;
        }
        self.cached_art_path = next;
        self.cached_art_px = None;
        let Some(p) = self.cached_art_path.as_deref() else {
            return;
        };
        if !p.is_file() {
            return;
        }
        if let Ok(img) = image::open(p) {
            let sz = (50.0 * gfx::ui_scale()).round() as u32;
            let rgba = img.to_rgba8();
            let resized = image::imageops::resize(&rgba, sz, sz, image::imageops::FilterType::Triangle);
            if let Some(mut px) = Pixmap::new(sz, sz) {
                let d = px.data_mut();
                for (s, dst) in resized.as_raw().chunks_exact(4).zip(d.chunks_exact_mut(4)) {
                    let a = s[3] as f32 / 255.0;
                    dst[0] = (s[0] as f32 * a).round() as u8;
                    dst[1] = (s[1] as f32 * a).round() as u8;
                    dst[2] = (s[2] as f32 * a).round() as u8;
                    dst[3] = s[3];
                }
                self.cached_art_px = Some(px);
            }
        }
    }
}

fn fmt_mmss(secs: f32) -> String {
    let s = secs.max(0.0).round() as u32;
    format!("{}:{:02}", s / 60, s % 60)
}

fn is_hov(hover: Option<(f32, f32)>, x: f32, y: f32, w: f32, h: f32) -> bool {
    if let Some((hx, hy)) = hover {
        hx >= x && hx <= x + w && hy >= y && hy <= y + h
    } else {
        false
    }
}
