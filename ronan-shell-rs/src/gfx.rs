use cosmic_text::{
    Attrs, Buffer, Family, FontSystem, Metrics, Shaping, SwashCache, Weight,
};
use std::path::Path;
use std::sync::atomic::{AtomicU32, Ordering};
use tiny_skia::{
    Color, FillRule, GradientStop, LinearGradient, Paint, PathBuilder, Pixmap, PixmapPaint,
    Point, RadialGradient, SpreadMode, Stroke, Transform,
};

static UI_SCALE_BITS: AtomicU32 = AtomicU32::new(0x3f80_0000);

pub fn set_ui_scale(scale: f32) {
    UI_SCALE_BITS.store(scale.clamp(1.0, 4.0).to_bits(), Ordering::Relaxed);
}

pub fn ui_scale() -> f32 {
    f32::from_bits(UI_SCALE_BITS.load(Ordering::Relaxed))
}

fn stf() -> Transform {
    let s = ui_scale();
    Transform::from_scale(s, s)
}

#[derive(Debug, Clone, Copy)]
pub struct Rgba {
    pub r: u8,
    pub g: u8,
    pub b: u8,
    pub a: f32,
}

impl Rgba {
    pub fn from_hex(hex: &str, a: f32) -> Self {
        let s = hex.trim().trim_start_matches('#');
        if s.len() >= 6 {
            let r = u8::from_str_radix(&s[0..2], 16).unwrap_or(255);
            let g = u8::from_str_radix(&s[2..4], 16).unwrap_or(255);
            let b = u8::from_str_radix(&s[4..6], 16).unwrap_or(255);
            return Self { r, g, b, a };
        }
        Self {
            r: 255,
            g: 255,
            b: 255,
            a,
        }
    }

    pub fn with_alpha(self, a: f32) -> Self {
        Self { a, ..self }
    }

