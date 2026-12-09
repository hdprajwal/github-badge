"""Morse: key dots and dashes on the diamond touch pad (or SELECT) and see them decoded.

Timing follows standard Morse ratios, based on one "unit" (the dot length):
  press shorter than 1.5 units -> dot
  press 1.5 units or longer    -> dash (a little early, so dashes need less holding)
  silence of 3 units           -> end of letter (decode it)
  silence of 7 units           -> end of word (add a space)
UP/DOWN change the speed (words per minute); it is saved between visits.
"""

from badgeware import State

badge.mode(HIRES | VSYNC)

W = screen.width
H = screen.height

TEXT_FONT = font.match           # 1x = 12 px tall; whole-number scales only
screen.font = TEXT_FONT

BG = color.rgb(14, 20, 30)
PANEL = color.rgb(26, 36, 52)
WHITE = color.rgb(255, 255, 255)
SOFT = color.rgb(150, 168, 200)
DIM = color.rgb(90, 104, 128)
AMBER = color.rgb(255, 190, 70)
GREEN = color.rgb(80, 220, 140)
RED = color.rgb(255, 110, 110)

CODES = {
    ".-": "A", "-...": "B", "-.-.": "C", "-..": "D", ".": "E", "..-.": "F",
    "--.": "G", "....": "H", "..": "I", ".---": "J", "-.-": "K", ".-..": "L",
    "--": "M", "-.": "N", "---": "O", ".--.": "P", "--.-": "Q", ".-.": "R",
    "...": "S", "-": "T", "..-": "U", "...-": "V", ".--": "W", "-..-": "X",
    "-.--": "Y", "--..": "Z",
    "-----": "0", ".----": "1", "..---": "2", "...--": "3", "....-": "4",
    ".....": "5", "-....": "6", "--...": "7", "---..": "8", "----.": "9",
    ".-.-.-": ".", "--..--": ",", "..--..": "?", "-.-.--": "!", "-..-.": "/",
    ".--.-.": "@", "---...": ":", "-...-": "=", ".-.-.": "+", "-....-": "-",
    ".----.": "'", ".-..-.": '"', "-.--.": "(", "-.--.-": ")",
}
CHEAT_ROWS = [(letter, code) for code, letter in CODES.items() if "A" <= letter <= "Z"]
CHEAT_ROWS.sort()

MIN_WPM = 5
MAX_WPM = 25
MAX_SYMBOL = 7                   # longest code we accept before forcing a decode
MAX_TEXT = 400                   # characters kept in the decoded text

# Learn mode: letters unlock in this order (short, distinct codes first).
LEARN_ORDER = "ETIANMSOHRUWDKGVFLPJBXCYZQ"
UNLOCK_STREAK = 5        # correct in a row to unlock the next letter
HINT_UNTIL = 2           # show a letter's code until keyed right this many times
FEEDBACK_MS = 900

state = {"wpm": 10, "unlocked": 2, "best_streak": 0}
try:
    State.load("morse", state)
except Exception:
    pass
try:
    state["wpm"] = min(MAX_WPM, max(MIN_WPM, int(state.get("wpm", 10))))
except (TypeError, ValueError):
    state["wpm"] = 10
for _key, _default, _hi in (("unlocked", 2, len(LEARN_ORDER)), ("best_streak", 0, 100000)):
    try:
        state[_key] = min(_hi, max(_default, int(state.get(_key, _default))))
    except (TypeError, ValueError):
        state[_key] = _default


def unit_ms():
    # PARIS standard: one unit = 1200 / WPM milliseconds.
    return 1200 // state["wpm"]


def dash_ms():
    # A press this long or longer is a dash: 1.5 units (10 wpm: 180 ms).
    return unit_ms() * 3 // 2


text = ""                        # decoded text
symbol = ""                      # dots/dashes for the letter being keyed
key_down = False
pressed_at = 0
released_at = 0
word_spaced = True               # avoid stacking spaces during long pauses
last_letter = ""                 # most recent decoded letter, for a flash
flash_until = 0
DECODE, LEARN, CHEAT = 0, 1, 2
view = DECODE

# Learn mode state.
import random
target = ""
streak = 0
known = {}               # letter -> correct answers this session (for hints)
feedback = ""            # "right" / "wrong" / "unlock"
feedback_keyed = ""      # code the player keyed when wrong
feedback_until = 0


def pick_target():
    global target
    pool = LEARN_ORDER[:state["unlocked"]]
    newest = pool[-1]
    choice = target
    # Favour the newest letter, never repeat the same letter twice in a row.
    for _ in range(6):
        choice = newest if random.random() < 0.4 else random.choice(pool)
        if choice != target:
            break
    target = choice


