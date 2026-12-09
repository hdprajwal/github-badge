"""Tokki: a pocket pet fed by your Claude Code tokens, dressed for the weather.

The octo-cat from Octo Dash lives on the badge. It gets hungry over a day and
eats whenever you spend tokens in Claude Code: a small server on your computer
(tools/tokki_feeder.py) counts them and the badge polls it over Wi-Fi. The
weather comes from Open-Meteo and decides what it wears.

secrets.py needs WIFI_SSID, WIFI_PASSWORD, TOKKI_URL, WEATHER_LAT, WEATHER_LON.

Controls:
* SELECT = pet it
* LEFT / RIGHT = pet / stats page
* UP = fetch tokens and weather now
* DOWN = preview the outfits for other weather (steps back to live at the end)
"""

import math
import random

import requests
from badgeware import State

try:
    import secrets
except ImportError:
    secrets = None

badge.mode(HIRES | VSYNC)

W = screen.width
H = screen.height
GROUND = H - 40
TEXT_FONT = font.match
screen.font = TEXT_FONT


def setting(name, default=None):
    value = getattr(secrets, name, default) if secrets else default
    return default if value in ("", None) else value


WIFI_SSID = setting("WIFI_SSID")
TOKKI_URL = setting("TOKKI_URL")
LAT = setting("WEATHER_LAT")
LON = setting("WEATHER_LON")

if WIFI_SSID:
    import wifi

# ---------------------------------------------------------------- tuning
TOKENS_PER_POINT = 10_000      # 1M tokens fills the 0-100 belly
HUNGER_PER_HOUR = 100 / 24     # a full belly lasts a day
COMA_TOKENS = 2_500_000        # a day this big ends in a food coma
SNACK_TOKENS = 50_000          # one falling snack per this many new tokens
MAX_SNACKS = 6

TOKENS_EVERY = 60_000          # ms; the feeder is on the LAN and answers fast
WEATHER_EVERY = 15 * 60_000
RETRY_MIN, RETRY_MAX = 30_000, 10 * 60_000
SAVE_EVERY = 60_000

# ---------------------------------------------------------------- saved data
state = {
    "full": 60.0,     # 0..100
    "at": 0,          # epoch the belly was last brought up to date (0 = never)
    "day": "",        # date the token count below belongs to
    "seen": -1,       # tokens_today already eaten
    "pets": 0,
}
try:
    State.load("tokki", state)
except Exception:
    pass


def save():
    try:
        State.save("tokki", state)
    except Exception:
        pass


# ---------------------------------------------------------------- live data
tokens = None          # last /tokki.json payload
weather = None         # {"temp", "code", "day", "wind", "at"}
clock = None           # (epoch, badge.ticks) of the last time sync
next_tokens = 0
next_weather = 0
tokens_retry = RETRY_MIN
weather_retry = RETRY_MIN
tokens_fault = None
weather_fault = None
last_save = 0


def now():
    if clock is None:
        return None
    return clock[0] + (badge.ticks - clock[1]) // 1000


def sync_clock(epoch):
    global clock
    first = clock is None
    clock = (int(epoch), badge.ticks)
    if first:
        settle()


def settle():
    """Bring the belly up to date with the real time that has passed."""
    t = now()
    if t is None:
        return
    if state["at"] and t > state["at"]:
        hours = (t - state["at"]) / 3600
        state["full"] = max(0.0, state["full"] - hours * HUNGER_PER_HOUR)
    state["at"] = t


def get_json(url, timeout):
    response = requests.get(url, timeout=timeout)
    try:
        if response.status_code != 200:
            raise OSError("HTTP %d" % response.status_code)
        return response.json()
    finally:
        response.close()


def fetch_tokens():
    global tokens
    data = get_json(TOKKI_URL, 4)
    tokens = data
    sync_clock(data["updated"])
    today = data["date"]
    count = int(data["tokens_today"])
    if state["seen"] < 0:
        new = count                      # first meeting: today's tokens are a welcome feast
    elif today != state["day"]:
        new = count                      # a new day
    else:
        new = max(0, count - state["seen"])
    state["day"] = today
    state["seen"] = count
    if new:
        feed(new)
    save()


WEATHER_URL = ("https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s"
               "&current=temperature_2m,weather_code,is_day,wind_speed_10m"
               "&timeformat=unixtime")


