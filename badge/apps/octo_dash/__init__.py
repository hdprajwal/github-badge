"""Octo Dash: an underwater endless runner.

An octo-cat (cat head, octopus tentacles) scoots along the seabed.
UP jumps over coral (hold it a little longer for a higher jump).
DOWN squishes flat to duck under drifting jellyfish, or dives when airborne.
UP or SELECT starts a run from the title and game-over screens.
"""

import math
import random

from badgeware import State

badge.mode(HIRES | VSYNC)

W = screen.width
H = screen.height
GROUND = H - 36          # y of the seabed surface

TEXT_FONT = font.match   # 1x = 12 px tall; only whole-number scales work
screen.font = TEXT_FONT

# ---------------------------------------------------------------- saved data
state = {"best": 0}
try:
    State.load("octo_dash", state)
except Exception:
    pass
try:
    state["best"] = max(0, int(state.get("best", 0)))
except (TypeError, ValueError):
    state["best"] = 0

# ---------------------------------------------------------------- palette
SAND = color.rgb(214, 186, 128)
SAND_DARK = color.rgb(176, 148, 96)
SAND_EDGE = color.rgb(236, 210, 150)
ROCK = color.rgb(16, 58, 92)
WEED = color.rgb(40, 150, 110)
WEED_DARK = color.rgb(26, 110, 84)
BUBBLE = color.rgb(170, 225, 255)
BUBBLE_HI = color.rgb(235, 250, 255)
WHITE = color.rgb(255, 255, 255)
SOFT = color.rgb(170, 215, 235)
GOLD = color.rgb(255, 214, 90)
PANEL = color.rgb(6, 20, 44, 200)
PANEL_EDGE = color.rgb(90, 200, 230)

CORAL_PINK = color.rgb(255, 110, 150)
CORAL_PINK_HI = color.rgb(255, 170, 195)
CORAL_ORANGE = color.rgb(255, 150, 60)
CORAL_ORANGE_DK = color.rgb(210, 100, 30)
CORAL_PURPLE = color.rgb(150, 70, 205)
CORAL_PURPLE_HI = color.rgb(195, 130, 240)
JELLY = color.rgb(255, 150, 230, 210)
JELLY_HI = color.rgb(255, 215, 245)
JELLY_LEG = color.rgb(255, 170, 235, 170)

# Water: lighter near the surface, deeper towards the seabed.
BANDS = []
_NB = 8
for _i in range(_NB):
    _t = _i / (_NB - 1)
    BANDS.append(color.rgb(int(26 - 16 * _t), int(118 - 70 * _t), int(160 - 70 * _t)))
BAND_H = GROUND // _NB + 1

