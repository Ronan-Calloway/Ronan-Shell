# Ronan Shell

**Bahasa:** [English](README.md) | **Bahasa Indonesia**

Desktop shell Wayland kustom untuk **Niri**, lengkap dengan widget Cyber-HUD transparan, dock bawah dengan animasi zoom, launcher Command Deck, Handheld Mode, tema dinamis, notifikasi bawaan, serta backend eksperimental berbasis Rust murni.

---

## Mulai Cepat (`git clone` & Instalasi)

```bash
git clone https://github.com/Ronan-Calloway/Ronan-Shell.git
cd Ronan-Shell
chmod +x install.sh switch-shell-backend.sh
./install.sh
```

Saat dijalankan, `./install.sh` akan meminta pilihan backend:
- **`[1] Python (GTK3 + gtk-layer-shell)`** — **Direkomendasikan / Stabil** (fitur lengkap).
- **`[2] Rust (ronan-shell-rs)`** — **Eksperimental / WIP** (dibangun dari source via `cargo build --release`; animasi zoom dock, lirik sinkron, prioritas audio Spotify, paritas handheld mode, dan window strut masih belum lengkap atau bermasalah).

Yang disiapkan oleh `./install.sh`:
- Menyalin konfigurasi `ronan-shell`, `niri`, `waybar`, `wofi`, dan `mako` lama ke `~/.config` (direktori lama otomatis di-backup).
- Memasang preset GTK 3/4 (`gtk/` → `~/.config/gtk-3.0/settings.ini` dan `gtk-4.0/settings.ini`).
- Memasang helper Wallswitch, shared library, tema rofi, dan template `~/.config/wallswitch/config.json`.
- Memasang helper screenshot wilayah Satty ke `~/.local/bin/screenshot-region-satty` beserta desktop entry-nya.
- Membangun tema kursor XCursor animasi `Rune-Dragon-Pixel` dari sprite sheet bawaan (butuh Python `numpy` + `Pillow`).
- Melakukan mask pada `mako.service` level user (backend Python) agar daemon bawaan `ronan-notify` dapat memiliki nama D-Bus `org.freedesktop.Notifications`; backend Rust eksperimental tetap memakai Mako.
- Menerapkan tema bawaan `rayin-rpg` (tema yang sudah ada dipertahankan saat install ulang) dan mengaktifkan `ronan-shell.service`.

Jalankan atau restart service shell setelah instalasi:
```bash
systemctl --user restart ronan-shell.service
```

Ganti backend kapan saja:
```bash
./switch-shell-backend.sh python   # Direkomendasikan
./switch-shell-backend.sh rust     # Eksperimental
```

