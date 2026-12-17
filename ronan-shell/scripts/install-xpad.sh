#!/bin/sh
set -eu

cat <<'EOF' > /tmp/99-dragonrise-gamepad.rules
# Hide raw DragonRise/Microntek (0079:0006) from user/SDL2/Steam/Sober; only dragonrise-xpad (root) reads it
SUBSYSTEM=="input", KERNEL=="event*", ATTRS{idVendor}=="0079", ATTRS{idProduct}=="0006", MODE="0600", OWNER="root", GROUP="root", TAG-="uaccess", ENV{ID_INPUT}="", ENV{ID_INPUT_JOYSTICK}=""
SUBSYSTEM=="input", KERNEL=="js*", ATTRS{idVendor}=="0079", ATTRS{idProduct}=="0006", MODE="0600", OWNER="root", GROUP="root", TAG-="uaccess", ENV{ID_INPUT}="", ENV{ID_INPUT_JOYSTICK}=""
KERNEL=="hidraw*", ATTRS{idVendor}=="0079", ATTRS{idProduct}=="0006", MODE="0600", OWNER="root", GROUP="root", TAG-="uaccess"
KERNEL=="uinput", SUBSYSTEM=="misc", MODE="0660", GROUP="input", TAG+="uaccess"
EOF

cat <<'EOF' > /tmp/dragonrise-xpad.service
[Unit]
Description=DragonRise USB Joystick to Xbox 360 Controller Mapper
After=systemd-udevd.service

[Service]
ExecStart=/usr/local/bin/dragonrise-xpad
Restart=always
RestartSec=2

[Install]
WantedBy=multi-user.target
EOF

echo "Memasang dragonrise-xpad system service & udev rules..."
sudo sh -c '
  rm -f /etc/udev/rules.d/70-dragonrise-gamepad.rules &&
  install -m 644 /tmp/99-dragonrise-gamepad.rules /etc/udev/rules.d/99-dragonrise-gamepad.rules &&
  install -m 755 $HOME/.local/bin/dragonrise-xpad /usr/local/bin/dragonrise-xpad &&
  install -m 644 /tmp/dragonrise-xpad.service /etc/systemd/system/dragonrise-xpad.service &&
  udevadm control --reload-rules &&
  udevadm trigger --action=add /sys/class/hidraw/hidraw0 /sys/class/input/event4 /sys/class/input/js0 &&
  systemctl daemon-reload &&
  systemctl enable --now dragonrise-xpad.service
'
rm -f /tmp/99-dragonrise-gamepad.rules /tmp/dragonrise-xpad.service
echo ""
echo "Selesai! Cek SDL2:"
python3 - <<'PY'
import ctypes
sdl = ctypes.CDLL("libSDL2-2.0.so.0")
sdl.SDL_SetHint(b"SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", b"1")
sdl.SDL_Init(0x00000200 | 0x00002000)
n = sdl.SDL_NumJoysticks()
print("SDL_NumJoysticks:", n)
sdl.SDL_JoystickNameForIndex.restype = ctypes.c_char_p
sdl.SDL_GameControllerNameForIndex.restype = ctypes.c_char_p
for i in range(n):
    print(f"  [{i}] Joystick={sdl.SDL_JoystickNameForIndex(i)!r} isGameController={sdl.SDL_IsGameController(i)} GCName={sdl.SDL_GameControllerNameForIndex(i)!r}")
sdl.SDL_Quit()
PY
echo ""
read -p "Tekan Enter untuk menutup..." _

