mod bar;
mod commands;
mod config;
mod dock;
mod edge_drawer;
mod gfx;
mod handheld;
mod lyrics;
mod osd;
mod telemetry;
mod wallpaper;
mod widgets_left;
mod widgets_right;

use bar::TopBar;
use calloop::signals::{Signal, Signals};
use calloop::timer::{TimeoutAction, Timer};
use calloop::EventLoop;
use commands::UiCommand;
use config::LoadedConfig;
use dock::Dock;
use edge_drawer::{EdgeDrawer, DRAWER_H, DRAWER_W, HANDLE_H, HANDLE_W};
use gfx::TextEngine;
use handheld::{HandheldState, HUD_H, HUD_W};
use osd::{OsdKind, OsdState, OSD_H, OSD_W};
use smithay_client_toolkit::compositor::{CompositorHandler, CompositorState, Region};
use smithay_client_toolkit::output::{OutputHandler, OutputState};
use smithay_client_toolkit::reexports::protocols::wp::viewporter::client::{
    wp_viewport::WpViewport, wp_viewporter::WpViewporter,
};
use smithay_client_toolkit::registry::{ProvidesRegistryState, RegistryState, SimpleGlobal};
use smithay_client_toolkit::seat::pointer::{PointerEvent, PointerEventKind, PointerHandler};
use smithay_client_toolkit::seat::{Capability, SeatHandler, SeatState};
use smithay_client_toolkit::shell::wlr_layer::{
    Anchor, KeyboardInteractivity, Layer, LayerShell, LayerShellHandler, LayerSurface,
    LayerSurfaceConfigure,
};
use smithay_client_toolkit::shell::WaylandSurface;
use smithay_client_toolkit::shm::slot::SlotPool;
use smithay_client_toolkit::shm::{Shm, ShmHandler};
use smithay_client_toolkit::{
    delegate_compositor, delegate_layer, delegate_output, delegate_pointer, delegate_registry,
    delegate_seat, delegate_shm, delegate_simple, registry_handlers,
};
use std::fs;
use std::io::{Read, Write};
use std::os::unix::net::UnixListener;
use std::path::{Path, PathBuf};
use std::sync::mpsc::Sender;
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};
use telemetry::{MediaCmd, TelemetryState};
use tiny_skia::Pixmap;
use wayland_client::globals::registry_queue_init;
use wayland_client::protocol::{wl_output, wl_pointer, wl_seat, wl_shm, wl_surface};
use wayland_client::{Connection, Dispatch, QueueHandle};
use widgets_left::{LeftWidgets, LEFT_H, LEFT_W};
use widgets_right::{RightWidgets, RIGHT_H, RIGHT_W};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum OnlyMode {
    All,
    Wallpaper,
    Bar,
    Widgets,
    Dock,
}

struct CliOpts {
    only: OnlyMode,
    no_wallpaper: bool,
    overlay: bool,
    handheld: bool,
    timeout_secs: Option<u64>,
    dump_preview: Option<PathBuf>,
}

fn parse_args() -> CliOpts {
    let mut opts = CliOpts {
        only: OnlyMode::All,
        no_wallpaper: false,
        overlay: false,
        handheld: false,
        timeout_secs: None,
        dump_preview: None,
    };
    let args: Vec<String> = std::env::args().collect();
    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--no-wallpaper" => opts.no_wallpaper = true,
            "--overlay" => opts.overlay = true,
            "--handheld" => opts.handheld = true,
            "--only" if i + 1 < args.len() => {
                i += 1;
                opts.only = match args[i].as_str() {
                    "wallpaper" => OnlyMode::Wallpaper,
                    "bar" => OnlyMode::Bar,
                    "widgets" => OnlyMode::Widgets,
                    "dock" => OnlyMode::Dock,
                    _ => OnlyMode::All,
                };
            }
            "--timeout" if i + 1 < args.len() => {
                i += 1;
                opts.timeout_secs = args[i].parse().ok();
            }
            "--dump-preview" if i + 1 < args.len() => {
                i += 1;
                opts.dump_preview = Some(PathBuf::from(&args[i]));
            }
            _ => {}
        }
        i += 1;
    }
    opts
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum SurfaceKind {
    Wallpaper,
    DockStrut,
    Bar,
    LeftWidgets,
    RightWidgets,
    Dock,
    EdgeHandle,
    EdgeDrawer,
    HandheldHud,
    HandheldHome,
    Osd,
}

struct ManagedSurface {
    kind: SurfaceKind,
    layer: LayerSurface,
    viewport: Option<WpViewport>,
    pool: SlotPool,
    width: u32,
    height: u32,
    configured: bool,
    hover: Option<(f32, f32)>,
    wallpaper_bytes: Option<Vec<u8>>,
    wallpaper_drawn: bool,
    pass_through: bool,
}

struct AppState {
    registry_state: RegistryState,
    seat_state: SeatState,
    output_state: OutputState,
    compositor_state: CompositorState,
    shm: Shm,
    layer_shell: LayerShell,
    wp_viewporter: SimpleGlobal<WpViewporter, 1>,
    qh: QueueHandle<AppState>,
    pointer: Option<wl_pointer::WlPointer>,

    cfg: LoadedConfig,
    telemetry: Arc<Mutex<TelemetryState>>,
    media_tx: Sender<MediaCmd>,
    text: TextEngine,
    bar: TopBar,
    right_widgets: RightWidgets,
    dock: Dock,
    edge_drawer: EdgeDrawer,
    handheld: HandheldState,
    osd: OsdState,

    ui_scale: f32,
    phys_w: u32,
    phys_h: u32,
    overlay: bool,
    only: OnlyMode,
    handheld_active: bool,
    handheld_home_visible: bool,
    edge_drawer_open: bool,

    surfaces: Vec<ManagedSurface>,
    pix_bar: Pixmap,
    pix_left: Pixmap,
    pix_right: Pixmap,
    pix_dock: Pixmap,
    pix_handle: Pixmap,
    pix_drawer: Pixmap,
    pix_hh_hud: Pixmap,
    pix_hh_home: Pixmap,
    pix_osd: Pixmap,

    runtime_dir: PathBuf,
    daemon_sock: Option<UnixListener>,
    exit: bool,
    started_at: Instant,
    timeout_secs: Option<u64>,
    last_slow_tick: Instant,
    last_rss_log: Instant,
}

