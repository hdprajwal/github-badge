"""Beam: type a short message and send it to a nearby badge.

Write a message on an on-screen keyboard (arrows move, SELECT types, BACK
deletes), then hold two badges back to back. Both badges must have Beam open.
Each badge sends its waiting message, if it has one, and saves the one it
receives in its inbox.

Badge-to-badge pairing uses the same `badgeware.link` Link and Proximity flow
as the Contacts app; the keyboard follows the Settings app.
"""

import json

import hints
import missing_details
from pairing import Pairing
from badgeware import State
from badgeware import link as badgelink

try:
    import secrets
except ImportError:
    secrets = None

badge.mode(HIRES | VSYNC)
screen.antialias = image.X2

GAME = "beam"
INBOX_KEY = "beam_inbox"
DRAFT_KEY = "beam_draft"
MAX_LEN = 120
INBOX_LIMIT = 20

EXCHANGE_MS = 8000
DONE_MS = 2500

PALETTE = [
    (88, 58, 247),
    (22, 143, 251),
    (15, 191, 62),
    (247, 54, 120),
]
BASE_STRENGTH = 0.22
MID_STRENGTH = 0.42

white = color.rgb(255, 255, 255)
black = color.rgb(0, 0, 0)
dim_white = color.rgb(255, 255, 255, 140)
faint_white = color.rgb(255, 255, 255, 60)
accent = color.rgb(*PALETTE[2])

title_font = font.ignore
body_font = missing_details.mona_sans()
key_font = font.yesterday
field_font = font.sins
BODY_SIZE = 15
HINT_SIZE = 13

WIDTH = 320
MARGIN = 4
TITLE_X = 8
TITLE_Y = 202

# Keyboard layout (matches Settings).
FIELD_TOP = 4
FIELD_HEIGHT = 50
KEY_GAP = 3
KEY_HEIGHT = 25
KEY_TOP = FIELD_TOP + FIELD_HEIGHT + 6
KEY_UNIT = (WIDTH - MARGIN * 2 - KEY_GAP * 9) // 10
LETTER_ROWS = ("1234567890", "qwertyuiop", "asdfghjkl", "zxcvbnm")
SYMBOL_ROWS = ("!@#$%^&*()", "-_=+[]{}\\|", ";:'\",./?~", "<>`")
SHIFT_OFF, SHIFT_ONCE, SHIFT_LOCK = 0, 1, 2

# Inbox list.
ROW_HEIGHT = 54
ROW_GAP = 4
ROW_PITCH = ROW_HEIGHT + ROW_GAP
LIST_TOP = 8
VISIBLE_ROWS = 3

PAIRING_X = 74
PAIRING_Y = 120
PAIRING_UNIT = 6
COLUMN_X = 232
COLUMN_WIDTH = 160

HINT_STYLE = hints.Style(white, dim_white, black)
HINT_RADIUS = 4
BUTTON_X = {BUTTON_LEFT: 80, BUTTON_RIGHT: 160, BUTTON_SELECT: 240}

pairing = Pairing(PAIRING_X, PAIRING_Y, PAIRING_UNIT)


# ---------------------------------------------------------------- helpers

def secret(key):
    return str(getattr(secrets, key, "") or "").strip()


def shade(rgb, strength):
    return color.rgb(*(round(channel * strength) for channel in rgb))


def measure(text, size=None):
    return screen.measure_text(text, font_size=size) if size else screen.measure_text(text)


def write(text, x, y, size=None):
    if size:
        screen.text(text, x, y, size)
    else:
        screen.text(text, x, y)


def fit(text, width, size=None):
    if measure(text, size)[0] <= width:
        return text
    while text and measure(text + "..", size)[0] > width:
        text = text[:-1]
    return text + ".."


def fit_tail(text, width, size=None):
    while text and measure(text, size)[0] > width:
        text = text[1:]
    return text


def wrap(text, width, size=None):
    """Split text into lines that fit width, breaking long words if needed."""
    lines = []
    line = ""
    for word in text.split(" "):
        candidate = word if not line else line + " " + word
        if measure(candidate, size)[0] <= width:
            line = candidate
            continue
        if line:
            lines.append(line)
        line = ""
        while measure(word, size)[0] > width:
            cut = len(word)
            while cut > 1 and measure(word[:cut], size)[0] > width:
                cut -= 1
            lines.append(word[:cut])
            word = word[cut:]
        line = word
    if line:
        lines.append(line)
    return lines


