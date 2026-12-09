"""Badge: a carousel of scannable profile cards, GitHub then LinkedIn.

Each card shows the owner's name, the profile handle and a QR code that opens
the profile on a phone. LEFT / RIGHT switch cards, SELECT pauses or resumes the
automatic rotation. Details come from the badge's secrets.py (the same fields
Settings edits), so nothing personal is stored in this app.
"""

badge.mode(HIRES | VSYNC)

SECRETS_FILE = "/system/secrets.py"
KEYS = ("GITHUB_USERNAME", "CONTACT_NAME", "CONTACT_LINKEDIN")

ROTATE_MS = 8000   # time on each card while auto-rotating
SLIDE_MS = 350     # length of the slide between cards
MARGIN = 14
QR_MAX = 150       # largest QR edge, scaled by a whole number of pixels
QUIET = 6          # white margin around the code so phones can read it

WHITE = color.rgb(255, 255, 255)
QR_PAPER = color.rgb(255, 255, 255)
TEXT_FONT = font.match   # scales in whole steps only


def load_secrets():
    """Use secrets.py from the import path, filling gaps from /system/secrets.py."""
    values = {}
    try:
        import secrets
        for key in KEYS:
            values[key] = getattr(secrets, key, "")
    except ImportError:
        pass
    if not all(str(values.get(key, "") or "").strip() for key in KEYS):
        extra = {}
        try:
            with open(SECRETS_FILE) as f:
                exec(f.read(), extra)
        except (OSError, SyntaxError):
            extra = {}
        for key in KEYS:
            if not str(values.get(key, "") or "").strip():
                values[key] = extra.get(key, "")
    return {key: str(values.get(key, "") or "").strip() for key in KEYS}


def github_url(value):
    value = value.strip().lstrip("@")
    if not value:
        return ""
    if "github.com/" in value:
        return "https://github.com/" + value.split("github.com/")[-1].strip("/")
    return "https://github.com/" + value.strip("/")


def linkedin_url(value):
    value = value.strip()
    if not value:
        return ""
    if "linkedin.com/" in value:
        return value if value.startswith("https://") else "https://" + value.split("://")[-1]
    return "https://www.linkedin.com/in/" + value.strip("/")


def short(url):
    return url.split("://")[-1].replace("www.", "")


SECRETS = load_secrets()
NAME = SECRETS["CONTACT_NAME"] or SECRETS["GITHUB_USERNAME"] or "Your Name"


def make_card(label, url, handle, bg, accent, missing_key):
    return {
        "label": label,
        "url": url,
        "handle": handle,
        "link": short(url) if url else "",
        "qr": image.qr(url, image.QR_LOW, 2) if url else None,
        "bg": bg,
        "accent": accent,
        "missing": missing_key,
    }


GH = github_url(SECRETS["GITHUB_USERNAME"])
LI = linkedin_url(SECRETS["CONTACT_LINKEDIN"])

CARDS = [
    make_card("GitHub", GH, "@" + GH.rsplit("/", 1)[-1] if GH else "",
              color.rgb(13, 17, 23), color.rgb(63, 185, 80), "GITHUB_USERNAME"),
    make_card("LinkedIn", LI, LI.rstrip("/").rsplit("/", 1)[-1] if LI else "",
              color.rgb(10, 102, 194), color.rgb(190, 222, 255), "CONTACT_LINKEDIN"),
]

W = screen.width
H = screen.height

screen.font = TEXT_FONT
LINE_H = screen.measure_text("Ag")[1]


def width_of(text, scale=1):
    return screen.measure_text(text, font_size=scale)[0] if scale != 1 else screen.measure_text(text)[0]


def best_scale(text, width, largest=3):
    for scale in range(largest, 0, -1):
        if width_of(text, scale) <= width:
            return scale
    return 1


def fit(text, width, scale=1):
    if width_of(text, scale) <= width:
        return text
    while text and width_of(text + "..", scale) > width:
        text = text[:-1]
    return text + ".."


def put(text, x, y, scale=1):
    if scale == 1:
        screen.text(text, x, y)
    else:
        screen.text(text, x, y, scale)


