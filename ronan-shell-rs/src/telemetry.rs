use crate::lyrics::{self, LyricsData};
use std::collections::VecDeque;
use std::fs;
use std::io::{Read, Write};
use std::os::unix::net::UnixStream;
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::mpsc::{self, Sender};
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::{Duration, Instant};

#[derive(Debug, Clone)]
pub struct WorkspaceInfo {
    pub idx: u32,
    pub is_focused: bool,
    pub is_active: bool,
}

#[derive(Debug, Clone)]
pub struct NiriWindow {
    pub id: u64,
    pub app_id: String,
    pub title: String,
    pub is_focused: bool,
}

#[derive(Debug, Clone)]
pub struct ProcEntry {
    pub name: String,
    pub cpu_pct: f32,
    pub mem_pct: f32,
}

#[derive(Debug, Clone)]
pub struct ContainerNode {
    pub name: String,
    pub icon: String,
    pub running: bool,
}

#[derive(Debug, Clone)]
pub struct MediaInfo {
    pub player: String,
    pub player_filter: Option<String>,
    pub title: String,
    pub artist: String,
    pub playing: bool,
    pub pos_secs: f32,
    pub pos_updated_at: Instant,
    pub len_secs: f32,
    pub art_url: Option<String>,
    pub art_local_path: Option<PathBuf>,
    pub lyrics: LyricsData,
    pub lyrics_loading: bool,
    pub lyrics_track_key: String,
    pub lyric_offset_secs: f32,
    pub eq_bars: [f32; 24],
    pub eq_peaks: [f32; 24],
    pub eq_phase: f32,
}

impl Default for MediaInfo {
    fn default() -> Self {
        Self {
            player: "Auto".into(),
            player_filter: None,
            title: "Not Playing".into(),
            artist: "Idle".into(),
            playing: false,
            pos_secs: 0.0,
            pos_updated_at: Instant::now(),
            len_secs: 0.0,
            art_url: None,
            art_local_path: None,
            lyrics: LyricsData::default(),
            lyrics_loading: false,
            lyrics_track_key: String::new(),
            lyric_offset_secs: 0.0,
            eq_bars: [0.0; 24],
            eq_peaks: [0.0; 24],
            eq_phase: 0.0,
        }
    }
}

impl MediaInfo {
    pub fn live_position_secs(&self) -> f32 {
        if self.playing {
            let elapsed = self.pos_updated_at.elapsed().as_secs_f32();
            (self.pos_secs + elapsed).min(self.len_secs.max(self.pos_secs + elapsed))
        } else {
            self.pos_secs
        }
    }
}

