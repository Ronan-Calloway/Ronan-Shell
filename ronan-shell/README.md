# Ronan Shell

Wayland shell skeleton for niri. Components are deliberately independent:

- Waybar: top bar and status modules
- Wofi: icon-enabled application launcher
- Mako: notification daemon/source for the future Quick Settings stack
- nwg-dock + nwg-drawer: existing Wayland dock/app-grid base
- swaybg: wallpaper handler
- `scripts/`: placeholders for the Python/GTK/gtk-layer-shell launcher, center popup, and Quick Settings popup

Palette: Catppuccin Mocha. Niri 26.04 native `background-effect { blur true }` rules are reserved for the layer-shell surfaces once their namespaces are known.
