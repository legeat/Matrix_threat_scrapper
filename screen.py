"""Four text rows and a row of drone icons on the 64x32 panel.
Text wider than the panel scrolls."""
import displayio

W = 64
GAP = 12                 # empty pixels between the end and start of scrolling text
ROWS_Y = (0, 6, 13, 19)
COLOURS = {"green": 0x00C020, "yellow": 0xFFB000, "red": 0xFF0000,
           "grey": 0x707070, "white": 0xFFFFFF, "blue": 0x2050C0}

# 3x5 glyphs: five rows, 3 bits each
FONT = {
    " ": "00000", "A": "25755", "B": "65656", "C": "34443", "D": "65556",
    "E": "74647", "F": "74644", "G": "34553", "H": "55755", "I": "72227",
    "J": "11152", "K": "55655", "L": "44447", "M": "57755", "N": "65555",
    "O": "25552", "P": "65644", "Q": "25563", "R": "65655", "S": "34216",
    "T": "72222", "U": "55557", "V": "55552", "W": "55775", "X": "55255",
    "Y": "55222", "Z": "71247", "0": "75557", "1": "26227", "2": "71747",
    "3": "71717", "4": "55711", "5": "74717", "6": "74757", "7": "71122",
    "8": "75757", "9": "75717", ":": "02020", ",": "00024", ".": "00002",
    "+": "02720", "-": "00700", "?": "71202", "/": "11244", "(": "12221",
    ")": "42224",
}

DRONE = ("..#..", ".###.", ".###.", "#####", "#.#.#")
ICON_STEP = 6            # 5 px icon + 1 px gap
MAX_ICONS = 10           # what fits across the panel


def draw_text(bmp, text, x, y=0, colour=1):
    for ch in text:
        glyph = FONT.get(ch, FONT["?"])
        for gy in range(5):
            bits = int(glyph[gy])
            for gx in range(3):
                if bits & (4 >> gx):
                    bmp[x + gx, y + gy] = colour
        x += 4


class Icons:
    """One icon per drone: red = Kyiv, amber = oblast. More than ten: '+N'."""

    def __init__(self, y):
        self.counts = (0, 0)
        self.bmp = displayio.Bitmap(W, 5, 4)
        pal = displayio.Palette(4)
        pal[0] = 0
        pal[1] = COLOURS["red"]
        pal[2] = COLOURS["yellow"]
        pal[3] = COLOURS["white"]
        self.tile = displayio.TileGrid(self.bmp, pixel_shader=pal, x=0, y=y)

    def set(self, city, oblast):
        if (city, oblast) == self.counts:
            return
        self.counts = (city, oblast)
        total = city + oblast
        shown = total if total <= MAX_ICONS else MAX_ICONS - 2
        self.bmp.fill(0)
        for i in range(shown):
            colour = 1 if i < city else 2
            for y in range(5):
                for x in range(5):
                    if DRONE[y][x] == "#":
                        self.bmp[i * ICON_STEP + x, y] = colour
        if total > shown:
            draw_text(self.bmp, "+%d" % min(total - shown, 99),
                      shown * ICON_STEP + 1, 0, 3)


class Row:
    def __init__(self, y, hold_steps):
        self.y = y
        self.hold_steps = hold_steps
        self.text = None
        self.group = displayio.Group()
        self.palette = displayio.Palette(2)
        self.palette[0] = 0
        self.tile = None
        self.period = 0          # 0 = fits, no scrolling
        self.hold = 0

    def set(self, text, colour):
        self.palette[1] = COLOURS[colour]
        if text == self.text:
            return               # unchanged: keep the scroll position
        self.text = text
        if self.tile is not None:
            self.group.pop()
            self.tile = None
        self.period = 0
        if not text:
            return
        width = len(text) * 4 - 1
        scroll = width > W
        bw = width + GAP if scroll else width
        bmp = displayio.Bitmap(bw, 5, 2)
        draw_text(bmp, text, 0)
        self.tile = displayio.TileGrid(bmp, pixel_shader=self.palette,
                                       width=2 if scroll else 1, height=1,
                                       tile_width=bw, tile_height=5, x=0, y=self.y)
        self.group.append(self.tile)
        if scroll:
            self.period = bw
            self.hold = self.hold_steps      # stand still so the start is readable

    def step(self):
        if not self.period:
            return
        if self.hold:
            self.hold -= 1
            return
        x = self.tile.x - 1
        if x <= -self.period:
            x = 0
            self.hold = self.hold_steps
        self.tile.x = x


class Screen:
    def __init__(self, hold_steps):
        self.group = displayio.Group()
        self.rows = [Row(y, hold_steps) for y in ROWS_Y]
        for r in self.rows:
            self.group.append(r.group)
        self.icons = Icons(27)
        self.group.append(self.icons.tile)

    def show(self, city, oblast, city_drones=0, oblast_drones=0):
        self.rows[0].set(city[0], city[2])
        self.rows[1].set(city[1], "white")
        self.rows[2].set(oblast[0], oblast[2])
        self.rows[3].set(oblast[1], "white")
        self.icons.set(city_drones, oblast_drones)

    def step(self):
        for r in self.rows:
            r.step()


def splash(credit):
    """Data source credit shown at boot (up to 16 characters)."""
    group = displayio.Group()
    pal = displayio.Palette(2)
    pal[0] = 0
    pal[1] = COLOURS["white"]
    bmp = displayio.Bitmap(W, 14, 2)
    for text, y in (("DATA:", 0), (credit.upper()[:16], 9)):
        draw_text(bmp, text, (W - len(text) * 4 + 1) // 2, y)
    group.append(displayio.TileGrid(bmp, pixel_shader=pal, x=0, y=9))
    return group