impl AppState {
    fn redraw_surface(&mut self, kind: SurfaceKind) {
        let Some(idx) = self.surfaces.iter().position(|s| s.kind == kind) else {
            return;
        };
        if !self.surfaces[idx].configured
            || self.surfaces[idx].width == 0
            || self.surfaces[idx].height == 0
        {
            return;
        }
        let log_w = self.surfaces[idx].width;
        let log_h = self.surfaces[idx].height;

        if kind == SurfaceKind::DockStrut {
            let stride = (log_w * 4) as i32;
            let len = (log_w * log_h * 4) as usize;
            if self.surfaces[idx].pool.len() < len {
                let _ = self.surfaces[idx].pool.resize(len);
            }
            if let Ok((buffer, canvas)) = self.surfaces[idx].pool.create_buffer(
                log_w as i32,
                log_h as i32,
                stride,
                wl_shm::Format::Argb8888,
            ) {
                canvas.fill(0);
                let wl_surf = self.surfaces[idx].layer.wl_surface();
                if let Ok(reg) = Region::new(&self.compositor_state) {
                    wl_surf.set_input_region(Some(reg.wl_region()));
                }
                wl_surf.damage_buffer(0, 0, log_w as i32, log_h as i32);
                let _ = buffer.attach_to(wl_surf);
                wl_surf.commit();
            }
            return;
        }

        let eff_scale = if self.surfaces[idx].viewport.is_some() {
            self.ui_scale
        } else {
            1.0
        };
        let phys_w = ((log_w as f32) * eff_scale).round().max(1.0) as u32;
        let phys_h = ((log_h as f32) * eff_scale).round().max(1.0) as u32;
        let hover = self.surfaces[idx].hover;

        if kind == SurfaceKind::Wallpaper {
            if self.surfaces[idx].wallpaper_drawn {
                return;
            }
            if self.surfaces[idx].wallpaper_bytes.is_none() {
                match wallpaper::render_native_wallpaper_xrgb8888(
                    &self.cfg.wallpaper_path,
                    phys_w,
                    phys_h,
                ) {
                    Ok(buf) => self.surfaces[idx].wallpaper_bytes = Some(buf),
                    Err(e) => eprintln!("[wallpaper] error: {}", e),
                }
            }
            let staged_bytes = self.surfaces[idx].wallpaper_bytes.take();
            let stride = (phys_w * 4) as i32;
            let len = (phys_w * phys_h * 4) as usize;
            if self.surfaces[idx].pool.len() < len {
                let _ = self.surfaces[idx].pool.resize(len);
            }
            let Ok((buffer, canvas)) = self.surfaces[idx].pool.create_buffer(
                phys_w as i32,
                phys_h as i32,
                stride,
                wl_shm::Format::Xrgb8888,
            ) else {
                self.surfaces[idx].wallpaper_bytes = staged_bytes;
                return;
            };
            if let Some(src) = &staged_bytes {
                let n = src.len().min(canvas.len());
                canvas[..n].copy_from_slice(&src[..n]);
            }
            if let Some(vp) = &self.surfaces[idx].viewport {
                vp.set_destination(log_w as i32, log_h as i32);
            }
            let wl_surf = self.surfaces[idx].layer.wl_surface();
            wl_surf.damage_buffer(0, 0, phys_w as i32, phys_h as i32);
            let _ = buffer.attach_to(wl_surf);
            wl_surf.commit();
            drop(staged_bytes);
            self.surfaces[idx].wallpaper_drawn = true;
            unsafe {
                libc::malloc_trim(0);
            }
            println!(
                "[ronan-shell-rs] Wallpaper committed (logical={}x{}, physical={}x{}), VmRSS: {:.1} MB",
                log_w,
                log_h,
                phys_w,
                phys_h,
                read_vm_rss_mb()
            );
            return;
        }

        let st = self.telemetry.lock().map(|g| g.clone()).unwrap_or_default();
        let pixmap: &mut Pixmap = match kind {
            SurfaceKind::Bar => {
                ensure_pixmap(&mut self.pix_bar, phys_w, phys_h);
                self.bar
                    .render(&mut self.pix_bar, &mut self.text, &self.cfg, &st, hover);
                &mut self.pix_bar
            }
            SurfaceKind::LeftWidgets => {
                ensure_pixmap(&mut self.pix_left, phys_w, phys_h);
                LeftWidgets::render(&mut self.pix_left, &mut self.text, &self.cfg, &st);
                &mut self.pix_left
            }
            SurfaceKind::RightWidgets => {
                ensure_pixmap(&mut self.pix_right, phys_w, phys_h);
                self.right_widgets
                    .render(&mut self.pix_right, &mut self.text, &self.cfg, &st, hover);
                &mut self.pix_right
            }
            SurfaceKind::Dock => {
                ensure_pixmap(&mut self.pix_dock, phys_w, phys_h);
                self.dock
                    .render(&mut self.pix_dock, &mut self.text, &self.cfg, &st, hover);
                &mut self.pix_dock
            }
            SurfaceKind::EdgeHandle => {
                ensure_pixmap(&mut self.pix_handle, phys_w, phys_h);
                EdgeDrawer::render_handle(&mut self.pix_handle, &self.cfg, hover.is_some());
                &mut self.pix_handle
            }
            SurfaceKind::EdgeDrawer => {
                ensure_pixmap(&mut self.pix_drawer, phys_w, phys_h);
                self.edge_drawer.render_drawer(
                    &mut self.pix_drawer,
                    &mut self.text,
                    &self.cfg,
                    &st,
                    self.handheld_active,
                    hover,
                );
                &mut self.pix_drawer
            }
            SurfaceKind::HandheldHud => {
                ensure_pixmap(&mut self.pix_hh_hud, phys_w, phys_h);
                self.handheld.render_hud(
                    &mut self.pix_hh_hud,
                    &mut self.text,
                    &self.cfg,
                    &st,
                    self.handheld_home_visible,
                    hover,
                );
                &mut self.pix_hh_hud
            }
            SurfaceKind::HandheldHome => {
                ensure_pixmap(&mut self.pix_hh_home, phys_w, phys_h);
                self.handheld
                    .render_home(&mut self.pix_hh_home, &mut self.text, &self.cfg, &st, hover);
                &mut self.pix_hh_home
            }
            SurfaceKind::Osd => {
                ensure_pixmap(&mut self.pix_osd, phys_w, phys_h);
                self.osd.render(&mut self.pix_osd, &mut self.text, &self.cfg);
                &mut self.pix_osd
            }
            SurfaceKind::Wallpaper | SurfaceKind::DockStrut => return,
        };

        let stride = (phys_w * 4) as i32;
        let len = (phys_w * phys_h * 4) as usize;
        if self.surfaces[idx].pool.len() < len {
            let _ = self.surfaces[idx].pool.resize(len);
        }
        let Ok((buffer, canvas)) = self.surfaces[idx].pool.create_buffer(
            phys_w as i32,
            phys_h as i32,
            stride,
            wl_shm::Format::Argb8888,
        ) else {
            return;
        };
        gfx::copy_pixmap_to_wl_argb8888(pixmap, canvas);
        if let Some(vp) = &self.surfaces[idx].viewport {
            vp.set_destination(log_w as i32, log_h as i32);
        }
        let pass_through = self.surfaces[idx].pass_through;
        let wl_surf = self.surfaces[idx].layer.wl_surface();
        if pass_through {
            if let Ok(reg) = Region::new(&self.compositor_state) {
                wl_surf.set_input_region(Some(reg.wl_region()));
            }
        }
        wl_surf.damage_buffer(0, 0, phys_w as i32, phys_h as i32);
        let _ = buffer.attach_to(wl_surf);
        wl_surf.commit();
    }