def centred(text, y, typeface, pen, size=None):
    screen.font = typeface
    screen.pen = pen
    text = fit(text, WIDTH - 16, size)
    write(text, (WIDTH - measure(text, size)[0]) / 2, y, size)


def column(text, y, typeface, pen, size=None):
    screen.font = typeface
    screen.pen = pen
    text = fit(text, COLUMN_WIDTH, size)
    write(text, COLUMN_X - measure(text, size)[0] / 2, y, size)


def draw_ribbon(title):
    screen.font = title_font
    screen.pen = white
    screen.text(title, TITLE_X, TITLE_Y)


def hint_size(label, shape):
    screen.font = body_font
    return hints.hint_width(shape, HINT_RADIUS) + 6 + measure(label, HINT_SIZE)[0]


def draw_hint(label, shape, left):
    screen.font = body_font
    dots_width = hints.hint_width(shape, HINT_RADIUS)
    hints.draw_hint(HINT_STYLE, shape, shape, left + dots_width / 2, 219, HINT_RADIUS)
    screen.pen = dim_white
    write(label, left + dots_width + 6, 211, HINT_SIZE)


def draw_hints(*pairs):
    if not hints.flipped() and all(len(shape) == 1 and shape[0] in BUTTON_X for _, shape in pairs):
        for label, shape in pairs:
            draw_hint(label, shape, BUTTON_X[shape[0]] - hint_size(label, shape) / 2)
        return
    right = WIDTH - TITLE_X
    for label, shape in pairs:
        right -= hint_size(label, shape)
        draw_hint(label, shape, right)
        right -= 12


def draw_tile(left, top, width, height, rgb, selected):
    if selected:
        screen.pen = white
        screen.rectangle(left, top, width, height)
        screen.pen = color.rgb(*rgb)
        screen.rectangle(left + 2, top + 2, width - 4, height - 4)
    else:
        screen.pen = shade(rgb, BASE_STRENGTH)
        screen.rectangle(left, top, width, height)


def clean_message(value):
    if not isinstance(value, dict):
        return None
    sender = str(value.get("from", "")).strip()[:40]
    text = str(value.get("text", "")).strip()[:MAX_LEN]
    if not text:
        return None
    return {"from": sender or "someone", "text": text}


# ---------------------------------------------------------------- storage

class Inbox:
    def __init__(self):
        saved = {"messages": []}
        State.load(INBOX_KEY, saved)
        raw = saved.get("messages")
        self.messages = []
        for entry in raw if isinstance(raw, list) else []:
            message = clean_message(entry)
            if message is not None:
                self.messages.append(message)

    def add(self, message):
        self.messages.insert(0, message)
        del self.messages[INBOX_LIMIT:]
        self.save()

    def remove(self, index):
        if 0 <= index < len(self.messages):
            self.messages.pop(index)
            self.save()

    def save(self):
        try:
            State.save(INBOX_KEY, {"messages": self.messages})
        except OSError as error:
            print("beam: could not save inbox:", error)


def load_draft():
    saved = {"text": ""}
    State.load(DRAFT_KEY, saved)
    text = saved.get("text")
    return text[:MAX_LEN] if isinstance(text, str) else ""


def save_draft(text):
    try:
        State.save(DRAFT_KEY, {"text": text})
    except OSError as error:
        print("beam: could not save draft:", error)


# ---------------------------------------------------------------- exchange