def fetch_weather():
    global weather
    data = get_json(WEATHER_URL % (LAT, LON), 10)["current"]
    weather = {
        "temp": float(data["temperature_2m"]),
        "code": int(data["weather_code"]),
        "day": bool(data["is_day"]),
        "wind": float(data["wind_speed_10m"]),
    }
    if clock is None:
        sync_clock(data["time"])


def fetch_due():
    """At most one fetch a frame; each blocks the frame briefly."""
    global next_tokens, next_weather, tokens_retry, weather_retry
    global tokens_fault, weather_fault
    if not WIFI_SSID or not wifi.connect():
        return
    if TOKKI_URL and badge.ticks >= next_tokens:
        try:
            fetch_tokens()
            tokens_fault = None
            tokens_retry = RETRY_MIN
            next_tokens = badge.ticks + TOKENS_EVERY
        except Exception as reason:
            tokens_fault = type(reason).__name__
            next_tokens = badge.ticks + tokens_retry
            tokens_retry = min(RETRY_MAX, tokens_retry * 2)
    elif LAT is not None and LON is not None and badge.ticks >= next_weather:
        try:
            fetch_weather()
            weather_fault = None
            weather_retry = RETRY_MIN
            next_weather = badge.ticks + WEATHER_EVERY
        except Exception as reason:
            weather_fault = type(reason).__name__
            next_weather = badge.ticks + weather_retry
            weather_retry = min(RETRY_MAX, weather_retry * 2)


# ---------------------------------------------------------------- weather kinds
CLEAR, CLOUDY, FOG, RAIN, SNOW, STORM = range(6)

# DOWN steps through these so every outfit can be seen on demand.
DEMOS = (
    {"temp": 29.0, "code": 0, "day": True, "wind": 5.0},
    {"temp": 16.0, "code": 3, "day": True, "wind": 15.0},
    {"temp": 9.0, "code": 45, "day": True, "wind": 2.0},
    {"temp": 11.0, "code": 63, "day": True, "wind": 20.0},
    {"temp": -3.0, "code": 73, "day": True, "wind": 10.0},
    {"temp": 2.0, "code": 1, "day": True, "wind": 5.0},
    {"temp": 18.0, "code": 95, "day": True, "wind": 30.0},
    {"temp": 14.0, "code": 0, "day": False, "wind": 3.0},
)
demo = -1          # index into DEMOS, or -1 for the real weather


def sky():
    return DEMOS[demo] if demo >= 0 else weather


def sky_kind():
    w = sky()
    if w is None:
        return CLEAR
    c = w["code"]
    if c in (0, 1):
        return CLEAR
    if c in (2, 3):
        return CLOUDY
    if c in (45, 48):
        return FOG
    if 71 <= c <= 77 or c in (85, 86):
        return SNOW
    if c >= 95:
        return STORM
    return RAIN


def is_night():
    w = sky()
    return w is not None and not w["day"]


def temp():
    w = sky()
    return None if w is None else w["temp"]


WEATHER_WORDS = {CLEAR: "clear", CLOUDY: "cloudy", FOG: "foggy",
                 RAIN: "rainy", SNOW: "snowy", STORM: "stormy"}

# ---------------------------------------------------------------- octo-cat sprite
# Same octo-cat as Octo Dash, with the eyes and mouth left blank so the mood
# can draw them. B body, F face, P nose.
HEAD = (
    ".BB........BB.",
    ".BBB......BBB.",
    ".BBBBBBBBBBBB.",
    "BBBBBBBBBBBBBB",
    "BBFFFFFFFFFFBB",
    "BFFFFFFFFFFFFB",
    "BFFFFFFFFFFFFB",
    "BFFFFFPPFFFFFB",
    "BBFFFFFFFFFFBB",
    ".BBBBBBBBBBBB.",
)
LEGS_A = (
    ".BB.BB..BB.BB.",
    "BB..B....B..BB",
    "B...BB..BB...B",
)
LEGS_B = (
    ".BB.BB..BB.BB.",
    ".B..BB..BB..B.",
    "..B.B....B.B..",
)
LEGS_SIT = (
    "BBBBBBBBBBBBBB",
    "B.BB.BB.BB.BB.",
    "..............",
)
SPR_W, SPR_H = 14, 13