    fn redraw_all_ui(&mut self) {
        let kinds: Vec<SurfaceKind> = self
            .surfaces
            .iter()
            .filter(|s| s.kind != SurfaceKind::Wallpaper && s.kind != SurfaceKind::DockStrut)
            .map(|s| s.kind)
            .collect();
        for k in kinds {
            self.redraw_surface(k);
        }
    }

    fn surface_kind_for(&self, surf: &wl_surface::WlSurface) -> Option<SurfaceKind> {
        self.surfaces
            .iter()
            .find(|s| s.layer.wl_surface() == surf)
            .map(|s| s.kind)
    }

    fn has_surface(&self, kind: SurfaceKind) -> bool {
        self.surfaces.iter().any(|s| s.kind == kind)
    }

    fn remove_surface(&mut self, kind: SurfaceKind) {
        self.surfaces.retain(|s| s.kind != kind);
    }

    fn spawn_pc_surfaces(&mut self) {
        let want_bar = matches!(self.only, OnlyMode::All | OnlyMode::Bar);
        let want_widgets = matches!(self.only, OnlyMode::All | OnlyMode::Widgets);
        let want_dock = matches!(self.only, OnlyMode::All | OnlyMode::Dock);

        let ui_layer_top = if self.overlay { Layer::Overlay } else { Layer::Top };
        let ui_layer_bot = if self.overlay { Layer::Overlay } else { Layer::Bottom };
        let bar_excl = if self.overlay { 0 } else { 34 };
        let widget_top_margin = if self.overlay { 46 } else { 12 };

        if want_bar && !self.has_surface(SurfaceKind::Bar) {
            spawn_surface(
                self,
                SurfaceKind::Bar,
                "ronan-rs-bar",
                ui_layer_top,
                Anchor::TOP | Anchor::LEFT | Anchor::RIGHT,
                0,
                34,
                (0, 0, 0, 0),
                bar_excl,
                false,
            );
        }

        if want_widgets {
            if !self.has_surface(SurfaceKind::LeftWidgets) {
                spawn_surface(
                    self,
                    SurfaceKind::LeftWidgets,
                    "ronan-rs-widgets-left",
                    ui_layer_bot,
                    Anchor::TOP | Anchor::LEFT,
                    LEFT_W,
                    LEFT_H,
                    (widget_top_margin, 0, 0, 20),
                    0,
                    true,
                );
            }
            if !self.has_surface(SurfaceKind::RightWidgets) {
                spawn_surface(
                    self,
                    SurfaceKind::RightWidgets,
                    "ronan-rs-widgets-right",
                    ui_layer_bot,
                    Anchor::TOP | Anchor::RIGHT,
                    RIGHT_W,
                    RIGHT_H,
                    (widget_top_margin, 20, 0, 0),
                    0,
                    false,
                );
            }
        }

        if want_dock && !self.has_surface(SurfaceKind::Dock) {
            let dw = self.dock.max_width;
            let dh = self.dock.height;
            if !self.overlay && !self.has_surface(SurfaceKind::DockStrut) {
                spawn_surface(
                    self,
                    SurfaceKind::DockStrut,
                    "ronan-rs-dock-strut",
                    Layer::Bottom,
                    Anchor::BOTTOM | Anchor::LEFT | Anchor::RIGHT,
                    0,
                    1,
                    (0, 0, 0, 0),
                    (dh + 6) as i32,
                    true,
                );
            }
            spawn_surface(
                self,
                SurfaceKind::Dock,
                "ronan-rs-dock",
                ui_layer_top,
                Anchor::BOTTOM,
                dw,
                dh,
                (0, 0, 6, 0),
                -1,
                false,
            );
        }

        if self.only == OnlyMode::All && !self.has_surface(SurfaceKind::EdgeHandle) {
            spawn_surface(
                self,
                SurfaceKind::EdgeHandle,
                "ronan-rs-edge-handle",
                Layer::Overlay,
                Anchor::RIGHT,
                HANDLE_W,
                HANDLE_H,
                (0, 0, 0, 0),
                -1,
                false,
            );
        }
    }

    fn despawn_pc_surfaces(&mut self) {
        for k in [
            SurfaceKind::Bar,
            SurfaceKind::LeftWidgets,
            SurfaceKind::RightWidgets,
            SurfaceKind::Dock,
            SurfaceKind::DockStrut,
        ] {
            self.remove_surface(k);
        }
    }

