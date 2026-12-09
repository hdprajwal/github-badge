"""Tilt Racer: a top-down road racer steered by tilting the badge.

Tilt (accelerometer) steers; LEFT / RIGHT also steer as a fallback.
UP accelerates, DOWN brakes. Reach checkpoints before the clock runs out.
BACK or MENU on the title screen re-runs the tilt calibration.
"""

import math
import random

from badgeware import State

badge.mode(HIRES | VSYNC)

W = screen.width
H = screen.height

TEXT_FONT = font.match   # 1x = 12 px tall; only whole-number scales work
screen.font = TEXT_FONT

# ---------------------------------------------------------------- saved data
# axis: -1 = not calibrated, 0 = ax, 1 = ay, 2 = buttons only (calibration skipped)
state = {"best": 0, "axis": -1, "sign": 1, "neutral": 0}
try:
    State.load("tilt_racer", state)
except Exception:
    pass


def _int(v, default):
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


state["best"] = max(0, _int(state.get("best"), 0))
state["axis"] = _int(state.get("axis"), -1)
if state["axis"] not in (-1, 0, 1, 2):
    state["axis"] = -1
state["sign"] = 1 if _int(state.get("sign"), 1) >= 0 else -1
state["neutral"] = max(-40000, min(40000, _int(state.get("neutral"), 0)))


def save_state():
    try:
        State.save("tilt_racer", state)
    except Exception:
        pass


# ---------------------------------------------------------------- palette
GRASS_A = color.rgb(58, 150, 72)
GRASS_B = color.rgb(48, 132, 62)
ROAD_A = color.rgb(70, 72, 82)
ROAD_B = color.rgb(64, 66, 76)
KERB_A = color.rgb(226, 60, 70)
KERB_B = color.rgb(245, 245, 245)
DASH = color.rgb(230, 230, 200)
CHECK_DARK = color.rgb(24, 24, 30)
WHITE = color.rgb(255, 255, 255)
SOFT = color.rgb(190, 215, 235)
GOLD = color.rgb(255, 210, 80)
RED = color.rgb(255, 90, 90)
PANEL = color.rgb(10, 16, 34, 210)
PANEL_EDGE = color.rgb(255, 170, 60)
BG_DARK = color.rgb(14, 20, 40)
BAR_BG = color.rgb(50, 60, 90)
BAR_FG = color.rgb(90, 220, 255)
TYRE = color.rgb(20, 20, 24)
GLASS = color.rgb(40, 60, 90)
GLASS_HI = color.rgb(120, 170, 210)
TAIL = color.rgb(255, 60, 60)
HEAD = color.rgb(255, 250, 200)

# Player: a teal wedge racer with an orange centre stripe.
P_BODY = color.rgb(30, 200, 190)
P_STRIPE = color.rgb(255, 140, 40)
# Traffic: boxy little hatchbacks in a few colours.
T_BODIES = (
    color.rgb(250, 210, 70),
    color.rgb(160, 100, 230),
    color.rgb(80, 140, 250),
    color.rgb(250, 120, 180),
)
T_ROOFS = (
    color.rgb(210, 170, 40),
    color.rgb(120, 70, 190),
    color.rgb(50, 100, 210),
    color.rgb(210, 80, 140),
)

# ---------------------------------------------------------------- road geometry
CX0 = W // 2
RH = 80                  # road half width (px)
KERB = 8
LANES = (-52, 0, 52)
DASH_X = (-27, 25)       # lane divider x offsets (2 px wide)
S = 16                   # strip height in world units (1 world unit = 1 px)
CAR_Y = H - 62           # screen y of the player car's top edge
CAR_W = 18
CAR_H = 34
CP_GAP = 3300            # world units between checkpoints


def road_cx(d):
    """Road centre x at world distance d: a smooth sum of sines, straight at the start."""
    a = d / 900.0
    if a > 1.0:
        a = 1.0
    elif a < 0.0:
        a = 0.0
    return CX0 + a * (55.0 * math.sin(d * 0.0019) + 30.0 * math.sin(d * 0.0047 + 1.7))