BODY = color.rgb(186, 160, 255)
BODY_DARK = color.rgb(150, 125, 225)
FACE = color.rgb(255, 230, 208)
INK = color.rgb(36, 28, 60)
SHINE = color.rgb(255, 255, 255)
PINK = color.rgb(255, 115, 155)
TEAR = color.rgb(120, 190, 255)
BLUSH = color.rgb(255, 160, 175)

PALETTE = {"B": BODY, "F": FACE, "P": PINK}


def build(rows):
    """Pixel rows as [(pen, [(x, y, w), ...])] runs, one list per colour."""
    groups = {}
    for y, row in enumerate(rows):
        x = 0
        while x < len(row):
            ch = row[x]
            if ch == ".":
                x += 1
                continue
            start = x
            while x < len(row) and row[x] == ch:
                x += 1
            groups.setdefault(ch, []).append((start, y, x - start))
    return [(PALETTE[k], groups[k]) for k in "BFP" if k in groups]


FRAMES = (build(HEAD + LEGS_A), build(HEAD + LEGS_B), build(HEAD + LEGS_SIT))

# Faces as (pen, [(x, y), ...]) pixels in sprite space.
EYES_OPEN = [(INK, [(3, 5), (4, 5), (3, 6), (4, 6), (9, 5), (10, 5), (9, 6), (10, 6)]),
             (SHINE, [(3, 5), (9, 5)])]
EYES_BLINK = [(INK, [(3, 6), (4, 6), (9, 6), (10, 6)])]
EYES_HAPPY = [(INK, [(2, 6), (3, 5), (4, 5), (5, 6), (8, 6), (9, 5), (10, 5), (11, 6)])]
EYES_SAD = EYES_OPEN + [(INK, [(4, 4), (5, 4), (8, 4), (9, 4)])]
MOUTH_SMILE = [(INK, [(5, 8), (8, 8)]), (PINK, [(6, 8), (7, 8)])]
MOUTH_FLAT = [(INK, [(6, 8), (7, 8)])]
MOUTH_OPEN = [(INK, [(5, 8), (6, 8), (7, 8), (8, 8)])]
CHEEKS = [(BLUSH, [(2, 7), (11, 7)])]
TEARS = [(TEAR, [(3, 7), (3, 8)])]


def px(x, y, u, points, pen):
    screen.pen = pen
    for a, b in points:
        screen.rectangle(x + a * u, y + b * u, u, u)


def draw_face(x, y, u, parts):
    for part in parts:
        for pen, points in part:
            px(x, y, u, points, pen)


def rows(x, y, u, spec):
    """Draw [(pen, [(col, row, width), ...])] in sprite space."""
    for pen, runs in spec:
        screen.pen = pen
        for a, b, w in runs:
            screen.rectangle(x + a * u, y + b * u, w * u, u)


# ---------------------------------------------------------------- outfits
RED = color.rgb(230, 70, 80)
RED_DARK = color.rgb(180, 40, 60)
WHITE = color.rgb(250, 250, 250)
YELLOW = color.rgb(255, 205, 50)
YELLOW_DARK = color.rgb(220, 160, 30)
STRAW = color.rgb(240, 210, 130)
STRAW_DARK = color.rgb(200, 165, 90)
NAVY = color.rgb(60, 70, 150)
BLACK = color.rgb(20, 20, 30)
MUFF = color.rgb(255, 150, 200)
TEAL = color.rgb(40, 180, 170)

