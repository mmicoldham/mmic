# بسم الله الرحمن الرحيم

# -*- coding: utf-8 -*-
from gevent import monkey
monkey.patch_all()

import os
import json
import time
import tempfile
import functools
import mimetypes

# Windows registry often lacks font MIME types; register them explicitly so
# Werkzeug serves font files with the correct Content-Type header.
mimetypes.add_type('font/ttf', '.ttf')
import pandas as pd
from datetime import datetime, timedelta
from flask import (Flask, render_template, request, session,
                   redirect, url_for, jsonify, flash,
                   Response, stream_with_context)
from flask_compress import Compress
from werkzeug.utils import secure_filename


app = Flask(
    __name__,
    template_folder='templates',
    static_folder='static',
    static_url_path='/static')

compress = Compress()
compress.init_app(app)

# ---------------------------------------------------------------------------
# Secrets — read from a .env file next to main.py (never committed).
# Copy .env.example to .env and fill in the values.
# ---------------------------------------------------------------------------

def _load_env(path=os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env')):
    """Minimal KEY=VALUE loader; real environment variables take precedence."""
    if not os.path.exists(path):
        return
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            key, value = line.split('=', 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"\''))


_load_env()

# Without MMIC_SECRET_KEY a random key is used, so admin logins reset on restart.
app.secret_key = os.environ.get('MMIC_SECRET_KEY') or os.urandom(32)

# Timestamp updated whenever slide config or prayer times are saved.
# All /stream SSE clients compare against this value to know when to reload.
app.config['LAST_UPDATE'] = time.time()

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Admin password from .env; if unset, admin login is disabled.
ADMIN_PASSWORD     = os.environ.get('MMIC_ADMIN_PASSWORD', '')

CSV_PATH           = 'static/DS-MMIC-2026-UC.csv'
CONFIG_PATH        = 'data/config.json'
ASSETS_DIR         = 'static/assets'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'svg', 'gif', 'webp'}

# The 11 editable columns in the CSV (excludes the 'Date' key column).
CSV_PRAYER_COLS = [
    'fajr', 'sunrise', 'dhuhr', 'asr', 'maghrib', 'isha',
    'fajrj', 'dhuhrj', 'asrj', 'maghribj', 'ishaj',
]

# ---------------------------------------------------------------------------
# Load CSV once at startup — all display requests read from this in-memory df.
# ---------------------------------------------------------------------------

df = pd.read_csv(CSV_PATH)


# ---------------------------------------------------------------------------
# Config helpers
# ---------------------------------------------------------------------------

def load_config():
    """Read and return the parsed slide config from data/config.json."""
    with open(CONFIG_PATH, 'r') as f:
        return json.load(f)


def save_config(config):
    """
    Atomically write the slide config to data/config.json.
    Writes to a temp file in the same directory first, then os.replace()
    to guarantee the file is never left in a corrupt half-written state.
    """
    dir_name = os.path.dirname(os.path.abspath(CONFIG_PATH))
    os.makedirs(dir_name, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(dir=dir_name, suffix='.tmp')
    try:
        with os.fdopen(fd, 'w') as f:
            json.dump(config, f, indent=2)
        os.replace(tmp_path, CONFIG_PATH)
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------

def login_required(f):
    """Decorator that redirects to the login page if the session is not authenticated."""
    @functools.wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('auth'):
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated


def allowed_file(filename):
    return ('.' in filename and
            filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS)


# ---------------------------------------------------------------------------
# Prayer-time helpers
# ---------------------------------------------------------------------------

def time_convert(raw_time_str):
    """Parse a 12-hour time string (e.g. '6:40 am') into 24-hour format (e.g. '06:40:00')."""
    cleaned = ' '.join(raw_time_str.split())
    return datetime.strptime(cleaned, '%I:%M %p').strftime('%H:%M:%S')


def get_prayer_context():
    """
    Build and return the full template context dictionary for the current day.
    Called by both display routes; only the template name differs between them.
    """
    jumuah = "Jumu'ah" if datetime.today().weekday() == 4 else 'Dhuhr'

    idx          = datetime.now().timetuple().tm_yday - 1
    tomorrow_idx = idx + 1

    fajr    = df.loc[idx, 'fajr']
    mysun   = df.loc[idx, 'sunrise']
    dhuhr   = df.loc[idx, 'dhuhr']
    asr     = df.loc[idx, 'asr']
    maghrib = df.loc[idx, 'maghrib']
    isha    = df.loc[idx, 'isha']

    fajrj    = df.loc[idx, 'fajrj']
    dhuhrj   = df.loc[idx, 'dhuhrj']
    asrj     = df.loc[idx, 'asrj']
    maghribj = df.loc[idx, 'maghribj']
    ishaj    = df.loc[idx, 'ishaj']

    fajrt = df.loc[tomorrow_idx, 'fajrj']

    d  = datetime.today().strftime('%b %d, %Y')
    d2 = (datetime.today() + timedelta(1)).strftime('%b %d, %Y')

    print(f"Today's date: {d}")

    return dict(
        fajr=fajr,
        fajrb=d + ' ' + time_convert(fajr),
        fajrj=fajrj,
        fajrc=d + ' ' + time_convert(fajrj),

        mysun=mysun,
        mysunc=d + ' ' + time_convert(mysun),

        dhuhr=dhuhr,
        dhuhrb=d + ' ' + time_convert(dhuhr),
        dhuhrj=dhuhrj,
        dhuhrc=d + ' ' + time_convert(dhuhrj),

        asr=asr,
        asrb=d + ' ' + time_convert(asr),
        asrj=asrj,
        asrc=d + ' ' + time_convert(asrj),

        maghrib=maghrib,
        maghribb=d + ' ' + time_convert(maghrib),
        maghribj=maghribj,
        maghribc=d + ' ' + time_convert(maghribj),

        isha=isha,
        ishab=d + ' ' + time_convert(isha),
        ishaj=ishaj,
        ishac=d + ' ' + time_convert(ishaj),

        jumuah=jumuah,

        fajrt=d2 + ' ' + time_convert(fajrt),
    )


# ---------------------------------------------------------------------------
# Display routes
# ---------------------------------------------------------------------------

@app.route('/')
def base_page():
    config        = load_config()
    # All active slides for the horizontal display, in config order.
    # Each object now carries its own 'type' and 'duration'; the prayer
    # slide is no longer a special-cased append — it is just another item.
    active_slides = [s for s in config['slides'] if s.get('active', True)]
    durations     = [s['duration'] for s in active_slides]
    return render_template(
        'base.html',
        slides=active_slides,
        slide_durations_json=json.dumps(durations),
        blackout_duration=config.get('blackout_duration', 15),
        blackout_enabled=config.get('blackout_enabled', True),
        **get_prayer_context()
    )


@app.route('/v')
def base_page2():
    config        = load_config()
    # Vertical display reads its own independent array.
    active_slides = [s for s in config['vertical_slides'] if s.get('active', True)]
    durations     = [s['duration'] for s in active_slides]
    return render_template(
        'dsv.html',
        slides=active_slides,
        slide_durations_json=json.dumps(durations),
        **get_prayer_context()
    )


# ---------------------------------------------------------------------------
# SSE stream — instant display refresh
# ---------------------------------------------------------------------------

@app.route('/stream')
def sse_stream():
    """
    Server-Sent Events endpoint consumed by base.html and dsv.html.

    Each connected display holds one long-lived GET to this route. When a
    save action bumps app.config['LAST_UPDATE'], all clients receive a
    'data: reload' event within ~1 second and call window.location.reload().

    The ': keep-alive' comment line is emitted every second on quiet ticks
    to prevent reverse proxies and load balancers from closing idle connections.

    gevent's monkey.patch_all() makes time.sleep() cooperative, so this
    generator yields control back to other greenlets on every sleep call.
    The browser reconnects automatically if the connection drops (SSE spec).
    """
    def generate():
        last_seen = app.config['LAST_UPDATE']
        while True:
            time.sleep(1)
            current = app.config['LAST_UPDATE']
            if current != last_seen:
                last_seen = current
                yield 'data: reload\n\n'
            else:
                yield ': keep-alive\n\n'

    return Response(
        stream_with_context(generate()),
        mimetype='text/event-stream',
        headers={
            'Cache-Control':    'no-cache',
            'X-Accel-Buffering': 'no',   # disables nginx buffering if proxied
        }
    )


# ---------------------------------------------------------------------------
# Admin: authentication
# ---------------------------------------------------------------------------

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    error = None
    if request.method == 'POST':
        if ADMIN_PASSWORD and request.form.get('password') == ADMIN_PASSWORD:
            session['auth'] = True
            return redirect(url_for('admin_panel'))
        error = 'Incorrect password. Please try again.'
    return render_template('admin_login.html', error=error)


@app.route('/admin/logout')
def admin_logout():
    session.clear()
    return redirect(url_for('admin_login'))


# ---------------------------------------------------------------------------
# Admin: dashboard
# ---------------------------------------------------------------------------

@app.route('/admin')
@login_required
def admin_panel():
    config      = load_config()
    asset_files = sorted(os.listdir(ASSETS_DIR))
    return render_template('admin.html', config=config, asset_files=asset_files)


# ---------------------------------------------------------------------------
# Admin: slide management
# ---------------------------------------------------------------------------

@app.route('/admin/slides/upload', methods=['POST'])
@login_required
def admin_slides_upload():
    file = request.files.get('image')
    if not file or file.filename == '':
        flash('No file selected.', 'danger')
        return redirect(url_for('admin_panel'))
    if not allowed_file(file.filename):
        flash('Invalid file type. Allowed: png, jpg, jpeg, svg, gif, webp', 'danger')
        return redirect(url_for('admin_panel'))

    filename  = secure_filename(file.filename)
    save_path = os.path.join(ASSETS_DIR, filename)
    file.save(save_path)

    # Route the new slide to the correct config array based on the form field.
    # Defaults to 'horizontal' so existing upload calls without the field still work.
    target_display = request.form.get('target_display', 'horizontal')
    if target_display == 'vertical':
        target_key   = 'vertical_slides'
        display_name = 'Vertical'
    else:
        target_key   = 'slides'
        display_name = 'Horizontal'

    config   = load_config()
    existing = [s['filename'] for s in config[target_key] if s.get('type') == 'image']
    if filename not in existing:
        config[target_key].append({
            'type':     'image',
            'filename': filename,
            'duration': 25000,
            'active':   True,
        })
        save_config(config)
        flash(f'"{filename}" uploaded and added to the {display_name} display.', 'success')
    else:
        flash(
            f'"{filename}" already exists in the {display_name} slide list '
            '(file overwritten on disk).',
            'warning'
        )

    return redirect(url_for('admin_panel'))


@app.route('/admin/slides/save', methods=['POST'])
@login_required
def admin_slides_save():
    """
    Accepts JSON body:
    {
      "slides":          [...],   // full horizontal display array
      "vertical_slides": [...]    // full vertical display array
    }

    Safety rule: each array must contain exactly one prayer-type object.
    This prevents an accidental frontend bug from wiping the prayer slide.
    """
    data = request.get_json(force=True)
    if not data or 'slides' not in data or 'vertical_slides' not in data:
        return jsonify({
            'error': 'Invalid payload — both "slides" and "vertical_slides" keys are required.'
        }), 400

    slides          = data['slides']
    vertical_slides = data['vertical_slides']

    # Validate prayer slide presence in each display array.
    h_prayer = sum(1 for s in slides if s.get('type') == 'prayer')
    v_prayer = sum(1 for s in vertical_slides if s.get('type') == 'prayer')

    if h_prayer != 1:
        return jsonify({
            'error': (f'Horizontal display must contain exactly one Prayer Times slide '
                      f'(found {h_prayer}). Save aborted.')
        }), 400
    if v_prayer != 1:
        return jsonify({
            'error': (f'Vertical display must contain exactly one Prayer Times slide '
                      f'(found {v_prayer}). Save aborted.')
        }), 400

    # Validate and persist blackout_duration if provided.
    blackout_duration = data.get('blackout_duration', None)
    if blackout_duration is not None:
        try:
            blackout_duration = max(1, int(blackout_duration))
        except (ValueError, TypeError):
            return jsonify({'error': '"blackout_duration" must be a positive integer.'}), 400

    # blackout_enabled is a JSON boolean; default True if absent.
    blackout_enabled = data.get('blackout_enabled', None)
    if blackout_enabled is not None:
        blackout_enabled = bool(blackout_enabled)

    config                    = load_config()
    config['slides']          = slides
    config['vertical_slides'] = vertical_slides
    if blackout_duration is not None:
        config['blackout_duration'] = blackout_duration
    if blackout_enabled is not None:
        config['blackout_enabled'] = blackout_enabled
    save_config(config)

    # Signal all SSE-connected displays to reload.
    app.config['LAST_UPDATE'] = time.time()

    return jsonify({'ok': True})


@app.route('/admin/slides/delete/<path:filename>', methods=['POST'])
@login_required
def admin_slides_delete(filename):
    filename = secure_filename(filename)

    config = load_config()

    # Remove from both arrays to prevent orphaned vertical_slides references
    # pointing at a file that no longer exists on disk.
    def remove_image(slide_list):
        return [
            s for s in slide_list
            if not (s.get('type') == 'image' and s.get('filename') == filename)
        ]

    config['slides']          = remove_image(config['slides'])
    config['vertical_slides'] = remove_image(config['vertical_slides'])
    save_config(config)

    file_path = os.path.join(ASSETS_DIR, filename)
    if os.path.isfile(file_path):
        os.remove(file_path)
        flash(f'"{filename}" deleted from both displays and disk.', 'success')
    else:
        flash(f'"{filename}" removed from config (file was not found on disk).', 'warning')

    return redirect(url_for('admin_panel'))


# ---------------------------------------------------------------------------
# Admin: prayer times editor
# ---------------------------------------------------------------------------

@app.route('/admin/prayer-times')
@login_required
def admin_prayer_times_get():
    """
    Query param: ?date=YYYY-MM-DD  (HTML5 <input type="date"> format)
    Converts to DD/MM/YYYY before the DataFrame lookup, because that is
    the format used in DS-MMIC-2026-UC.csv.
    Returns JSON: {"date": "DD/MM/YYYY", "times": {col: value, ...}}
    """
    date_str = request.args.get('date', '').strip()
    if not date_str:
        return jsonify({'error': 'date query parameter is required.'}), 400

    # Critical conversion: YYYY-MM-DD  →  DD/MM/YYYY
    try:
        csv_date = datetime.strptime(date_str, '%Y-%m-%d').strftime('%d/%m/%Y')
    except ValueError:
        return jsonify({'error': f'Invalid date format "{date_str}". Expected YYYY-MM-DD.'}), 400

    matches = df.index[df['Date'] == csv_date].tolist()
    if not matches:
        return jsonify({'error': f'Date {csv_date} was not found in the CSV.'}), 404

    idx = matches[0]
    row = {col: str(df.at[idx, col]) for col in CSV_PRAYER_COLS}
    return jsonify({'date': csv_date, 'times': row})


@app.route('/admin/prayer-times/save', methods=['POST'])
@login_required
def admin_prayer_times_save():
    """
    Accepts JSON body:
    {
      "date":  "YYYY-MM-DD",
      "times": {"fajr": "6:40 am", "sunrise": "8:24 am", ...}
    }

    Validation:  all 11 fields must be present and parseable as h:mm am/pm.
    Update:      df is mutated in-place with df.at[] (immediately visible to
                 live display requests without a server restart).
    Persistence: df.to_csv() writes the updated data back to disk.
    """
    global df
    data = request.get_json(force=True)

    if not data or 'date' not in data or 'times' not in data:
        return jsonify({'error': 'Invalid payload — "date" and "times" keys required.'}), 400

    # Critical conversion: YYYY-MM-DD  →  DD/MM/YYYY
    try:
        csv_date = datetime.strptime(data['date'], '%Y-%m-%d').strftime('%d/%m/%Y')
    except ValueError:
        return jsonify({'error': f'Invalid date format "{data["date"]}". Expected YYYY-MM-DD.'}), 400

    times = data['times']

    # Validate all 11 fields are present and correctly formatted.
    for col in CSV_PRAYER_COLS:
        if col not in times:
            return jsonify({'error': f'Missing field: "{col}".'}), 400
        try:
            time_convert(times[col])
        except ValueError:
            return jsonify({
                'error': (f'Invalid time value for "{col}": "{times[col]}". '
                          'Expected format: h:mm am or h:mm pm  (e.g. "6:40 am").')
            }), 400

    # Locate the row.
    matches = df.index[df['Date'] == csv_date].tolist()
    if not matches:
        return jsonify({'error': f'Date {csv_date} was not found in the CSV.'}), 404

    idx = matches[0]

    # Mutate in-place — all live display requests will see updated values immediately.
    for col in CSV_PRAYER_COLS:
        df.at[idx, col] = times[col]

    # Persist to disk.
    df.to_csv(CSV_PATH, index=False)

    # Signal all SSE-connected displays to reload.
    app.config['LAST_UPDATE'] = time.time()

    return jsonify({'ok': True, 'date': csv_date})


####################################################################################


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