def code_for(letter):
    for code, value in CODES.items():
        if value == letter:
            return code
    return ""


def learn_answer(keyed, now):
    global streak, feedback, feedback_keyed, feedback_until
    if CODES.get(keyed) == target:
        streak += 1
        known[target] = known.get(target, 0) + 1
        feedback = "right"
        if streak > state["best_streak"]:
            state["best_streak"] = streak
            State.save("morse", state)
        if streak % UNLOCK_STREAK == 0 and state["unlocked"] < len(LEARN_ORDER):
            state["unlocked"] += 1
            State.save("morse", state)
            feedback = "unlock"
    else:
        streak = 0
        known[target] = 0          # bring the hint back for this letter
        feedback = "wrong"
        feedback_keyed = keyed
    feedback_until = now + (FEEDBACK_MS * 2 if feedback == "unlock" else FEEDBACK_MS)


pick_target()


def finish_letter(now):
    global symbol, text, last_letter, flash_until, word_spaced
    if not symbol:
        return
    letter = CODES.get(symbol, "?")
    if view == LEARN:
        keyed = symbol
        symbol = ""
        learn_answer(keyed, now)
        return
    text = (text + letter)[-MAX_TEXT:]
    last_letter = letter
    flash_until = now + 600
    symbol = ""
    word_spaced = False


def handle_key(now):
    global key_down, pressed_at, released_at, symbol, word_spaced
    # The key is SELECT: the diamond touch pad or the physical button.
    held = badge.held(BUTTON_SELECT)
    unit = unit_ms()
    if held and not key_down:
        key_down = True
        pressed_at = now
    elif not held and key_down:
        key_down = False
        released_at = now
        duration = now - pressed_at
        symbol += "." if duration < dash_ms() else "-"
        if len(symbol) > MAX_SYMBOL:
            finish_letter(now)
    elif not held:
        gap = now - released_at
        if symbol and gap >= unit * 3:
            finish_letter(now)
        if view == DECODE and not symbol and not word_spaced and gap >= unit * 7:
            add_space()


def add_space():
    global text, word_spaced
    if text and not text.endswith(" "):
        text = (text + " ")[-MAX_TEXT:]
    word_spaced = True


# ------------------------------------------------------------------ touch
# The front art has capacitive touch pads. badge.held() reports a button when
# either its physical switch or its touch pad is active; badge.touched() reports
# only the pad. The four touch direction pads are ignored (they're easy to
# brush by accident), so UP/DOWN/LEFT/RIGHT read the physical buttons only.
# The other touch pads on the front, by shape (checked on the badge):
#   circle      = BACK    -> delete (tap) / clear (hold)
#   diamond     = SELECT  -> the Morse key
#   left dash   = MENU    -> switch between the decoder and Learn
#   right dash  = HOME    -> owned by the launcher
_touched = getattr(badge, "touched", None)


def touching(button):
    if _touched is None:
        return False
    try:
        return bool(_touched(button))
    except Exception:
        return False


def physical(button):
    """True while the physical switch (not the touch pad) is held."""
    return badge.held(button) and not touching(button)


_physical_was = {}


def physical_pressed(button):
    down = physical(button)
    was = _physical_was.get(button, False)
    _physical_was[button] = down
    return down and not was


HOLD_MS = 700           # hold LEFT/RIGHT this long for their second action
hold_started = {}       # button -> ticks when it went down
hold_fired = {}         # button -> long-press action already done


def tap_or_hold(button, now, down=None):
    """Return "tap" on a short press release, "hold" once a press lasts HOLD_MS.

    By default this reads the physical button only, so brushing a touch
    direction pad does nothing. Pass down=touching for a touch pad.
    """
    if (down or physical)(button):
        if button not in hold_started:
            hold_started[button] = now
            hold_fired[button] = False
        elif not hold_fired[button] and now - hold_started[button] >= HOLD_MS:
            hold_fired[button] = True
            return "hold"
        return None
    if button in hold_started:
        fired = hold_fired.pop(button, False)
        hold_started.pop(button, None)
        if not fired:
            return "tap"
    return None


def next_view():
    global view, symbol, feedback
    view = (view + 1) % 3
    symbol = ""
    feedback = ""
    if view == LEARN:
        pick_target()


_touch_was = {}


def touch_pressed(button):
    down = touching(button)
    was = _touch_was.get(button, False)
    _touch_was[button] = down
    return down and not was


