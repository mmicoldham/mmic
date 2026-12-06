# MMIC Screen
![image](https://user-images.githubusercontent.com/84813634/210011751-01538faf-ce57-4f00-a13c-79a5e87b73c4.png)

This is a Python-based HTML site that displays the prayer timetable for a local Masjid. It ~~scrapes timetable data from another website and~~ is intended to be displayed on the Masjid's TV screens.

The project has been created and maintained by: (https://github.com/mdukasa)

## Versions

- **v5.0** (current, `main`) – offline-capable Flask app with an admin panel for slides and prayer times, live updates to the screens, a vertical display at `/v`, and a phone-friendly admin page.
- **v4.1 and earlier** – the original version, kept unchanged on the [`v4`](../../tree/v4) branch and the `4.1` release.

## Running v5 onwards

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env                              # set the admin password and secret key
cp data/config.example.json data/config.json
.venv/bin/python main.py                          # http://localhost:5000  (/v vertical, /admin)
```

Prayer times come from `static/DS-MMIC-2026-UC.csv`. Slide images uploaded in the admin panel go to `static/assets/`. See [docs/2026-12-06-deployment.md](docs/2026-12-06-deployment.md) for how it runs on the Masjid's NUC (systemd service + Chromium kiosk).
