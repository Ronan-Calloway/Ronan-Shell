use crate::config::{self, LoadedConfig};
use crate::gfx::{self, Rgba, TextAlign, TextEngine};
use crate::telemetry::{self, NiriWindow, TelemetryState};
use fast_image_resize::images::Image;
use fast_image_resize::{FilterType, PixelType, ResizeAlg, ResizeOptions, Resizer};
use std::collections::HashMap;
use std::path::Path;
use std::process::Command;
use tiny_skia::{Pixmap, PixmapPaint, Transform};

pub enum DockAction {
    AppGrid,
    FocusWindow(u64),
    Launch(String),
    Nav(&'static str),
}

pub struct DockHit {
    pub x: f32,
    pub y: f32,
    pub w: f32,
    pub h: f32,
    pub action: DockAction,
}

struct LoadedIcon {
    name: String,
    exec: String,
    wm_class: String,
    pixmap: Option<Pixmap>,
}

struct RenderSlot<'a> {
    name: String,
    pixmap: Option<&'a Pixmap>,
    action: DockAction,
    is_focused: bool,
    is_running: bool,
}

pub struct Dock {
    app_grid: Option<Pixmap>,
    items: Vec<LoadedIcon>,
    extra_cache: HashMap<String, Option<Pixmap>>,
    pub max_width: u32,
    pub height: u32,
    pub hits: Vec<DockHit>,
    cycle_idx: HashMap<String, usize>,
}

impl Dock {
    pub fn new(cfg: &LoadedConfig) -> Self {
        let base_sz = cfg.settings.dock.icon_size.clamp(24, 42);
        let zoom_sz = cfg.settings.dock.zoom_max.max(base_sz).clamp(28, 56);
        // Load icons at zoom_max physical size so magnified icons stay crisp!
        let phys_sz = ((zoom_sz as f32) * gfx::ui_scale()).round() as u32;

        let app_grid = cfg
            .app_grid_icon
            .as_ref()
            .and_then(|p| load_icon_pixmap(p, phys_sz));

        let mut items = Vec::with_capacity(cfg.dock_pins.len());
        for pin in &cfg.dock_pins {
            let pixmap = pin
                .icon_path
                .as_ref()
                .and_then(|p| load_icon_pixmap(p, phys_sz));
            items.push(LoadedIcon {
                name: pin.name.clone(),
                exec: pin.exec.clone(),
                wm_class: pin.wm_class.to_lowercase(),
                pixmap,
            });
        }

        let slot = (base_sz + 10) as u32;
        let nav_w = if cfg.settings.dock.show_nav_pill {
            10 + 3 * 32
        } else {
            0
        };
        // Reserve headroom for up to 6 extra unpinned running apps + magnification
        let total_slots = 1 + items.len() as u32 + 6;
        let max_width = 36 + total_slots * slot + nav_w;
        // Include 16px transparent top headroom so magnified icons pop cleanly above the dock pill
        let height = base_sz + 36;

        Self {
            app_grid,
            items,
            extra_cache: HashMap::new(),
            max_width,
            height,
            hits: Vec::new(),
            cycle_idx: HashMap::new(),
        }
    }

    pub fn pill_width(&self, cfg: &LoadedConfig, st: &TelemetryState) -> f32 {
        let base_sz = cfg.settings.dock.icon_size.clamp(24, 42) as f32;
        let slot = base_sz + 10.0;
        let unpinned = self.collect_unpinned(st);
        let nav_w = if cfg.settings.dock.show_nav_pill {
            10.0 + 3.0 * 32.0
        } else {
            0.0
        };
        let extra_w = if unpinned.is_empty() {
            0.0
        } else {
            8.0 + (unpinned.len() as f32) * slot
        };
        20.0 + (1.0 + self.items.len() as f32) * slot + extra_w + nav_w + 8.0
    }