> **Catatan:** Pasang dependensi distro di bagian [Dependensi Lintas Distro](#dependensi-lintas-distro) sebelum menjalankan `./install.sh`.

---

## Tangkapan Layar (Screenshots)

| Desktop & Cyber-HUD | Command Deck (`SYS.LAUNCH`) |
| :---: | :---: |
| ![Desktop HUD](docs/screenshots/01-desktop-hud.jpg) | ![Command Deck](docs/screenshots/02-command-deck.jpg) |

| Handheld Mode (UI ala SteamOS) |
| :---: |
| ![Handheld Mode](docs/screenshots/03-handheld-mode.jpg) |

---

## Fitur Utama

- **Waybar Top Bar**: Indikator workspace, jam, monitor sistem, kecepatan jaringan, Bluetooth, volume, baterai, Quick Settings, serta **modul opsional auto-hide** (`DB`, `Nix`, `BSD`, `Kali`, `Hermes`) dengan `exec-if` sehingga nol pemborosan resource jika tidak terpasang.
- **Widget Desktop Cyber-HUD**: Panel kiri transparan (tanggal, kalender, storage, network, topologi Distrobox) dan panel kanan (reactor CPU/GPU/RAM/BAT, kontrol media, visualizer `cava`, lirik LRCLIB, daftar proses aktif).
- **Dock Bawah**: Animasi pembesaran ikon saat hover, indikator aplikasi berjalan, aplikasi tersemat, dan tombol app grid.
- **Command Deck & Wallswitch**: Launcher terpadu (`Mod+Space`), app grid layar penuh (`Mod+A`), serta carousel wallpaper & tema (`Mod+Shift+T`). Wallswitch dipasang oleh `install.sh` dan dikonfigurasi di `~/.config/wallswitch/config.json`.
- **Handheld Mode**: Antarmuka layar penuh ramah kontroler ala SteamOS (`Mod+Shift+G`).
- **Notifikasi & OSD Bawaan**: `ronan-notify` (di-host oleh `ronan-daemon.py`) menyediakan toast, inline reply, DND, dan riwayat notifikasi untuk Notification & Calendar Center. `.config/mako/config` hanya dipertahankan sebagai kompatibilitas lama; `mako.service` di-mask saat instalasi untuk mencegah konflik kepemilikan D-Bus. Backend Rust eksperimental tidak punya daemon notifikasi, jadi `switch-shell-backend.sh rust` melepas mask Mako, dan beralih kembali ke Python akan me-mask-nya lagi.
- **Ekstra Quick Settings**: Night Light (`wlsunset` atau `gammastep`), Screen Record (`wf-recorder` atau `wl-screenrec`, disimpan ke `~/Videos/rec-<timestamp>.mp4`), DND, kontrol volume/brightness/media.
- **Screenshot & Satty**: Aksi screenshot bawaan Niri (`Print`/`Ctrl+Print`/`Alt+Print`) plus `screenshot-region-satty` (desktop entry **Screenshot with Satty**) untuk ambil wilayah, anotasi, salin ke clipboard, dan simpan ke `~/Pictures/Screenshots`.
- **Tampilan, GTK & Kursor**: Installer menulis `settings.ini` GTK 3/4, membangun paket kursor animasi `Rune-Dragon-Pixel`, dan menerapkan konfigurasi `kitty` + `fastfetch` (`RONAN SHELL` ASCII). Preset GTK merujuk `Colorful-Dark-Icons` yang bersifat opsional/eksternal dan akan fallback bila tidak terpasang.
- **Idle & Lock Berbasis Konfigurasi**: Saat startup, `idle.lock_timeout`, `idle.dpms_timeout`, dan `idle.lock_before_sleep` dibaca dari `~/.config/ronan-shell/shell-settings.json` (jalur sama dengan Settings → Idle & DND) lalu diterapkan ke `swayidle`.

---

## Pintasan Keyboard (Niri)

Semua keybinding didefinisikan di `niri/config.kdl`.

### Shell & Aplikasi

| Pintasan | Fungsi |
| :--- | :--- |
| `Mod + Space` | Command Deck (`cyber-launcher`) |
| `Mod + D` | Menu Aplikasi Ronan |
| `Mod + A` | App Grid Layar Penuh |
| `Mod + P` / `Alt + Space` | Roda Radial Fly-Pie |
| `Mod + Shift + P` | Pengaturan Fly-Pie |
| `Mod + N` | Pusat Notifikasi & Kalender |
| `Mod + S` | Panel Quick Settings |
| `Mod + Shift + S` / `Mod + ,` | Pengaturan Ronan Shell |
| `Mod + Shift + T` | Carousel Tema & Wallpaper (`wallswitch carousel`) |
| `Mod + Alt + T` | Buka Galeri Tema di Pengaturan Ronan |
| `Mod + T` / `Mod + Enter` | Buka Terminal (`kitty`) |
| `Mod + E` | File Manager (`dolphin`) |
| `Mod + B` | Browser Web (`firefox`) |
| `Mod + Shift + G` | Aktif/Nonaktifkan Handheld Gaming Mode |
| `Mod + Alt + L` / `XF86ScreenSaver` | Kunci Layar (`hyprlock`, fallback `swaylock`) |
| `Mod + Shift + E` | Keluar dari Sesi Niri |
| `Mod + Shift + /` | Tampilkan Overlay Hotkey Niri |

### Jendela & Workspace

| Pintasan | Fungsi |
| :--- | :--- |
| `Mod + Q` | Tutup jendela yang fokus |
| `Mod + O` | Toggle Overview |
| `Mod + Arah` atau `Mod + H/J/K/L` | Fokus jendela/kolom (kiri/bawah/atas/kanan) |
| `Mod + Shift + Arah` atau `Mod + Shift + H/J/K/L` | Pindahkan jendela/kolom (kiri/bawah/atas/kanan) |
| `Mod + R` | Ganti preset lebar kolom |
| `Mod + F` | Maksimalkan kolom |
| `Mod + Shift + F` / `F11` | Toggle fullscreen |
| `Mod + V` | Toggle jendela floating |
| `Mod + C` | Pusatkan kolom |
| `Mod + -` / `Mod + =` | Ubah lebar kolom −10% / +10% |
| `Mod + Shift + -` / `Mod + Shift + =` | Ubah tinggi jendela −10% / +10% |
| `Mod + [` / `Mod + ]` | Consume / expel jendela dalam kolom |
| `Mod + W` | Toggle split kolom / tabbed stack |
| `Mod + 1` … `Mod + 9` | Pindah ke workspace 1–9 |
| `Mod + Shift + 1` … `Mod + Shift + 9` | Pindahkan kolom ke workspace 1–9 |
| `Mod + Wheel Scroll` | Scroll workspace turun / naik |

### Screenshot, Media & Hardware

| Pintasan | Fungsi |
| :--- | :--- |
| `Print` | Screenshot area via UI screenshot Niri |
| `Ctrl + Print` | Screenshot seluruh layar |
| `Alt + Print` | Screenshot jendela |
| `XF86AudioRaiseVolume` / `LowerVolume` / `Mute` | Kontrol volume + OSD (`osd-ctl.sh`) |
| `XF86MonBrightnessUp` / `Down` | Kontrol brightness + OSD |
| `XF86AudioPlay` / `Next` / `Prev` | Kontrol media via `playerctl` |

> Anotasi wilayah Satty tersedia dari app launcher (**Screenshot with Satty**) atau dengan menjalankan `screenshot-region-satty`; secara default tidak di-bind ke tombol Niri.

---

## Struktur Repositori

```text
.
├── install.sh                 # Installer interaktif (Python / Rust) + config/kursor/GTK/wallswitch/Satty
├── switch-shell-backend.sh    # Ganti backend antara python dan rust
├── ronan-shell.service        # Unit systemd user service
├── ronan-shell/               # Skrip shell Python utama, aset (termasuk sprite sheet kursor), tema, settings
├── ronan-shell-rs/            # Shell Wayland Rust murni (eksperimental)
├── niri/                      # Konfigurasi compositor Niri (keybind, layer, aturan blur)
├── waybar/                    # Konfigurasi Waybar (auto-detect exec-if) & CSS
├── wofi/                      # Styling Wofi
├── mako/                      # Konfigurasi Mako lama (service di-mask; ronan-notify yang aktif)
├── wallswitch/                # CLI/carousel Wallswitch, shared lib, tema rofi, template konfigurasi
├── gtk/                       # Preset settings.ini GTK 3 / GTK 4
├── kitty/                     # Tema warna & layout terminal Kitty
├── fastfetch/                 # Konfigurasi Fastfetch & logo ASCII RONAN SHELL
└── docs/screenshots/          # Screenshot dokumentasi README
```

---

## Dependensi Lintas Distro

Komponen inti:
- **Compositor & desktop shell**: `niri`, `waybar`, `wofi`, `swaybg`, `swayidle`, `hyprlock` (atau `swaylock` sebagai fallback lock)
- **Stack Python GTK**: `python3`, `PyGObject` (`gi`), `gtk3`, `gtk-layer-shell`, `gtk4` (carousel Wallswitch; `gtk4-layer-shell` opsional untuk mode overlay layar penuh), `pycairo`, `Pillow`, `numpy` (build kursor)
- **Audio, media & hardware**: `cava`, `playerctl`, `wireplumber` (`wpctl`), `brightnessctl`
- **Screenshot & clipboard**: `grim`, `slurp`, `wl-clipboard` (`wl-copy`/`wl-paste`), `satty`
- **Tools Quick Settings**: `wlsunset` (atau `gammastep`) untuk Night Light, `wf-recorder` (atau `wl-screenrec`) untuk Screen Record
- **Tools wallpaper**: `imagemagick` (`magick`) untuk thumbnail/backdrop Wallswitch; `rofi` opsional untuk picker daftar Wallswitch
- **Terminal & font**: `kitty`, `fastfetch`, `JetBrainsMono Nerd Font`
- **Notifikasi**: `ronan-notify` bawaan tidak membutuhkan daemon eksternal; `mako` **tidak** wajib dan service-nya di-mask. `notify-send` (`libnotify`) opsional untuk skrip.
- **Opsional**: `cliphist` riwayat clipboard, `rofi` picker aplikasi/wallpaper, `dolphin` (bind `Mod+E`), `firefox` (bind `Mod+B`), toolchain Rust (`rust`, `cargo`) hanya untuk backend eksperimental.

### Arch Linux / CachyOS
```bash
sudo pacman -S --needed niri waybar wofi swaybg swayidle hyprlock \
  kitty fastfetch python python-gobject python-cairo python-pillow python-numpy \
  gtk3 gtk4 gtk-layer-shell cava playerctl wireplumber brightnessctl \
  grim slurp wl-clipboard satty wlsunset wf-recorder imagemagick \
  ttf-jetbrains-mono-nerd
# Opsional: rofi libnotify cliphist swaylock
# Opsional untuk backend Rust:
sudo pacman -S --needed rust
```

### Fedora
```bash
sudo dnf install niri waybar wofi swaybg swayidle hyprlock \
  kitty fastfetch python3 python3-gobject python3-cairo python3-pillow python3-numpy \
  gtk3 gtk4 gtk-layer-shell cava playerctl wireplumber brightnessctl \
  grim slurp wl-clipboard satty wlsunset wf-recorder ImageMagick
# Pasang JetBrainsMono Nerd Font manual ke ~/.local/share/fonts atau via COPR
# Opsional: rofi libnotify cliphist swaylock
# Opsional untuk backend Rust:
sudo dnf install rust cargo
```
*Beberapa paket (mis. `niri`, `satty`, `wlsunset`, `wf-recorder`) mungkin butuh rilis Fedora lebih baru, COPR, atau build dari source.*

### Ubuntu / Debian (24.04+ / Testing/Sid)
```bash
sudo apt update && sudo apt install -y niri waybar wofi swaybg swayidle \
  hyprlock kitty fastfetch python3 python3-gi python3-gi-cairo python3-pil python3-numpy \
  gir1.2-gtk-3.0 gir1.2-gtk-4.0 gir1.2-gtklayershell-0.1 \
  cava playerctl wireplumber brightnessctl grim slurp wl-clipboard satty \
  wlsunset wf-recorder imagemagick rofi
# Opsional: libnotify-bin cliphist swaylock
# Opsional untuk backend Rust:
sudo apt install -y cargo rustc
```
*Pada rilis Ubuntu/Debian lama, `niri`, `fastfetch`, `satty`, `wlsunset`, `wf-recorder`, dan `gtk-layer-shell` mungkin perlu rilis lebih baru, PPA, atau build dari source.*

### openSUSE Tumbleweed
```bash
sudo zypper install niri waybar wofi swaybg swayidle hyprlock kitty fastfetch \
  python3-gobject python3-gobject-Gdk python3-pycairo python3-Pillow python3-numpy \
  gtk3 gtk4 typelib-1_0-GtkLayerShell-0_1 cava playerctl wireplumber brightnessctl \
  grim slurp wl-clipboard satty wlsunset wf-recorder ImageMagick rofi
# Opsional untuk backend Rust:
sudo zypper install rust cargo
```

### Void Linux
```bash
sudo xbps-install -S niri Waybar wofi swaybg swayidle hyprlock kitty fastfetch \
  python3 python3-gobject python3-cairo python3-Pillow python3-numpy gtk+3 gtk4 gtk-layer-shell \
  cava playerctl wireplumber brightnessctl grim slurp wl-clipboard \
  satty wlsunset wf-recorder ImageMagick rofi nerd-fonts-symbols-ttf
# Opsional untuk backend Rust:
sudo xbps-install -S rust cargo
```

### Alpine Linux
```bash
sudo apk add niri waybar wofi swaybg swayidle hyprlock kitty fastfetch \
  python3 py3-gobject3 py3-cairo py3-pillow py3-numpy gtk+3.0 gtk4.0 gtk-layer-shell \
  cava playerctl wireplumber brightnessctl grim slurp wl-clipboard \
  satty wlsunset wf-recorder imagemagick rofi font-jetbrains-mono-nerd
# Opsional untuk backend Rust:
sudo apk add rust cargo
```
*Beberapa paket berada di repo Alpine `community`/`testing`; aktifkan repo tersebut jika belum tersedia.*

### Gentoo
Pastikan USE flag `wayland`, `X` (jika perlu), dan `introspection` aktif bila relevan:
```bash
sudo emerge -av gui-wm/niri gui-apps/waybar gui-apps/wofi gui-apps/swaybg gui-apps/swayidle \
  x11-terms/kitty app-misc/fastfetch dev-python/pygobject dev-python/pycairo \
  dev-python/pillow dev-python/numpy gui-libs/gtk-layer-shell media-sound/cava \
  media-sound/playerctl media-video/wireplumber app-misc/brightnessctl \
  gui-apps/grim gui-apps/slurp gui-apps/wl-clipboard media-gfx/imagemagick \
  gui-apps/wlsunset gui-apps/wf-recorder x11-misc/rofi
# hyprlock / satty mungkin ada di overlay seperti GURU; opsional: gui-apps/mako
# Opsional untuk backend Rust:
sudo emerge -av dev-lang/rust
```

### NixOS / Nix
Tambahkan paket ke `environment.systemPackages` (atau `home.packages`) dan aktifkan `programs.niri.enable = true;`:
```nix
environment.systemPackages = with pkgs; [
  waybar wofi swaybg swayidle hyprlock kitty fastfetch
  (python3.withPackages (ps: with ps; [ pygobject3 pycairo pillow numpy ]))
  gtk3 gtk4 gtk-layer-shell cava playerctl wireplumber brightnessctl
  grim slurp wl-clipboard satty wlsunset wf-recorder imagemagick rofi
  nerd-fonts.jetbrains-mono
];
```
*(Pastikan `gobject-introspection` / `wrapGAppsHook` tersedia di environment shell agar typelib `GtkLayerShell` dapat terbaca.)*

---

## Troubleshooting Umum

- **Shell tidak muncul / widget kosong setelah login**
  Periksa status service dan log:
  ```bash
  systemctl --user status ronan-shell.service
  ls -la "$XDG_RUNTIME_DIR/ronan-shell/"
  cat "$XDG_RUNTIME_DIR/ronan-shell/init.log"
  cat "$XDG_RUNTIME_DIR/ronan-shell/ronan-daemon.log"
  ```
- **`ValueError: Namespace GtkLayerShell not available`**
  Typelib GObject introspection untuk `gtk-layer-shell` belum terpasang. Pasang paket `gtk-layer-shell` / `gir1.2-gtklayershell-0.1` / `typelib-1_0-GtkLayerShell-0_1` sesuai distro Anda.
- **Notifikasi tidak muncul / konflik Mako**
  Backend Python memakai `ronan-notify` bawaan di dalam `ronan-shell.service`, dan `./install.sh` melakukan mask pada `mako.service`. Backend Rust sengaja memakai Mako. Periksa pemilik bus dengan:
  ```bash
  busctl --user status org.freedesktop.Notifications
  systemctl --user is-enabled mako.service   # harusnya: masked
  ```
  Jika pemiliknya masih `mako`, hentikan dengan `systemctl --user stop mako.service` lalu restart `ronan-shell.service`. Status DND tersimpan di `$XDG_RUNTIME_DIR/ronan-shell/dnd.state`; riwayat di `$XDG_RUNTIME_DIR/ronan-shell/notifications.json`.
- **Tile Night Light atau Screen Record bertuliskan `Unavailable`**
  Pasang `wlsunset` atau `gammastep` untuk Night Light, dan `wf-recorder` atau `wl-screenrec` untuk Screen Record, pastikan tersedia di `PATH` sesi user (mis. `~/.local/bin`). Hasil rekaman disimpan ke `~/Videos/rec-<timestamp>.mp4`.
- **Wallpaper tidak tampil (layar hitam/abu-abu) / Wallswitch kosong**
  Preset tema mengarah ke wallpaper seperti `~/Pictures/Wallpapers/07-skybound-duo.png` dan `~/Pictures/moonlit-pack-4k.png`; aset wallpaper berukuran besar tidak dibundel. Taruh gambar di `~/Pictures/Wallpapers` lalu pilih lewat Wallswitch (`Mod+Shift+T`), kemudian sesuaikan/pasangkan tema di Pengaturan Ronan. Cek konfigurasi Wallswitch efektif dengan `wallswitch config`; edit `~/.config/wallswitch/config.json` bila folder wallpaper Anda berbeda. `imagemagick` dibutuhkan untuk thumbnail/blur; `rofi` opsional untuk picker daftar (carousel GTK4 tetap jalan tanpanya).
- **Helper screenshot Satty gagal**
  Pastikan `grim`, `slurp`, `satty`, dan `wl-clipboard` (`wl-copy`) terpasang. Jalankan `screenshot-region-satty` dari terminal atau pilih **Screenshot with Satty** dari launcher. Log dan hasil: `~/.local/state/satty-screenshot.log`, gambar tersimpan di `~/Pictures/Screenshots`. Bind `Print` Niri memakai UI screenshot native Niri.
- **Kursor atau gaya GTK tidak muncul**
  `./install.sh` membangun ulang kursor `Rune-Dragon-Pixel` dari `ronan-shell/assets/rune-dragon-cursor-sheet.jpg`; butuh `python-numpy` dan `python-pillow`. Build manual dengan:
  ```bash
  python3 ~/.config/ronan-shell/scripts/build-rune-dragon-cursor.py
  ```
  Pengaturan GTK ditulis ke `~/.config/gtk-3.0/settings.ini` dan `~/.config/gtk-4.0/settings.ini`. Preset merujuk tema ikon `Colorful-Dark-Icons`; pasang paket tersebut atau ubah `gtk-icon-theme-name` bila tidak tersedia.
- **Timer idle / lock screen tidak sesuai Settings**
  Timeout dibaca dari `~/.config/ronan-shell/shell-settings.json` (`idle.lock_timeout`, `idle.dpms_timeout`, `idle.lock_before_sleep`) baik saat login maupun saat diubah di Settings → Idle & DND. Pastikan `swayidle` dan `hyprlock` (atau `swaylock`) terpasang; cek perintah berjalan dengan `pgrep -a swayidle`.
- **Tombol `DB`, `Nix`, `BSD`, `Kali`, atau `Hermes` di bar atas tidak muncul**
  Ini normal. Waybar memakai `exec-if` untuk menyembunyikan modul tersebut secara otomatis (dan tidak menjalankan skripnya) jika `distrobox`, `nix`, `bsdctl`, entri desktop Kali, atau `~/.hermes` tidak ada di sistem Anda.
- **Visualizer audio (`cava`) atau lirik tidak bergerak**
  Pastikan `cava` dan `playerctl` terpasang, serta pemutar media berbasis MPRIS (misalnya Spotify atau browser) sedang berjalan.
- **Bermasalah saat mencoba backend Rust eksperimental (`ronan-shell-rs`)**
  Kembalikan ke backend Python stabil kapan saja dengan:
  ```bash
  ./switch-shell-backend.sh python
  ```

---

## Lisensi

Dirilis di bawah lisensi **GNU General Public License v3.0 or later** (`GPL-3.0-or-later`). Lihat [LICENSE](LICENSE) untuk detail lengkapnya.