#[derive(Debug, Clone)]
pub enum MediaCmd {
    SelectFilter(Option<String>),
    PlayerAction(&'static str),
    NudgeLyrics(f32),
    RefreshLyrics,
}

#[derive(Debug, Clone)]
pub struct TelemetryState {
    pub cpu_pct: f32,
    pub ram_pct: f32,
    pub gpu_pct: f32,
    pub bat_pct: f32,
    pub bat_status: String,
    pub temp_c: u32,
    pub uptime_str: String,
    pub kernel_ver: String,
    pub disk_used_gb: f32,
    pub disk_total_gb: f32,
    pub disk_pct: f32,
    pub net_iface: String,
    pub net_ip: String,
    pub rx_bps: f64,
    pub tx_bps: f64,
    pub tcp_listen: u32,
    pub volume_pct: u32,
    pub muted: bool,
    pub gamepad_connected: bool,
    pub cpu_hist: VecDeque<f32>,
    pub ram_hist: VecDeque<f32>,
    pub procs: Vec<ProcEntry>,
    pub containers: Vec<ContainerNode>,
    pub workspaces: Vec<WorkspaceInfo>,
    pub windows: Vec<NiriWindow>,
    pub focused_app_ids: Vec<String>,
    pub open_app_ids: Vec<String>,
    pub media: MediaInfo,
    pub pulse: bool,
}

impl Default for TelemetryState {
    fn default() -> Self {
        let mut cpu_hist = VecDeque::with_capacity(36);
        let mut ram_hist = VecDeque::with_capacity(36);
        for _ in 0..36 {
            cpu_hist.push_back(0.0);
            ram_hist.push_back(0.0);
        }
        Self {
            cpu_pct: 0.0,
            ram_pct: 0.0,
            gpu_pct: 0.0,
            bat_pct: 100.0,
            bat_status: "FULL".into(),
            temp_c: 45,
            uptime_str: "up 0m".into(),
            kernel_ver: read_kernel_ver(),
            disk_used_gb: 0.0,
            disk_total_gb: 1.0,
            disk_pct: 0.0,
            net_iface: "Network".into(),
            net_ip: "127.0.0.1".into(),
            rx_bps: 0.0,
            tx_bps: 0.0,
            tcp_listen: 0,
            volume_pct: 100,
            muted: false,
            gamepad_connected: detect_gamepad_connected(),
            cpu_hist,
            ram_hist,
            procs: Vec::new(),
            containers: vec![
                ContainerNode {
                    name: "ubuntu".into(),
                    icon: "".into(),
                    running: false,
                },
                ContainerNode {
                    name: "blueteam".into(),
                    icon: "".into(),
                    running: false,
                },
                ContainerNode {
                    name: "opensuse".into(),
                    icon: "".into(),
                    running: true,
                },
            ],
            workspaces: vec![
                WorkspaceInfo {
                    idx: 1,
                    is_focused: true,
                    is_active: true,
                },
                WorkspaceInfo {
                    idx: 2,
                    is_focused: false,
                    is_active: false,
                },
                WorkspaceInfo {
                    idx: 3,
                    is_focused: false,
                    is_active: false,
                },
            ],
            windows: Vec::new(),
            focused_app_ids: Vec::new(),
            open_app_ids: Vec::new(),
            media: MediaInfo::default(),
            pulse: true,
        }
    }
}

pub fn spawn_worker(
    shared: Arc<Mutex<TelemetryState>>,
    host_home: PathBuf,
    headless_once: bool,
) -> Sender<MediaCmd> {
    let (cmd_tx, cmd_rx) = mpsc::channel::<MediaCmd>();
    let (lyr_tx, lyr_rx) = mpsc::channel::<(String, String, f32, bool)>();
    let (art_tx, art_rx) = mpsc::channel::<String>();

    let mut prev_cpu_total: u64 = 0;
    let mut prev_cpu_idle: u64 = 0;
    let mut prev_rx: u64 = 0;
    let mut prev_tx: u64 = 0;
    let mut tick: u64 = 0;
    let mut player_filter: Option<String> = None;

    let sample_step = {
        let shared = shared.clone();
        let lyr_tx = lyr_tx.clone();
        let art_tx = art_tx.clone();
        move |tick: u64, filter: Option<&str>| {
            let cpu_pct = read_cpu_pct(&mut prev_cpu_total, &mut prev_cpu_idle);
            let ram_pct = read_ram_pct();
            let gpu_pct = read_gpu_pct();
            let temp_c = read_cpu_temp();
            let (bat_pct, bat_status) = read_battery();
            let uptime_str = read_uptime();
            let (rx_bps, tx_bps, net_iface, net_ip) = read_net(&mut prev_rx, &mut prev_tx, tick == 0);
            let (disk_used_gb, disk_total_gb, disk_pct) = read_root_disk();

            let (workspaces, windows, focused_app_ids, open_app_ids) = read_niri_state();
            let (procs, tcp_listen, containers, vol_muted, raw_media, gamepad) = if tick % 2 == 0 {
                let procs = read_top_procs();
                let tcp_listen = read_tcp_listen();
                let containers = read_containers();
                let (vol, muted) = read_volume();
                let raw_media = read_media(filter);
                let gamepad = detect_gamepad_connected();
                (
                    Some(procs),
                    Some(tcp_listen),
                    Some(containers),
                    Some((vol, muted)),
                    Some(raw_media),
                    Some(gamepad),
                )
            } else {
                (None, None, None, None, None, None)
            };

            if let Ok(mut st) = shared.lock() {
                st.cpu_pct = cpu_pct;
                st.ram_pct = ram_pct;
                st.gpu_pct = gpu_pct;
                st.temp_c = temp_c;
                st.bat_pct = bat_pct;
                st.bat_status = bat_status;
                st.uptime_str = uptime_str;
                st.disk_used_gb = disk_used_gb;
                st.disk_total_gb = disk_total_gb;
                st.disk_pct = disk_pct;
                st.net_iface = net_iface;
                if let Some(ip) = net_ip {
                    st.net_ip = ip;
                }
                if tick > 0 {
                    st.rx_bps = rx_bps;
                    st.tx_bps = tx_bps;
                }
                if st.cpu_hist.len() >= 36 {
                    st.cpu_hist.pop_front();
                }
                st.cpu_hist.push_back(cpu_pct);
                if st.ram_hist.len() >= 36 {
                    st.ram_hist.pop_front();
                }
                st.ram_hist.push_back(ram_pct);
                if !workspaces.is_empty() {
                    st.workspaces = workspaces;
                }
                st.windows = windows;
                st.focused_app_ids = focused_app_ids;
                st.open_app_ids = open_app_ids;
                if let Some(p) = procs {
                    st.procs = p;
                }
                if let Some(t) = tcp_listen {
                    st.tcp_listen = t;
                }
                if let Some(c) = containers {
                    st.containers = c;
                }
                if let Some((v, m)) = vol_muted {
                    st.volume_pct = v;
                    st.muted = m;
                }
                if let Some(gp) = gamepad {
                    st.gamepad_connected = gp;
                }
                if let Some(rm) = raw_media {
                    let prev_key = st.media.lyrics_track_key.clone();
                    let new_key = format!(
                        "{}|{}",
                        rm.artist.trim().to_lowercase(),
                        rm.title.trim().to_lowercase()
                    );
                    st.media.player = rm.player;
                    st.media.playing = rm.playing;
                    st.media.title = rm.title.clone();
                    st.media.artist = rm.artist.clone();
                    st.media.pos_secs = rm.pos_secs;
                    st.media.pos_updated_at = Instant::now();
                    st.media.len_secs = rm.len_secs;

                    if st.media.art_url != rm.art_url {
                        st.media.art_url = rm.art_url.clone();
                        st.media.art_local_path = None;
                        if let Some(url) = rm.art_url {
                            let _ = art_tx.send(url);
                        }
                    }

                    if new_key != prev_key {
                        st.media.lyrics_track_key = new_key;
                        st.media.lyric_offset_secs = 0.0;
                        if rm.title != "Not Playing" && !rm.title.is_empty() {
                            st.media.lyrics_loading = true;
                            st.media.lyrics = LyricsData::default();
                            let _ = lyr_tx.send((rm.artist, rm.title, rm.len_secs, false));
                        } else {
                            st.media.lyrics_loading = false;
                            st.media.lyrics = LyricsData::default();
                        }
                    }
                }
                st.pulse = !st.pulse;
            }
        }
    };

    // Spawn lyrics background fetcher
    let shared_lyr = shared.clone();
    let home_lyr = host_home.clone();
    if !headless_once {
        thread::spawn(move || {
            while let Ok((artist, title, dur, force)) = lyr_rx.recv() {
                let data = lyrics::fetch_lyrics(&home_lyr, &artist, &title, dur, force);
                let expected_key = format!(
                    "{}|{}",
                    artist.trim().to_lowercase(),
                    title.trim().to_lowercase()
                );
                if let Ok(mut st) = shared_lyr.lock() {
                    if st.media.lyrics_track_key == expected_key {
                        st.media.lyrics = data;
                        st.media.lyrics_loading = false;
                    }
                }
            }
        });

        // Spawn album art background fetcher
        let shared_art = shared.clone();
        let home_art = host_home.clone();
        thread::spawn(move || {
            while let Ok(url) = art_rx.recv() {
                let local = lyrics::fetch_album_art(&home_art, &url);
                if let Ok(mut st) = shared_art.lock() {
                    if st.media.art_url.as_deref() == Some(url.as_str()) {
                        st.media.art_local_path = local;
                    }
                }
            }
        });

        // Spawn CAVA visualizer controller thread
        let shared_cava = shared.clone();
        thread::spawn(move || run_cava_manager(shared_cava));
    }

    let mut sample_step = sample_step;
    sample_step(0, player_filter.as_deref());
    if headless_once {
        // Synchronously resolve cached/fetched lyrics & art for preview dump
        let (artist, title, len, art_url) = if let Ok(st) = shared.lock() {
            (
                st.media.artist.clone(),
                st.media.title.clone(),
                st.media.len_secs,
                st.media.art_url.clone(),
            )
        } else {
            (String::new(), String::new(), 0.0, None)
        };
        if !title.is_empty() && title != "Not Playing" {
            let lyr = lyrics::fetch_lyrics(&host_home, &artist, &title, len, false);
            let art = art_url
                .as_deref()
                .and_then(|u| lyrics::fetch_album_art(&host_home, u));
            if let Ok(mut st) = shared.lock() {
                st.media.lyrics = lyr;
                st.media.lyrics_loading = false;
                st.media.art_local_path = art;
            }
        }
        thread::sleep(Duration::from_millis(120));
        sample_step(1, player_filter.as_deref());
        return cmd_tx;
    }

    thread::spawn(move || {
        let mut last_sample = Instant::now();
        loop {
            while let Ok(cmd) = cmd_rx.try_recv() {
                match cmd {
                    MediaCmd::SelectFilter(f) => {
                        player_filter = f.clone();
                        if let Ok(mut st) = shared.lock() {
                            st.media.player_filter = f;
                            st.media.lyrics_track_key.clear();
                        }
                        sample_step(0, player_filter.as_deref());
                    }
                    MediaCmd::PlayerAction(act) => {
                        let mut cmd = Command::new("playerctl");
                        if let Some(p) = resolve_player_arg(player_filter.as_deref()) {
                            cmd.args(["-p", &p]);
                        }
                        let _ = cmd.arg(act).status();
                        thread::sleep(Duration::from_millis(120));
                        sample_step(0, player_filter.as_deref());
                    }
                    MediaCmd::NudgeLyrics(delta) => {
                        if let Ok(mut st) = shared.lock() {
                            st.media.lyric_offset_secs =
                                (st.media.lyric_offset_secs + delta).clamp(-30.0, 30.0);
                        }
                    }
                    MediaCmd::RefreshLyrics => {
                        if let Ok(mut st) = shared.lock() {
                            if st.media.title != "Not Playing" && !st.media.title.is_empty() {
                                st.media.lyrics_loading = true;
                                let _ = lyr_tx.send((
                                    st.media.artist.clone(),
                                    st.media.title.clone(),
                                    st.media.len_secs,
                                    true,
                                ));
                            }
                        }
                    }
                }
            }

            if last_sample.elapsed() >= Duration::from_secs(1) {
                last_sample = Instant::now();
                tick = tick.wrapping_add(1);
                sample_step(tick, player_filter.as_deref());
            }
            thread::sleep(Duration::from_millis(100));
        }
    });

    cmd_tx
}

fn run_cava_manager(shared: Arc<Mutex<TelemetryState>>) {
    let conf_path = PathBuf::from("/tmp/ronan-rs-cava.conf");
    let conf_body = "[general]\nbars = 24\nframerate = 30\nsensitivity = 100\n\n[output]\nmethod = raw\nraw_target = /dev/stdout\ndata_format = binary\nbit_format = 8bit\n";
    let mut child: Option<Child> = None;

    loop {
        let playing = shared.lock().map(|s| s.media.playing).unwrap_or(false);
        if playing && child.is_none() {
            if fs::write(&conf_path, conf_body).is_ok() {
                if let Ok(mut proc) = Command::new("cava")
                    .arg("-p")
                    .arg(&conf_path)
                    .stdout(Stdio::piped())
                    .stderr(Stdio::null())
                    .spawn()
                {
                    if let Some(mut stdout) = proc.stdout.take() {
                        let sh = shared.clone();
                        thread::spawn(move || {
                            let mut buf = [0u8; 24];
                            while stdout.read_exact(&mut buf).is_ok() {
                                if let Ok(mut st) = sh.lock() {
                                    for i in 0..24 {
                                        let v = (buf[i] as f32) / 255.0;
                                        let old = st.media.eq_bars[i];
                                        let lv = old * 0.30 + v * 0.70;
                                        let pk = lv.max(st.media.eq_peaks[i] - 0.018);
                                        st.media.eq_bars[i] = lv;
                                        st.media.eq_peaks[i] = pk;
                                    }
                                }
                            }
                        });
                    }
                    child = Some(proc);
                }
            }
        } else if !playing {
            if let Some(mut ch) = child.take() {
                let _ = ch.kill();
                let _ = ch.wait();
            }
            if let Ok(mut st) = shared.lock() {
                for i in 0..24 {
                    st.media.eq_bars[i] *= 0.78;
                    st.media.eq_peaks[i] = (st.media.eq_peaks[i] - 0.025).max(0.0);
                }
            }
        }
        if let Some(ch) = child.as_mut() {
            if matches!(ch.try_wait(), Ok(Some(_))) {
                child = None;
            }
        }
        thread::sleep(Duration::from_millis(80));
    }
}

pub fn niri_focus_workspace(idx: u32) {
    let payload = format!(
        "{{\"Action\":{{\"FocusWorkspace\":{{\"reference\":{{\"Index\":{}}}}}}}}}\n",
        idx
    );
    let _ = niri_send(&payload);
}

pub fn niri_focus_window(id: u64) {
    let payload = format!("{{\"Action\":{{\"FocusWindow\":{{\"id\":{}}}}}}}\n", id);
    let _ = niri_send(&payload);
}

pub fn niri_send(req: &str) -> Option<String> {
    let sock_path = std::env::var("NIRI_SOCKET").ok().or_else(|| {
        let rt = std::env::var("XDG_RUNTIME_DIR").unwrap_or_else(|_| "/run/user/1000".into());
        fs::read_dir(&rt)
            .ok()?
            .flatten()
            .map(|e| e.path())
            .find(|p| {
                p.file_name()
                    .and_then(|s| s.to_str())
                    .map(|n| n.starts_with("niri.") && n.ends_with(".sock"))
                    .unwrap_or(false)
            })
            .map(|p| p.to_string_lossy().to_string())
    })?;

    let mut stream = UnixStream::connect(sock_path).ok()?;
    let _ = stream.set_read_timeout(Some(Duration::from_millis(200)));
    let _ = stream.set_write_timeout(Some(Duration::from_millis(200)));
    stream.write_all(req.as_bytes()).ok()?;
    let _ = stream.shutdown(std::net::Shutdown::Write);
    let mut out = String::new();
    let _ = stream.read_to_string(&mut out);
    Some(out)
}

fn read_niri_state() -> (Vec<WorkspaceInfo>, Vec<NiriWindow>, Vec<String>, Vec<String>) {
    let mut wss = Vec::new();
    if let Some(raw) = niri_send("\"Workspaces\"\n") {
        if let Ok(v) = serde_json::from_str::<serde_json::Value>(raw.trim()) {
            if let Some(arr) = v
                .get("Ok")
                .and_then(|o| o.get("Workspaces"))
                .and_then(|w| w.as_array())
            {
                for item in arr {
                    let idx = item.get("idx").and_then(|x| x.as_u64()).unwrap_or(0) as u32;
                    if idx > 0 {
                        wss.push(WorkspaceInfo {
                            idx,
                            is_focused: item
                                .get("is_focused")
                                .and_then(|x| x.as_bool())
                                .unwrap_or(false),
                            is_active: item
                                .get("is_active")
                                .and_then(|x| x.as_bool())
                                .unwrap_or(false),
                        });
                    }
                }
                wss.sort_by_key(|w| w.idx);
            }
        }
    }

    let mut windows = Vec::new();
    let mut focused = Vec::new();
    let mut open = Vec::new();
    if let Some(raw) = niri_send("\"Windows\"\n") {
        if let Ok(v) = serde_json::from_str::<serde_json::Value>(raw.trim()) {
            if let Some(arr) = v
                .get("Ok")
                .and_then(|o| o.get("Windows"))
                .and_then(|w| w.as_array())
            {
                for w in arr {
                    let id = w.get("id").and_then(|x| x.as_u64()).unwrap_or(0);
                    let app_id = w
                        .get("app_id")
                        .and_then(|x| x.as_str())
                        .unwrap_or("")
                        .to_string();
                    let title = w
                        .get("title")
                        .and_then(|x| x.as_str())
                        .unwrap_or("")
                        .to_string();
                    let is_focused = w
                        .get("is_focused")
                        .and_then(|x| x.as_bool())
                        .unwrap_or(false);
                    if !app_id.is_empty() {
                        let low = app_id.to_lowercase();
                        if !open.contains(&low) {
                            open.push(low.clone());
                        }
                        if is_focused && !focused.contains(&low) {
                            focused.push(low);
                        }
                    }
                    if id > 0 {
                        windows.push(NiriWindow {
                            id,
                            app_id,
                            title,
                            is_focused,
                        });
                    }
                }
                windows.sort_by_key(|w| w.id);
            }
        }
    }

    (wss, windows, focused, open)
}

pub fn read_niri_output_info() -> (f32, u32, u32) {
    if let Some(raw) = niri_send("\"Outputs\"\n") {
        if let Ok(v) = serde_json::from_str::<serde_json::Value>(raw.trim()) {
            if let Some(outs) = v
                .get("Ok")
                .and_then(|o| o.get("Outputs"))
                .and_then(|o| o.as_object())
            {
                if let Some(first) = outs.values().next() {
                    let scale = first
                        .get("logical")
                        .and_then(|l| l.get("scale"))
                        .and_then(|s| s.as_f64())
                        .unwrap_or(1.25) as f32;
                    let cur_idx = first
                        .get("current_mode")
                        .and_then(|m| m.as_u64())
                        .unwrap_or(0) as usize;
                    let modes = first.get("modes").and_then(|m| m.as_array());
                    if let Some(mode) = modes.and_then(|arr| arr.get(cur_idx).or_else(|| arr.first())) {
                        let pw = mode.get("width").and_then(|x| x.as_u64()).unwrap_or(1920) as u32;
                        let ph = mode.get("height").and_then(|x| x.as_u64()).unwrap_or(1200) as u32;
                        return (scale.clamp(1.0, 4.0), pw, ph);
                    }
                }
            }
        }
    }
    (1.25, 1920, 1200)
}

pub fn detect_gamepad_connected() -> bool {
    if let Ok(entries) = fs::read_dir("/dev/input") {
        for ent in entries.flatten() {
            if let Some(name) = ent.file_name().to_str() {
                if name.starts_with("js") {
                    return true;
                }
            }
        }
    }
    false
}

fn read_kernel_ver() -> String {
    fs::read_to_string("/proc/sys/kernel/osrelease")
        .ok()
        .map(|s| s.trim().split('-').next().unwrap_or("linux").to_string())
        .unwrap_or_else(|| "linux".into())
}

fn read_uptime() -> String {
    let raw = fs::read_to_string("/proc/uptime").unwrap_or_default();
    let secs = raw
        .split_whitespace()
        .next()
        .and_then(|s| s.parse::<f64>().ok())
        .unwrap_or(0.0) as u64;
    let h = secs / 3600;
    let m = (secs % 3600) / 60;
    if h > 0 {
        format!("up {}h {}m", h, m)
    } else {
        format!("up {}m", m)
    }
}

fn read_cpu_pct(prev_total: &mut u64, prev_idle: &mut u64) -> f32 {
    let Ok(stat) = fs::read_to_string("/proc/stat") else {
        return 0.0;
    };
    let Some(line) = stat.lines().next() else {
        return 0.0;
    };
    let nums: Vec<u64> = line
        .split_whitespace()
        .skip(1)
        .filter_map(|x| x.parse::<u64>().ok())
        .collect();
    if nums.len() < 4 {
        return 0.0;
    }
    let idle = nums[3] + nums.get(4).copied().unwrap_or(0);
    let total: u64 = nums.iter().sum();
    let dt = total.saturating_sub(*prev_total);
    let di = idle.saturating_sub(*prev_idle);
    let pct = if *prev_total > 0 && dt > 0 {
        ((dt.saturating_sub(di)) as f32 / dt as f32) * 100.0
    } else {
        0.0
    };
    *prev_total = total;
    *prev_idle = idle;
    pct.clamp(0.0, 100.0)
}

fn read_ram_pct() -> f32 {
    let Ok(raw) = fs::read_to_string("/proc/meminfo") else {
        return 0.0;
    };
    let mut total = 0.0f32;
    let mut avail = 0.0f32;
    for line in raw.lines() {
        if let Some(rest) = line.strip_prefix("MemTotal:") {
            total = rest
                .split_whitespace()
                .next()
                .and_then(|s| s.parse().ok())
                .unwrap_or(0.0);
        } else if let Some(rest) = line.strip_prefix("MemAvailable:") {
            avail = rest
                .split_whitespace()
                .next()
                .and_then(|s| s.parse().ok())
                .unwrap_or(0.0);
        }
    }
    if total > 0.0 {
        (((total - avail) / total) * 100.0).clamp(0.0, 100.0)
    } else {
        0.0
    }
}

fn read_gpu_pct() -> f32 {
    if let Ok(entries) = fs::read_dir("/sys/class/drm") {
        for ent in entries.flatten() {
            let p = ent.path().join("device/gpu_busy_percent");
            if let Ok(v) = fs::read_to_string(&p) {
                if let Ok(pct) = v.trim().parse::<f32>() {
                    return pct.clamp(0.0, 100.0);
                }
            }
        }
    }
    0.0
}

fn read_cpu_temp() -> u32 {
    if let Ok(entries) = fs::read_dir("/sys/class/hwmon") {
        for ent in entries.flatten() {
            let base = ent.path();
            let name = fs::read_to_string(base.join("name")).unwrap_or_default();
            let name_t = name.trim();
            if name_t == "k10temp" || name_t == "coretemp" || name_t == "zenpower" {
                if let Ok(t) = fs::read_to_string(base.join("temp1_input")) {
                    if let Ok(mc) = t.trim().parse::<u32>() {
                        return mc / 1000;
                    }
                }
            }
        }
    }
    if let Ok(t) = fs::read_to_string("/sys/class/thermal/thermal_zone0/temp") {
        if let Ok(mc) = t.trim().parse::<u32>() {
            return mc / 1000;
        }
    }
    45
}

fn read_battery() -> (f32, String) {
    if let Ok(entries) = fs::read_dir("/sys/class/power_supply") {
        for ent in entries.flatten() {
            let name = ent.file_name().to_string_lossy().to_string();
            if !name.starts_with("BAT") {
                continue;
            }
            let cap = fs::read_to_string(ent.path().join("capacity"))
                .ok()
                .and_then(|s| s.trim().parse::<f32>().ok())
                .unwrap_or(100.0);
            let st = fs::read_to_string(ent.path().join("status"))
                .ok()
                .map(|s| s.trim().to_uppercase())
                .unwrap_or_else(|| "FULL".into());
            return (cap.clamp(0.0, 100.0), st);
        }
    }
    (100.0, "FULL".into())
}

fn read_root_disk() -> (f32, f32, f32) {
    let mut stat: libc::statvfs = unsafe { std::mem::zeroed() };
    let path = b"/\0";
    let rc = unsafe { libc::statvfs(path.as_ptr() as *const libc::c_char, &mut stat) };
    if rc != 0 || stat.f_blocks == 0 {
        return (0.0, 1.0, 0.0);
    }
    let bsize = stat.f_frsize as f64;
    let total = (stat.f_blocks as f64) * bsize / 1_073_741_824.0;
    let avail = (stat.f_bavail as f64) * bsize / 1_073_741_824.0;
    let used = (total - avail).max(0.0);
    let pct = (used / total.max(0.001)).clamp(0.0, 1.0);
    (used as f32, total as f32, pct as f32)
}

fn read_net(
    prev_rx: &mut u64,
    prev_tx: &mut u64,
    first: bool,
) -> (f64, f64, String, Option<String>) {
    let Ok(raw) = fs::read_to_string("/proc/net/dev") else {
        return (0.0, 0.0, "Network".into(), None);
    };
    let mut total_rx: u64 = 0;
    let mut total_tx: u64 = 0;
    let mut active_iface = None;

    for line in raw.lines().skip(2) {
        let Some((iface_raw, rest)) = line.split_once(':') else {
            continue;
        };
        let iface = iface_raw.trim();
        if iface == "lo" || iface.starts_with("veth") || iface.starts_with("docker") {
            continue;
        }
        let cols: Vec<u64> = rest
            .split_whitespace()
            .filter_map(|s| s.parse::<u64>().ok())
            .collect();
        if cols.len() >= 9 {
            total_rx = total_rx.saturating_add(cols[0]);
            total_tx = total_tx.saturating_add(cols[8]);
            if active_iface.is_none()
                && (cols[0] > 0 || iface.starts_with("wl") || iface.starts_with("en"))
            {
                active_iface = Some(iface.to_string());
            }
        }
    }

    let rx_bps = if !first && *prev_rx > 0 {
        total_rx.saturating_sub(*prev_rx) as f64
    } else {
        0.0
    };
    let tx_bps = if !first && *prev_tx > 0 {
        total_tx.saturating_sub(*prev_tx) as f64
    } else {
        0.0
    };
    *prev_rx = total_rx;
    *prev_tx = total_tx;

    let ip = read_primary_ip();
    (
        rx_bps,
        tx_bps,
        active_iface.unwrap_or_else(|| "Network".into()),
        ip,
    )
}

fn read_primary_ip() -> Option<String> {
    for bin in ["ip", "/sbin/ip", "/usr/sbin/ip"] {
        if let Ok(out) = Command::new(bin)
            .args(["-4", "-o", "addr", "show", "scope", "global"])
            .output()
        {
            if out.status.success() {
                let text = String::from_utf8_lossy(&out.stdout);
                for line in text.lines() {
                    let parts: Vec<&str> = line.split_whitespace().collect();
                    if let Some(pos) = parts.iter().position(|&p| p == "inet") {
                        if let Some(cidr) = parts.get(pos + 1) {
                            return Some(cidr.split('/').next().unwrap_or(cidr).to_string());
                        }
                    }
                }
            }
        }
    }
    if let Ok(trie) = fs::read_to_string("/proc/net/fib_trie") {
        let mut prev_line = String::new();
        for line in trie.lines() {
            let trimmed = line.trim();
            if trimmed.contains("/32 host LOCAL") {
                if let Some(ip) = prev_line.trim().strip_prefix("|-- ") {
                    if !ip.starts_with("127.") {
                        return Some(ip.to_string());
                    }
                }
            }
            prev_line = line.to_string();
        }
    }
    None
}

fn read_tcp_listen() -> u32 {
    let mut cnt = 0u32;
    for path in ["/proc/net/tcp", "/proc/net/tcp6"] {
        if let Ok(raw) = fs::read_to_string(path) {
            for line in raw.lines().skip(1) {
                if line.split_whitespace().nth(3) == Some("0A") {
                    cnt += 1;
                }
            }
        }
    }
    cnt
}

fn read_top_procs() -> Vec<ProcEntry> {
    let mut list = Vec::new();
    let Ok(out) = Command::new("ps")
        .args(["-eo", "comm=,%cpu=,%mem=", "--sort=-%cpu"])
        .output()
    else {
        return list;
    };
    let text = String::from_utf8_lossy(&out.stdout);
    for line in text.lines() {
        let cols: Vec<&str> = line.split_whitespace().collect();
        if cols.len() >= 3 && cols[0] != "ps" {
            let name = cols[0].to_string();
            let cpu_pct = cols[1].parse::<f32>().unwrap_or(0.0);
            let mem_pct = cols[2].parse::<f32>().unwrap_or(0.0);
            list.push(ProcEntry {
                name,
                cpu_pct,
                mem_pct,
            });
            if list.len() >= 4 {
                break;
            }
        }
    }
    list
}

pub fn distro_icon(name: &str, image: &str) -> &'static str {
    let hay = format!("{} {}", name, image).to_lowercase();
    if hay.contains("ubuntu") {
        ""
    } else if hay.contains("blueteam") || hay.contains("fedora") {
        ""
    } else if hay.contains("chimera") {
        ""
    } else if hay.contains("pentoo") || hay.contains("gentoo") {
        ""
    } else if hay.contains("kali") {
        ""
    } else if hay.contains("debian") || hay.contains("osint") {
        ""
    } else if hay.contains("alpine") {
        ""
    } else if hay.contains("arch") {
        "󰣇"
    } else if hay.contains("suse") || hay.contains("opensuse") {
        ""
    } else if hay.contains("void") {
        ""
    } else if hay.contains("nix") {
        ""
    } else {
        "󰆧"
    }
}