    fn collect_unpinned<'a>(&self, st: &'a TelemetryState) -> Vec<(&'a NiriWindow, bool)> {
        let mut out: Vec<(&NiriWindow, bool)> = Vec::new();
        let mut seen_classes: Vec<String> = Vec::new();
        for w in &st.windows {
            let low = w.app_id.to_lowercase();
            if low.is_empty() {
                continue;
            }
            let is_pinned = self
                .items
                .iter()
                .any(|p| low.contains(&p.wm_class) || p.wm_class.contains(&low));
            if is_pinned {
                continue;
            }
            if let Some(pos) = seen_classes.iter().position(|c| c == &low) {
                if w.is_focused {
                    out[pos] = (w, true);
                }
                continue;
            }
            seen_classes.push(low);
            out.push((w, w.is_focused));
            if out.len() >= 6 {
                break;
            }
        }
        out
    }

    fn ensure_extra_icon(&mut self, app_id: &str, cfg: &LoadedConfig) {
        let key = app_id.to_lowercase();
        if self.extra_cache.contains_key(&key) {
            return;
        }
        let base_sz = cfg.settings.dock.icon_size.clamp(24, 42);
        let zoom_sz = cfg.settings.dock.zoom_max.max(base_sz).clamp(28, 56);
        let phys_sz = ((zoom_sz as f32) * gfx::ui_scale()).round() as u32;
        let px = config::resolve_icon(&key, &cfg.icon_index)
            .or_else(|| {
                key.split('.')
                    .last()
                    .and_then(|s| config::resolve_icon(s, &cfg.icon_index))
            })
            .and_then(|p| load_icon_pixmap(&p, phys_sz));
        self.extra_cache.insert(key, px);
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

        let unpinned_keys: Vec<String> = self
            .collect_unpinned(st)
            .into_iter()
            .map(|(w, _)| w.app_id.clone())
            .collect();
        for k in &unpinned_keys {
            self.ensure_extra_icon(k, cfg);
        }

        let t = &cfg.theme;
        let deep = Rgba::from_hex(&t.bg_deep, 0.74);
        let aq = Rgba::from_hex(&t.aqua, 1.0);
        let acc = Rgba::from_hex(&t.accent, 1.0);
        let sec = Rgba::from_hex(&t.secondary, 1.0);
        let txt = Rgba::from_hex(&t.text, 0.94);

        let w = (pixmap.width() as f32) / gfx::ui_scale();
        let h = (pixmap.height() as f32) / gfx::ui_scale();
        let base_sz = cfg.settings.dock.icon_size.clamp(24, 42) as f32;
        let zoom_sz = cfg.settings.dock.zoom_max.max(base_sz as u32).clamp(28, 56) as f32;
        let slot = base_sz + 10.0;

        let pill_w = self.pill_width(cfg, st).min(w - 4.0);
        let pill_x = (w - pill_w) * 0.5;
        let box_y = 16.0;
        let box_h = h - 20.0;

        gfx::fill_rounded_rect(pixmap, pill_x, box_y, pill_w, box_h, 6.0, deep);
        gfx::stroke_rounded_rect(
            pixmap,
            pill_x + 0.5,
            box_y + 0.5,
            pill_w - 1.0,
            box_h - 1.0,
            6.0,
            aq.with_alpha(0.30),
            1.0,
        );
        gfx::draw_line(
            pixmap,
            pill_x + 4.0,
            box_y + 0.8,
            pill_x + pill_w - 4.0,
            box_y + 0.8,
            1.5,
            sec.with_alpha(0.45),
        );

        // Build unified slots list for smooth hover index calculation
        let mut slots: Vec<RenderSlot<'_>> = Vec::new();
        let unpinned = self.collect_unpinned(st);
        for item in &self.items {
            let matching_wins: Vec<&NiriWindow> = st
                .windows
                .iter()
                .filter(|win| {
                    let low = win.app_id.to_lowercase();
                    !low.is_empty() && (low.contains(&item.wm_class) || item.wm_class.contains(&low))
                })
                .collect();
            let is_focused = matching_wins.iter().any(|win| win.is_focused);
            let is_running = !matching_wins.is_empty();
            let action = if let Some(first_win) = matching_wins.first() {
                // Focus next matching window in cycle
                let focused_pos = matching_wins.iter().position(|win| win.is_focused);
                let target_id = if let Some(fp) = focused_pos {
                    matching_wins[(fp + 1) % matching_wins.len()].id
                } else {
                    first_win.id
                };
                DockAction::FocusWindow(target_id)
            } else {
                DockAction::Launch(item.exec.clone())
            };
            slots.push(RenderSlot {
                name: item.name.clone(),
                pixmap: item.pixmap.as_ref(),
                action,
                is_focused,
                is_running,
            });
        }

        let pinned_count = slots.len();
        for (win, is_focused) in unpinned {
            let key = win.app_id.to_lowercase();
            let px = self.extra_cache.get(&key).and_then(|o| o.as_ref());
            slots.push(RenderSlot {
                name: win.app_id.clone(),
                pixmap: px,
                action: DockAction::FocusWindow(win.id),
                is_focused,
                is_running: true,
            });
        }

        // Compute hovered slot index for parabolic magnification
        let mut cx = pill_x + 12.0;
        let iy_base = box_y + (box_h - base_sz) * 0.5 - 2.0;

        // App grid button
        let hov_grid = is_hov(hover, cx - 2.0, box_y, slot, box_h);
        if hov_grid {
            gfx::fill_rounded_rect(
                pixmap,
                cx - 2.0,
                box_y + 4.0,
                slot,
                box_h - 8.0,
                4.0,
                acc.with_alpha(0.18),
            );
            gfx::stroke_rounded_rect(
                pixmap,
                cx - 2.0,
                box_y + 4.0,
                slot,
                box_h - 8.0,
                4.0,
                aq.with_alpha(0.60),
                1.0,
            );
        }
        if let Some(icon) = &self.app_grid {
            draw_scaled_icon(
                pixmap,
                icon,
                cx + (slot - 4.0 - base_sz) * 0.5,
                iy_base,
                base_sz,
            );
        } else {
            let gx = cx + (slot - 4.0 - 18.0) * 0.5;
            let gy = iy_base + (base_sz - 18.0) * 0.5;
            for r in 0..3 {
                for c in 0..3 {
                    gfx::fill_rounded_rect(
                        pixmap,
                        gx + (c as f32) * 7.0,
                        gy + (r as f32) * 7.0,
                        4.2,
                        4.2,
                        1.0,
                        txt,
                    );
                }
            }
        }
        self.hits.push(DockHit {
            x: cx - 2.0,
            y: box_y,
            w: slot,
            h: box_h,
            action: DockAction::AppGrid,
        });
        cx += slot + 4.0;
        gfx::fill_rect(pixmap, cx - 3.0, box_y + 8.0, 1.0, box_h - 16.0, txt.with_alpha(0.18));
        cx += 4.0;

        // Precompute hovered item index among pinned + running slots
        let mut slot_xs = Vec::with_capacity(slots.len());
        let mut tmp_x = cx;
        for idx in 0..slots.len() {
            if idx == pinned_count && slots.len() > pinned_count {
                tmp_x += 8.0;
            }
            slot_xs.push(tmp_x);
            tmp_x += slot;
        }
        let hov_idx = hover.and_then(|(hx, hy)| {
            if hy < 4.0 || hy > h {
                return None;
            }
            slot_xs
                .iter()
                .position(|&sx| hx >= sx - 2.0 && hx <= sx + slot - 2.0)
        });

        for (idx, item) in slots.into_iter().enumerate() {
            if idx == pinned_count {
                gfx::fill_rect(
                    pixmap,
                    cx + 1.0,
                    box_y + 8.0,
                    1.0,
                    box_h - 16.0,
                    txt.with_alpha(0.20),
                );
                cx += 8.0;
            }

            let cur_sz = if cfg.settings.dock.magnification {
                if let Some(hi) = hov_idx {
                    let dist = (idx as isize - hi as isize).abs();
                    match dist {
                        0 => zoom_sz,
                        1 => base_sz + (zoom_sz - base_sz) * 0.50,
                        2 => base_sz + (zoom_sz - base_sz) * 0.18,
                        _ => base_sz,
                    }
                } else {
                    base_sz
                }
            } else {
                base_sz
            };

            let hov = hov_idx == Some(idx);
            if hov {
                gfx::fill_rounded_rect(
                    pixmap,
                    cx - 2.0,
                    box_y + 3.0,
                    slot,
                    box_h - 6.0,
                    4.0,
                    acc.with_alpha(0.18),
                );
                gfx::stroke_rounded_rect(
                    pixmap,
                    cx - 2.0,
                    box_y + 3.0,
                    slot,
                    box_h - 6.0,
                    4.0,
                    aq.with_alpha(0.60),
                    1.0,
                );
            }

            let ix = cx + (slot - 4.0 - cur_sz) * 0.5;
            // Anchor magnified icon upward toward bottom baseline
            let iy = iy_base - (cur_sz - base_sz) * 0.92;
            if let Some(px) = item.pixmap {
                draw_scaled_icon(pixmap, px, ix, iy, cur_sz);
            } else {
                let ch = item.name.chars().next().unwrap_or('A').to_string();
                gfx::fill_rounded_rect(pixmap, ix, iy, cur_sz, cur_sz, 6.0, acc.with_alpha(0.24));
                text.draw_text(
                    pixmap,
                    &ch,
                    ix + cur_sz * 0.5,
                    iy + (cur_sz - 14.0) * 0.45,
                    14.0,
                    true,
                    txt,
                    TextAlign::Center,
                    None,
                );
            }

            if item.is_focused {
                gfx::fill_rounded_rect(
                    pixmap,
                    cx + slot * 0.5 - 11.0,
                    box_y + box_h - 6.0,
                    22.0,
                    2.5,
                    1.0,
                    sec,
                );
            } else if item.is_running {
                gfx::fill_rounded_rect(
                    pixmap,
                    cx + slot * 0.5 - 5.0,
                    box_y + box_h - 6.0,
                    10.0,
                    2.5,
                    1.0,
                    aq.with_alpha(0.75),
                );
            }

            self.hits.push(DockHit {
                x: cx - 2.0,
                y: 4.0,
                w: slot,
                h: h - 4.0,
                action: item.action,
            });
            cx += slot;
        }

        if cfg.settings.dock.show_nav_pill {
            cx += 2.0;
            gfx::fill_rect(pixmap, cx, box_y + 8.0, 1.0, box_h - 16.0, txt.with_alpha(0.18));
            cx += 6.0;
            for (ico, act) in [("◀", "back"), ("■", "home"), ("☰", "overview")] {
                let bw = 30.0;
                let hov = is_hov(hover, cx, box_y + 4.0, bw, box_h - 8.0);
                if hov {
                    gfx::fill_rounded_rect(
                        pixmap,
                        cx,
                        box_y + 4.0,
                        bw,
                        box_h - 8.0,
                        4.0,
                        acc.with_alpha(0.24),
                    );
                }
                text.draw_text(
                    pixmap,
                    ico,
                    cx + bw * 0.5,
                    box_y + (box_h - 16.0) * 0.5,
                    13.0,
                    true,
                    if hov { sec } else { txt },
                    TextAlign::Center,
                    None,
                );
                self.hits.push(DockHit {
                    x: cx,
                    y: box_y + 4.0,
                    w: bw,
                    h: box_h - 8.0,
                    action: DockAction::Nav(act),
                });
                cx += 32.0;
            }
        }
    }

    pub fn handle_click(&mut self, x: f32, y: f32, host_home: &Path) -> bool {
        let _ = &mut self.cycle_idx;
        for hit in &self.hits {
            if x >= hit.x && x <= hit.x + hit.w && y >= hit.y && y <= hit.y + hit.h {
                match &hit.action {
                    DockAction::AppGrid => {
                        let _ = Command::new(host_home.join(".config/ronan-shell/scripts/ronan-ctl"))
                            .args(["toggle", "launcher"])
                            .spawn();
                        return true;
                    }
                    DockAction::FocusWindow(wid) => {
                        telemetry::niri_focus_window(*wid);
                        return true;
                    }
                    DockAction::Launch(exec) => {
                        let cmd_clean: Vec<String> = exec
                            .split_whitespace()
                            .filter(|t| !t.starts_with('%'))
                            .map(str::to_string)
                            .collect();
                        if let Some((prog, args)) = cmd_clean.split_first() {
                            let _ = Command::new(prog).args(args).spawn();
                        }
                        return true;
                    }
                    DockAction::Nav(act) => {
                        match *act {
                            "overview" => {
                                let _ = Command::new("niri")
                                    .args(["msg", "action", "toggle-overview"])
                                    .spawn();
                            }
                            "back" => {
                                let _ = Command::new("niri")
                                    .args(["msg", "action", "focus-window-previous"])
                                    .spawn();
                            }
                            _ => {
                                let _ = Command::new("niri")
                                    .args(["msg", "action", "focus-workspace-down"])
                                    .spawn();
                            }
                        }
                        return true;
                    }
                }
            }
        }
        false
    }
}