def toggle_learn():
    """MENU pad: decoder -> Learn, and Learn or cheat sheet -> decoder."""
    global view, symbol, feedback
    view = LEARN if view == DECODE else DECODE
    symbol = ""
    feedback = ""
    if view == LEARN:
        pick_target()


def handle_controls(now):
    global text, symbol, word_spaced, streak
    if physical_pressed(BUTTON_UP) and state["wpm"] < MAX_WPM:
        state["wpm"] += 1
        State.save("morse", state)
    if physical_pressed(BUTTON_DOWN) and state["wpm"] > MIN_WPM:
        state["wpm"] -= 1
        State.save("morse", state)

    right = tap_or_hold(BUTTON_RIGHT, now)
    left = tap_or_hold(BUTTON_LEFT, now)
    # Touch shortcuts: the circle (BACK pad) works like the LEFT button,
    # the left dash (MENU pad) flips to Learn.
    back = tap_or_hold(BUTTON_BACK, now, touching)
    if touch_pressed(BUTTON_MENU):
        toggle_learn()
        return
    if right == "hold":
        next_view()
        return
    if view == CHEAT:
        if right == "tap":
            next_view()
        return
    if view == LEARN:
        if back in ("tap", "hold"):
            symbol = ""            # the circle clears the marks keyed so far
        if left == "tap":
            # Skip: reveal this letter's code and move on, streak resets.
            symbol = ""
            streak = 0
            known[target] = 0
            pick_target()
        return
    if left == "tap" or back == "tap":
        if symbol:
            symbol = ""
        else:
            text = text[:-1]
        word_spaced = True
    elif left == "hold" or back == "hold":
        text = ""
        symbol = ""
        word_spaced = True
    if right == "tap":
        symbol = ""
        add_space()


# ------------------------------------------------------------------ drawing
def text_w(value, scale=1):
    return screen.measure_text(value, font_size=scale)[0] if scale != 1 else screen.measure_text(value)[0]


def draw_text(value, x, y, scale=1):
    if scale == 1:
        screen.text(value, x, y)
    else:
        screen.text(value, x, y, scale)


def wrap(value, width, scale):
    """Split text into lines that fit width (breaking long words if needed)."""
    lines = []
    line = ""
    for word in value.split(" "):
        candidate = word if not line else line + " " + word
        if text_w(candidate, scale) <= width:
            line = candidate
            continue
        if line:
            lines.append(line)
        while text_w(word, scale) > width:
            cut = len(word)
            while cut > 1 and text_w(word[:cut], scale) > width:
                cut -= 1
            lines.append(word[:cut])
            word = word[cut:]
        line = word
    lines.append(line)
    return lines


def marks_width(code):
    return sum(18 if m == "." else 38 for m in code) - 8 if code else 0


def draw_marks(code, x, y, pen):
    screen.pen = pen
    for mark in code:
        if mark == ".":
            screen.shape(shape.rounded_rectangle(x, y, 10, 10, 5))
            x += 18
        else:
            screen.shape(shape.rounded_rectangle(x, y, 30, 10, 5))
            x += 38
    return x