# ---------------------------------------------------------------- physics
MAX_SPEED = 330.0        # world px/s (shown as ~198 km/h)
ACCEL = 190.0
BRAKE = 420.0
COAST = 45.0
OFFROAD_MAX = 85.0
OFFROAD_DRAG = 380.0
START_TIME = 20000       # ms
CRASH_MS = 900

# ---------------------------------------------------------------- tilt
DEAD = 700               # raw units ignored around neutral
FULL = 5500              # raw units from neutral for full steering lock
MIN_CAL_DELTA = 2500
CAL_SAMPLES = 10

imu_a = 0.0              # filtered ax
imu_b = 0.0              # filtered ay
imu_raw_a = 0
imu_raw_b = 0
imu_live = False
imu_primed = False
steer = 0.0              # -1 (left) .. +1 (right)


def read_imu(dt):
    global imu_a, imu_b, imu_raw_a, imu_raw_b, imu_live, imu_primed
    try:
        v = badge.imu()
        ra = v[0]
        rb = v[1]
        rz = v[2]
    except Exception:
        imu_live = False
        return
    imu_raw_a = ra
    imu_raw_b = rb
    imu_live = ra != 0 or rb != 0 or rz != 0
    if not imu_primed:
        imu_a = float(ra)
        imu_b = float(rb)
        imu_primed = True
        return
    k = dt / 70.0
    if k > 1.0:
        k = 1.0
    imu_a += (ra - imu_a) * k
    imu_b += (rb - imu_b) * k


def compute_steer():
    global steer
    t = 0.0
    ax = state["axis"]
    if ax == 0 or ax == 1:
        v = imu_a if ax == 0 else imu_b
        d = (v - state["neutral"]) * state["sign"]
        if d > DEAD:
            t = (d - DEAD) / (FULL - DEAD)
        elif d < -DEAD:
            t = (d + DEAD) / (FULL - DEAD)
        if t > 1.0:
            t = 1.0
        elif t < -1.0:
            t = -1.0
    if badge.held(BUTTON_LEFT):
        t = -1.0
    elif badge.held(BUTTON_RIGHT):
        t = 1.0
    steer = t


# ---------------------------------------------------------------- game state
CAL1, CAL2, TITLE, PLAYING, OVER = 0, 1, 2, 3, 4
mode = TITLE if state["axis"] != -1 else CAL1

dist = 0.0
speed = 0.0
px = float(CX0)
time_left = START_TIME
next_cp = CP_GAP
cps = 0
crash_ms = 0
over_at = 0
new_best = False
bonus_ms = 0
bonus_text = ""
next_spawn = 400.0
last_lane = 1

cal_count = 0
cal_sum_a = 0
cal_sum_b = 0
cal_msg = ""
cal_neutral_a = 0.0
cal_neutral_b = 0.0

MAX_TRAFFIC = 6
# active, world distance, lane index, speed, colour index, already hit
traffic = [[False, 0.0, 0, 0.0, 0, False] for _ in range(MAX_TRAFFIC)]

spd_val = -1
spd_text = "0 km/h"
dist_val = -1
dist_text = "0 m"
time_val = -1
time_text = "20"
best_text = ""
cp_text = ""


def fmt_best():
    global best_text
    best_text = "BEST " + str(state["best"]) + " m"


fmt_best()


def refresh_hud():
    global spd_val, spd_text, dist_val, dist_text, time_val, time_text
    v = int(speed * 0.6)
    if v != spd_val:
        spd_val = v
        spd_text = str(v) + " km/h"
    v = int(dist / 6)
    if v != dist_val:
        dist_val = v
        dist_text = str(v) + " m"
    v = (time_left + 999) // 1000
    if v != time_val:
        time_val = v
        time_text = str(v)


def start_pressed():
    return badge.pressed(BUTTON_UP) or badge.pressed(BUTTON_SELECT)


