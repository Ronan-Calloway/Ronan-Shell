# Ronan Shell

**Bahasa:** [English](README.md) | **Bahasa Indonesia**

Desktop shell Wayland kustom untuk **Niri**, lengkap dengan widget Cyber-HUD transparan, dock bawah dengan animasi zoom, launcher Command Deck, Handheld Mode, tema dinamis, serta backend eksperimental berbasis Rust murni.

---

## Mulai Cepat (`git clone` & Instalasi)

```bash
git clone https://github.com/Ronan-Calloway/Ronan-Shell.git
cd Ronan-Shell
chmod +x install.sh switch-shell-backend.sh
./install.sh
```

Saat dijalankan, `./install.sh` akan meminta Anda memilih backend:
- **`[1] Python (GTK3 + gtk-layer-shell)`** — **Direkomendasikan / Stabil** (fitur lengkap).
- **`[2] Rust (ronan-shell-rs)`** — **Eksperimental / WIP** (dibangun dari source via `cargo build --release`; beberapa fitur seperti animasi zoom dock, lirik sinkron, prioritas audio Spotify, paritas handheld mode, dan window strut masih belum lengkap atau bermasalah).

Jalankan atau restart service setelah instalasi selesai:
```bash
systemctl --user restart ronan-shell.service
```

Ganti backend kapan saja:
```bash
./switch-shell-backend.sh python   # Direkomendasikan
./switch-shell-backend.sh rust     # Eksperimental
```