# Layout shared by every card: QR on the right, text on the left.
def qr_size(qr):
    if qr is None:
        return QR_MAX
    size = max(1, QR_MAX // qr.width) * qr.width
    while size > qr.width and size + QUIET * 2 > H - MARGIN * 2 - 16:
        size -= qr.width
    return size


QR_BOX = max(qr_size(card["qr"]) for card in CARDS) + QUIET * 2
QR_X = W - MARGIN - QR_BOX
QR_Y = (H - 16 - QR_BOX) // 2
TEXT_W = QR_X - MARGIN * 2
NAME_SCALE = best_scale(NAME, TEXT_W, 2)


def draw_card(card, dx):
    screen.pen = card["bg"]
    screen.rectangle(dx, 0, W, H)

    x = dx + MARGIN
    y = MARGIN
    screen.font = TEXT_FONT

    screen.pen = card["accent"]
    put(card["label"], x, y, 2)
    y += LINE_H * 2 + 10

    screen.pen = WHITE
    put(fit(NAME, TEXT_W, NAME_SCALE), x, y, NAME_SCALE)
    y += LINE_H * NAME_SCALE + 6

    if card["handle"]:
        screen.pen = card["accent"]
        put(fit(card["handle"], TEXT_W), x, y)
        y += LINE_H + 14
        screen.pen = color.rgb(255, 255, 255, 170)
        put("Scan to open", x, y)
        put("my profile", x, y + LINE_H + 2)

    box_x = dx + QR_X
    screen.pen = QR_PAPER
    screen.shape(shape.rounded_rectangle(box_x, QR_Y, QR_BOX, QR_BOX, 8))
    qr = card["qr"]
    if qr is None:
        screen.pen = color.rgb(87, 96, 106)
        lines = ("Set", card["missing"], "in Settings")
        for i, line in enumerate(lines):
            line = fit(line, QR_BOX - 8)
            put(line, box_x + (QR_BOX - width_of(line)) // 2, QR_Y + QR_BOX // 2 - 24 + i * 16)
        return
    size = qr_size(qr)
    off = (QR_BOX - size) // 2
    screen.blit(
        qr,
        rect(0, 0, qr.width, qr.height),
        rect(box_x + off, QR_Y + off, size, size),
        image.NEAREST,
    )


def draw_dots(current, auto):
    gap = 14
    left = (W - gap * (len(CARDS) - 1)) // 2
    y = H - 12
    for i in range(len(CARDS)):
        screen.pen = WHITE if i == current else color.rgb(255, 255, 255, 90)
        r = 4 if i == current else 3
        screen.shape(shape.circle(left + i * gap, y, r))
    if not auto:
        screen.pen = color.rgb(255, 255, 255, 170)
        put("paused", W - MARGIN - width_of("paused"), H - 12 - LINE_H // 2)


index = 0
previous = None      # card we are sliding away from
direction = 1        # +1 slides left (next), -1 slides right (back)
slide_start = 0
shown_at = None
auto = True


def go(step):
    global index, previous, direction, slide_start, shown_at
    previous = index
    index = (index + step) % len(CARDS)
    direction = 1 if step > 0 else -1
    slide_start = badge.ticks
    shown_at = badge.ticks


def update():
    global previous, shown_at, auto

    now = badge.ticks
    if shown_at is None:
        shown_at = now

    if badge.pressed(BUTTON_RIGHT):
        go(1)
    elif badge.pressed(BUTTON_LEFT):
        go(-1)
    elif badge.pressed(BUTTON_SELECT):
        auto = not auto
        shown_at = now
    elif auto and now - shown_at >= ROTATE_MS:
        go(1)

    if previous is not None:
        t = (now - slide_start) / SLIDE_MS
        if t >= 1:
            previous = None
        else:
            t = 1 - (1 - t) * (1 - t)   # ease out
            shift = int(W * t) * direction
            draw_card(CARDS[previous], -shift)
            draw_card(CARDS[index], W * direction - shift)
    if previous is None:
        draw_card(CARDS[index], 0)

    draw_dots(index, auto)


run(update)
