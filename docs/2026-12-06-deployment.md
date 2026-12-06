# MMIC v5.0 deployment

How v5.0 runs on the Masjid's signage PC. It replaced the Raspberry Pi 3B used by v4 with an Intel NUC. The same steps work on any x86-64 Debian machine.

## Overview

| Item | Value |
|---|---|
| Hardware | Intel NUC (x86-64) |
| OS | Debian 13 "Trixie" (originally installed as Debian 12) |
| Desktop | XFCE on X11, autologin via LightDM |
| App folder | `/opt/mmic`, owned by the `mmic` user |
| Screen | Portrait TV (1080x1920) showing `http://localhost:5000/v` |

The setup has two separate parts:

1. **Flask app** (`mmic.service`): a system service that starts at boot, before the desktop.
2. **Chromium kiosk** (`mmic-kiosk.service`): opens the screen page once the XFCE desktop is ready.

They are kept apart on purpose. The app has to be running before the browser loads, and the kiosk can be restarted without touching the app.

## 1. Install the app

```bash
sudo apt install -y python3 python3-venv python3-pip git
sudo git clone https://github.com/mmicoldham/mmic.git /opt/mmic
sudo chown -R mmic:mmic /opt/mmic
cd /opt/mmic

python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt

cp .env.example .env && chmod 600 .env      # set MMIC_ADMIN_PASSWORD and MMIC_SECRET_KEY
cp data/config.example.json data/config.json
```

The `mmic` user is the desktop autologin user as well. If it doesn't exist yet, create it as a normal user with `sudo adduser mmic`.

Always build a fresh virtualenv on the machine itself. A `.venv` copied from a Raspberry Pi contains ARM binaries and won't run.

Before setting up the service, run the app once by hand:

```bash
.venv/bin/python main.py
# in another terminal: curl -I http://localhost:5000/v   → HTTP 200
```

## 2. Flask app service

Copy `mmic.service` from the repo to `/etc/systemd/system/mmic.service`:

```ini
[Unit]
Description=MMIC v5.0 digital signage Flask app
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=mmic
Group=mmic
WorkingDirectory=/opt/mmic
ExecStart=/opt/mmic/.venv/bin/python /opt/mmic/main.py
Restart=always
RestartSec=3
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
```

- `WorkingDirectory` is required because the app reads `data/` and `static/` using relative paths.
- `multi-user.target` starts the app before, and independently of, the desktop.

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now mmic
curl -I http://localhost:5000/v   # → HTTP 200
```

## 3. Desktop

- **XFCE on X11**, not GNOME/Wayland. Remote desktop tools such as RealVNC need X11.
- **Autologin:** in `/etc/lightdm/lightdm.conf`, under `[Seat:*]`:
  ```ini
  autologin-user=mmic
  user-session=xfce
  ```
- **Portrait rotation:** XFCE *Settings → Display → Rotation*, or `xrandr --output <connector> --rotate right`. Run `xrandr` to find the connector name, and choose `left` or `right` to match how the TV is mounted.
- **No screen blanking:** create `/etc/X11/xorg.conf.d/10-nodpms.conf`:
  ```
  Section "ServerFlags"
    Option "BlankTime" "0"
    Option "StandbyTime" "0"
    Option "SuspendTime" "0"
    Option "OffTime" "0"
  EndSection
  ```
  Also turn off the XFCE screensaver and power management.

## 4. Chromium kiosk

Chromium needs the live X session, which a system service can't reach directly. The kiosk is therefore a **user service** that XFCE starts at login, plus a small **system wrapper** so it can be controlled with `sudo systemctl`.

**User service:** `/home/mmic/.config/systemd/user/mmic-kiosk.service`

```ini
[Unit]
Description=MMIC Kiosk (Chromium)