def reset_game():
    global mode, dist, speed, px, time_left, next_cp, cps, crash_ms, new_best
    global bonus_ms, next_spawn, last_lane
    for c in traffic:
        c[0] = False
    mode = PLAYING
    dist = 0.0
    speed = 0.0
    px = float(CX0)
    time_left = START_TIME
    next_cp = CP_GAP
    cps = 0
    crash_ms = 0
    new_best = False
    bonus_ms = 0
    next_spawn = 400.0
    last_lane = 1
    refresh_hud()


def start_calibration():
    global mode, cal_count, cal_msg
    mode = CAL1
    cal_count = 0
    cal_msg = ""


# ---------------------------------------------------------------- traffic
def spawn_traffic():
    global last_lane
    td = dist + CAR_Y + 60          # just above the top of the screen
    near = 0
    for c in traffic:
        if c[0] and abs(c[1] - td) < 110:
            near += 1
    if near >= 2:
        return                      # never wall off all three lanes
    lane = random.randint(0, 2)
    if lane == last_lane:
        lane = (lane + random.randint(1, 2)) % 3
    for c in traffic:
        if c[0] and c[2] == lane and abs(c[1] - td) < 80:
            return
    for c in traffic:
        if not c[0]:
            c[0] = True
            c[1] = td
            c[2] = lane
            c[3] = random.uniform(110.0, 190.0)
            c[4] = random.randint(0, len(T_BODIES) - 1)
            c[5] = False
            last_lane = lane
            return


def step_traffic(s):
    global speed, crash_ms
    for c in traffic:
        if not c[0]:
            continue
        # Don't drive through the car ahead in the same lane.
        for o in traffic:
            if o is not c and o[0] and o[2] == c[2] and 0 < o[1] - c[1] < 50 and o[3] < c[3]:
                c[3] = o[3]
        c[1] += c[3] * s
        rel = c[1] - dist
        if rel < -H or rel > CAR_Y + 160:
            c[0] = False
            continue
        if not c[5] and abs(rel) < CAR_H - 6:
            tx = road_cx(c[1]) + LANES[c[2]]
            if abs(tx - px) < CAR_W - 2:
                c[5] = True
                speed *= 0.25
                crash_ms = CRASH_MS


def step_play(dt):
    global dist, speed, px, time_left, next_cp, cps, crash_ms, bonus_ms, bonus_text
    global next_spawn
    s = dt / 1000.0

    if crash_ms > 0:
        crash_ms -= dt
    elif badge.held(BUTTON_UP):
        speed += ACCEL * (1.0 - 0.6 * speed / MAX_SPEED) * s
    if badge.held(BUTTON_DOWN):
        speed -= BRAKE * s
    elif not badge.held(BUTTON_UP) or crash_ms > 0:
        speed -= COAST * s

    cx = road_cx(dist)
    if abs(px - cx) > RH - 3 and speed > OFFROAD_MAX:
        speed -= OFFROAD_DRAG * s
        if speed < OFFROAD_MAX:
            speed = OFFROAD_MAX
    if speed < 0.0:
        speed = 0.0
    elif speed > MAX_SPEED:
        speed = MAX_SPEED

    px += steer * (30.0 + speed * 0.65) * s
    if px < 10:
        px = 10.0
    elif px > W - 10:
        px = float(W - 10)

    dist += speed * s

    if dist >= next_cp:
        cps += 1
        bonus = max(6, 14 - cps)
        time_left += bonus * 1000
        bonus_ms = 1200
        bonus_text = "CHECKPOINT +" + str(bonus) + "s"
        next_cp += CP_GAP
    if bonus_ms > 0:
        bonus_ms -= dt

    if dist >= next_spawn:
        spawn_traffic()
        gap = random.uniform(150.0, 280.0) - min(70.0, dist / 400.0)
        next_spawn = dist + gap

    step_traffic(s)

    time_left -= dt
    if time_left <= 0:
        time_left = 0
        finish()
    refresh_hud()


def finish():
    global mode, over_at, new_best, cp_text
    mode = OVER
    over_at = badge.ticks
    cp_text = "Checkpoints " + str(cps)
    m = int(dist / 6)
    if m > state["best"]:
        state["best"] = m
        new_best = True
        fmt_best()
        save_state()