def draw_learn(now):
    global feedback
    screen.pen = SOFT
    draw_text("LEARN", 16, 8, 2)
    info = "%d/%d letters  %d wpm" % (state["unlocked"], len(LEARN_ORDER), state["wpm"])
    screen.pen = DIM
    draw_text(info, W - 16 - text_w(info), 14)

    if feedback and now >= feedback_until:
        if feedback != "wrong":
            pick_target()
        feedback = ""

    # Target letter, big and centred.
    screen.pen = PANEL
    screen.shape(shape.rounded_rectangle(8, 36, W - 16, 112, 10))
    colour = WHITE
    if feedback in ("right", "unlock"):
        colour = GREEN
    elif feedback == "wrong":
        colour = RED
    screen.pen = colour
    draw_text(target, (W - text_w(target, 5)) // 2, 42, 5)

    code = code_for(target)
    show_hint = known.get(target, 0) < HINT_UNTIL or feedback == "wrong"
    if show_hint:
        draw_marks(code, (W - marks_width(code)) // 2, 112, SOFT)
    else:
        screen.pen = DIM
        msg = "from memory!"
        draw_text(msg, (W - text_w(msg)) // 2, 112)

    # What the player is keying right now (or keyed, if wrong).
    keyed = feedback_keyed if feedback == "wrong" else symbol
    end = draw_marks(keyed, (W - marks_width(keyed)) // 2, 132, RED if feedback == "wrong" else AMBER)
    if key_down and not feedback:
        screen.pen = DIM
        screen.shape(shape.rounded_rectangle(end if keyed else W // 2 - 5, 132, 10, 10, 5))

    draw_press_bar(now, 156)

    # Status line.
    if feedback == "right":
        screen.pen = GREEN
        msg = "Correct!"
    elif feedback == "unlock":
        screen.pen = GREEN
        msg = "New letter unlocked: " + LEARN_ORDER[state["unlocked"] - 1]
    elif feedback == "wrong":
        screen.pen = RED
        got = CODES.get(feedback_keyed, "?")
        msg = "That was %s. Try again" % got
    else:
        screen.pen = SOFT
        msg = "streak %d   best %d" % (streak, state["best_streak"])
    draw_text(msg, (W - text_w(msg)) // 2, 186)

    screen.pen = DIM
    draw_text("diamond key  circle clear  LEFT skip", 10, H - 18)


def draw_symbol(y):
    # Dots and dashes for the current letter, drawn as shapes.
    x = 16
    for mark in symbol:
        screen.pen = AMBER
        if mark == ".":
            screen.shape(shape.rounded_rectangle(x, y + 6, 10, 10, 5))
            x += 18
        else:
            screen.shape(shape.rounded_rectangle(x, y + 6, 30, 10, 5))
            x += 38
    if key_down:
        screen.pen = DIM
        screen.shape(shape.rounded_rectangle(x, y + 6, 10, 10, 5))
    guess = CODES.get(symbol, "?") if symbol else ""
    if guess:
        screen.pen = SOFT
        label = "= " + guess
        draw_text(label, W - 16 - text_w(label, 2), y, 2)


def draw_press_bar(now, y):
    # Shows how long SELECT is held; past the marker it becomes a dash.
    unit = unit_ms()
    left, width, height = 16, W - 32, 8
    screen.pen = PANEL
    screen.shape(shape.rounded_rectangle(left, y, width, height, 4))
    span = unit * 4
    marker = left + width * dash_ms() // span
    if key_down:
        held_for = min(now - pressed_at, span)
        screen.pen = AMBER if held_for < dash_ms() else GREEN
        screen.shape(shape.rounded_rectangle(left, y, max(8, width * held_for // span), height, 4))
    screen.pen = SOFT
    screen.rectangle(marker - 1, y - 3, 2, height + 6)
    screen.pen = DIM
    draw_text("dot", left, y + 12)
    draw_text("dash", marker + 4, y + 12)


def draw_main(now):
    screen.pen = SOFT
    draw_text("MORSE", 16, 8, 2)
    speed = "%d wpm" % state["wpm"]
    screen.pen = DIM
    draw_text(speed, W - 16 - text_w(speed), 14)

    screen.pen = PANEL
    screen.shape(shape.rounded_rectangle(8, 38, W - 16, 32, 8))
    draw_symbol(40)

    draw_press_bar(now, 80)

    # Decoded text area.
    screen.pen = PANEL
    top = 108
    screen.shape(shape.rounded_rectangle(8, top, W - 16, H - top - 24, 8))
    scale = 2
    line_h = 12 * scale + 2
    rows = (H - top - 24 - 12) // line_h
    lines = wrap(text, W - 40, scale)[-rows:]
    y = top + 8
    for i, line in enumerate(lines):
        screen.pen = WHITE
        draw_text(line, 20, y, scale)
        if i == len(lines) - 1 and (now // 500) % 2 == 0:
            screen.pen = AMBER
            screen.rectangle(20 + text_w(line, scale) + 2, y + 2, 3, 12 * scale - 4)
        y += line_h

    screen.pen = DIM
    draw_text("diamond key  circle del  left dash learn", 10, H - 18)


def draw_cheat():
    screen.pen = SOFT
    draw_text("CHEAT SHEET", 16, 8, 2)
    screen.pen = DIM
    hint = "RIGHT: decoder"
    draw_text(hint, W - 16 - text_w(hint), 14)
    cols, rows = 3, 9
    col_w = (W - 24) // cols
    for i, (letter, code) in enumerate(CHEAT_ROWS):
        col, row = i // rows, i % rows
        x = 14 + col * col_w
        y = 40 + row * 21
        screen.pen = WHITE
        draw_text(letter, x, y)
        screen.pen = AMBER
        draw_text(code, x + 16, y)


def update():
    now = badge.ticks
    handle_controls(now)
    if view == DECODE or (view == LEARN and not feedback):
        handle_key(now)
    screen.pen = BG
    screen.rectangle(screen.clip)
    if view == CHEAT:
        draw_cheat()
    elif view == LEARN:
        draw_learn(now)
    else:
        draw_main(now)


run(update)