BEANIE = [
    (RED, [(3, -2, 8), (2, -1, 10), (1, 0, 12), (1, 1, 12)]),
    (WHITE, [(6, -3, 2), (1, 2, 12)]),
]
NIGHTCAP = [
    (NAVY, [(4, -1, 6), (2, 0, 10), (1, 1, 12), (8, -2, 4), (10, -3, 3), (12, -2, 2)]),
    (WHITE, [(1, 2, 12), (13, -1, 2), (13, 0, 2)]),
    (YELLOW, [(5, 0, 1), (8, 1, 1)]),
]
SUN_HAT = [
    (STRAW, [(4, -2, 6), (3, -1, 8), (-2, 1, 18)]),
    (RED, [(3, 0, 8)]),
    (STRAW_DARK, [(-1, 2, 16)]),
]
RAIN_HAT = [
    (YELLOW, [(4, -2, 6), (3, -1, 8), (2, 0, 10), (0, 1, 14), (-1, 2, 16)]),
    (YELLOW_DARK, [(2, 1, 10)]),
]
EARMUFFS = [
    (BLACK, [(2, -1, 10), (1, 0, 1), (12, 0, 1), (0, 1, 1), (13, 1, 1)]),
    (MUFF, [(-1, 2, 2), (-1, 3, 2), (-1, 4, 2), (13, 2, 2), (13, 3, 2), (13, 4, 2)]),
]
SUNGLASSES = [
    (BLACK, [(2, 5, 4), (8, 5, 4), (2, 6, 4), (8, 6, 4), (6, 5, 2), (1, 5, 1), (12, 5, 1)]),
    (SHINE, [(3, 5, 1), (9, 5, 1)]),
]
SCARF = [
    (RED, [(1, 9, 3), (6, 9, 3), (11, 9, 2), (9, 10, 2), (9, 12, 2)]),
    (WHITE, [(4, 9, 2), (9, 9, 2), (9, 11, 2)]),
]
RAINCOAT = [
    (YELLOW, [(0, 10, 14)]),
    (YELLOW_DARK, [(6, 10, 1), (7, 10, 1)]),
]
BELLY = [(BODY, [(-1, 8, 1), (14, 8, 1), (-1, 9, 1), (14, 9, 1), (0, 10, 14)]),
         (BODY_DARK, [(-1, 10, 1), (14, 10, 1)])]


def outfit():
    """(hat, extras) for the weather right now."""
    kind = sky_kind()
    t = temp()
    extras = []
    if kind in (RAIN, STORM):
        hat = RAIN_HAT
        extras.append(RAINCOAT)
    elif kind == SNOW:
        hat = EARMUFFS
    elif t is not None and t < 5:
        hat = BEANIE
    elif is_night():
        hat = NIGHTCAP
    elif kind == CLEAR and t is not None and t >= 20:
        hat = SUN_HAT
        extras.append(SUNGLASSES)
    else:
        hat = None
    if t is not None and t < 12 and kind not in (RAIN, STORM):
        extras.append(SCARF)
    return hat, extras


