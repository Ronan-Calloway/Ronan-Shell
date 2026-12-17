use serde::{Deserialize, Serialize};
use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;
use std::time::{SystemTime, UNIX_EPOCH};

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct LyricsData {
    #[serde(default)]
    pub version: u32,
    #[serde(default)]
    pub fetched_at: f64,
    #[serde(default)]
    pub synced: Vec<(f32, String)>,
    #[serde(default)]
    pub plain: Vec<String>,
    #[serde(default)]
    pub estimated: bool,
    #[serde(default)]
    pub source: String,
}

/// Minimal RFC 3174 SHA-1 producing lowercase 40-char hex matching Python hashlib.sha1.
pub fn sha1_hex(input: &[u8]) -> String {
    let mut h0: u32 = 0x67452301;
    let mut h1: u32 = 0xEFCDAB89;
    let mut h2: u32 = 0x98BADCFE;
    let mut h3: u32 = 0x10325476;
    let mut h4: u32 = 0xC3D2E1F0;

    let bit_len = (input.len() as u64) * 8;
    let mut msg = input.to_vec();
    msg.push(0x80);
    while (msg.len() % 64) != 56 {
        msg.push(0);
    }
    msg.extend_from_slice(&bit_len.to_be_bytes());

    for chunk in msg.chunks_exact(64) {
        let mut w = [0u32; 80];
        for i in 0..16 {
            w[i] = u32::from_be_bytes([
                chunk[i * 4],
                chunk[i * 4 + 1],
                chunk[i * 4 + 2],
                chunk[i * 4 + 3],
            ]);
        }
        for i in 16..80 {
            w[i] = (w[i - 3] ^ w[i - 8] ^ w[i - 14] ^ w[i - 16]).rotate_left(1);
        }
        let (mut a, mut b, mut c, mut d, mut e) = (h0, h1, h2, h3, h4);
        for i in 0..80 {
            let (f, k) = match i {
                0..=19 => ((b & c) | ((!b) & d), 0x5A827999u32),
                20..=39 => (b ^ c ^ d, 0x6ED9EBA1u32),
                40..=59 => ((b & c) | (b & d) | (c & d), 0x8F1BBCDCu32),
                _ => (b ^ c ^ d, 0xCA62C1D6u32),
            };
            let temp = a
                .rotate_left(5)
                .wrapping_add(f)
                .wrapping_add(e)
                .wrapping_add(k)
                .wrapping_add(w[i]);
            e = d;
            d = c;
            c = b.rotate_left(30);
            b = a;
            a = temp;
        }
        h0 = h0.wrapping_add(a);
        h1 = h1.wrapping_add(b);
        h2 = h2.wrapping_add(c);
        h3 = h3.wrapping_add(d);
        h4 = h4.wrapping_add(e);
    }
    format!("{:08x}{:08x}{:08x}{:08x}{:08x}", h0, h1, h2, h3, h4)
}

fn now_epoch_secs() -> f64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_secs_f64())
        .unwrap_or(0.0)
}

fn url_encode(s: &str) -> String {
    let mut out = String::with_capacity(s.len() * 2);
    for b in s.as_bytes() {
        match b {
            b'A'..=b'Z' | b'a'..=b'z' | b'0'..=b'9' | b'-' | b'_' | b'.' | b'~' => {
                out.push(*b as char);
            }
            b' ' => out.push('+'),
            _ => out.push_str(&format!("%{:02X}", b)),
        }
    }
    out
}

fn clean_title(raw: &str) -> String {
    let mut s = raw.trim().to_string();
    for sep in [" (Official", " [Official", " (Lyrics", " [Lyrics", " - Topic"] {
        if let Some(idx) = s.find(sep) {
            s.truncate(idx);
        }
    }
    s.trim().to_string()
}

fn clean_artist(raw: &str) -> String {
    let s = raw.trim();
    if let Some(idx) = s.find(" - Topic") {
        s[..idx].trim().to_string()
    } else {
        s.to_string()
    }
}