fn read_containers() -> Vec<ContainerNode> {
    let mut parsed = Vec::new();
    let mut seen = std::collections::HashSet::new();

    for bin in ["distrobox", "/run/host/usr/bin/distrobox"] {
        if let Ok(out) = Command::new(bin).args(["list", "--no-color"]).output() {
            if out.status.success() {
                let text = String::from_utf8_lossy(&out.stdout);
                for line in text.lines() {
                    if !line.contains('|') {
                        continue;
                    }
                    let cols: Vec<&str> = line.split('|').map(|s| s.trim()).collect();
                    if cols.len() >= 4
                        && !cols[0].eq_ignore_ascii_case("ID")
                        && !cols[1].eq_ignore_ascii_case("NAME")
                        && !cols[1].is_empty()
                    {
                        let name = cols[1].to_string();
                        if seen.insert(name.clone()) {
                            let icon = distro_icon(&name, cols[3]).to_string();
                            let running = cols[2].to_lowercase().starts_with("up");
                            parsed.push(ContainerNode {
                                name,
                                icon,
                                running,
                            });
                        }
                    }
                }
                if !parsed.is_empty() {
                    return parsed;
                }
            }
        }
    }

    let home = std::env::var("HOME").unwrap_or_default();
    let apps_path = std::path::PathBuf::from(home).join(".local/share/applications");
    let apps_dir = apps_path.as_path();
    if let Ok(entries) = fs::read_dir(apps_dir) {
        let cur_ct = fs::read_to_string("/run/.containerenv").unwrap_or_default();
        let mut names: Vec<(String, String)> = Vec::new();
        for ent in entries.flatten() {
            let p = ent.path();
            if p.extension().and_then(|e| e.to_str()) != Some("desktop") {
                continue;
            }
            if let Ok(txt) = fs::read_to_string(&p) {
                if txt.contains("Categories=Distrobox") {
                    let stem = p
                        .file_stem()
                        .and_then(|s| s.to_str())
                        .unwrap_or("")
                        .to_string();
                    let icon_line = txt
                        .lines()
                        .find(|l| l.starts_with("Icon="))
                        .unwrap_or("")
                        .to_string();
                    if !stem.is_empty() && stem.to_lowercase() != "kali" {
                        names.push((stem, icon_line));
                    }
                }
            }
        }
        names.sort_by(|a, b| a.0.cmp(&b.0));
        for (name, icon_line) in names {
            if seen.insert(name.clone()) {
                let icon = distro_icon(&name, &icon_line).to_string();
                let running = cur_ct.contains(&format!("name=\"{}\"", name))
                    || cur_ct.contains(&format!("name={}", name));
                parsed.push(ContainerNode {
                    name,
                    icon,
                    running,
                });
            }
        }
    }

    if !parsed.is_empty() {
        return parsed;
    }

    vec![
        ContainerNode {
            name: "ubuntu".into(),
            icon: "".into(),
            running: false,
        },
        ContainerNode {
            name: "blueteam".into(),
            icon: "".into(),
            running: false,
        },
        ContainerNode {
            name: "opensuse".into(),
            icon: "".into(),
            running: true,
        },
    ]
}