# ---------------------------------------------------------------- octo-cat sprite
# Original pixel art: cat head with ears and a cream face, tentacles below.
#   B body  F face  E eye  W eye shine  P nose
HEAD = (
    ".BB........BB.",
    ".BBB......BBB.",
    ".BBBBBBBBBBBB.",
    "BBBBBBBBBBBBBB",
    "BBFFFFFFFFFFBB",
    "BFFWEFFFFWEFFB",
    "BFFEEFFFFEEFFB",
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
LEGS_JUMP = (
    ".BBBBB..BBBBB.",
    ".B.B.B..B.B.B.",
    ".B.B.B..B.B.B.",
)
# Squished flat pose for ducking (8 rows instead of 13), squinting eyes.
DUCK_A = (
    "..B........B..",
    ".BBBBBBBBBBBB.",
    "BBFFFFFFFFFFBB",
    "BFFEEFFFFEEFFB",
    "BFFFFFPPFFFFFB",
    "BBBBBBBBBBBBBB",
    "BB.BB.BB.BB.BB",
    "B..B..B..B..B.",
)
DUCK_B = DUCK_A[:6] + (
    "BB.BB.BB.BB.BB",
    ".B..B..B..B..B",
)
SPRITE_COLORS = {
    "B": color.rgb(186, 160, 255),
    "F": color.rgb(255, 230, 208),
    "E": color.rgb(36, 28, 60),
    "W": color.rgb(255, 255, 255),
    "P": color.rgb(255, 115, 155),
}
SPR_W = 14
SPR_H = 13
DUCK_ROWS = 8


def build_frame(rows):
    """Turn pixel rows into [(pen, [(x, y, w), ...]), ...] runs grouped by colour."""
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
    return [(SPRITE_COLORS[k], groups[k]) for k in "BFEWP" if k in groups]


F_RUN_A, F_RUN_B, F_JUMP, F_DUCK_A, F_DUCK_B = 0, 1, 2, 3, 4
FRAMES = (
    build_frame(HEAD + LEGS_A),
    build_frame(HEAD + LEGS_B),
    build_frame(HEAD + LEGS_JUMP),
    build_frame(DUCK_A),
    build_frame(DUCK_B),
)


def draw_octo(x, y, u, frame):
    x = int(x)
    y = int(y)
    for pen, runs in FRAMES[frame]:
        screen.pen = pen
        for rx, ry, rw in runs:
            screen.rectangle(x + rx * u, y + ry * u, rw * u, u)


# ---------------------------------------------------------------- player
UNIT = 3
PW = SPR_W * UNIT
PH = SPR_H * UNIT
DH = DUCK_ROWS * UNIT
PX = 44                              # fixed screen x
# Forgiving hitboxes (relative to sprite top-left); tentacle tips do not count.
HB_X0 = 3 * UNIT
HB_W = 8 * UNIT
HB_Y0 = 2 * UNIT                     # standing / jumping
HB_H = 9 * UNIT
DHB_Y0 = 1 * UNIT                    # ducking (relative to duck sprite top)
DHB_H = 5 * UNIT
STAND_TOP = GROUND - PH              # sprite top when standing on the seabed
DUCK_TOP = GROUND - DH

GRAVITY = 2000.0                     # px/s^2
JUMP_V = -540.0                      # px/s
HOLD_GRAVITY = 0.58                  # gravity factor while holding UP and rising
DIVE_GRAVITY = 3.2                   # gravity factor while holding DOWN in the air
BUFFER_MS = 130                      # remember an UP press just before landing

# ---------------------------------------------------------------- obstacles
K_TALL, K_WIDE, K_DOUBLE, K_JELLY = 0, 1, 2, 3
KW = (30, 44, 40, 24)                # drawn widths
KH = (48, 24, 38, 20)                # drawn heights
# Hitboxes (x offset, top offset, width, height) relative to (x, top).
KHB = (
    (5, 8, 20, 40),
    (5, 5, 34, 19),
    (3, 6, 34, 32),
    (4, 2, 16, 14),
)
# Jellyfish hitbox bottom sits 5 px above a ducking octo-cat's hitbox top, and
# 7+ px below a standing one's, so DOWN always clears it and standing never does.
_DUCK_HB_TOP = DUCK_TOP + DHB_Y0
_STAND_HB_TOP = STAND_TOP + HB_Y0
JELLY_TOP = _DUCK_HB_TOP - 5 - (KHB[K_JELLY][1] + KHB[K_JELLY][3])
JELLY_BOB = 1                        # tiny bob that keeps both margins
JELLY_SCORE = 150                    # jellyfish start appearing after this score

MAX_OBS = 8
obs = [[False, 0, 0.0, 0.0] for _ in range(MAX_OBS)]   # active, kind, x, phase

START_SPEED = 150.0
MAX_SPEED = 380.0

# ---------------------------------------------------------------- scenery
BUBBLES = [[random.randint(0, W), random.randint(0, GROUND), random.randint(2, 5), random.uniform(14, 34)] for _ in range(12)]
WEEDS = [[i * 64 + random.randint(0, 30), random.randint(4, 7)] for i in range(6)]
ROCKS = ((0, 70, 26), (110, 90, 36), (230, 60, 22), (300, 80, 30))
PEBBLES = [(random.randint(0, W), random.randint(GROUND + 6, H - 4), random.randint(2, 4)) for _ in range(18)]
SCENE_W = W + 80

# ---------------------------------------------------------------- game state
TITLE, PLAYING, OVER = 0, 1, 2
mode = TITLE
py = float(STAND_TOP)                # sprite top while standing / jumping
vy = 0.0
on_ground = True
ducking = False
speed = START_SPEED
distance = 0.0
score = 0
new_best = False
hit_jelly = False
over_at = 0
jump_buffer = 0
gap_left = 0.0
next_kind = K_TALL
scroll = 0.0                         # total scroll for parallax, also runs on title
anim_ms = 0
anim_frame = 0

score_text = "0"
best_text = "BEST 0"


def fmt_best():
    global best_text
    best_text = "BEST " + str(state["best"])


fmt_best()


def start_pressed():
    return badge.pressed(BUTTON_SELECT) or badge.pressed(BUTTON_UP)


def pick_kind():
    if score >= JELLY_SCORE and random.random() < 0.22:
        return K_JELLY
    r = random.random()
    if r < 0.4:
        return K_TALL
    if r < 0.72:
        return K_WIDE
    return K_DOUBLE


def plan_gap(prev_kind):
    """Distance from the previous obstacle's left edge to the next spawn."""
    global next_kind, gap_left
    next_kind = pick_kind()
    # A full held jump lasts about 0.82 s; leave room to land and react.
    min_gap = speed * 0.8 + 40
    if prev_kind == K_JELLY or next_kind == K_JELLY:
        # Switching between ducking and jumping needs extra room.
        min_gap = speed * 1.15 + 80
    gap_left = KW[prev_kind] + min_gap + random.uniform(0, speed * 1.1)


def reset_game():
    global mode, py, vy, on_ground, ducking, speed, distance, score, new_best
    global hit_jelly, jump_buffer, gap_left, next_kind, score_text
    for o in obs:
        o[0] = False
    mode = PLAYING
    py = float(STAND_TOP)
    vy = 0.0
    on_ground = True
    ducking = False
    speed = START_SPEED
    distance = 0.0
    score = 0
    score_text = "0"
    new_best = False
    hit_jelly = False
    jump_buffer = 0
    next_kind = K_TALL
    gap_left = W * 0.6


def spawn(kind):
    for o in obs:
        if not o[0]:
            o[0] = True
            o[1] = kind
            o[2] = float(W + 4)
            o[3] = random.uniform(0, 6.28)
            return


def obstacle_top(o):
    if o[1] == K_JELLY:
        return JELLY_TOP + JELLY_BOB * math.sin(o[3])
    return GROUND - KH[o[1]]


def hits(o):
    hx, hy, hw, hh = KHB[o[1]]
    ox = o[2] + hx
    oy = obstacle_top(o) + hy
    px0 = PX + HB_X0
    if ducking:
        py0 = DUCK_TOP + DHB_Y0
        ph = DHB_H
    else:
        py0 = py + HB_Y0
        ph = HB_H
    return px0 < ox + hw and px0 + HB_W > ox and py0 < oy + hh and py0 + ph > oy


def game_over(kind):
    global mode, over_at, new_best, hit_jelly
    mode = OVER
    over_at = badge.ticks
    hit_jelly = kind == K_JELLY
    if score > state["best"]:
        state["best"] = score
        new_best = True
        fmt_best()
        try:
            State.save("octo_dash", state)
        except Exception:
            pass


def step_play(dt):
    global py, vy, on_ground, ducking, speed, distance, score, score_text
    global jump_buffer, gap_left, anim_ms, anim_frame
    s = dt / 1000.0
    down = badge.held(BUTTON_DOWN)

    if badge.pressed(BUTTON_UP):
        jump_buffer = BUFFER_MS
    elif jump_buffer > 0:
        jump_buffer -= dt

    if on_ground and jump_buffer > 0:
        vy = JUMP_V
        on_ground = False
        jump_buffer = 0

    if not on_ground:
        g = GRAVITY
        if down:
            g *= DIVE_GRAVITY
            if vy < 150:
                vy = 150
        elif vy < 0 and badge.held(BUTTON_UP):
            g *= HOLD_GRAVITY
        vy += g * s
        py += vy * s
        if py >= STAND_TOP:
            py = float(STAND_TOP)
            vy = 0.0
            on_ground = True

    ducking = on_ground and down

    move = speed * s
    distance += move
    speed = min(MAX_SPEED, START_SPEED + distance * 0.012)
    sc = int(distance / 10)
    if sc != score:
        score = sc
        score_text = str(sc)

    for o in obs:
        if o[0]:
            o[2] -= move
            if o[1] == K_JELLY:
                o[3] += s * 4
            if o[2] < -KW[o[1]] - 4:
                o[0] = False
            elif hits(o):
                game_over(o[1])
                return

    gap_left -= move
    if gap_left <= 0:
        k = next_kind
        spawn(k)
        plan_gap(k)

    anim_ms += dt
    if anim_ms > 140:
        anim_ms = 0
        anim_frame ^= 1


# ---------------------------------------------------------------- drawing
def draw_background(ds):
    for i in range(_NB):
        screen.pen = BANDS[i]
        screen.rectangle(0, i * BAND_H, W, BAND_H)

    # Far rocks (slow parallax).
    screen.pen = ROCK
    off = scroll * 0.15
    for rx, rw, rh in ROCKS:
        x = int((rx - off) % SCENE_W) - 40
        screen.shape(shape.rounded_rectangle(x, GROUND - rh, rw, rh + 8, 10))

    # Rising bubbles.
    for b in BUBBLES:
        b[1] -= b[3] * ds
        if b[1] < -12:
            b[1] = GROUND + random.randint(0, 20)
            b[0] = random.randint(0, W)
        bx = int((b[0] - scroll * 0.3) % W)
        by = int(b[1])
        r = b[2]
        screen.pen = BUBBLE
        screen.shape(shape.rounded_rectangle(bx, by, r * 2, r * 2, r))
        screen.pen = BUBBLE_HI
        screen.rectangle(bx + 1, by + 1, 1 + r // 2, 1 + r // 2)

    # Swaying seaweed (mid parallax).
    t = badge.ticks / 600.0
    off = scroll * 0.45
    for wx, segs in WEEDS:
        base = int((wx - off) % SCENE_W) - 40
        for j in range(segs):
            sway = int(math.sin(t + j * 0.7 + wx) * j * 1.2)
            screen.pen = WEED if j % 2 == 0 else WEED_DARK
            screen.rectangle(base + sway, GROUND - (j + 1) * 9, 6, 10)

    # Seabed.
    screen.pen = SAND
    screen.rectangle(0, GROUND, W, H - GROUND)
    screen.pen = SAND_EDGE
    screen.rectangle(0, GROUND, W, 3)
    screen.pen = SAND_DARK
    for x, y, r in PEBBLES:
        screen.rectangle(int((x - scroll) % W), y, r + 1, r)


def draw_obstacle(o):
    kind = o[1]
    x = int(o[2])
    top = int(obstacle_top(o))
    rr = shape.rounded_rectangle
    if kind == K_TALL:
        screen.pen = CORAL_PINK
        screen.shape(rr(x + 11, top, 8, 48, 4))           # trunk
        screen.shape(rr(x + 2, top + 12, 7, 22, 3))        # left arm
        screen.shape(rr(x + 2, top + 28, 14, 6, 3))
        screen.shape(rr(x + 22, top + 4, 7, 20, 3))        # right arm
        screen.shape(rr(x + 15, top + 18, 14, 6, 3))
        screen.pen = CORAL_PINK_HI
        screen.rectangle(x + 13, top + 2, 2, 40)
        screen.rectangle(x + 4, top + 14, 2, 14)
        screen.rectangle(x + 24, top + 6, 2, 14)
    elif kind == K_WIDE:
        screen.pen = CORAL_ORANGE
        screen.shape(rr(x, top, 44, 30, 11))
        screen.pen = CORAL_ORANGE_DK
        for i in range(4):
            screen.rectangle(x + 7 + i * 9, top + 5 + (i % 2) * 5, 3, 10)
        screen.rectangle(x + 6, top + 16, 32, 2)
    elif kind == K_DOUBLE:
        screen.pen = CORAL_PURPLE
        screen.shape(rr(x + 1, top + 10, 11, 32, 4))
        screen.shape(rr(x + 14, top, 12, 42, 4))
        screen.shape(rr(x + 28, top + 14, 11, 28, 4))
        screen.pen = CORAL_PURPLE_HI
        screen.rectangle(x + 3, top + 10, 7, 3)
        screen.rectangle(x + 16, top, 8, 3)
        screen.rectangle(x + 30, top + 14, 7, 3)
    else:
        # Jellyfish: bell plus short wiggling tentacles.
        screen.pen = JELLY
        screen.shape(rr(x, top, 24, 14, 7))
        screen.pen = JELLY_LEG
        wig = 1 if math.sin(o[3] * 2) > 0 else -1
        for i in range(4):
            lx = x + 4 + i * 5 + (wig if i % 2 else -wig)
            screen.rectangle(lx, top + 13, 2, 6)
        screen.pen = JELLY_HI
        screen.rectangle(x + 5, top + 3, 5, 3)


def centered(text, y, scale=1):
    if scale == 1:
        w = screen.measure_text(text)[0]
        screen.text(text, (W - w) // 2, y)
    else:
        w = screen.measure_text(text, font_size=scale)[0]
        screen.text(text, (W - w) // 2, y, scale)


def draw_hud():
    screen.font = TEXT_FONT
    screen.pen = SOFT
    screen.text(best_text, 6, 4)
    screen.pen = WHITE
    w = screen.measure_text(score_text, font_size=2)[0]
    screen.text(score_text, W - w - 6, 2, 2)


def draw_title():
    screen.font = TEXT_FONT
    screen.pen = GOLD
    centered("Octo Dash", 18, 3)
    bob = int(math.sin(badge.ticks / 300.0) * 5)
    frame = (badge.ticks // 200) % 2
    draw_octo((W - SPR_W * 5) // 2, 64 + bob, 5, frame)
    screen.pen = SOFT
    centered(best_text, 146)
    screen.pen = WHITE
    centered("UP jump   DOWN duck", 166)
    screen.pen = GOLD
    centered("UP / SELECT to start", GROUND + 12)


def draw_over():
    pw = 220
    ph = 112
    x = (W - pw) // 2
    y = 40
    screen.pen = PANEL_EDGE
    screen.shape(shape.rounded_rectangle(x - 2, y - 2, pw + 4, ph + 4, 12))
    screen.pen = PANEL
    screen.shape(shape.rounded_rectangle(x, y, pw, ph, 10))
    screen.font = TEXT_FONT
    screen.pen = CORAL_PINK
    centered("Zap! Jelly!" if hit_jelly else "Glub! Coral!", y + 8, 2)
    screen.pen = WHITE
    centered("Score " + score_text, y + 40)
    if new_best:
        screen.pen = GOLD
        centered("New best!", y + 58)
    else:
        screen.pen = SOFT
        centered(best_text, y + 58)
    screen.pen = WHITE
    centered("UP / SELECT to retry", y + 84)


def update():
    global scroll
    dt = min(badge.ticks_delta, 50)
    if dt < 0:
        dt = 0

    if mode == PLAYING:
        step_play(dt)
        scroll += speed * dt / 1000.0
    elif mode == TITLE:
        scroll += 40 * dt / 1000.0
        if start_pressed():
            reset_game()
    elif badge.ticks - over_at > 450 and start_pressed():
        reset_game()

    draw_background(dt / 1000.0)

    if mode == TITLE:
        draw_title()
        return

    for o in obs:
        if o[0]:
            draw_obstacle(o)
    if ducking:
        draw_octo(PX, DUCK_TOP, UNIT, F_DUCK_A + anim_frame)
    elif not on_ground:
        draw_octo(PX, py, UNIT, F_JUMP)
    else:
        draw_octo(PX, py, UNIT, anim_frame)
    draw_hud()
    if mode == OVER:
        draw_over()


run(update)
