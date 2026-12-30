"""Kyiv / Kyiv Oblast threat monitor
Raspberry Pi Pico W + Waveshare RGB-Matrix-P3-64x32, CircuitPython 10.x
The API address is set in settings.toml (see README.md).
NOT an official warning system.
"""
import gc
import os
import ssl
import time

import board
import displayio
import framebufferio
import microcontroller
import rgbmatrix
import socketpool
import wifi
from digitalio import DigitalInOut, Direction

import adafruit_connection_manager
import adafruit_requests
import feed
from screen import Screen, splash

ROTATION = os.getenv("ROTATION", 0)      # 0 or 180
BIT_DEPTH = 3                            # low = more RAM free for HTTPS
ALERTS_EVERY = 20_000                    # ms (check your API's rate limit)
THREATS_EVERY = 10_000
STALE_AFTER = 90_000                     # older data is shown as NO DATA
NET_TIMEOUT = 7                          # s per network step (the library tries twice)
MAX_DOWNLOAD = 15_000                    # ms, give up on a response that trickles in
FETCH_GAP = 5_000                        # ms of free scrolling between downloads
RESET_AFTER = 600_000                    # reboot after this long without any data
SCROLL_STEP = 90                         # ms per pixel: higher = slower
SCROLL_HOLD = 4_000                      # ms a long line stands still before scrolling
CREDIT_SECONDS = 1                       # data source credit at boot
API_URL = (os.getenv("API_URL") or "").rstrip("/")
API_CREDIT = os.getenv("API_CREDIT") or ""
API_CA = os.getenv("API_CA") or "/api_ca.pem"
HEADERS = {"User-Agent": "PicoKyivThreatMonitor/1.0"}


def now():
    return time.monotonic_ns() // 1_000_000


# ---------------- panel ----------------
displayio.release_displays()


def init_panel():
    """Register setup needed by this panel's driver chips."""
    rgb = [DigitalInOut(p) for p in
           (board.GP2, board.GP3, board.GP4, board.GP5, board.GP8, board.GP9)]
    clk = DigitalInOut(board.GP11)
    stb = DigitalInOut(board.GP12)
    oe = DigitalInOut(board.GP13)
    pins = rgb + [clk, stb, oe]
    for p in pins:
        p.direction = Direction.OUTPUT
    oe.value = True
    stb.value = False
    clk.value = False
    for bits, latch in (((0,) + (1,) * 15, 12), ((0,) * 9 + (1,) + (0,) * 6, 13)):
        for i in range(64):
            for p in rgb:
                p.value = bits[i % 16] == 1
            stb.value = i > 64 - latch
            clk.value = True
            clk.value = False
        stb.value = False
    for p in pins:
        p.deinit()


init_panel()
matrix = rgbmatrix.RGBMatrix(
    width=64, height=32, bit_depth=BIT_DEPTH,
    rgb_pins=[board.GP2, board.GP3, board.GP4, board.GP5, board.GP8, board.GP9],
    addr_pins=[board.GP10, board.GP16, board.GP18, board.GP20],
    clock_pin=board.GP11, latch_pin=board.GP12, output_enable_pin=board.GP13,
    doublebuffer=True)
display = framebufferio.FramebufferDisplay(matrix, auto_refresh=False, rotation=ROTATION)
screen = Screen(SCROLL_HOLD // SCROLL_STEP)

# ---------------- network ----------------
pool = socketpool.SocketPool(wifi.radio)
session = None
next_step = 0


def tick():
    """Scroll one pixel if it is time to."""
    global next_step
    t = now()
    if t >= next_step:
        next_step = t + SCROLL_STEP
        screen.step()
        display.refresh()


def chunks(response):
    """Response body in pieces; the text keeps scrolling while they arrive."""
    began = now()
    for chunk in response.iter_content(512):
        if now() - began > MAX_DOWNLOAD:
            raise RuntimeError("download too slow")
        yield chunk
        tick()


def drop_connections(response):
    """A half-read or stalled connection must not be reused."""
    if session is None:
        return
    try:
        if response is not None:
            response.close()             # release it first, or the library gets stuck
        adafruit_connection_manager.connection_manager_close_all(pool)
    except Exception as e:
        print("close error:", repr(e))


def get_session():
    global session
    if not wifi.radio.connected:
        wifi.radio.connect(os.getenv("CIRCUITPY_WIFI_SSID"),
                           os.getenv("CIRCUITPY_WIFI_PASSWORD"), timeout=10)
    if session is None:
        ctx = ssl.create_default_context()
        try:
            with open(API_CA) as f:
                ctx.load_verify_locations(cadata=f.read())
        except OSError:
            print("No", API_CA, "- using built-in certificates")
        session = adafruit_requests.Session(pool, ctx)
    return session


def fetch(name, reader):
    """Return reader(chunks), or None on any failure."""
    began = now()
    gc.collect()
    r = None
    try:
        r = get_session().get(API_URL + "/" + name, stream=True, headers=HEADERS, timeout=NET_TIMEOUT)
        if r.status_code != 200:
            raise RuntimeError("HTTP %d" % r.status_code)
        result = reader(chunks(r))
        r.close()
        print(name, result, "%d ms, %d bytes free" % (now() - began, gc.mem_free()))
        return result
    except Exception as e:               # stay alive; the screen goes to NO DATA
        print(name, "error:", repr(e), "after %d ms" % (now() - began))
        drop_connections(r)
        return None
    finally:
        gc.collect()


# ---------------- main loop ----------------
alerts = threats = None
alerts_at = threats_at = None            # time of the last good answer
next_alerts = next_threats = 0
last_good = now()


def draw():
    t = now()
    a = alerts if alerts_at is not None and t - alerts_at < STALE_AFTER else None
    h = threats if threats_at is not None and t - threats_at < STALE_AFTER else None
    city = feed.lines("KYIV", a[0] if a else None, h[0] if h else None)
    oblast = feed.lines("OBLAST", a[1] if a else None, h[1] if h else None,
                          a[2] if a else ())
    screen.show(city, oblast, feed.drones(h and h[0]), feed.drones(h and h[1]))


if API_CREDIT:
    display.root_group = splash(API_CREDIT)
    display.refresh()
    time.sleep(CREDIT_SECONDS)
if not API_URL:
    screen.show(("SET API_URL", "", "red"), ("IN SETTINGS.TOML", "", "red"))
    display.root_group = screen.group
    display.refresh()
    raise SystemExit("API_URL is missing from settings.toml")
screen.show(("KYIV: LOADING", "", "grey"), ("OBLAST: LOADING", "", "grey"))
display.root_group = screen.group
display.refresh()

while True:
    t = now()
    if t >= next_alerts:
        got = fetch("alerts", feed.read_alerts)
        if got is not None:
            alerts, alerts_at = got, now()
            last_good = alerts_at
        next_alerts = now() + ALERTS_EVERY
        next_threats = max(next_threats, now() + FETCH_GAP)
        draw()
    elif t >= next_threats:
        got = fetch("threats", feed.read_threats)
        if got is not None:
            threats, threats_at = got, now()
            last_good = threats_at
        next_threats = now() + THREATS_EVERY
        next_alerts = max(next_alerts, now() + FETCH_GAP)
        draw()
    if now() - last_good > RESET_AFTER:
        microcontroller.reset()
    tick()
    time.sleep(0.005)