pub fn parse_lrc(lrc_text: &str) -> Vec<(f32, String)> {
    let mut out: Vec<(f32, String)> = Vec::new();
    for raw_line in lrc_text.lines() {
        let mut rest = raw_line.trim();
        let mut stamps = Vec::new();
        while rest.starts_with('[') {
            let Some(end) = rest.find(']') else {
                break;
            };
            let tag = &rest[1..end];
            if let Some((mm_s, ss_s)) = tag.split_once(':') {
                if let (Ok(mm), Ok(ss)) = (mm_s.trim().parse::<f32>(), ss_s.trim().parse::<f32>()) {
                    stamps.push(mm * 60.0 + ss);
                }
            }
            rest = rest[end + 1..].trim_start();
        }
        let text = rest.trim().to_string();
        if !stamps.is_empty() && !text.is_empty() {
            for t in stamps {
                out.push((t, text.clone()));
            }
        }
    }
    out.sort_by(|a, b| a.0.partial_cmp(&b.0).unwrap_or(std::cmp::Ordering::Equal));
    out
}

pub fn fetch_lyrics(
    host_home: &Path,
    artist: &str,
    title: &str,
    duration_sec: f32,
    force_refresh: bool,
) -> LyricsData {
    if title.trim().is_empty() || title == "Not Playing" {
        return LyricsData::default();
    }
    let dur_bucket = (((duration_sec.max(0.0) / 5.0).round() as i64) * 5).max(0);
    let key_raw = format!(
        "v3|{}|{}|{}",
        artist.trim().to_lowercase(),
        title.trim().to_lowercase(),
        dur_bucket
    );
    let cache_dir = host_home.join(".cache/ronan-shell/lyrics");
    let _ = fs::create_dir_all(&cache_dir);
    let cache_path = cache_dir.join(format!("{}.json", sha1_hex(key_raw.as_bytes())));

    if !force_refresh && cache_path.is_file() {
        if let Ok(raw) = fs::read_to_string(&cache_path) {
            if let Ok(cached) = serde_json::from_str::<LyricsData>(&raw) {
                if cached.version == 3 {
                    let has_data = !cached.synced.is_empty() || !cached.plain.is_empty();
                    let age = now_epoch_secs() - cached.fetched_at;
                    if has_data || age < 600.0 {
                        return cached;
                    }
                }
            }
        }
    }

    let c_artist = clean_artist(artist);
    let c_title = clean_title(title);

    let mut candidates: Vec<serde_json::Value> = Vec::new();
    let get_url = if duration_sec > 5.0 {
        format!(
            "https://lrclib.net/api/get?artist_name={}&track_name={}&duration={}",
            url_encode(&c_artist),
            url_encode(&c_title),
            duration_sec.round() as i64
        )
    } else {
        format!(
            "https://lrclib.net/api/get?artist_name={}&track_name={}",
            url_encode(&c_artist),
            url_encode(&c_title)
        )
    };
    if let Some(val) = curl_json(&get_url) {
        if val.is_object() {
            candidates.push(val);
        }
    }

    let need_search = !candidates.iter().any(|c| {
        c.get("syncedLyrics")
            .and_then(|s| s.as_str())
            .map(|s| parse_lrc(s).len() >= 6)
            .unwrap_or(false)
    });

    if need_search {
        let q = format!("{} {}", c_artist, c_title).trim().to_string();
        let search_url = format!("https://lrclib.net/api/search?q={}", url_encode(&q));
        if let Some(val) = curl_json(&search_url) {
            if let Some(arr) = val.as_array() {
                for item in arr.iter().take(10) {
                    candidates.push(item.clone());
                }
            }
        }
    }

    let mut best_synced: Vec<(f32, String)> = Vec::new();
    let mut best_plain: Vec<String> = Vec::new();
    let mut best_score = -1000.0f32;
    let mut source = String::new();

    for cand in &candidates {
        let cand_dur = cand.get("duration").and_then(|d| d.as_f64()).unwrap_or(0.0) as f32;
        let cand_title = cand
            .get("trackName")
            .and_then(|s| s.as_str())
            .unwrap_or("")
            .to_lowercase();
        let cand_artist = cand
            .get("artistName")
            .and_then(|s| s.as_str())
            .unwrap_or("")
            .to_lowercase();
        let s_lrc = cand
            .get("syncedLyrics")
            .and_then(|s| s.as_str())
            .unwrap_or("");
        let p_lrc = cand
            .get("plainLyrics")
            .and_then(|s| s.as_str())
            .unwrap_or("");

        let parsed_s = parse_lrc(s_lrc);
        let parsed_p: Vec<String> = p_lrc
            .lines()
            .map(|l| l.trim().to_string())
            .filter(|l| !l.is_empty())
            .collect();
        if parsed_s.is_empty() && parsed_p.is_empty() {
            continue;
        }

        let mut sc = 0.0f32;
        if parsed_s.len() >= 4 {
            sc += 120.0;
        } else if !parsed_p.is_empty() {
            sc += 40.0;
        }
        if !c_title.is_empty() && cand_title.contains(&c_title.to_lowercase()) {
            sc += 50.0;
        }
        if !c_artist.is_empty() && cand_artist.contains(&c_artist.to_lowercase()) {
            sc += 40.0;
        }
        if duration_sec > 5.0 && cand_dur > 5.0 {
            let diff = (cand_dur - duration_sec).abs();
            sc -= diff * 2.5;
        }
        if sc > best_score {
            best_score = sc;
            best_synced = parsed_s;
            best_plain = parsed_p;
            source = "LRCLIB".into();
        }
    }

    let mut estimated = false;
    if best_synced.is_empty() && !best_plain.is_empty() && duration_sec > 10.0 {
        let n = best_plain.len() as f32;
        let t_start = duration_sec * 0.06;
        let t_span = duration_sec * 0.88;
        for (idx, line) in best_plain.iter().enumerate() {
            let ts = t_start + ((idx as f32) / n.max(1.0)) * t_span;
            best_synced.push((ts, line.clone()));
        }
        estimated = true;
    }

    let out = LyricsData {
        version: 3,
        fetched_at: now_epoch_secs(),
        synced: best_synced,
        plain: best_plain,
        estimated,
        source,
    };

    if let Ok(json_str) = serde_json::to_string(&out) {
        let tmp = cache_path.with_extension("tmp");
        if fs::write(&tmp, json_str).is_ok() {
            let _ = fs::rename(tmp, cache_path);
        }
    }
    out
}