fn draw_scaled_icon(dst: &mut Pixmap, icon: &Pixmap, log_x: f32, log_y: f32, target_log_sz: f32) {
    let s = gfx::ui_scale();
    let phys_target = target_log_sz * s;
    let factor = phys_target / (icon.width().max(1) as f32);
    let paint = PixmapPaint {
        quality: tiny_skia::FilterQuality::Bilinear,
        ..PixmapPaint::default()
    };
    let tf = Transform::from_scale(factor, factor).post_translate(log_x * s, log_y * s);
    dst.draw_pixmap(0, 0, icon.as_ref(), &paint, tf, None);
}

fn is_hov(hover: Option<(f32, f32)>, x: f32, y: f32, w: f32, h: f32) -> bool {
    if let Some((hx, hy)) = hover {
        hx >= x && hx <= x + w && hy >= y && hy <= y + h
    } else {
        false
    }
}

fn load_icon_pixmap(path: &Path, size: u32) -> Option<Pixmap> {
    let ext = path
        .extension()
        .and_then(|s| s.to_str())
        .unwrap_or("")
        .to_ascii_lowercase();
    if ext == "svg" {
        let data = std::fs::read(path).ok()?;
        let opt = resvg::usvg::Options::default();
        let tree = resvg::usvg::Tree::from_data(&data, &opt).ok()?;
        let mut px = Pixmap::new(size, size)?;
        let sz = tree.size();
        let sx = (size as f32) / sz.width().max(1.0);
        let sy = (size as f32) / sz.height().max(1.0);
        let s = sx.min(sy);
        let dx = ((size as f32) - sz.width() * s) * 0.5;
        let dy = ((size as f32) - sz.height() * s) * 0.5;
        let tf = Transform::from_scale(s, s).post_translate(dx, dy);
        resvg::render(&tree, tf, &mut px.as_mut());
        return Some(px);
    }

    let img = image::open(path).ok()?.to_rgba8();
    let (w, h) = img.dimensions();
    let src = Image::from_vec_u8(w, h, img.into_raw(), PixelType::U8x4).ok()?;
    let mut dst = Image::new(size, size, PixelType::U8x4);
    let mut resizer = Resizer::new();
    let opts = ResizeOptions::new().resize_alg(ResizeAlg::Convolution(FilterType::Lanczos3));
    resizer.resize(&src, &mut dst, Some(&opts)).ok()?;

    let mut px = Pixmap::new(size, size)?;
    let out = px.data_mut();
    for (s, d) in dst.buffer().chunks_exact(4).zip(out.chunks_exact_mut(4)) {
        let a = s[3] as f32 / 255.0;
        d[0] = (s[0] as f32 * a).round() as u8;
        d[1] = (s[1] as f32 * a).round() as u8;
        d[2] = (s[2] as f32 * a).round() as u8;
        d[3] = s[3];
    }
    Some(px)
}