class Exchange:
    """Send our message (or 'nothing') and receive theirs, in chunks."""

    def __init__(self, outgoing):
        self.outgoing = json.dumps(outgoing).encode() if outgoing else None
        self.chunks = None
        self.sent = 0
        self.said_none = False
        self.parts = {}
        self.received = None
        self.they_have_none = False
        self.acked = outgoing is None

    def pump(self, link):
        if self.outgoing is None:
            if not self.said_none and link.send(b"N"):
                self.said_none = True
            return
        if self.chunks is None:
            size = max(1, link.capacity() - 3)
            self.chunks = [self.outgoing[i:i + size] for i in range(0, len(self.outgoing), size)]
        while self.sent < len(self.chunks):
            chunk = b"C" + bytes((self.sent, len(self.chunks))) + self.chunks[self.sent]
            if not link.send(chunk):
                return
            self.sent += 1

    def receive(self, message, link):
        kind = message[:1]
        if kind == b"K":
            self.acked = True
        elif kind == b"N":
            self.they_have_none = True
        elif kind == b"C" and len(message) >= 3 and self.received is None:
            total = message[2]
            self.parts[message[1]] = message[3:]
            if len(self.parts) == total:
                try:
                    data = b"".join(self.parts[i] for i in range(total))
                    received = clean_message(json.loads(data))
                except (KeyError, ValueError):
                    received = None
                if received is not None:
                    self.received = received
                    link.send(b"K")

    @property
    def got_theirs(self):
        return self.received is not None or self.they_have_none

    @property
    def done(self):
        return self.acked and self.got_theirs


# ---------------------------------------------------------------- keyboard

class Key:
    def __init__(self, label, action, units):
        self.label = label
        self.action = action
        self.units = units
        self.left = 0
        self.top = 0
        self.width = 0

    @property
    def centre(self):
        return self.left + self.width / 2


