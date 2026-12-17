use crate::config::LoadedConfig;
use crate::gfx::{self, Rgba, TextAlign, TextEngine};
use std::ffi::CString;
use std::fs::{self, OpenOptions};
use std::io::Read;
use std::os::unix::fs::OpenOptionsExt;
use std::path::PathBuf;
use std::time::{Duration, Instant};
use tiny_skia::Pixmap;

pub const OSD_W: u32 = 264;
pub const OSD_H: u32 = 50;

#[derive(Debug, Clone)]
pub enum OsdKind {
    Volume { pct: u32, muted: bool },
    Brightness { pct: u32 },
}

pub struct OsdState {
    fifo_file: Option<std::fs::File>,
    pub current: Option<OsdKind>,
    pub shown_at: Option<Instant>,
    pub dirty: bool,
}

impl OsdState {
    pub fn new() -> Self {
        let rt = std::env::var("XDG_RUNTIME_DIR").unwrap_or_else(|_| "/run/user/1000".into());
        let dir = PathBuf::from(rt).join("ronan-shell");
        let _ = fs::create_dir_all(&dir);
        let fifo_path = dir.join("osd.fifo");

        if !fifo_path.exists() {
            if let Ok(c_path) = CString::new(fifo_path.to_string_lossy().as_bytes()) {
                unsafe {
                    libc::mkfifo(c_path.as_ptr(), 0o600);
                }
            }
        }

        let fifo_file = OpenOptions::new()
            .read(true)
            .write(true)
            .custom_flags(libc::O_NONBLOCK)
            .open(&fifo_path)
            .ok();

        Self {
            fifo_file,
            current: None,
            shown_at: None,
            dirty: false,
        }
    }

    pub fn demo(kind: OsdKind) -> Self {
        Self {
            fifo_file: None,
            current: Some(kind),
            shown_at: Some(Instant::now()),
            dirty: false,
        }
    }

    pub fn disabled() -> Self {
        Self {
            fifo_file: None,
            current: None,
            shown_at: None,
            dirty: false,
        }
    }

    pub fn poll(&mut self) -> bool {
        let mut changed = false;
        if let Some(f) = self.fifo_file.as_mut() {
            let mut buf = [0u8; 4096];
            if let Ok(n) = f.read(&mut buf) {
                if n > 0 {
                    let s = String::from_utf8_lossy(&buf[..n]);
                    if let Some(last) = s.lines().map(str::trim).filter(|l| !l.is_empty()).last() {
                        if let Some(parsed) = parse_osd_line(last) {
                            self.current = Some(parsed);
                            self.shown_at = Some(Instant::now());
                            self.dirty = true;
                            changed = true;
                        }
                    }
                }
            }
        }
        if let Some(at) = self.shown_at {
            if at.elapsed() >= Duration::from_millis(1500) {
                self.current = None;
                self.shown_at = None;
                self.dirty = true;
                changed = true;
            }
        }
        changed
    }

    pub fn is_visible(&self) -> bool {
        self.current.is_some()
    }

    pub fn render(&self, pixmap: &mut Pixmap, text: &mut TextEngine, cfg: &LoadedConfig) {
        pixmap.fill(tiny_skia::Color::TRANSPARENT);
        let Some(kind) = &self.current else { return };

        let t = &cfg.theme;
        let deep = Rgba::from_hex(&t.bg_deep, 0.90);
        let aq = Rgba::from_hex(&t.aqua, 1.0);
        let acc = Rgba::from_hex(&t.accent, 1.0);
        let sec = Rgba::from_hex(&t.secondary, 1.0);
        let red = Rgba::from_hex(&t.red, 1.0);
        let txt = Rgba::from_hex(&t.text, 0.96);
        let dim = Rgba::from_hex(&t.muted, 0.90);

        let w = OSD_W as f32;
        let h = OSD_H as f32;

        gfx::fill_rounded_rect(pixmap, 2.0, 2.0, w - 4.0, h - 4.0, 22.0, deep);
        gfx::stroke_rounded_rect(
            pixmap,
            2.5,
            2.5,
            w - 5.0,
            h - 5.0,
            22.0,
            aq.with_alpha(0.45),
            1.2,
        );

        let (ico, pct, lbl, bar_a, bar_b) = match kind {
            OsdKind::Volume { pct, muted } => {
                if *muted {
                    ("󰝟", 0u32, "Muted".to_string(), dim, dim)
                } else {
                    let i = if *pct >= 66 {
                        "󰕾"
                    } else if *pct >= 30 {
                        "󰖀"
                    } else if *pct > 0 {
                        "󰕿"
                    } else {
                        "󰖁"
                    };
                    let end_col = if *pct > 100 { red } else { sec };
                    (i, *pct, format!("{}%", pct), acc, end_col)
                }
            }
            OsdKind::Brightness { pct } => {
                let i = if *pct >= 70 {
                    "󰃠"
                } else if *pct >= 35 {
                    "󰃟"
                } else {
                    "󰃞"
                };
                (i, *pct, format!("{}%", pct), sec, acc)
            }
        };

        text.draw_text(pixmap, ico, 24.0, 15.0, 16.0, true, sec, TextAlign::Center, None);
        let bar_x = 46.0;
        let bar_w = w - 104.0;
        let frac = (pct as f32 / 100.0).clamp(0.0, 1.0);
        gfx::draw_gradient_bar(pixmap, bar_x, 20.0, bar_w, 10.0, frac, aq, bar_a, bar_b);
        text.draw_text(
            pixmap,
            &lbl,
            w - 16.0,
            17.5,
            12.0,
            true,
            txt,
            TextAlign::Right,
            None,
        );
    }
}

fn parse_osd_line(line: &str) -> Option<OsdKind> {
    let parts: Vec<&str> = line.split_whitespace().collect();
    let kind = *parts.first()?;
    let pct = parts.get(1).and_then(|s| s.parse::<f32>().ok()).unwrap_or(0.0).round() as u32;
    match kind {
        "volume" => {
            let muted = parts
                .get(2)
                .map(|s| matches!(*s, "1" | "true" | "MUTED"))
                .unwrap_or(false);
            Some(OsdKind::Volume { pct, muted })
        }
        "brightness" => Some(OsdKind::Brightness { pct }),
        _ => None,
    }
}