# ---------------------------------------------------------------- calibration
def step_calibration():
    global mode, cal_count, cal_sum_a, cal_sum_b, cal_msg, cal_neutral_a, cal_neutral_b
    if cal_count > 0:
        cal_sum_a += imu_raw_a
        cal_sum_b += imu_raw_b
        cal_count -= 1
        if cal_count > 0:
            return
        a = cal_sum_a / CAL_SAMPLES
        b = cal_sum_b / CAL_SAMPLES
        if mode == CAL1:
            cal_neutral_a = a
            cal_neutral_b = b
            cal_msg = ""
            mode = CAL2
            return
        da = a - cal_neutral_a
        db = b - cal_neutral_b
        if abs(da) >= abs(db):
            axis, delta, neutral = 0, da, cal_neutral_a
        else:
            axis, delta, neutral = 1, db, cal_neutral_b
        if abs(delta) < MIN_CAL_DELTA:
            cal_msg = "Tilt a bit more, then SELECT"
            return
        state["axis"] = axis
        state["sign"] = 1 if delta > 0 else -1
        state["neutral"] = int(neutral)
        save_state()
        cal_msg = ""
        mode = TITLE
        return

    if badge.pressed(BUTTON_SELECT):
        cal_count = CAL_SAMPLES
        cal_sum_a = 0
        cal_sum_b = 0
    elif badge.pressed(BUTTON_MENU):
        # Skip: steer with LEFT / RIGHT only.
        state["axis"] = 2
        save_state()
        cal_msg = ""
        mode = TITLE
    elif badge.pressed(BUTTON_BACK):
        if mode == CAL2:
            mode = CAL1
            cal_msg = ""
        elif state["axis"] != -1:
            mode = TITLE


# ---------------------------------------------------------------- drawing
def draw_road():
    screen.pen = GRASS_A
    screen.rectangle(screen.clip)
    base = CAR_Y + dist
    k0 = int(math.floor((dist + CAR_Y - H) / S))
    k1 = int(math.floor((dist + CAR_Y) / S))
    rect_ = screen.rectangle
    for k in range(k0, k1 + 1):
        yt = int(base - (k + 1) * S)
        h = int(base - k * S) - yt
        cx = int(road_cx((k + 0.5) * S))
        band = (k >> 1) & 1
        if band:
            screen.pen = GRASS_B
            rect_(0, yt, W, h)
        screen.pen = ROAD_B if band else ROAD_A
        rect_(cx - RH, yt, RH * 2, h)
        screen.pen = KERB_A if k & 1 else KERB_B
        rect_(cx - RH - KERB, yt, KERB, h)
        rect_(cx + RH, yt, KERB, h)
        if k % 3 == 0:
            screen.pen = DASH
            rect_(cx + DASH_X[0], yt, 2, h)
            rect_(cx + DASH_X[1], yt, 2, h)

    # Chequered checkpoint lines (the start line is checkpoint 0).
    for d in (next_cp - CP_GAP, next_cp):
        y = int(base - d)
        if -12 < y < H:
            cx = int(road_cx(d))
            x0 = cx - RH
            screen.pen = WHITE
            rect_(x0, y, RH * 2, 12)
            screen.pen = CHECK_DARK
            for i in range(0, 20, 2):
                rect_(x0 + i * 8, y, 8, 6)
                rect_(x0 + i * 8 + 8, y + 6, 8, 6)