    pub fn to_skia(self) -> Color {
        Color::from_rgba8(self.r, self.g, self.b, (self.a.clamp(0.0, 1.0) * 255.0) as u8)
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum TextAlign {
    Left,
    Center,
    Right,
}

pub struct TextEngine {
    font_system: FontSystem,
    swash_cache: SwashCache,
    family_name: String,
}

impl TextEngine {
    pub fn new() -> Self {
        let mut db = cosmic_text::fontdb::Database::new();
        let candidates = [
            "/usr/share/fonts/TTF/JetBrainsMonoNerdFont-Regular.ttf",
            "/usr/share/fonts/TTF/JetBrainsMonoNerdFont-Medium.ttf",
            "/usr/share/fonts/TTF/JetBrainsMonoNerdFont-SemiBold.ttf",
            "/usr/share/fonts/TTF/JetBrainsMonoNerdFont-Bold.ttf",
            "/usr/share/fonts/TTF/JetBrainsMonoNerdFont-ExtraBold.ttf",
            "/run/host/usr/share/fonts/TTF/JetBrainsMonoNerdFont-Regular.ttf",
            "/run/host/usr/share/fonts/TTF/JetBrainsMonoNerdFont-Medium.ttf",
            "/run/host/usr/share/fonts/TTF/JetBrainsMonoNerdFont-SemiBold.ttf",
            "/run/host/usr/share/fonts/TTF/JetBrainsMonoNerdFont-Bold.ttf",
            "/run/host/usr/share/fonts/TTF/JetBrainsMonoNerdFont-ExtraBold.ttf",
            "/usr/share/fonts/truetype/JetBrainsMono-Regular.ttf",
            "/usr/share/fonts/truetype/JetBrainsMono-Bold.ttf",
            "/usr/share/fonts/truetype/JetBrainsMono-ExtraBold.ttf",
            "/usr/share/fonts/TTF/DejaVuSans.ttf",
            "/run/host/usr/share/fonts/TTF/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/DejaVuSans.ttf",
        ];
        for path in candidates {
            let p = Path::new(path);
            if p.is_file() {
                let _ = db.load_font_file(p);
            }
        }
        if db.is_empty() {
            db.load_system_fonts();
        }
        let family_name = if db
            .faces()
            .any(|f| f.families.iter().any(|(n, _)| n == "JetBrainsMono Nerd Font"))
        {
            "JetBrainsMono Nerd Font".to_string()
        } else {
            "JetBrains Mono".to_string()
        };

        let locale = "en-US".to_string();
        let font_system = FontSystem::new_with_locale_and_db(locale, db);
        let swash_cache = SwashCache::new();
        Self {
            font_system,
            swash_cache,
            family_name,
        }
    }

    pub fn measure_width(&mut self, text: &str, size_px: f32, bold: bool) -> f32 {
        if text.is_empty() {
            return 0.0;
        }
        let s = ui_scale();
        let px_size = size_px * s;
        let line_h = (px_size * 1.32).ceil();
        let mut buf = Buffer::new(&mut self.font_system, Metrics::new(px_size, line_h));
        buf.set_size(&mut self.font_system, Some(2400.0 * s), Some(line_h * 2.0));
        let attrs = Attrs::new()
            .family(Family::Name(&self.family_name))
            .weight(if bold { Weight::BOLD } else { Weight::NORMAL });
        buf.set_text(&mut self.font_system, text, attrs, Shaping::Advanced);
        buf.shape_until_scroll(&mut self.font_system, false);
        buf.layout_runs()
            .next()
            .map(|r| r.line_w / s)
            .unwrap_or(0.0)
    }

    /// Draw text with top-left logical y coordinate (or centered/right aligned on x), returning logical width.
    pub fn draw_text(
        &mut self,
        pixmap: &mut Pixmap,
        text: &str,
        x: f32,
        y: f32,
        size_px: f32,
        bold: bool,
        color: Rgba,
        align: TextAlign,
        max_w: Option<f32>,
    ) -> f32 {
        if text.is_empty() || color.a <= 0.001 {
            return 0.0;
        }
        let display_text = if let Some(mw) = max_w {
            self.truncate_to_width(text, size_px, bold, mw)
        } else {
            text.to_string()
        };

        let s = ui_scale();
        let px_size = size_px * s;
        let line_h = (px_size * 1.32).ceil();
        let mut buf = Buffer::new(&mut self.font_system, Metrics::new(px_size, line_h));
        buf.set_size(&mut self.font_system, Some(2400.0 * s), Some(line_h * 2.0));
        let attrs = Attrs::new()
            .family(Family::Name(&self.family_name))
            .weight(if bold { Weight::BOLD } else { Weight::NORMAL });
        buf.set_text(&mut self.font_system, &display_text, attrs, Shaping::Advanced);
        buf.shape_until_scroll(&mut self.font_system, false);

        let phys_w = buf
            .layout_runs()
            .next()
            .map(|r| r.line_w)
            .unwrap_or(0.0);

        let origin_x = match align {
            TextAlign::Left => x * s,
            TextAlign::Center => x * s - phys_w * 0.5,
            TextAlign::Right => x * s - phys_w,
        };
        let origin_y = y * s;

        let pw = pixmap.width() as i32;
        let ph = pixmap.height() as i32;
        let data = pixmap.data_mut();
        let base_a = color.a.clamp(0.0, 1.0);
        let cr_u = color.r as f32;
        let cg_u = color.g as f32;
        let cb_u = color.b as f32;

        buf.draw(
            &mut self.font_system,
            &mut self.swash_cache,
            cosmic_text::Color::rgba(color.r, color.g, color.b, (base_a * 255.0) as u8),
            |gx, gy, w, h, c| {
                let px = origin_x.round() as i32 + gx;
                let py = origin_y.round() as i32 + gy;
                if w != 1 || h != 1 || px < 0 || py < 0 || px >= pw || py >= ph {
                    return;
                }
                let ca = (c.a() as f32) / 255.0;
                if ca <= 0.002 {
                    return;
                }
                let idx = ((py as usize) * (pw as usize) + (px as usize)) * 4;
                let src_r = (cr_u * ca).round();
                let src_g = (cg_u * ca).round();
                let src_b = (cb_u * ca).round();
                let inv = 1.0 - ca;
                data[idx] = (src_r + data[idx] as f32 * inv).min(255.0) as u8;
                data[idx + 1] = (src_g + data[idx + 1] as f32 * inv).min(255.0) as u8;
                data[idx + 2] = (src_b + data[idx + 2] as f32 * inv).min(255.0) as u8;
                data[idx + 3] = (ca * 255.0 + data[idx + 3] as f32 * inv).min(255.0) as u8;
            },
        );

        phys_w / s
    }

    fn truncate_to_width(&mut self, text: &str, size_px: f32, bold: bool, max_w: f32) -> String {
        if self.measure_width(text, size_px, bold) <= max_w {
            return text.to_string();
        }
        let mut chars: Vec<char> = text.chars().collect();
        while !chars.is_empty() {
            chars.pop();
            let mut candidate: String = chars.iter().collect();
            candidate.push('…');
            if self.measure_width(&candidate, size_px, bold) <= max_w {
                return candidate;
            }
        }
        "…".to_string()
    }
}

/// Convert tiny-skia premultiplied RGBA ([R, G, B, A]) to Wayland wl_shm::Format::Argb8888 ([B, G, R, A]).
pub fn copy_pixmap_to_wl_argb8888(pixmap: &Pixmap, dst: &mut [u8]) {
    let src = pixmap.data();
    let len = src.len().min(dst.len());
    for (s, d) in src[..len].chunks_exact(4).zip(dst[..len].chunks_exact_mut(4)) {
        d[0] = s[2];
        d[1] = s[1];
        d[2] = s[0];
        d[3] = s[3];
    }
}

pub fn chamfer_path(
    x: f32,
    y: f32,
    w: f32,
    h: f32,
    tl: f32,
    tr: f32,
    br: f32,
    bl: f32,
) -> Option<tiny_skia::Path> {
    let mut pb = PathBuilder::new();
    pb.move_to(x + tl, y);
    pb.line_to(x + w - tr, y);
    if tr > 0.0 {
        pb.line_to(x + w, y + tr);
    }
    pb.line_to(x + w, y + h - br);
    if br > 0.0 {
        pb.line_to(x + w - br, y + h);
    }
    pb.line_to(x + bl, y + h);
    if bl > 0.0 {
        pb.line_to(x, y + h - bl);
    }
    pb.line_to(x, y + tl);
    pb.close();
    pb.finish()
}

pub fn rounded_rect_path(x: f32, y: f32, w: f32, h: f32, r: f32) -> Option<tiny_skia::Path> {
    let r = r.min(w * 0.5).min(h * 0.5);
    if r <= 0.1 {
        let rect = tiny_skia::Rect::from_xywh(x, y, w, h)?;
        let mut pb = PathBuilder::new();
        pb.push_rect(rect);
        return pb.finish();
    }
    let k = r * 0.55228475;
    let mut pb = PathBuilder::new();
    pb.move_to(x + r, y);
    pb.line_to(x + w - r, y);
    pb.cubic_to(x + w - r + k, y, x + w, y + r - k, x + w, y + r);
    pb.line_to(x + w, y + h - r);
    pb.cubic_to(x + w, y + h - r + k, x + w - r + k, y + h, x + w - r, y + h);
    pb.line_to(x + r, y + h);
    pb.cubic_to(x + r - k, y + h, x, y + h - r + k, x, y + h - r);
    pb.line_to(x, y + r);
    pb.cubic_to(x, y + r - k, x + r - k, y, x + r, y);
    pb.close();
    pb.finish()
}

pub fn fill_rect(pixmap: &mut Pixmap, x: f32, y: f32, w: f32, h: f32, color: Rgba) {
    let Some(rect) = tiny_skia::Rect::from_xywh(x, y, w.max(0.1), h.max(0.1)) else {
        return;
    };
    let mut paint = Paint::default();
    paint.set_color(color.to_skia());
    paint.anti_alias = true;
    pixmap.fill_rect(rect, &paint, stf(), None);
}

pub fn fill_rounded_rect(pixmap: &mut Pixmap, x: f32, y: f32, w: f32, h: f32, r: f32, color: Rgba) {
    let Some(path) = rounded_rect_path(x, y, w, h, r) else {
        return;
    };
    let mut paint = Paint::default();
    paint.set_color(color.to_skia());
    paint.anti_alias = true;
    pixmap.fill_path(&path, &paint, FillRule::Winding, stf(), None);
}

pub fn stroke_rounded_rect(
    pixmap: &mut Pixmap,
    x: f32,
    y: f32,
    w: f32,
    h: f32,
    r: f32,
    color: Rgba,
    width: f32,
) {
    let Some(path) = rounded_rect_path(x, y, w, h, r) else {
        return;
    };
    let mut paint = Paint::default();
    paint.set_color(color.to_skia());
    paint.anti_alias = true;
    let stroke = Stroke {
        width,
        ..Stroke::default()
    };
    pixmap.stroke_path(&path, &paint, &stroke, stf(), None);
}

pub fn fill_stroke_chamfer(
    pixmap: &mut Pixmap,
    x: f32,
    y: f32,
    w: f32,
    h: f32,
    corners: (f32, f32, f32, f32),
    fill: Option<Rgba>,
    stroke: Option<(Rgba, f32)>,
) {
    let Some(path) = chamfer_path(x, y, w, h, corners.0, corners.1, corners.2, corners.3) else {
        return;
    };
    if let Some(fc) = fill {
        let mut paint = Paint::default();
        paint.set_color(fc.to_skia());
        paint.anti_alias = true;
        pixmap.fill_path(&path, &paint, FillRule::Winding, stf(), None);
    }
    if let Some((sc, sw)) = stroke {
        let mut paint = Paint::default();
        paint.set_color(sc.to_skia());
        paint.anti_alias = true;
        let st = Stroke {
            width: sw,
            ..Stroke::default()
        };
        pixmap.stroke_path(&path, &paint, &st, stf(), None);
    }
}

pub fn draw_line(pixmap: &mut Pixmap, x0: f32, y0: f32, x1: f32, y1: f32, width: f32, color: Rgba) {
    let mut pb = PathBuilder::new();
    pb.move_to(x0, y0);
    pb.line_to(x1, y1);
    let Some(path) = pb.finish() else { return };
    let mut paint = Paint::default();
    paint.set_color(color.to_skia());
    paint.anti_alias = true;
    let stroke = Stroke {
        width,
        line_cap: tiny_skia::LineCap::Round,
        ..Stroke::default()
    };
    pixmap.stroke_path(&path, &paint, &stroke, stf(), None);
}

pub fn draw_polyline(pixmap: &mut Pixmap, pts: &[(f32, f32)], width: f32, color: Rgba) {
    if pts.len() < 2 {
        return;
    }
    let mut pb = PathBuilder::new();
    pb.move_to(pts[0].0, pts[0].1);
    for &(px, py) in &pts[1..] {
        pb.line_to(px, py);
    }
    let Some(path) = pb.finish() else { return };
    let mut paint = Paint::default();
    paint.set_color(color.to_skia());
    paint.anti_alias = true;
    let stroke = Stroke {
        width,
        line_cap: tiny_skia::LineCap::Round,
        line_join: tiny_skia::LineJoin::Miter,
        ..Stroke::default()
    };
    pixmap.stroke_path(&path, &paint, &stroke, stf(), None);
}

pub fn fill_circle(pixmap: &mut Pixmap, cx: f32, cy: f32, r: f32, color: Rgba) {
    let Some(path) = PathBuilder::from_circle(cx, cy, r) else {
        return;
    };
    let mut paint = Paint::default();
    paint.set_color(color.to_skia());
    paint.anti_alias = true;
    pixmap.fill_path(&path, &paint, FillRule::Winding, stf(), None);
}

pub fn stroke_circle(pixmap: &mut Pixmap, cx: f32, cy: f32, r: f32, width: f32, color: Rgba) {
    let Some(path) = PathBuilder::from_circle(cx, cy, r) else {
        return;
    };
    let mut paint = Paint::default();
    paint.set_color(color.to_skia());
    paint.anti_alias = true;
    let stroke = Stroke {
        width,
        ..Stroke::default()
    };
    pixmap.stroke_path(&path, &paint, &stroke, stf(), None);
}

pub fn draw_radial_vignette(pixmap: &mut Pixmap, cx: f32, cy: f32, r: f32, deep: Rgba, max_alpha: f32) {
    let Some(path) = PathBuilder::from_circle(cx, cy, r) else {
        return;
    };
    let stops = vec![
        GradientStop::new(0.0, deep.with_alpha(max_alpha).to_skia()),
        GradientStop::new(0.75, deep.with_alpha(max_alpha * 0.55).to_skia()),
        GradientStop::new(1.0, deep.with_alpha(0.0).to_skia()),
    ];
    let Some(shader) = RadialGradient::new(
        Point::from_xy(cx, cy),
        Point::from_xy(cx, cy),
        r,
        stops,
        SpreadMode::Pad,
        Transform::identity(),
    ) else {
        return;
    };
    let paint = Paint {
        shader,
        anti_alias: true,
        ..Paint::default()
    };
    pixmap.fill_path(&path, &paint, FillRule::Winding, stf(), None);
}

pub fn draw_arc(
    pixmap: &mut Pixmap,
    cx: f32,
    cy: f32,
    radius: f32,
    start_rad: f32,
    end_rad: f32,
    width: f32,
    color: Rgba,
) {
    let span = end_rad - start_rad;
    if span.abs() < 0.001 {
        return;
    }
    let steps = ((span.abs() / std::f32::consts::TAU) * 72.0).ceil().max(6.0) as usize;
    let mut pb = PathBuilder::new();
    for i in 0..=steps {
        let a = start_rad + span * (i as f32 / steps as f32);
        let px = cx + radius * a.cos();
        let py = cy + radius * a.sin();
        if i == 0 {
            pb.move_to(px, py);
        } else {
            pb.line_to(px, py);
        }
    }
    let Some(path) = pb.finish() else { return };
    let mut paint = Paint::default();
    paint.set_color(color.to_skia());
    paint.anti_alias = true;
    let stroke = Stroke {
        width,
        line_cap: tiny_skia::LineCap::Butt,
        ..Stroke::default()
    };
    pixmap.stroke_path(&path, &paint, &stroke, stf(), None);
}

pub fn draw_glow_arc(
    pixmap: &mut Pixmap,
    cx: f32,
    cy: f32,
    radius: f32,
    start_rad: f32,
    end_rad: f32,
    width: f32,
    color: Rgba,
) {
    draw_arc(
        pixmap,
        cx,
        cy,
        radius,
        start_rad,
        end_rad,
        width + 5.5,
        color.with_alpha(color.a * 0.14),
    );
    draw_arc(
        pixmap,
        cx,
        cy,
        radius,
        start_rad,
        end_rad,
        width + 2.4,
        color.with_alpha(color.a * 0.28),
    );
    draw_arc(pixmap, cx, cy, radius, start_rad, end_rad, width, color);
}

pub fn draw_seg_bar(
    pixmap: &mut Pixmap,
    x: f32,
    y: f32,
    w: f32,
    h: f32,
    frac: f32,
    color: Rgba,
    segs: usize,
) {
    let gap = 2.5;
    let cw = (w - (segs.saturating_sub(1) as f32) * gap) / (segs.max(1) as f32);
    let lit = ((frac.clamp(0.0, 1.0) * segs as f32).round() as usize).min(segs);
    for i in 0..segs {
        let cx = x + (i as f32) * (cw + gap);
        let c = if i < lit {
            color.with_alpha(0.92)
        } else {
            color.with_alpha(0.16)
        };
        fill_rect(pixmap, cx, y, cw, h, c);
    }
}

pub fn draw_gradient_bar(
    pixmap: &mut Pixmap,
    x: f32,
    y: f32,
    w: f32,
    h: f32,
    frac: f32,
    aqua: Rgba,
    accent: Rgba,
    sec: Rgba,
) {
    fill_rounded_rect(pixmap, x, y, w, h, 2.0, aqua.with_alpha(0.14));
    let fw = (w * frac.clamp(0.0, 1.0)).max(2.0);
    let Some(path) = rounded_rect_path(x, y, fw, h, 2.0) else {
        return;
    };
    let stops = vec![
        GradientStop::new(0.0, aqua.with_alpha(0.95).to_skia()),
        GradientStop::new(0.55, accent.with_alpha(0.95).to_skia()),
        GradientStop::new(1.0, sec.with_alpha(0.95).to_skia()),
    ];
    let Some(shader) = LinearGradient::new(
        Point::from_xy(x, y),
        Point::from_xy(x + w, y),
        stops,
        SpreadMode::Pad,
        Transform::identity(),
    ) else {
        return;
    };
    let paint = Paint {
        shader,
        anti_alias: true,
        ..Paint::default()
    };
    pixmap.fill_path(&path, &paint, FillRule::Winding, stf(), None);
}

pub fn draw_cyber_blueprint_frame(
    pixmap: &mut Pixmap,
    x: f32,
    y: f32,
    w: f32,
    h: f32,
    corners: (f32, f32, f32, f32),
    fill: Rgba,
    aqua: Rgba,
    sec: Rgba,
) {
    let (tl, tr, br, bl) = corners;
    fill_stroke_chamfer(
        pixmap,
        x,
        y,
        w,
        h,
        corners,
        Some(fill),
        Some((aqua.with_alpha(0.16), 3.6)),
    );
    fill_stroke_chamfer(
        pixmap,
        x,
        y,
        w,
        h,
        corners,
        None,
        Some((aqua.with_alpha(0.80), 1.3)),
    );
    // Top-left slash
    draw_polyline(
        pixmap,
        &[
            (x, y + tl + 8.0),
            (x, y + tl),
            (x + tl, y),
            (x + tl + 14.0, y),
        ],
        2.0,
        sec.with_alpha(0.90),
    );
    // Bottom-right slash
    draw_polyline(
        pixmap,
        &[
            (x + w - br - 14.0, y + h),
            (x + w - br, y + h),
            (x + w, y + h - br),
            (x + w, y + h - br - 8.0),
        ],
        2.0,
        sec.with_alpha(0.90),
    );
    let _ = tr;
    let _ = bl;
}

pub fn draw_pixmap(dst: &mut Pixmap, src: &Pixmap, x: i32, y: i32) {
    let s = ui_scale();
    let paint = PixmapPaint::default();
    dst.draw_pixmap(
        (x as f32 * s).round() as i32,
        (y as f32 * s).round() as i32,
        src.as_ref(),
        &paint,
        Transform::identity(),
        None,
    );
}

pub fn draw_pixmap_unscaled(dst: &mut Pixmap, src: &Pixmap, phys_x: i32, phys_y: i32) {
    let paint = PixmapPaint::default();
    dst.draw_pixmap(phys_x, phys_y, src.as_ref(), &paint, Transform::identity(), None);
}