    fn set_handheld_mode(&mut self, enable: bool) {
        if self.handheld_active == enable {
            if enable && !self.handheld_home_visible {
                self.set_handheld_home(true);
            }
            return;
        }
        self.handheld_active = enable;
        self.edge_drawer_open = false;
        self.remove_surface(SurfaceKind::EdgeDrawer);

        let hh_flag = self.runtime_dir.join("handheld.active");
        if enable {
            if !self.overlay {
                let _ = fs::write(&hh_flag, "");
            }
            self.despawn_pc_surfaces();
            if !self.has_surface(SurfaceKind::HandheldHud) {
                spawn_surface(
                    self,
                    SurfaceKind::HandheldHud,
                    "ronan-rs-handheld-hud",
                    Layer::Overlay,
                    Anchor::TOP,
                    HUD_W,
                    HUD_H,
                    (8, 0, 0, 0),
                    -1,
                    false,
                );
            }
            self.set_handheld_home(true);
        } else {
            if !self.overlay {
                let _ = fs::remove_file(&hh_flag);
            }
            self.set_handheld_home(false);
            self.remove_surface(SurfaceKind::HandheldHud);
            self.spawn_pc_surfaces();
        }
    }

    fn set_handheld_home(&mut self, visible: bool) {
        self.handheld_home_visible = visible;
        let vis_flag = self.runtime_dir.join("handheld-home.visible");
        if visible {
            if !self.overlay {
                let _ = fs::write(&vis_flag, "");
            }
            if !self.has_surface(SurfaceKind::HandheldHome) {
                spawn_surface(
                    self,
                    SurfaceKind::HandheldHome,
                    "ronan-rs-handheld-home",
                    Layer::Overlay,
                    Anchor::TOP | Anchor::BOTTOM | Anchor::LEFT | Anchor::RIGHT,
                    0,
                    0,
                    (0, 0, 0, 0),
                    -1,
                    false,
                );
            }
        } else {
            if !self.overlay {
                let _ = fs::remove_file(&vis_flag);
            }
            self.remove_surface(SurfaceKind::HandheldHome);
        }
        self.redraw_surface(SurfaceKind::HandheldHud);
    }

    fn set_edge_drawer(&mut self, open: bool) {
        self.edge_drawer_open = open;
        if open {
            if !self.has_surface(SurfaceKind::EdgeDrawer) {
                spawn_surface(
                    self,
                    SurfaceKind::EdgeDrawer,
                    "ronan-rs-edge-drawer",
                    Layer::Overlay,
                    Anchor::RIGHT,
                    DRAWER_W,
                    DRAWER_H,
                    (0, 0, 0, 0),
                    -1,
                    false,
                );
            }
        } else {
            self.remove_surface(SurfaceKind::EdgeDrawer);
        }
    }

    fn apply_ui_command(&mut self, cmd: UiCommand) {
        match cmd {
            UiCommand::Media(mc) => {
                let _ = self.media_tx.send(mc);
                self.redraw_surface(SurfaceKind::RightWidgets);
            }
            UiCommand::ToggleEdgeDrawer => self.set_edge_drawer(!self.edge_drawer_open),
            UiCommand::CloseEdgeDrawer => self.set_edge_drawer(false),
            UiCommand::SetHandheld(en) => self.set_handheld_mode(en),
            UiCommand::ToggleHandheld => self.set_handheld_mode(!self.handheld_active),
            UiCommand::ToggleHandheldHome => self.set_handheld_home(!self.handheld_home_visible),
            UiCommand::HideHandheldHome => self.set_handheld_home(false),
            UiCommand::SelectHandheldTab(tab) => {
                self.handheld.active_tab = tab;
                self.redraw_surface(SurfaceKind::HandheldHome);
            }
            UiCommand::SelectHandheldGame(idx) => {
                self.handheld.selected_idx = idx;
                self.redraw_surface(SurfaceKind::HandheldHome);
            }
            UiCommand::LaunchHandheldGame(idx) => {
                self.handheld.selected_idx = idx;
                self.handheld.launch_game(idx);
                self.set_handheld_home(false);
            }
            UiCommand::None => {}
        }
    }

    fn poll_daemon_socket(&mut self) {
        let mut cmds: Vec<String> = Vec::new();
        if let Some(listener) = self.daemon_sock.as_ref() {
            while let Ok((mut stream, _)) = listener.accept() {
                let _ = stream.set_read_timeout(Some(Duration::from_millis(50)));
                let mut buf = [0u8; 512];
                if let Ok(n) = stream.read(&mut buf) {
                    let msg = String::from_utf8_lossy(&buf[..n]).trim().to_string();
                    if msg == "status" {
                        let resp = format!(
                            "ok {{\"backend\":\"rust\",\"handheld\":{},\"vmrss_mb\":{:.1}}}\n",
                            self.handheld_active,
                            read_vm_rss_mb()
                        );
                        let _ = stream.write_all(resp.as_bytes());
                    } else {
                        let _ = stream.write_all(b"ok\n");
                        if !msg.is_empty() {
                            cmds.push(msg);
                        }
                    }
                }
            }
        }
        for c in cmds {
            match c.as_str() {
                "reload-theme" | "widgets-reload" => {
                    self.cfg = config::load_all();
                    self.bar = TopBar::new(&self.cfg);
                    self.dock = Dock::new(&self.cfg);
                    self.redraw_all_ui();
                }
                "dock-disable" => {
                    self.remove_surface(SurfaceKind::Dock);
                    self.remove_surface(SurfaceKind::DockStrut);
                }
                "dock-enable" => {
                    if !self.handheld_active {
                        self.spawn_pc_surfaces();
                    }
                }
                "handheld-enter" => self.set_handheld_mode(true),
                "handheld-exit" => self.set_handheld_mode(false),
                "handheld-toggle" => self.set_handheld_mode(!self.handheld_active),
                "handheld-home" => {
                    if !self.handheld_active {
                        self.set_handheld_mode(true);
                    } else {
                        self.set_handheld_home(!self.handheld_home_visible);
                    }
                }
                "quit" => self.exit = true,
                _ => {}
            }
        }
    }

    fn sync_external_handheld_flag(&mut self) {
        if self.overlay || self.only != OnlyMode::All {
            return;
        }
        let flag_exists = self.runtime_dir.join("handheld.active").exists();
        if flag_exists != self.handheld_active {
            self.set_handheld_mode(flag_exists);
        }
    }
}