fn read_volume() -> (u32, bool) {
    if let Ok(out) = Command::new("wpctl")
        .args(["get-volume", "@DEFAULT_AUDIO_SINK@"])
        .output()
    {
        if out.status.success() {
            let text = String::from_utf8_lossy(&out.stdout);
            let muted = text.contains("MUTED");
            let vol = text
                .split_whitespace()
                .nth(1)
                .and_then(|s| s.parse::<f32>().ok())
                .map(|v| (v * 100.0).round() as u32)
                .unwrap_or(100);
            return (vol, muted);
        }
    }
    (100, false)
}

fn resolve_player_arg(filter: Option<&str>) -> Option<String> {
    let f = filter?;
    let out = Command::new("playerctl").arg("-l").output().ok()?;
    let list = String::from_utf8_lossy(&out.stdout);
    for line in list.lines() {
        let low = line.trim().to_lowercase();
        if f == "spotify" && low.contains("spotify") {
            return Some(line.trim().to_string());
        }
        if f == "youtube" && (low.contains("chrom") || low.contains("firefox") || low.contains("vivaldi")) {
            return Some(line.trim().to_string());
        }
    }
    None
}

struct RawMedia {
    player: String,
    playing: bool,
    title: String,
    artist: String,
    pos_secs: f32,
    len_secs: f32,
    art_url: Option<String>,
}