def draw_player(x, y):
    x = int(x)
    y = int(y)
    rr = shape.rounded_rectangle
    screen.pen = TYRE
    screen.rectangle(x - 12, y + 5, 4, 8)
    screen.rectangle(x + 8, y + 5, 4, 8)
    screen.rectangle(x - 12, y + 22, 4, 9)
    screen.rectangle(x + 8, y + 22, 4, 9)
    screen.pen = P_BODY
    screen.shape(rr(x - 9, y + 2, 18, 32, 4))
    screen.shape(rr(x - 6, y, 12, 8, 3))              # pointed nose
    screen.pen = P_STRIPE
    screen.rectangle(x - 2, y, 4, 34)
    screen.rectangle(x - 11, y + 30, 22, 4)           # rear wing
    screen.pen = GLASS
    screen.rectangle(x - 6, y + 12, 12, 7)
    screen.pen = GLASS_HI
    screen.rectangle(x - 5, y + 13, 3, 2)
    screen.pen = HEAD
    screen.rectangle(x - 7, y + 3, 3, 2)
    screen.rectangle(x + 4, y + 3, 3, 2)


def draw_traffic_car(x, y, ci):
    x = int(x)
    y = int(y)
    screen.pen = TYRE
    screen.rectangle(x - 11, y + 5, 3, 8)
    screen.rectangle(x + 8, y + 5, 3, 8)
    screen.rectangle(x - 11, y + 22, 3, 8)
    screen.rectangle(x + 8, y + 22, 3, 8)
    screen.pen = T_BODIES[ci]
    screen.shape(shape.rounded_rectangle(x - 9, y, 18, 34, 5))
    screen.pen = T_ROOFS[ci]
    screen.rectangle(x - 7, y + 13, 14, 12)
    screen.pen = GLASS
    screen.rectangle(x - 6, y + 7, 12, 5)
    screen.rectangle(x - 6, y + 26, 12, 3)
    screen.pen = TAIL
    screen.rectangle(x - 8, y + 31, 4, 2)
    screen.rectangle(x + 4, y + 31, 4, 2)


def draw_traffic():
    base = CAR_Y + dist
    for c in traffic:
        if c[0]:
            y = base - c[1]
            if -CAR_H < y < H:
                draw_traffic_car(road_cx(c[1]) + LANES[c[2]], y, c[4])