impl CompositorHandler for AppState {
    fn scale_factor_changed(&mut self, _: &Connection, _: &QueueHandle<Self>, _: &wl_surface::WlSurface, _: i32) {}
    fn transform_changed(&mut self, _: &Connection, _: &QueueHandle<Self>, _: &wl_surface::WlSurface, _: wl_output::Transform) {}
    fn frame(&mut self, _: &Connection, _: &QueueHandle<Self>, _: &wl_surface::WlSurface, _: u32) {}
    fn surface_enter(&mut self, _: &Connection, _: &QueueHandle<Self>, _: &wl_surface::WlSurface, _: &wl_output::WlOutput) {}
    fn surface_leave(&mut self, _: &Connection, _: &QueueHandle<Self>, _: &wl_surface::WlSurface, _: &wl_output::WlOutput) {}
}

impl OutputHandler for AppState {
    fn output_state(&mut self) -> &mut OutputState {
        &mut self.output_state
    }
    fn new_output(&mut self, _: &Connection, _: &QueueHandle<Self>, _: wl_output::WlOutput) {}
    fn update_output(&mut self, _: &Connection, _: &QueueHandle<Self>, _: wl_output::WlOutput) {}
    fn output_destroyed(&mut self, _: &Connection, _: &QueueHandle<Self>, _: wl_output::WlOutput) {}
}

impl LayerShellHandler for AppState {
    fn closed(&mut self, _: &Connection, _: &QueueHandle<Self>, layer: &LayerSurface) {
        if let Some(s) = self.surfaces.iter().find(|s| &s.layer == layer) {
            if s.kind == SurfaceKind::Wallpaper {
                self.exit = true;
            }
        }
    }

    fn configure(
        &mut self,
        _: &Connection,
        _: &QueueHandle<Self>,
        layer: &LayerSurface,
        configure: LayerSurfaceConfigure,
        _: u32,
    ) {
        let mut target_kind = None;
        for s in &mut self.surfaces {
            if &s.layer == layer {
                if configure.new_size.0 > 0 {
                    s.width = configure.new_size.0;
                }
                if configure.new_size.1 > 0 {
                    s.height = configure.new_size.1;
                }
                s.configured = true;
                target_kind = Some(s.kind);
                break;
            }
        }
        if let Some(k) = target_kind {
            self.redraw_surface(k);
        }
    }
}

impl SeatHandler for AppState {
    fn seat_state(&mut self) -> &mut SeatState {
        &mut self.seat_state
    }
    fn new_seat(&mut self, _: &Connection, _: &QueueHandle<Self>, _: wl_seat::WlSeat) {}
    fn new_capability(
        &mut self,
        _: &Connection,
        qh: &QueueHandle<Self>,
        seat: wl_seat::WlSeat,
        capability: Capability,
    ) {
        if capability == Capability::Pointer && self.pointer.is_none() {
            self.pointer = self.seat_state.get_pointer(qh, &seat).ok();
        }
    }
    fn remove_capability(
        &mut self,
        _: &Connection,
        _: &QueueHandle<Self>,
        _: wl_seat::WlSeat,
        capability: Capability,
    ) {
        if capability == Capability::Pointer {
            if let Some(ptr) = self.pointer.take() {
                ptr.release();
            }
        }
    }
    fn remove_seat(&mut self, _: &Connection, _: &QueueHandle<Self>, _: wl_seat::WlSeat) {}
}

impl PointerHandler for AppState {
    fn pointer_frame(
        &mut self,
        _: &Connection,
        _: &QueueHandle<Self>,
        _: &wl_pointer::WlPointer,
        events: &[PointerEvent],
    ) {
        for ev in events {
            let Some(kind) = self.surface_kind_for(&ev.surface) else {
                continue;
            };
            let pos = (ev.position.0 as f32, ev.position.1 as f32);
            match ev.kind {
                PointerEventKind::Enter { .. } | PointerEventKind::Motion { .. } => {
                    if let Some(s) = self.surfaces.iter_mut().find(|s| s.kind == kind) {
                        s.hover = Some(pos);
                    }
                    if !matches!(
                        kind,
                        SurfaceKind::Wallpaper | SurfaceKind::LeftWidgets | SurfaceKind::DockStrut | SurfaceKind::Osd
                    ) {
                        self.redraw_surface(kind);
                    }
                }
                PointerEventKind::Leave { .. } => {
                    if let Some(s) = self.surfaces.iter_mut().find(|s| s.kind == kind) {
                        s.hover = None;
                    }
                    if !matches!(
                        kind,
                        SurfaceKind::Wallpaper | SurfaceKind::LeftWidgets | SurfaceKind::DockStrut | SurfaceKind::Osd
                    ) {
                        self.redraw_surface(kind);
                    }
                }
                PointerEventKind::Press { button: 272, .. } => {
                    let host_home = self.cfg.host_home.clone();
                    match kind {
                        SurfaceKind::Bar => {
                            if self.bar.handle_click(pos.0, pos.1, &host_home) {
                                self.redraw_surface(kind);
                            }
                        }
                        SurfaceKind::RightWidgets => {
                            if let Some(cmd) = self.right_widgets.handle_click(pos.0, pos.1, &host_home) {
                                self.apply_ui_command(cmd);
                            }
                        }
                        SurfaceKind::Dock => {
                            if self.dock.handle_click(pos.0, pos.1, &host_home) {
                                self.redraw_surface(kind);
                            }
                        }
                        SurfaceKind::EdgeHandle => {
                            self.apply_ui_command(UiCommand::ToggleEdgeDrawer);
                        }
                        SurfaceKind::EdgeDrawer => {
                            if let Some(cmd) = self.edge_drawer.handle_click(pos.0, pos.1) {
                                self.apply_ui_command(cmd);
                            }
                        }
                        SurfaceKind::HandheldHud => {
                            if let Some(cmd) = self.handheld.handle_hud_click(pos.0, pos.1) {
                                self.apply_ui_command(cmd);
                            }
                        }
                        SurfaceKind::HandheldHome => {
                            if let Some(cmd) = self.handheld.handle_home_click(pos.0, pos.1) {
                                self.apply_ui_command(cmd);
                            }
                        }
                        _ => {}
                    }
                }
                _ => {}
            }
        }
    }
}

impl ShmHandler for AppState {
    fn shm_state(&mut self) -> &mut Shm {
        &mut self.shm
    }
}

impl Dispatch<WpViewport, ()> for AppState {
    fn event(
        _: &mut Self,
        _: &WpViewport,
        _: <WpViewport as wayland_client::Proxy>::Event,
        _: &(),
        _: &Connection,
        _: &QueueHandle<Self>,
    ) {
    }
}