[Service]
Type=simple
Environment=DISPLAY=:0
Environment=XAUTHORITY=/home/mmic/.Xauthority
ExecStartPre=/bin/bash -c 'until DISPLAY=:0 XAUTHORITY=/home/mmic/.Xauthority xset q &>/dev/null; do sleep 1; done'
ExecStartPre=-/usr/bin/pkill -x chromium
ExecStart=/usr/bin/chromium --kiosk --incognito --noerrdialogs --disable-infobars --disable-session-crashed-bubble --disable-restore-session-state --hide-scrollbars http://localhost:5000/v
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
```

- The `xset q` loop waits until X11 is actually ready, instead of sleeping for a fixed time.
- To show the horizontal screen instead, use `http://localhost:5000/`.

```bash
systemctl --user daemon-reload
systemctl --user enable mmic-kiosk
```

**XFCE autostart:** `/home/mmic/.config/autostart/mmic-kiosk.desktop`. XFCE doesn't activate `graphical-session.target`, so the login itself has to start the kiosk:

```ini
[Desktop Entry]
Type=Application
Name=MMIC Kiosk
Exec=systemctl --user start mmic-kiosk
X-GNOME-Autostart-enabled=true
```

**System wrapper:** `/etc/systemd/system/mmic-kiosk.service`. Replace `1000` with the output of `id -u mmic`.

```ini
[Unit]
Description=MMIC Kiosk (Chromium) - system wrapper
After=graphical.target

[Service]
Type=forking
User=mmic
Environment=XDG_RUNTIME_DIR=/run/user/1000
ExecStart=/bin/systemctl --user start mmic-kiosk
ExecStop=/bin/systemctl --user stop mmic-kiosk
RemainAfterExit=yes

[Install]
WantedBy=graphical.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable mmic-kiosk
```

### Boot order

1. systemd starts the Flask app (`multi-user.target`).
2. LightDM logs `mmic` in to XFCE.
3. XFCE autostart runs `systemctl --user start mmic-kiosk`.
4. The kiosk waits for X11, closes any leftover Chromium, then opens the screen page.

## 5. Machine settings

- **BIOS:** turn on power-on after power loss, so the screen comes back by itself after a power cut. Turn off sleep and suspend.
- **Updates:** run unattended-upgrades for security updates only, with an automatic reboot at 03:00 if one is needed (`/etc/apt/apt.conf.d/50unattended-upgrades`).
- **Remote access** (optional): RealVNC Connect in service mode (`vncserver-x11-serviced`) shows the live `:0` session. It needs a licence key before port 5900 opens.

## 6. Day-to-day operation

| Task | Command |
|---|---|
| App status / restart | `sudo systemctl status mmic` / `sudo systemctl restart mmic` |
| App logs | `journalctl -u mmic -f` |
| Kiosk status / restart | `sudo systemctl status mmic-kiosk` / `sudo systemctl restart mmic-kiosk` |
| Kiosk logs | `journalctl --user -u mmic-kiosk -f` |
| Restart both | `sudo systemctl restart mmic && sudo systemctl restart mmic-kiosk` |

- Changes made in the admin panel (`/admin`) take effect straight away, and the screens reload on their own. No restart is needed.
- Restart `mmic` after editing `data/config.json`, the prayer-times CSV or a template by hand. The app loads these once at start-up.
- Update the code from GitHub:
  ```bash
  cd /opt/mmic && git pull && .venv/bin/pip install -r requirements.txt && sudo systemctl restart mmic
  ```

## Troubleshooting

| Symptom | Check |
|---|---|
| Screen shows an error or "can't connect" | `journalctl -u mmic -n 50`: look for a missing module, or a missing `data/config.json` or `.env` |
| Can't log in to `/admin` | `.env` is missing or has no `MMIC_ADMIN_PASSWORD`, so admin login is switched off |
| Kiosk doesn't appear after boot | `journalctl --user -u mmic-kiosk`: check that autologin happened and that the `xset` loop finished |
| Chromium keeps crashing | `pkill chromium`, then `sudo systemctl restart mmic-kiosk` |
| Screen goes blank after a while | Check `10-nodpms.conf` and the XFCE power-management settings |
| Logs show `GET /` many times a second | Reload loop. Make sure you have the clock-change fix (v5.0 or later) |
