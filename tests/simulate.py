"""Runs the real code.py on a PC with fake hardware and sample data.
python3 tests/simulate.py out_folder   (needs Pillow)"""
import json, os, sys, types
from unittest.mock import MagicMock
from PIL import Image, ImageDraw
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)

class Bitmap:
    def __init__(s, w, h, n): s.width, s.height, s.n, s.d = w, h, n, bytearray(w * h)
    def fill(s, v): s.d = bytearray([v]) * (s.width * s.height)
    def __setitem__(s, k, v):
        assert 0 <= k[0] < s.width and 0 <= k[1] < s.height and v < s.n
        s.d[k[1] * s.width + k[0]] = v
class Palette(list):
    def __init__(s, n): super().__init__([0] * n)
class TileGrid:
    def __init__(s, bmp, *, pixel_shader, width=1, height=1, tile_width=None, tile_height=None, x=0, y=0):
        s.b, s.p, s.w, s.x, s.y = bmp, pixel_shader, width, x, y
class Group(list): pass

def render(g, img):
    for e in g:
        if isinstance(e, Group): render(e, img); continue
        for i in range(e.w * e.b.width):
            for j in range(e.b.height):
                v = e.b.d[j * e.b.width + i % e.b.width]
                if v and 0 <= e.x + i < 64 and 0 <= e.y + j < 32:
                    c = e.p[v]; img.putpixel((e.x + i, e.y + j), (c >> 16, c >> 8 & 255, c & 255))

os.environ.update(API_URL="https://api.example/v1", API_CREDIT="YOUR API NAME")
clock = [0]
display = MagicMock()
longest = [0, 0]             # longest time without a refresh, last refresh
def refresh():
    longest[0] = max(longest[0], clock[0] - longest[1]); longest[1] = clock[0]
display.refresh = refresh
def snap(name):
    img = Image.new("RGB", (64, 32)); render(display.root_group, img)
    big = Image.new("RGB", (640, 320), (12, 12, 12)); d = ImageDraw.Draw(big)
    for x in range(64):
        for y in range(32):
            c = img.getpixel((x, y))
            d.ellipse((x * 10 + 1, y * 10 + 1, x * 10 + 8, y * 10 + 8), fill=c if any(c) else (28, 28, 28))
    big.save(os.path.join(OUT, name + ".png"))

K, O = "м. Київ", "Київська область"
feeds = {"alerts": {"raions": [dict(name="Бориспільський район", oblast=O, level="yellow")], "oblasts": [dict(name="м. Київ", oblast="м. Київ", level="red")]},
         "threats": {"threats": [dict(type="uav", region=K, district="Дарницький район", count=1, status="active"),
                                 dict(type="uav", region=O, locality="Бориспіль", count=2, status="active")]}}
online = [True]
class Resp:
    status_code = 200
    def __init__(s, b): s.b = b
    def iter_content(s, n): return (s.b[i:i + n] for i in range(0, len(s.b), n) if not clock.__setitem__(0, clock[0] + 200))
    def close(s): pass
class Session:
    def __init__(s, *a): pass
    def get(s, url, **k):
        clock[0] += 1500
        if not online[0]:
            clock[0] += 2 * k["timeout"] * 1000 - 1500      # stalls, retried once
            raise OSError("offline")
        return Resp(json.dumps(feeds[url.split("/")[-1]], ensure_ascii=False).encode())

for m in ("board", "framebufferio", "microcontroller", "rgbmatrix", "socketpool", "wifi", "digitalio", "adafruit_connection_manager"):
    sys.modules[m] = MagicMock()
sys.modules["framebufferio"].FramebufferDisplay = lambda *a, **k: display
sys.modules["displayio"] = types.SimpleNamespace(Bitmap=Bitmap, Palette=Palette, TileGrid=TileGrid, Group=Group, release_displays=lambda: None)
sys.modules["adafruit_requests"] = types.SimpleNamespace(Session=Session)
class Reset(Exception): pass
def reset(): raise Reset
sys.modules["microcontroller"].reset = reset
import gc, time
gc.mem_free = lambda: 0
time.monotonic_ns = lambda: clock[0] * 1_000_000
steps = [(1000, lambda: snap("0_credit")), (6000, lambda: snap("1_threats")),
         (7000, lambda: feeds.update(threats={"threats": [dict(type="uav", region=K, locality="Троєщина", count=0), dict(type="ballistic", region=K, count=0),
            dict(type="uav", region=O, locality="Вишгород", count=14), dict(type="missile", region=O, locality="Біла Церква", count=1)]})),
         (26000, lambda: snap("2_mixed")),
         (27000, lambda: feeds.update(threats={"threats": []}, alerts={"raions": [], "oblasts": []})), (56000, lambda: snap("3_quiet")),
         (57000, lambda: online.__setitem__(0, False)), (175000, lambda: snap("4_no_data"))]
def sleep(s):
    clock[0] += max(1, int(s * 1000))
    while steps and clock[0] >= steps[0][0]: steps.pop(0)[1]()
time.sleep = sleep
import io, contextlib
log = io.StringIO()
try:
    with contextlib.redirect_stdout(log):
        exec(compile(open(os.path.join(ROOT, "code.py")).read(), "code.py", "exec"), {"__name__": "__main__"})
except Reset:
    print("longest freeze while the API stalls: %.1f s" % (longest[0] / 1000))
    print("rebooted after", clock[0] // 1000, "s offline as designed; snapshots left:", len(steps))
print("\n".join(log.getvalue().splitlines()[:4]))