class Keyboard:
    def __init__(self, value):
        self.value = value
        self.shift = SHIFT_ONCE if not value else SHIFT_OFF
        self.symbols = False
        self.row = 1
        self.column = 0
        self.rows = []
        self.build()

    def build(self):
        source = SYMBOL_ROWS if self.symbols else LETTER_ROWS
        upper = self.shift != SHIFT_OFF and not self.symbols
        rows = []
        for index, characters in enumerate(source):
            keys = [Key(c.upper() if upper else c, c.upper() if upper else c, 1) for c in characters]
            if index == 3:
                if not self.symbols:
                    keys.insert(0, Key(("shift", "Shift", "SHIFT")[self.shift], "shift", 1.5))
                keys.append(Key("del", "delete", 1.5))
            rows.append(keys)
        rows.append([
            Key("abc" if self.symbols else "#+=", "symbols", 2),
            Key("space", " ", 5),
            Key("done", "done", 3),
        ])
        for index, keys in enumerate(rows):
            for key in keys:
                key.width = int(key.units * KEY_UNIT + (key.units - 1) * KEY_GAP)
            width = sum(key.width for key in keys) + KEY_GAP * (len(keys) - 1)
            x = (WIDTH - width) // 2
            for key in keys:
                key.left = x
                key.top = KEY_TOP + index * (KEY_HEIGHT + KEY_GAP)
                x += key.width + KEY_GAP
        self.rows = rows
        self.column = min(self.column, len(rows[self.row]) - 1)

    @property
    def selected(self):
        return self.rows[self.row][self.column]

    def move_row(self, step):
        centre = self.selected.centre
        self.row = (self.row + step) % len(self.rows)
        keys = self.rows[self.row]
        self.column = min(range(len(keys)), key=lambda i: abs(keys[i].centre - centre))

    def press(self, key):
        """Returns True when the user pressed done."""
        if key.action == "shift":
            self.shift = (self.shift + 1) % 3
            self.build()
        elif key.action == "symbols":
            self.symbols = not self.symbols
            self.build()
        elif key.action == "delete":
            self.value = self.value[:-1]
        elif key.action == "done":
            return True
        elif len(self.value) < MAX_LEN:
            self.value += key.action
            if self.shift == SHIFT_ONCE:
                self.shift = SHIFT_OFF
                self.build()
        return False

    def update(self):
        if badge.pressed(BUTTON_RIGHT):
            self.column = (self.column + 1) % len(self.rows[self.row])
        if badge.pressed(BUTTON_LEFT):
            self.column = (self.column - 1) % len(self.rows[self.row])
        if badge.pressed(BUTTON_DOWN):
            self.move_row(1)
        if badge.pressed(BUTTON_UP):
            self.move_row(-1)
        if badge.pressed(BUTTON_BACK):
            self.value = self.value[:-1]
        if badge.pressed(BUTTON_SELECT):
            return self.press(self.selected)
        return False

    def draw(self):
        screen.pen = shade(PALETTE[0], BASE_STRENGTH)
        screen.rectangle(MARGIN, FIELD_TOP, WIDTH - MARGIN * 2, FIELD_HEIGHT)
        screen.font = body_font
        inner = WIDTH - MARGIN * 2 - 20
        lines = wrap(self.value, inner, BODY_SIZE) or [""]
        lines = lines[-2:]
        screen.pen = white
        for i, line in enumerate(lines):
            write(line, MARGIN + 8, FIELD_TOP + 5 + i * 20, BODY_SIZE)
        if (badge.ticks // 500) % 2 == 0:
            last = lines[-1]
            cursor_x = MARGIN + 8 + measure(last, BODY_SIZE)[0] + 2
            screen.rectangle(cursor_x, FIELD_TOP + 7 + (len(lines) - 1) * 20, 2, 16)
        screen.pen = dim_white
        count = "%d/%d" % (len(self.value), MAX_LEN)
        write(count, WIDTH - MARGIN - 6 - measure(count, HINT_SIZE)[0], FIELD_TOP + FIELD_HEIGHT - 16, HINT_SIZE)

        for row_index, keys in enumerate(self.rows):
            for column_index, key in enumerate(keys):
                selected = row_index == self.row and column_index == self.column
                rgb = PALETTE[row_index % len(PALETTE)]
                draw_tile(key.left, key.top, key.width, KEY_HEIGHT, rgb, selected)
                if not selected and key.action == "shift" and self.shift != SHIFT_OFF:
                    screen.pen = shade(rgb, MID_STRENGTH)
                    screen.rectangle(key.left, key.top, key.width, KEY_HEIGHT)
                screen.font = key_font
                width, _ = screen.measure_text(key.label)
                screen.pen = white
                screen.text(key.label, key.left + (key.width - width) // 2, key.top + 4)


# ---------------------------------------------------------------- app

class Beam:
    HOME = 0
    COMPOSE = 1
    EXCHANGE = 2
    DONE = 3
    INBOX = 4
    READ = 5

    def __init__(self):
        self.link = badgelink.Link(GAME)
        self.proximity = badgelink.Proximity(self.link)
        self.name = secret("CONTACT_NAME") or secret("GITHUB_USERNAME") or self.link.name
        self.inbox = Inbox()
        self.draft = load_draft()
        self.keyboard = None
        self.exchange = None
        self.partner_name = ""
        self.result = ""
        self.message = ""
        self.mode = self.HOME
        self.mode_at = 0
        self.was_linked = False
        self.cursor = 0
        self.top_row = 0
        self.glow = 0.0

    def set_mode(self, mode, now):
        self.mode = mode
        self.mode_at = now

    def part(self, now, message=""):
        partner = self.link.partner
        self.proximity.rest(partner.id if partner else None, now)
        self.link.leave()
        self.exchange = None
        self.message = message
        self.set_mode(self.HOME, now)

    # ---- frame logic

    def update(self, now):
        self.link.pump()
        linked = self.link.linked
        if linked and not self.was_linked:
            if self.mode == self.HOME:
                partner = self.link.partner
                self.partner_name = partner.name if partner else "a badge"
                outgoing = {"from": self.name, "text": self.draft} if self.draft else None
                self.exchange = Exchange(outgoing)
                self.message = ""
                self.set_mode(self.EXCHANGE, now)
            else:
                self.link.leave()
        if self.was_linked and not linked and self.mode == self.EXCHANGE:
            self.proximity.clear()
            if self.exchange is not None and (self.exchange.received is not None or self.exchange.acked and self.draft):
                self.finish(now)
            else:
                self.exchange = None
                self.message = "they walked away"
                self.set_mode(self.HOME, now)
        self.was_linked = linked

        if linked:
            for message in self.link.receive():
                if self.exchange is not None:
                    self.exchange.receive(message, self.link)

        if self.mode == self.HOME:
            self.home_frame(now)
        elif self.mode == self.COMPOSE:
            self.compose_frame(now)
        elif self.mode == self.EXCHANGE:
            self.exchange_frame(now)
        elif self.mode == self.DONE:
            if now - self.mode_at > DONE_MS or badge.pressed(BUTTON_SELECT):
                self.set_mode(self.HOME, now)
        elif self.mode == self.INBOX:
            self.inbox_frame(now)
        elif self.mode == self.READ:
            self.read_frame(now)
        self.link.update()

        self.glow *= 0.95
        lights = self.proximity.lights(now) if self.mode == self.HOME else None
        if lights is None:
            badge.caselights(max(self.glow, 0.5 if self.mode == self.EXCHANGE else 0))
        else:
            badge.caselights(*lights)

    def home_frame(self, now):
        self.proximity.update(now)
        if badge.pressed(BUTTON_SELECT):
            self.proximity.clear()
            self.keyboard = Keyboard(self.draft)
            self.set_mode(self.COMPOSE, now)
        elif badge.pressed(BUTTON_RIGHT) and self.inbox.messages:
            self.proximity.clear()
            self.cursor = 0
            self.top_row = 0
            self.set_mode(self.INBOX, now)
        elif badge.pressed(BUTTON_LEFT) and self.draft:
            self.draft = ""
            save_draft("")
            self.message = "message cleared"

    def compose_frame(self, now):
        if self.keyboard.update():
            self.draft = self.keyboard.value.strip()
            save_draft(self.draft)
            self.keyboard = None
            self.message = "ready to beam" if self.draft else ""
            self.set_mode(self.HOME, now)

    def exchange_frame(self, now):
        self.exchange.pump(self.link)
        if self.exchange.done:
            self.finish(now)
        elif now - self.mode_at > EXCHANGE_MS:
            self.part(now, "beam failed, try again")

    def finish(self, now):
        exchange = self.exchange
        got = exchange.received
        sent = bool(self.draft) and exchange.acked
        if got is not None:
            self.inbox.add(got)
            self.glow = 1.0
        if got is not None and sent:
            self.result = "swapped messages"
        elif got is not None:
            self.result = "message received"
        elif sent:
            self.result = "message sent"
        else:
            self.result = "no messages to beam"
        if sent:
            self.draft = ""
            save_draft("")
        self.part(now)
        self.set_mode(self.DONE, now)

    def inbox_frame(self, now):
        count = len(self.inbox.messages)
        if count == 0 or badge.pressed(BUTTON_BACK) or badge.pressed(BUTTON_LEFT):
            self.set_mode(self.HOME, now)
            return
        if badge.pressed(BUTTON_DOWN):
            self.cursor = (self.cursor + 1) % count
        if badge.pressed(BUTTON_UP):
            self.cursor = (self.cursor - 1) % count
        self.top_row = max(min(self.top_row, self.cursor), self.cursor - VISIBLE_ROWS + 1)
        if badge.pressed(BUTTON_SELECT):
            self.set_mode(self.READ, now)

    def read_frame(self, now):
        if badge.pressed(BUTTON_LEFT) or badge.pressed(BUTTON_BACK):
            self.set_mode(self.INBOX, now)
        elif badge.pressed(BUTTON_RIGHT):
            self.inbox.remove(self.cursor)
            self.cursor = max(0, min(self.cursor, len(self.inbox.messages) - 1))
            self.set_mode(self.INBOX if self.inbox.messages else self.HOME, now)

    # ---- drawing

    def draw(self, now):
        screen.pen = black
        screen.clear()
        if self.mode == self.HOME:
            self.draw_home(now)
        elif self.mode == self.COMPOSE:
            self.keyboard.draw()
            draw_ribbon("write")
            draw_hints(("type", (BUTTON_SELECT,)))
        elif self.mode == self.EXCHANGE:
            centred(self.partner_name, 80, title_font, white)
            centred("beaming...", 112, body_font, dim_white, BODY_SIZE)
            remaining = max(0, EXCHANGE_MS - (now - self.mode_at))
            screen.pen = faint_white
            screen.rectangle(TITLE_X, 150, int((WIDTH - TITLE_X * 2) * remaining / EXCHANGE_MS), 4)
        elif self.mode == self.DONE:
            centred(self.result, 90, title_font, white)
            centred("with " + self.partner_name, 122, body_font, dim_white, BODY_SIZE)
        elif self.mode == self.INBOX:
            self.draw_inbox()
        elif self.mode == self.READ:
            self.draw_read()

    def draw_draft_card(self, top):
        draw_tile(MARGIN, top, WIDTH - MARGIN * 2, 70, PALETTE[0], False)
        screen.font = body_font
        screen.pen = dim_white
        write("your message", MARGIN + 10, top + 6, HINT_SIZE)
        if self.draft:
            screen.pen = white
            lines = wrap(self.draft, WIDTH - MARGIN * 2 - 20, BODY_SIZE)
            if len(lines) > 2:
                lines = lines[:2]
                lines[1] = fit(lines[1] + " ...", WIDTH - MARGIN * 2 - 20, BODY_SIZE)
            for i, line in enumerate(lines):
                write(line, MARGIN + 10, top + 24 + i * 19, BODY_SIZE)
        else:
            screen.pen = faint_white
            write("none yet: press SELECT to write", MARGIN + 10, top + 30, BODY_SIZE)

    def draw_home(self, now):
        self.draw_draft_card(LIST_TOP)
        peer = self.proximity.syncing()
        remaining = self.proximity.cooling(now)
        subtitle = None
        if peer is not None:
            progress = self.proximity.progress(now)
            pairing.draw_together(now)
            column("connecting..." if progress >= 1.0 else "syncing", 100, title_font, white)
            column(peer.name, 128, body_font, dim_white, BODY_SIZE)
            left = COLUMN_X - COLUMN_WIDTH / 2
            screen.pen = faint_white
            screen.rectangle(left, 154, COLUMN_WIDTH, 8)
            screen.pen = accent
            screen.rectangle(left, 154, int(COLUMN_WIDTH * progress), 8)
        elif remaining is not None:
            pairing.draw_apart()
            column("pull apart", 108, title_font, white)
            subtitle = "to beam again"
        else:
            pairing.draw_loop(now)
            column("hold badges", 96, title_font, white)
            column("back to back", 120, title_font, white)
            subtitle = "to beam" if self.draft else "to receive"
        if self.message:
            subtitle = self.message
        if subtitle:
            column(subtitle, 150, body_font, dim_white, BODY_SIZE)

        count = len(self.inbox.messages)
        draw_ribbon("%d message%s" % (count, "" if count == 1 else "s") if count else "beam")
        pairs = [("write", (BUTTON_SELECT,))]
        if count:
            pairs.append(("inbox", (BUTTON_RIGHT,)))
        if self.draft:
            pairs.append(("clear", (BUTTON_LEFT,)))
        draw_hints(*pairs)

    def draw_inbox(self):
        messages = self.inbox.messages
        for row in range(VISIBLE_ROWS):
            index = self.top_row + row
            if index >= len(messages):
                break
            message = messages[index]
            top = LIST_TOP + row * ROW_PITCH
            draw_tile(MARGIN, top, WIDTH - MARGIN * 2, ROW_HEIGHT, PALETTE[index % len(PALETTE)], index == self.cursor)
            screen.font = title_font
            screen.pen = white
            write(fit(message["from"], WIDTH - 40), MARGIN + 12, top + 4)
            screen.font = body_font
            screen.pen = dim_white
            write(fit(message["text"], WIDTH - MARGIN * 2 - 24, BODY_SIZE), MARGIN + 12, top + 30, BODY_SIZE)
        draw_ribbon("%d of %d" % (self.cursor + 1, len(messages)))
        draw_hints(("read", (BUTTON_SELECT,)), ("back", (BUTTON_LEFT,)))

    def draw_read(self):
        message = self.inbox.messages[self.cursor]
        screen.font = title_font
        screen.pen = accent
        write(fit("from " + message["from"], WIDTH - 20), TITLE_X + 4, 10)
        screen.font = body_font
        screen.pen = white
        for i, line in enumerate(wrap(message["text"], WIDTH - 24, BODY_SIZE)[:8]):
            write(line, TITLE_X + 4, 46 + i * 19, BODY_SIZE)
        draw_hints(("back", (BUTTON_LEFT,)), ("delete", (BUTTON_RIGHT,)))


app = Beam()


def update():
    now = badge.ticks
    app.update(now)
    app.draw(now)


def on_exit():
    badge.caselights(0)
    app.link.close()


run(update)