fn read_media(filter: Option<&str>) -> RawMedia {
    let mut info = RawMedia {
        player: "Auto".into(),
        playing: false,
        title: "Not Playing".into(),
        artist: "Idle".into(),
        pos_secs: 0.0,
        len_secs: 0.0,
        art_url: None,
    };

    let mut cmd = Command::new("playerctl");
    if let Some(p) = resolve_player_arg(filter) {
        cmd.args(["-p", &p]);
    }
    cmd.args([
        "metadata",
        "--format",
        "{{playerName}}\t{{status}}\t{{title}}\t{{artist}}\t{{position}}\t{{mpris:length}}\t{{mpris:artUrl}}",
    ]);
    let Ok(out) = cmd.output() else {
        return info;
    };
    if !out.status.success() {
        return info;
    }
    let raw = String::from_utf8_lossy(&out.stdout);
    let parts: Vec<&str> = raw.trim().split('\t').collect();
    if parts.len() >= 4 {
        info.player = parts[0].to_string();
        info.playing = parts[1].eq_ignore_ascii_case("Playing");
        if !parts[2].is_empty() {
            info.title = parts[2].to_string();
        }
        if !parts[3].is_empty() {
            info.artist = parts[3].to_string();
        }
        if let Some(pos_us) = parts.get(4).and_then(|s| s.parse::<f64>().ok()) {
            info.pos_secs = (pos_us / 1_000_000.0) as f32;
        }
        if let Some(len_us) = parts.get(5).and_then(|s| s.parse::<f64>().ok()) {
            info.len_secs = (len_us / 1_000_000.0) as f32;
        }
        if let Some(art) = parts.get(6) {
            if !art.is_empty() {
                info.art_url = Some((*art).to_string());
            }
        }
    }
    info
}

pub fn fmt_rate(bps: f64) -> String {
    if bps >= 1_048_576.0 {
        format!("{:.1} MB/s", bps / 1_048_576.0)
    } else if bps >= 1024.0 {
        format!("{:.1} KB/s", bps / 1024.0)
    } else {
        format!("{:.0} B/s", bps)
    }
}

pub fn fmt_rate_compact(bps: f64) -> String {
    if bps >= 1_048_576.0 {
        format!("{:.1}M/s", bps / 1_048_576.0)
    } else if bps >= 1024.0 {
        format!("{:.1}K/s", bps / 1024.0)
    } else {
        format!("{:.0}B/s", bps)
    }
}