def umbrella(x, y, u):
    """A teal umbrella held over the right shoulder."""
    cx = x + 13 * u
    top = y - 9 * u
    screen.pen = TEAL
    for i, half in enumerate((3, 6, 8, 9)):
        screen.rectangle(cx - half * u, top + i * u, half * 2 * u, u)
    screen.pen = WHITE
    for k in (-6, 0, 6):
        screen.rectangle(cx + k * u, top + 3 * u, u, u)
    screen.pen = BLACK
    screen.rectangle(cx, top - u, u, u)
    screen.rectangle(cx, top + 4 * u, max(1, u // 2), 12 * u)
    screen.rectangle(cx - u, top + 16 * u, u, u)


# ---------------------------------------------------------------- pet behaviour
U = 5                              # sprite unit in pixels
PET_W, PET_H = SPR_W * U, SPR_H * U
pet_x = (W - PET_W) / 2
target_x = pet_x
facing = 1
walk_ms = 0
leg_frame = 0
blink_at = 0
happy_until = 0
chomp_until = 0
last_touch = 0
hearts = []        # [x, y, age]
snacks = []        # [x, y, vy]
floaters = []      # [text, x, y, age]
page = 0


def mood():
    full = state["full"]
    if tokens and int(tokens["tokens_today"]) >= COMA_TOKENS:
        return "coma"
    if badge.ticks < happy_until or badge.ticks < chomp_until:
        return "happy"
    if is_night() and badge.ticks - last_touch > 20_000:
        return "sleep"
    if full < 10:
        return "starving"
    if full < 35:
        return "hungry"
    if full > 70:
        return "happy"
    return "ok"


def feed(new):
    """Queue snacks for new tokens; the belly fills as each one lands."""
    count = max(1, min(MAX_SNACKS, new // SNACK_TOKENS))
    share = new / count
    for i in range(count):
        snacks.append([pet_x + PET_W / 2 + random.randint(-30, 30),
                       -20 - i * 45, 0.0, share])
    floaters.append(["+%s" % short(new), pet_x + PET_W / 2, 70, 0])


def short(n):
    if n >= 1_000_000:
        return "%.2fM" % (n / 1_000_000)
    if n >= 1_000:
        return ("%.1fk" % (n / 1_000)).replace(".0k", "k")
    return str(int(n))


def pet():
    global happy_until, last_touch
    happy_until = badge.ticks + 2500
    last_touch = badge.ticks
    state["pets"] += 1
    for i in range(3):
        hearts.append([pet_x + PET_W / 2 + random.randint(-25, 25), GROUND - PET_H - 5, -i * 150])


def step(dt):
    global pet_x, target_x, facing, walk_ms, leg_frame, blink_at, chomp_until
    m = mood()
    walking = m in ("happy", "ok") and badge.ticks >= chomp_until

    # Wander between random spots on the meadow.
    if walking:
        if abs(target_x - pet_x) < 2:
            if random.random() < dt / 2500:
                target_x = random.randint(20, W - PET_W - 40)
        else:
            facing = 1 if target_x > pet_x else -1
            pet_x += facing * min(abs(target_x - pet_x), 28 * dt / 1000)
            walk_ms += dt
            if walk_ms > 180:
                walk_ms = 0
                leg_frame ^= 1
    if badge.ticks > blink_at + 150:
        if random.random() < dt / 3000:
            blink_at = badge.ticks

    # Snacks fall into its mouth.
    mouth_x = pet_x + PET_W / 2
    mouth_y = GROUND - PET_H + 8 * U
    for s in snacks[:]:
        s[2] += 600 * dt / 1000
        s[1] += s[2] * dt / 1000
        s[0] += (mouth_x - s[0]) * min(1, dt / 300)
        if s[1] >= mouth_y:
            snacks.remove(s)
            state["full"] = min(100.0, state["full"] + s[3] / TOKENS_PER_POINT)
            chomp_until = badge.ticks + 600

    for h in hearts[:]:
        h[2] += dt
        if h[2] > 0:
            h[1] -= 30 * dt / 1000
        if h[2] > 1400:
            hearts.remove(h)
    for f in floaters[:]:
        f[3] += dt
        f[2] -= 12 * dt / 1000
        if f[3] > 2200:
            floaters.remove(f)


# ---------------------------------------------------------------- scenery
SKY = {             # (top, bottom) as RGB, mixed into bands once
    CLEAR: ((110, 190, 255), (190, 230, 255)),
    CLOUDY: ((140, 160, 185), (195, 205, 220)),
    FOG: ((175, 180, 190), (210, 212, 218)),
    RAIN: ((90, 105, 135), (140, 155, 180)),
    SNOW: ((170, 185, 210), (225, 232, 245)),
    STORM: ((55, 60, 85), (100, 105, 135)),
}
NIGHT_SKY = ((12, 16, 45), (40, 45, 95))
GRASS = color.rgb(90, 180, 90)
GRASS_DARK = color.rgb(60, 140, 70)
GRASS_NIGHT = color.rgb(35, 70, 55)
SNOW_GROUND = color.rgb(240, 245, 255)
SUN = color.rgb(255, 220, 80)
MOON = color.rgb(245, 240, 210)
CLOUD = color.rgb(245, 248, 252)
CLOUD_DARK = color.rgb(120, 125, 145)
DROP = color.rgb(200, 220, 255, 200)
FLAKE = color.rgb(255, 255, 255)
STAR = color.rgb(255, 255, 220)
PUDDLE = color.rgb(110, 140, 190)

STARS = [(random.randint(0, W), random.randint(0, GROUND - 60)) for _ in range(30)]
DROPS = [[random.randint(0, W), random.randint(0, H)] for _ in range(50)]
FLAKES = [[random.randint(0, W), random.randint(0, H), random.uniform(0, 6)] for _ in range(40)]
CLOUDS = [[random.randint(0, W), random.randint(18, 70), random.randint(30, 55)] for _ in range(4)]
TUFTS = [random.randint(0, W) for _ in range(14)]
SKY_BANDS = 8
flash_until = 0


def mix(a, b, t):
    return color.rgb(*[int(a[i] + (b[i] - a[i]) * t) for i in range(3)])


sky_cache = {}


def sky_bands(key):
    if key not in sky_cache:
        top, bottom = NIGHT_SKY if key[1] else SKY[key[0]]
        sky_cache[key] = [mix(top, bottom, i / (SKY_BANDS - 1)) for i in range(SKY_BANDS)]
    return sky_cache[key]


def cloud(x, y, r, pen):
    screen.pen = pen
    screen.shape(shape.circle(x, y, r * 0.45))
    screen.shape(shape.circle(x + r * 0.45, y - r * 0.2, r * 0.5))
    screen.shape(shape.circle(x + r * 0.95, y, r * 0.4))
    screen.rectangle(int(x), int(y), int(r * 0.95), int(r * 0.4))


def draw_scene(dt):
    global flash_until
    kind = sky_kind()
    night = is_night()
    bands = sky_bands((CLEAR if night else kind, night))
    band_h = GROUND // SKY_BANDS + 1
    for i, pen in enumerate(bands):
        screen.pen = pen
        screen.rectangle(0, i * band_h, W, band_h)

    if night:
        screen.pen = STAR
        for i, (sx, sy) in enumerate(STARS):
            if (badge.ticks // 400 + i) % 7:
                screen.rectangle(sx, sy, 2, 2)
        screen.pen = MOON
        screen.shape(shape.circle(W - 50, 40, 16))
        screen.pen = bands[1]
        screen.shape(shape.circle(W - 43, 35, 14))
    elif kind == CLEAR:
        spin = badge.ticks / 2000
        screen.pen = SUN
        for k in range(8):
            a = spin + k * math.pi / 4
            screen.shape(shape.line(vec2(W - 50 + math.cos(a) * 24, 42 + math.sin(a) * 24),
                                    vec2(W - 50 + math.cos(a) * 32, 42 + math.sin(a) * 32), 3))
        screen.shape(shape.circle(W - 50, 42, 18))

    if kind in (CLOUDY, RAIN, STORM, SNOW, FOG) or (night and kind != CLEAR):
        pen = CLOUD_DARK if kind in (RAIN, STORM) else CLOUD
        drift = 6 + (sky()["wind"] if sky() else 0) * 0.6
        for c in CLOUDS:
            c[0] += drift * dt / 1000
            if c[0] > W + 20:
                c[0] = -c[2] * 1.5
            cloud(c[0], c[1], c[2], pen)

    # Ground.
    ground = SNOW_GROUND if kind == SNOW else (GRASS_NIGHT if night else GRASS)
    screen.pen = ground
    screen.rectangle(0, GROUND, W, H - GROUND)
    if kind != SNOW:
        screen.pen = GRASS_DARK
        for tx in TUFTS:
            screen.rectangle(tx, GROUND + 4, 2, 4)
            screen.rectangle(tx + 3, GROUND + 2, 2, 6)
    if kind in (RAIN, STORM):
        screen.pen = PUDDLE
        screen.shape(shape.rounded_rectangle(30, GROUND + 14, 50, 6, 3))
        screen.shape(shape.rounded_rectangle(210, GROUND + 20, 40, 5, 3))

    if kind == STORM:
        if badge.ticks > flash_until + 4000 and random.random() < dt / 3000:
            flash_until = badge.ticks + 120


def draw_weather_front(dt):
    kind = sky_kind()
    if kind in (RAIN, STORM):
        screen.pen = DROP
        fall = 320 * dt / 1000
        for d in DROPS:
            d[1] += fall
            d[0] -= fall * 0.15
            if d[1] > H:
                d[1] = -10
                d[0] = random.randint(0, W + 40)
            screen.rectangle(int(d[0]), int(d[1]), 1, 7)
    elif kind == SNOW:
        screen.pen = FLAKE
        for f in FLAKES:
            f[1] += 30 * dt / 1000
            f[2] += dt / 600
            if f[1] > H:
                f[1] = -4
                f[0] = random.randint(0, W)
            screen.rectangle(int(f[0] + math.sin(f[2]) * 4), int(f[1]), 3, 3)
    elif kind == FOG:
        screen.pen = color.rgb(230, 232, 238, 110)
        off = badge.ticks / 60
        for i in range(4):
            screen.rectangle(int((off * (i + 1) * 0.3) % (W + 120)) - 120, 60 + i * 34, 200, 14)
    if kind == STORM and badge.ticks < flash_until:
        screen.pen = color.rgb(255, 255, 255, 170)
        screen.rectangle(0, 0, W, H)


SNACK = color.rgb(217, 119, 87)       # a warm orange token
SNACK_HI = color.rgb(250, 190, 160)
HEART = color.rgb(255, 90, 130)


def draw_pet():
    m = mood()
    x = int(pet_x)
    sit = m in ("coma", "sleep", "starving")
    bob = 0 if sit else int(abs(math.sin(badge.ticks / 250)) * 2) if pet_x != target_x else int(math.sin(badge.ticks / 600) * 2)
    y = GROUND - PET_H + bob + (U * 2 if sit else 0)
    hat, extras = outfit()

    if (sky_kind() in (RAIN, STORM)) and m != "sleep":
        umbrella(x, y, U)

    frame = 2 if sit else leg_frame
    rows(x, y, U, FRAMES[frame])
    if m == "coma":
        rows(x, y, U, BELLY)
    for extra in extras:
        rows(x, y, U, extra)

    chomping = badge.ticks < chomp_until
    blinking = badge.ticks - blink_at < 150
    if m in ("sleep", "coma"):
        face = [EYES_BLINK, MOUTH_FLAT if m == "sleep" else MOUTH_SMILE]
    elif chomping:
        face = [EYES_HAPPY, MOUTH_OPEN if (badge.ticks // 120) % 2 else MOUTH_FLAT]
    elif m == "happy":
        face = [EYES_HAPPY, MOUTH_SMILE, CHEEKS]
    elif m == "starving":
        face = [EYES_SAD, MOUTH_FLAT, TEARS]
    elif m == "hungry":
        face = [EYES_BLINK if blinking else EYES_SAD, MOUTH_FLAT]
    else:
        face = [EYES_BLINK if blinking else EYES_OPEN, MOUTH_SMILE]
    if SUNGLASSES in extras:
        face = [part for part in face if part not in (EYES_OPEN, EYES_BLINK, EYES_HAPPY, EYES_SAD)]
    draw_face(x, y, U, face)
    if hat:
        rows(x, y, U, hat)

    # Thought bubbles.
    screen.font = TEXT_FONT
    if m in ("sleep", "coma"):
        t = (badge.ticks // 500) % 3
        screen.pen = WHITE
        for i in range(t + 1):
            screen.text("z", x + PET_W + 4 + i * 8, y - 6 - i * 10)
    elif m in ("hungry", "starving") and (badge.ticks // 1500) % 2:
        bubble(x + PET_W - 6, y - 30, "feed me!" if m == "hungry" else "so hungry...")


def bubble(x, y, text):
    w = screen.measure_text(text)[0] + 12
    x = min(x, W - w - 4)
    screen.pen = WHITE
    screen.shape(shape.rounded_rectangle(x, y, w, 20, 6))
    screen.rectangle(x + 6, y + 18, 6, 6)
    screen.pen = INK
    screen.text(text, x + 6, y + 4)


def draw_bits():
    for s in snacks:
        screen.pen = SNACK
        screen.shape(shape.circle(s[0], s[1], 7))
        screen.pen = SNACK_HI
        screen.rectangle(int(s[0]) - 1, int(s[1]) - 4, 2, 8)
        screen.rectangle(int(s[0]) - 4, int(s[1]) - 1, 8, 2)
    screen.pen = HEART
    for h in hearts:
        if h[2] >= 0:
            hx, hy = int(h[0]), int(h[1])
            screen.shape(shape.circle(hx - 3, hy, 4))
            screen.shape(shape.circle(hx + 3, hy, 4))
            screen.shape(shape.custom([vec2(hx - 7, hy + 1), vec2(hx + 7, hy + 1), vec2(hx, hy + 9)]))
    screen.font = TEXT_FONT
    for text, fx, fy, age in floaters:
        screen.pen = SNACK if (age // 150) % 2 else WHITE
        w = screen.measure_text(text, font_size=2)[0]
        screen.text(text, int(fx - w / 2), int(fy), 2)


PANEL = color.rgb(10, 14, 30, 170)
BAR_BACK = color.rgb(255, 255, 255, 60)
BAR_GOOD = color.rgb(120, 220, 120)
BAR_MID = color.rgb(255, 200, 70)
BAR_LOW = color.rgb(255, 100, 100)
SOFT = color.rgb(200, 210, 230)


def belly_pen():
    full = state["full"]
    return BAR_GOOD if full > 50 else BAR_MID if full > 20 else BAR_LOW


def weather_text():
    w = sky()
    if w is None:
        return weather_fault and "weather: " + weather_fault or "weather..."
    return "%s%dC %s" % ("demo " if demo >= 0 else "", round(w["temp"]), WEATHER_WORDS[sky_kind()])


def draw_hud():
    screen.font = TEXT_FONT
    screen.pen = PANEL
    screen.rectangle(0, 0, W, 22)
    screen.pen = WHITE
    screen.text("FOOD", 6, 5)
    screen.pen = BAR_BACK
    screen.rectangle(48, 7, 90, 9)
    screen.pen = belly_pen()
    screen.rectangle(48, 7, int(90 * state["full"] / 100), 9)
    text = weather_text()
    screen.pen = WHITE
    screen.text(text, W - screen.measure_text(text)[0] - 6, 5)

    screen.pen = PANEL
    screen.rectangle(0, H - 20, W, 20)
    screen.pen = SOFT
    if tokens is not None:
        line = "%s tokens today" % short(int(tokens["tokens_today"]))
    elif tokens_fault:
        line = "feeder: %s" % tokens_fault
    elif WIFI_SSID and not wifi.is_connected():
        line = "joining wifi..."
    else:
        line = "looking for food..."
    screen.text(line, 6, H - 16)
    if tokens_fault and tokens is not None:
        screen.pen = BAR_LOW
        screen.text("offline", W - screen.measure_text("offline")[0] - 6, H - 16)


def draw_missing():
    screen.pen = PANEL
    screen.rectangle(10, 40, W - 20, 120)
    screen.font = TEXT_FONT
    screen.pen = WHITE
    need = [n for n, v in (("WIFI_SSID", WIFI_SSID), ("TOKKI_URL", TOKKI_URL),
                           ("WEATHER_LAT", LAT), ("WEATHER_LON", LON)) if v is None]
    screen.text("Tokki needs in secrets.py:", 20, 50)
    for i, n in enumerate(need):
        screen.text(n, 30, 72 + i * 18)


def draw_stats():
    screen.pen = color.rgb(16, 20, 40)
    screen.rectangle(0, 0, W, H)
    screen.font = TEXT_FONT
    screen.pen = WHITE
    screen.text("Tokki's week", 10, 8)
    screen.pen = SOFT
    screen.text("food %d%%   pets %d" % (int(state["full"]), state["pets"]), 10, 28)
    screen.text(weather_text(), 10, 46)

    days = tokens["days"] if tokens else []
    if not days:
        screen.text("no token data yet", 10, 100)
        return
    top = max(max(int(d[1]) for d in days), 1)
    base, height = H - 30, 120
    slot = (W - 20) // len(days)
    for i, (day, count) in enumerate(days):
        bx = 10 + i * slot
        bh = int(height * int(count) / top)
        today = i == len(days) - 1
        screen.pen = SNACK if today else color.rgb(120, 110, 200)
        screen.rectangle(bx + 4, base - bh, slot - 8, max(1, bh))
        screen.pen = SOFT
        label = day[8:10]
        screen.text(label, bx + (slot - screen.measure_text(label)[0]) // 2, base + 4)
        if count:
            value = short(int(count))
            screen.text(value, bx + (slot - screen.measure_text(value)[0]) // 2, base - bh - 14)


# ---------------------------------------------------------------- main loop
if WIFI_SSID:
    # High retries so wifi's own error card never takes over the screen.
    wifi.connect(timeout=10, retries=100000)


def update():
    global page, next_tokens, next_weather, last_save, demo
    dt = max(0, min(badge.ticks_delta, 50))

    if badge.pressed(BUTTON_SELECT):
        pet()
    if badge.pressed(BUTTON_LEFT) or badge.pressed(BUTTON_RIGHT):
        page ^= 1
    if badge.pressed(BUTTON_UP):
        next_tokens = 0
        next_weather = 0
    if badge.pressed(BUTTON_DOWN):
        demo = demo + 1 if demo + 1 < len(DEMOS) else -1

    fetch_due()
    settle()
    step(dt)
    if badge.ticks - last_save > SAVE_EVERY:
        last_save = badge.ticks
        save()

    if page == 1:
        draw_stats()
        return

    draw_scene(dt)
    draw_pet()
    draw_bits()
    draw_weather_front(dt)
    draw_hud()
    if not (WIFI_SSID and TOKKI_URL and LAT is not None and LON is not None):
        draw_missing()


run(update)