delegate_compositor!(AppState);
delegate_output!(AppState);
delegate_shm!(AppState);
delegate_seat!(AppState);
delegate_pointer!(AppState);
delegate_layer!(AppState);
delegate_registry!(AppState);
delegate_simple!(AppState, WpViewporter, 1);

impl ProvidesRegistryState for AppState {
    fn registry(&mut self) -> &mut RegistryState {
        &mut self.registry_state
    }
    registry_handlers![OutputState, SeatState];
}

fn ensure_pixmap(px: &mut Pixmap, w: u32, h: u32) {
    if px.width() != w || px.height() != h {
        if let Some(np) = Pixmap::new(w.max(1), h.max(1)) {
            *px = np;
        }
    }
}

fn spawn_surface(
    app: &mut AppState,
    kind: SurfaceKind,
    namespace: &str,
    layer_kind: Layer,
    anchor: Anchor,
    w: u32,
    h: u32,
    margin: (i32, i32, i32, i32),
    exclusive: i32,
    pass_through: bool,
) {
    let qh = app.qh.clone();
    let wl_surf = app.compositor_state.create_surface(&qh);
    if pass_through {
        if let Ok(reg) = Region::new(&app.compositor_state) {
            wl_surf.set_input_region(Some(reg.wl_region()));
        }
    }
    let viewport = if kind != SurfaceKind::DockStrut {
        app.wp_viewporter
            .get()
            .ok()
            .map(|vp| vp.get_viewport(&wl_surf, &qh, ()))
    } else {
        None
    };
    let layer = app
        .layer_shell
        .create_layer_surface(&qh, wl_surf, layer_kind, Some(namespace), None);
    layer.set_anchor(anchor);
    if w > 0 || h > 0 {
        layer.set_size(w, h);
    }
    layer.set_exclusive_zone(exclusive);
    layer.set_keyboard_interactivity(KeyboardInteractivity::None);
    layer.set_margin(margin.0, margin.1, margin.2, margin.3);
    layer.commit();

    let init_bytes = ((w.max(64)) * (h.max(64)) * 8) as usize;
    let pool = SlotPool::new(init_bytes, &app.shm).expect("create wl_shm pool");
    app.surfaces.push(ManagedSurface {
        kind,
        layer,
        viewport,
        pool,
        width: w,
        height: h,
        configured: false,
        hover: None,
        wallpaper_bytes: None,
        wallpaper_drawn: false,
        pass_through,
    });
}

fn run_dump_preview(out_dir: &Path, cfg: &LoadedConfig, scale: f32, phys_w: u32, phys_h: u32) {
    let _ = fs::create_dir_all(out_dir);
    gfx::set_ui_scale(scale);
    let telemetry = Arc::new(Mutex::new(TelemetryState::default()));
    let _tx = telemetry::spawn_worker(telemetry.clone(), cfg.host_home.clone(), true);
    let mut st = telemetry.lock().unwrap().clone();

    // Populate demo CAVA + lyrics preview if nothing is playing on host so widget preview shows full layout
    if st.media.title == "Not Playing" {
        st.media.title = "The Resistance".into();
        st.media.artist = "Skillet".into();
        st.media.len_secs = 232.0;
        st.media.pos_secs = 89.0;
        st.media.playing = true;
        st.media.lyrics = lyrics::LyricsData {
            version: 3,
            fetched_at: 0.0,
            synced: vec![
                (84.0, "Walk through the fire, walk on the water".into()),
                (89.0, "Used to be a slave, but now you are a conqueror".into()),
                (94.0, "They can take my heart, they can take my breath".into()),
            ],
            plain: vec![],
            estimated: false,
            source: "LRCLIB".into(),
        };
        for i in 0..24 {
            st.media.eq_bars[i] = 0.25 + 0.55 * (((i as f32) * 0.42).sin().abs());
            st.media.eq_peaks[i] = (st.media.eq_bars[i] + 0.10).min(1.0);
        }
    }

    let mut text = TextEngine::new();
    let mut bar = TopBar::new(cfg);
    let mut right_widgets = RightWidgets::new();
    let mut dock = Dock::new(cfg);
    let mut hh = HandheldState::new(cfg);

    let mut composite = Pixmap::new(phys_w, phys_h).unwrap();
    if let Ok(bgra) = wallpaper::render_native_wallpaper_xrgb8888(&cfg.wallpaper_path, phys_w, phys_h)
    {
        let dst = composite.data_mut();
        for (s, d) in bgra.chunks_exact(4).zip(dst.chunks_exact_mut(4)) {
            d[0] = s[2];
            d[1] = s[1];
            d[2] = s[0];
            d[3] = 255;
        }
    }

    // Also keep clean wallpaper copy for Handheld preview
    let mut hh_composite = composite.clone();

    let bar_h_px = (34.0 * scale).round() as u32;
    let mut pix_bar = Pixmap::new(phys_w, bar_h_px).unwrap();
    bar.render(&mut pix_bar, &mut text, cfg, &st, None);
    let _ = pix_bar.save_png(out_dir.join("bar.png"));
    gfx::draw_pixmap_unscaled(&mut composite, &pix_bar, 0, 0);

    let lw_px = ((LEFT_W as f32) * scale).round() as u32;
    let lh_px = ((LEFT_H as f32) * scale).round() as u32;
    let mut pix_left = Pixmap::new(lw_px, lh_px).unwrap();
    LeftWidgets::render(&mut pix_left, &mut text, cfg, &st);
    let _ = pix_left.save_png(out_dir.join("widgets-left.png"));
    gfx::draw_pixmap_unscaled(
        &mut composite,
        &pix_left,
        (20.0 * scale).round() as i32,
        (46.0 * scale).round() as i32,
    );

    let rw_px = ((RIGHT_W as f32) * scale).round() as u32;
    let rh_px = ((RIGHT_H as f32) * scale).round() as u32;
    let mut pix_right = Pixmap::new(rw_px, rh_px).unwrap();
    right_widgets.render(&mut pix_right, &mut text, cfg, &st, None);
    let _ = pix_right.save_png(out_dir.join("widgets-right.png"));
    gfx::draw_pixmap_unscaled(
        &mut composite,
        &pix_right,
        (phys_w as i32) - (rw_px as i32) - (20.0 * scale).round() as i32,
        (46.0 * scale).round() as i32,
    );

    let dw_px = ((dock.max_width as f32) * scale).round() as u32;
    let dh_px = ((dock.height as f32) * scale).round() as u32;
    let mut pix_dock = Pixmap::new(dw_px, dh_px).unwrap();
    dock.render(&mut pix_dock, &mut text, cfg, &st, None);
    let _ = pix_dock.save_png(out_dir.join("dock.png"));
    gfx::draw_pixmap_unscaled(
        &mut composite,
        &pix_dock,
        ((phys_w as i32) - (dw_px as i32)) / 2,
        (phys_h as i32) - (dh_px as i32) - (6.0 * scale).round() as i32,
    );

    // Edge Handle pill
    let hw_px = ((HANDLE_W as f32) * scale).round() as u32;
    let hh_px = ((HANDLE_H as f32) * scale).round() as u32;
    let mut pix_handle = Pixmap::new(hw_px, hh_px).unwrap();
    EdgeDrawer::render_handle(&mut pix_handle, cfg, false);
    gfx::draw_pixmap_unscaled(
        &mut composite,
        &pix_handle,
        (phys_w as i32) - (hw_px as i32),
        ((phys_h as i32) - (hh_px as i32)) / 2,
    );

    // OSD pill sample above dock
    let osd_demo = OsdState::demo(OsdKind::Volume {
        pct: st.volume_pct,
        muted: st.muted,
    });
    let ow_px = ((OSD_W as f32) * scale).round() as u32;
    let oh_px = ((OSD_H as f32) * scale).round() as u32;
    let mut pix_osd = Pixmap::new(ow_px, oh_px).unwrap();
    osd_demo.render(&mut pix_osd, &mut text, cfg);
    gfx::draw_pixmap_unscaled(
        &mut composite,
        &pix_osd,
        ((phys_w as i32) - (ow_px as i32)) / 2,
        (phys_h as i32) - (oh_px as i32) - (82.0 * scale).round() as i32,
    );

    let comp_path = out_dir.join("composite-1920x1200.png");
    let _ = composite.save_png(&comp_path);

    // Handheld Mode preview
    let mut pix_hh_home = Pixmap::new(phys_w, phys_h).unwrap();
    hh.render_home(&mut pix_hh_home, &mut text, cfg, &st, None);
    gfx::draw_pixmap_unscaled(&mut hh_composite, &pix_hh_home, 0, 0);
    let hdw_px = ((HUD_W as f32) * scale).round() as u32;
    let hdh_px = ((HUD_H as f32) * scale).round() as u32;
    let mut pix_hh_hud = Pixmap::new(hdw_px, hdh_px).unwrap();
    hh.render_hud(&mut pix_hh_hud, &mut text, cfg, &st, true, None);
    gfx::draw_pixmap_unscaled(
        &mut hh_composite,
        &pix_hh_hud,
        ((phys_w as i32) - (hdw_px as i32)) / 2,
        (8.0 * scale).round() as i32,
    );
    let hh_path = out_dir.join("handheld-1920x1200.png");
    let _ = hh_composite.save_png(&hh_path);

    println!(
        "Previews saved to {} & {} (scale={}, VmRSS: {:.1} MB)",
        comp_path.display(),
        hh_path.display(),
        scale,
        read_vm_rss_mb()
    );
}