pub fn current_triplet(data: &LyricsData, pos_sec: f32) -> (String, String, String) {
    if data.synced.is_empty() {
        if let Some(first) = data.plain.first() {
            let next = data.plain.get(1).cloned().unwrap_or_default();
            return (String::new(), first.clone(), next);
        }
        if data.source.is_empty() {
            return (
                String::new(),
                "No lyrics found".into(),
                "Play a track or click 󰑐".into(),
            );
        }
        return (String::new(), "Instrumental / No Lyrics".into(), String::new());
    }

    let mut cur_idx: Option<usize> = None;
    for (i, (ts, _)) in data.synced.iter().enumerate() {
        if *ts <= pos_sec + 0.15 {
            cur_idx = Some(i);
        } else {
            break;
        }
    }
    match cur_idx {
        None => {
            let first = data.synced[0].1.clone();
            ("♪ Intro…".into(), first, data.synced.get(1).map(|x| x.1.clone()).unwrap_or_default())
        }
        Some(idx) => {
            let prev = if idx > 0 {
                data.synced[idx - 1].1.clone()
            } else {
                String::new()
            };
            let cur = data.synced[idx].1.clone();
            let next = data.synced.get(idx + 1).map(|x| x.1.clone()).unwrap_or_default();
            (prev, cur, next)
        }
    }
}

pub fn fetch_album_art(host_home: &Path, art_url: &str) -> Option<PathBuf> {
    let trimmed = art_url.trim();
    if trimmed.is_empty() {
        return None;
    }
    if let Some(local) = trimmed.strip_prefix("file://") {
        let p = PathBuf::from(local);
        return if p.is_file() { Some(p) } else { None };
    }
    if trimmed.starts_with('/') {
        let p = PathBuf::from(trimmed);
        return if p.is_file() { Some(p) } else { None };
    }
    if !trimmed.starts_with("http://") && !trimmed.starts_with("https://") {
        return None;
    }
    let dir = host_home.join(".cache/ronan-shell/widget-art");
    let _ = fs::create_dir_all(&dir);
    let dest = dir.join(format!("{}.img", sha1_hex(trimmed.as_bytes())));
    if dest.is_file() {
        return Some(dest);
    }
    let tmp = dest.with_extension("tmp");
    let status = Command::new("curl")
        .args(["-fsSL", "--max-time", "6", "-o"])
        .arg(&tmp)
        .arg(trimmed)
        .status()
        .ok()?;
    if status.success() && tmp.is_file() {
        let _ = fs::rename(&tmp, &dest);
        return Some(dest);
    }
    let _ = fs::remove_file(tmp);
    None
}

fn curl_json(url: &str) -> Option<serde_json::Value> {
    let out = Command::new("curl")
        .args(["-fsSL", "--max-time", "5", "-A", "ronan-shell/2.0", url])
        .output()
        .ok()?;
    if !out.status.success() {
        return None;
    }
    serde_json::from_slice(&out.stdout).ok()
}