> **Catatan:** Pastikan dependensi untuk distro Anda (ada di bagian [Dependensi Lintas Distro](#dependensi-lintas-distro) di bawah) sudah terpasang sebelum menjalankan `./install.sh`.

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
- **Command Deck & Wallswitch**: Launcher terpadu dengan preview desktop langsung serta pemilih wallpaper (`Mod+Space`, `Mod+Shift+T`).
- **Handheld Mode**: Antarmuka layar penuh ramah kontroler ala SteamOS (`Mod+Shift+G`).
- **Popup, Notifikasi & OSD**: Control Center, Quick Settings, OSD volume/brightness, dan notifikasi Mako.
- **Terminal**: Konfigurasi warna `kitty.conf` serasi dan logo ASCII `RONAN SHELL` untuk `fastfetch`.

---

## Pintasan Keyboard (Niri)

| Pintasan | Fungsi |
| :--- | :--- |
| `Mod + Space` | Command Deck (`cyber-launcher`) |
| `Mod + D` | Menu Aplikasi Ronan |
| `Mod + A` | App Grid Layar Penuh |
| `Mod + P` / `Alt + Space` | Roda Radial Fly-Pie |
| `Mod + N` | Pusat Notifikasi & Kalender |
| `Mod + S` | Panel Quick Settings |
| `Mod + Shift + S` / `Mod + ,` | Pengaturan Ronan Shell |
| `Mod + Shift + T` | Galeri Wallpaper & Tema (`wallswitch`) |
| `Mod + Shift + G` | Aktif/Nonaktifkan Handheld Gaming Mode |
| `Mod + Alt + L` | Kunci Layar |

---

## Struktur Repositori

```text
.
├── install.sh                 # Skrip instalasi interaktif (English, pilih Python / Rust)
├── switch-shell-backend.sh    # Ganti backend antara python dan rust
├── ronan-shell.service        # Unit systemd user service
├── ronan-shell/               # Skrip shell Python utama, aset, dan tema
├── ronan-shell-rs/            # Shell Wayland Rust murni (eksperimental)
├── niri/                      # Konfigurasi compositor Niri
├── waybar/                    # Konfigurasi Waybar (auto-detect exec-if) & CSS
├── wofi/                      # Tema Wofi
├── mako/                      # Konfigurasi daemon notifikasi
├── kitty/                     # Tema warna terminal Kitty
├── fastfetch/                 # Konfigurasi Fastfetch & logo ASCII RONAN SHELL
└── docs/screenshots/          # Screenshot dokumentasi README
```

---

## Dependensi Lintas Distro

Komponen inti yang dibutuhkan di semua distro:
- **Compositor & utilitas Wayland**: `niri`, `waybar`, `wofi`, `mako`, `swaybg`, `swayidle`
- **Stack Python GTK3**: `python3`, `PyGObject` (`gi`), `gtk3`, `gtk-layer-shell`, `pycairo`, `Pillow`
- **Audio, Media & Hardware**: `cava`, `playerctl`, `wireplumber` (`wpctl`), `brightnessctl`, `grim`, `slurp`, `wl-clipboard`
- **Terminal & Font**: `kitty`, `fastfetch`, `JetBrainsMono Nerd Font`
- **Opsional (hanya jika memilih backend Rust)**: `rust`, `cargo`

### Arch Linux / CachyOS
```bash
sudo pacman -S --needed niri waybar wofi mako swaybg swayidle kitty fastfetch \
  python python-gobject python-cairo python-pillow gtk3 gtk-layer-shell \
  cava playerctl wireplumber brightnessctl grim slurp wl-clipboard \
  ttf-jetbrains-mono-nerd
# Opsional untuk backend Rust:
sudo pacman -S --needed rust
```

### Fedora
```bash
sudo dnf install niri waybar wofi mako swaybg swayidle kitty fastfetch \
  python3 python3-gobject python3-cairo python3-pillow gtk3 gtk-layer-shell \
  cava playerctl wireplumber brightnessctl grim slurp wl-clipboard
# Pasang JetBrainsMono Nerd Font secara manual ke ~/.local/share/fonts atau via COPR
# Opsional untuk backend Rust:
sudo dnf install rust cargo
```

### Ubuntu / Debian (24.04+ / Testing/Sid)
```bash
sudo apt update && sudo apt install -y waybar wofi mako-notifier swaybg swayidle kitty \
  python3 python3-gi python3-gi-cairo python3-pil gir1.2-gtk-3.0 gir1.2-gtklayershell-0.1 \
  cava playerctl wireplumber brightnessctl grim slurp wl-clipboard
# Catatan: Pada rilis Ubuntu/Debian lama, niri dan fastfetch mungkin perlu build dari source
# atau dipasang melalui PPA / rilisan GitHub.
# Opsional untuk backend Rust:
sudo apt install -y cargo rustc
```

### openSUSE Tumbleweed
```bash
sudo zypper install niri waybar wofi mako swaybg swayidle kitty fastfetch \
  python3-gobject python3-gobject-Gdk python3-pycairo python3-Pillow \
  gtk3 typelib-1_0-GtkLayerShell-0_1 cava playerctl wireplumber brightnessctl \
  grim slurp wl-clipboard
# Opsional untuk backend Rust:
sudo zypper install rust cargo
```

### Void Linux
```bash
sudo xbps-install -S niri Waybar wofi mako swaybg swayidle kitty fastfetch \
  python3 python3-gobject python3-cairo python3-Pillow gtk+3 gtk-layer-shell \
  cava playerctl wireplumber brightnessctl grim slurp wl-clipboard \
  nerd-fonts-symbols-ttf
# Opsional untuk backend Rust:
sudo xbps-install -S rust cargo
```

### Alpine Linux
```bash
sudo apk add niri waybar wofi mako swaybg swayidle kitty fastfetch \
  python3 py3-gobject3 py3-cairo py3-pillow gtk+3.0 gtk-layer-shell \
  cava playerctl wireplumber brightnessctl grim slurp wl-clipboard \
  font-jetbrains-mono-nerd
# Opsional untuk backend Rust:
sudo apk add rust cargo
```

### Gentoo
Pastikan USE flag `wayland` dan `introspection` aktif jika diperlukan:
```bash
sudo emerge -av gui-wm/niri gui-apps/waybar gui-apps/wofi gui-apps/mako \
  gui-apps/swaybg gui-apps/swayidle x11-terms/kitty app-misc/fastfetch \
  dev-python/pygobject dev-python/pycairo dev-python/pillow \
  gui-libs/gtk-layer-shell media-sound/cava media-sound/playerctl \
  media-video/wireplumber app-misc/brightnessctl gui-apps/grim gui-apps/slurp \
  gui-apps/wl-clipboard
# Opsional untuk backend Rust:
sudo emerge -av dev-lang/rust
```

### NixOS / Nix
Tambahkan paket berikut ke `environment.systemPackages` (atau `home.packages`) dan aktifkan `programs.niri.enable = true;`:
```nix
environment.systemPackages = with pkgs; [
  waybar wofi mako swaybg swayidle kitty fastfetch
  (python3.withPackages (ps: with ps; [ pygobject3 pycairo pillow ]))
  gtk3 gtk-layer-shell cava playerctl wireplumber brightnessctl
  grim slurp wl-clipboard nerd-fonts.jetbrains-mono
];
```
*(Pastikan `gobject-introspection` / `wrapGAppsHook` tersedia agar typelib `GtkLayerShell` dapat terbaca.)*

---

## Troubleshooting Umum

- **Shell tidak muncul / widget kosong setelah login**
  Periksa status service dan log runtime:
  ```bash
  systemctl --user status ronan-shell.service
  ls -la "$XDG_RUNTIME_DIR/ronan-shell/"
  cat "$XDG_RUNTIME_DIR/ronan-shell/ronan-daemon.log"
  ```
- **`ValueError: Namespace GtkLayerShell not available`**
  Typelib GObject introspection untuk `gtk-layer-shell` belum terpasang. Pasang paket `gtk-layer-shell` / `gir1.2-gtklayershell-0.1` / `typelib-1_0-GtkLayerShell-0_1` sesuai distro Anda.
- **Wallpaper tidak tampil (layar hitam/abu-abu)**
  Path bawaan tema mengarah ke `~/Pictures/Wallpapers/...`. Taruh wallpaper Anda di sana atau buka Command Deck (`Mod+Space` -> `WALLPAPERS`) / `wallswitch` (`Mod+Shift+T`) untuk memilih gambar yang sudah ada.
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