fn read_vm_rss_mb() -> f64 {
    let raw = fs::read_to_string("/proc/self/status").unwrap_or_default();
    for line in raw.lines() {
        if let Some(rest) = line.strip_prefix("VmRSS:") {
            if let Some(kb) = rest
                .split_whitespace()
                .next()
                .and_then(|s| s.parse::<f64>().ok())
            {
                return kb / 1024.0;
            }
        }
    }
    0.0
}

fn main() {
    let opts = parse_args();
    let cfg = config::load_all();
    let (ui_scale, phys_w, phys_h) = telemetry::read_niri_output_info();
    println!(
        "[ronan-shell-rs] theme={} ({:?}) output={}x{} scale={} wallpaper={} pins={}",
        cfg.theme.id,
        cfg.theme.ui_style,
        phys_w,
        phys_h,
        ui_scale,
        cfg.wallpaper_path.display(),
        cfg.dock_pins.len()
    );

    if let Some(dir) = &opts.dump_preview {
        run_dump_preview(dir, &cfg, ui_scale, phys_w, phys_h);
        return;
    }

    let runtime_dir = PathBuf::from(
        std::env::var("XDG_RUNTIME_DIR").unwrap_or_else(|_| "/run/user/1000".into()),
    )
    .join("ronan-shell");
    let _ = fs::create_dir_all(&runtime_dir);

    let daemon_sock = if !opts.overlay && opts.only == OnlyMode::All {
        let sock_path = runtime_dir.join("daemon.sock");
        let _ = fs::remove_file(&sock_path);
        UnixListener::bind(&sock_path)
            .ok()
            .and_then(|l| {
                l.set_nonblocking(true).ok()?;
                Some(l)
            })
    } else {
        None
    };

    let telemetry = Arc::new(Mutex::new(TelemetryState::default()));
    let media_tx = telemetry::spawn_worker(telemetry.clone(), cfg.host_home.clone(), false);

    let conn = Connection::connect_to_env().expect("connect to WAYLAND_DISPLAY");
    let (globals, event_queue) = registry_queue_init(&conn).expect("registry_queue_init");
    let qh = event_queue.handle();

    let registry_state = RegistryState::new(&globals);
    let seat_state = SeatState::new(&globals, &qh);
    let output_state = OutputState::new(&globals, &qh);
    let compositor_state = CompositorState::bind(&globals, &qh).expect("wl_compositor");
    let shm = Shm::bind(&globals, &qh).expect("wl_shm");
    let layer_shell = LayerShell::bind(&globals, &qh).expect("zwlr_layer_shell_v1");
    let wp_viewporter =
        SimpleGlobal::<WpViewporter, 1>::bind(&globals, &qh).expect("wp_viewporter");

    let eff_scale = if wp_viewporter.get().is_ok() {
        ui_scale
    } else {
        1.0
    };
    gfx::set_ui_scale(eff_scale);

    let text = TextEngine::new();
    let bar = TopBar::new(&cfg);
    let right_widgets = RightWidgets::new();
    let dock = Dock::new(&cfg);
    let edge_drawer = EdgeDrawer::new();
    let handheld = HandheldState::new(&cfg);
    let osd = if opts.overlay {
        OsdState::disabled()
    } else {
        OsdState::new()
    };

    let dock_w = dock.max_width;
    let dock_h = dock.height;

    let mut app = AppState {
        registry_state,
        seat_state,
        output_state,
        compositor_state,
        shm,
        layer_shell,
        wp_viewporter,
        qh: qh.clone(),
        pointer: None,
        cfg,
        telemetry,
        media_tx,
        text,
        bar,
        right_widgets,
        dock,
        edge_drawer,
        handheld,
        osd,
        ui_scale: eff_scale,
        phys_w,
        phys_h,
        overlay: opts.overlay,
        only: opts.only,
        handheld_active: false,
        handheld_home_visible: false,
        edge_drawer_open: false,
        surfaces: Vec::new(),
        pix_bar: Pixmap::new(phys_w, (34.0 * eff_scale).round() as u32).unwrap(),
        pix_left: Pixmap::new(
            ((LEFT_W as f32) * eff_scale).round() as u32,
            ((LEFT_H as f32) * eff_scale).round() as u32,
        )
        .unwrap(),
        pix_right: Pixmap::new(
            ((RIGHT_W as f32) * eff_scale).round() as u32,
            ((RIGHT_H as f32) * eff_scale).round() as u32,
        )
        .unwrap(),
        pix_dock: Pixmap::new(
            ((dock_w as f32) * eff_scale).round() as u32,
            ((dock_h as f32) * eff_scale).round() as u32,
        )
        .unwrap(),
        pix_handle: Pixmap::new(
            ((HANDLE_W as f32) * eff_scale).round() as u32,
            ((HANDLE_H as f32) * eff_scale).round() as u32,
        )
        .unwrap(),
        pix_drawer: Pixmap::new(
            ((DRAWER_W as f32) * eff_scale).round() as u32,
            ((DRAWER_H as f32) * eff_scale).round() as u32,
        )
        .unwrap(),
        pix_hh_hud: Pixmap::new(
            ((HUD_W as f32) * eff_scale).round() as u32,
            ((HUD_H as f32) * eff_scale).round() as u32,
        )
        .unwrap(),
        pix_hh_home: Pixmap::new(phys_w, phys_h).unwrap(),
        pix_osd: Pixmap::new(
            ((OSD_W as f32) * eff_scale).round() as u32,
            ((OSD_H as f32) * eff_scale).round() as u32,
        )
        .unwrap(),
        runtime_dir: runtime_dir.clone(),
        daemon_sock,
        exit: false,
        started_at: Instant::now(),
        timeout_secs: opts.timeout_secs,
        last_slow_tick: Instant::now(),
        last_rss_log: Instant::now(),
    };

    let want_wall = !opts.no_wallpaper && matches!(opts.only, OnlyMode::All | OnlyMode::Wallpaper);
    if want_wall {
        let l = if opts.overlay {
            Layer::Overlay
        } else {
            Layer::Background
        };
        spawn_surface(
            &mut app,
            SurfaceKind::Wallpaper,
            "ronan-rs-wallpaper",
            l,
            Anchor::TOP | Anchor::BOTTOM | Anchor::LEFT | Anchor::RIGHT,
            0,
            0,
            (0, 0, 0, 0),
            -1,
            true,
        );
    }

    let start_handheld = opts.handheld || (!opts.overlay && runtime_dir.join("handheld.active").exists());
    if start_handheld {
        app.set_handheld_mode(true);
    } else {
        app.spawn_pc_surfaces();
    }

    if !opts.overlay && opts.only == OnlyMode::All {
        spawn_surface(
            &mut app,
            SurfaceKind::Osd,
            "ronan-rs-osd",
            Layer::Overlay,
            Anchor::BOTTOM,
            OSD_W,
            OSD_H,
            (0, 0, 82, 0),
            -1,
            true,
        );
    }

    let mut event_loop: EventLoop<AppState> = EventLoop::try_new().expect("calloop");
    let loop_handle = event_loop.handle();
    let wayland_source =
        smithay_client_toolkit::reexports::calloop_wayland_source::WaylandSource::new(
            conn,
            event_queue,
        );
    loop_handle
        .insert_source(wayland_source, |_, queue, state| {
            queue.dispatch_pending(state)
        })
        .expect("insert wayland source");

    if let Ok(sigs) = Signals::new(&[Signal::SIGINT, Signal::SIGTERM]) {
        let _ = loop_handle.insert_source(sigs, |_, _, state| {
            state.exit = true;
        });
    }

    let timer = Timer::from_duration(Duration::from_millis(180));
    let _ = loop_handle.insert_source(timer, |_, _, state| {
        if let Some(t) = state.timeout_secs {
            if state.started_at.elapsed() >= Duration::from_secs(t) {
                state.exit = true;
                return TimeoutAction::Drop;
            }
        }

        state.poll_daemon_socket();
        if state.osd.poll() || state.osd.dirty {
            state.osd.dirty = false;
            state.redraw_surface(SurfaceKind::Osd);
        }

        let playing = state
            .telemetry
            .lock()
            .map(|s| s.media.playing)
            .unwrap_or(false);
        if playing && !state.handheld_active {
            state.redraw_surface(SurfaceKind::RightWidgets);
        }

        if state.last_slow_tick.elapsed() >= Duration::from_secs(1) {
            state.last_slow_tick = Instant::now();
            state.sync_external_handheld_flag();
            state.redraw_all_ui();
        }

        if state.last_rss_log.elapsed() >= Duration::from_secs(15) {
            state.last_rss_log = Instant::now();
            println!("[ronan-shell-rs] VmRSS: {:.1} MB", read_vm_rss_mb());
        }

        TimeoutAction::ToDuration(Duration::from_millis(180))
    });

    println!(
        "[ronan-shell-rs] Running foreground loop (overlay={}, handheld={}, scale={}, VmRSS={:.1} MB). Press Ctrl+C to exit.",
        opts.overlay,
        app.handheld_active,
        app.ui_scale,
        read_vm_rss_mb()
    );

    while !app.exit {
        event_loop
            .dispatch(Some(Duration::from_millis(100)), &mut app)
            .expect("dispatch");
    }

    println!(
        "[ronan-shell-rs] Clean exit (VmRSS={:.1} MB).",
        read_vm_rss_mb()
    );
}