def draw_tilt_meter(x, y, w):
    screen.pen = BAR_BG
    screen.rectangle(x, y + 3, w, 4)
    screen.pen = SOFT
    screen.rectangle(x + w // 2 - 1, y, 2, 10)
    screen.pen = BAR_FG
    screen.rectangle(x + w // 2 + int(steer * (w // 2 - 3)) - 3, y, 6, 10)


def centered(text, y, scale=1):
    if scale == 1:
        w = screen.measure_text(text)[0]
        screen.text(text, (W - w) // 2, y)
    else:
        w = screen.measure_text(text, font_size=scale)[0]
        screen.text(text, (W - w) // 2, y, scale)


def draw_hud():
    screen.font = TEXT_FONT
    screen.pen = PANEL
    screen.rectangle(0, 0, W, 26)
    screen.pen = WHITE
    screen.text(spd_text, 6, 7)
    w = screen.measure_text(dist_text)[0]
    screen.text(dist_text, W - w - 6, 7)
    if time_left < 5000 and (badge.ticks // 250) & 1:
        screen.pen = RED
    else:
        screen.pen = GOLD
    centered(time_text, 1, 2)
    if bonus_ms > 0:
        screen.pen = GOLD
        centered(bonus_text, 34)
    draw_tilt_meter(W - 96, H - 16, 88)


def draw_panel(x, y, pw, ph):
    screen.pen = PANEL_EDGE
    screen.shape(shape.rounded_rectangle(x - 2, y - 2, pw + 4, ph + 4, 12))
    screen.pen = PANEL
    screen.shape(shape.rounded_rectangle(x, y, pw, ph, 10))


def draw_title():
    draw_panel(20, 12, W - 40, 158)
    screen.font = TEXT_FONT
    screen.pen = GOLD
    centered("Tilt Racer", 20, 3)
    screen.pen = SOFT
    centered(best_text, 62)
    screen.pen = WHITE
    centered("Tilt to steer (or LEFT/RIGHT)", 80)
    centered("UP gas   DOWN brake", 96)
    centered("Hit checkpoints for more time!", 112)
    screen.pen = GOLD
    centered("UP to start", 132)
    screen.pen = SOFT
    centered("BACK: recalibrate tilt", 150)
    draw_tilt_meter(W - 96, H - 16, 88)


def draw_over():
    pw = 230
    ph = 128
    x = (W - pw) // 2
    y = 44
    draw_panel(x, y, pw, ph)
    screen.font = TEXT_FONT
    screen.pen = RED
    centered("Time up!", y + 8, 2)
    screen.pen = WHITE
    centered("Distance " + dist_text, y + 40)
    centered(cp_text, y + 56)
    if new_best:
        screen.pen = GOLD
        centered("New best!", y + 74)
    else:
        screen.pen = SOFT
        centered(best_text, y + 74)
    screen.pen = WHITE
    centered("UP / SELECT to retry", y + 96)
    screen.pen = SOFT
    centered("BACK: title", y + 112)


def draw_axis_bar(label, value, y):
    screen.pen = SOFT
    screen.text(label, 40, y)
    screen.pen = BAR_BG
    screen.rectangle(70, y + 3, 200, 6)
    screen.pen = SOFT
    screen.rectangle(169, y, 2, 12)
    off = int(value / 16384.0 * 100)
    if off > 98:
        off = 98
    elif off < -98:
        off = -98
    screen.pen = BAR_FG
    screen.rectangle(167 + off, y, 6, 12)


def draw_calibration():
    screen.pen = BG_DARK
    screen.rectangle(screen.clip)
    screen.font = TEXT_FONT
    screen.pen = GOLD
    centered("Tilt setup", 12, 2)
    screen.pen = SOFT
    centered("Step " + ("1" if mode == CAL1 else "2") + " of 2", 44)
    screen.pen = WHITE
    if mode == CAL1:
        centered("Hold the badge how you'll play,", 68)
        centered("then press SELECT", 84)
    else:
        centered("Now tilt it to the RIGHT", 68)
        centered("(like steering right) and press SELECT", 84)
    draw_axis_bar("X", imu_a, 112)
    draw_axis_bar("Y", imu_b, 130)
    if cal_count > 0:
        screen.pen = GOLD
        centered("Hold still...", 156)
    elif cal_msg:
        screen.pen = RED
        centered(cal_msg, 156)
    elif not imu_live:
        screen.pen = RED
        centered("No tilt data yet", 156)
    screen.pen = SOFT
    centered("MENU: skip (buttons only)", 190)
    if mode == CAL2:
        centered("BACK: redo step 1", 206)
    elif state["axis"] != -1:
        centered("BACK: cancel", 206)


def update():
    global dist, px, next_cp
    dt = min(badge.ticks_delta, 50)
    if dt < 0:
        dt = 0

    read_imu(dt)

    if mode == CAL1 or mode == CAL2:
        step_calibration()
        if mode == CAL1 or mode == CAL2:
            draw_calibration()
            return

    compute_steer()

    if mode == PLAYING:
        step_play(dt)
    elif mode == TITLE:
        dist += 120.0 * dt / 1000.0
        px = road_cx(dist)
        if dist >= next_cp:
            next_cp += CP_GAP
        if start_pressed():
            reset_game()
        elif badge.pressed(BUTTON_BACK) or badge.pressed(BUTTON_MENU):
            start_calibration()
            draw_calibration()
            return
    elif badge.ticks - over_at > 450:
        if start_pressed():
            reset_game()
        elif badge.pressed(BUTTON_BACK):
            mode_title()

    draw_road()
    if mode == TITLE:
        draw_player(px, CAR_Y)
        draw_title()
        return
    draw_traffic()
    if crash_ms <= 0 or (badge.ticks // 80) & 1:
        shake = 0
        if crash_ms > 0:
            shake = 2 if (badge.ticks // 40) & 1 else -2
        draw_player(px + shake, CAR_Y)
    draw_hud()
    if mode == OVER:
        draw_over()


def mode_title():
    global mode, dist, next_cp
    mode = TITLE
    dist = 0.0
    next_cp = CP_GAP
    for c in traffic:
        c[0] = False


run(update)
