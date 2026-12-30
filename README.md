# Kyiv threat monitor for a 64x32 RGB matrix

Live text on an LED panel: how many drones and missiles are reported over Kyiv and
Kyiv Oblast, and where. It runs on a Raspberry Pi Pico W alone, with no server.

![Scrolling preview](docs/scroll-preview.gif)

*Simulated with made-up data.*

> **This is not a warning system.** Threat feeds can be late, wrong or offline.
> Always follow official alerts.

## What you need
- Raspberry Pi Pico W (not Pico 2)
- Waveshare RGB-Matrix-P3-64x32 with its Pico driver board
- 2.4 GHz Wi-Fi
- An API of the type described below

## The API
No API is included. You need an **air-raid and threat-tracking API for Ukraine** that
returns JSON over HTTPS from two `GET` endpoints under one address and needs no key:

**`<API_URL>/alerts`**: official alerts by region and district
```json
{
  "oblasts": [{"name": "м. Київ", "oblast": "м. Київ", "level": "red"}],
  "raions":  [{"name": "Бориспільський район", "oblast": "Київська область", "level": "yellow"}]
}
```

**`<API_URL>/threats`**: drones and missiles being tracked
```json
{
  "threats": [{
    "type": "uav", "region": "м. Київ", "district": "Дарницький район", "locality": "",
    "lat": 50.40, "lon": 30.66, "count": 1, "status": "active"
  }]
}
```

- `type`: `uav`, `recon`, `missile`, `ballistic`, `kab`, `mig31k` or `unknown`
- `status`: `active`, `stale` or `resolved`
- `count`: 0 or missing means the number is unknown
- Optional: `areaOnly` (only the region is known), `uncertaintyKm`, `advisory`

For an API with other field names, change `read_alerts` and `read_threats` in `feed.py`.
Alerts are requested about every 20 seconds and threats about every 10. Check your API's
limits and credit rules: the boot credit alone may not be enough.

## Install
1. **Install CircuitPython 10.x.** Download the *Raspberry Pi Pico W* build from
   [circuitpython.org](https://circuitpython.org/board/raspberry_pi_pico_w/). Hold **BOOT**
   while plugging in USB, then copy the `.uf2` file to the `RPI-RP2` drive. The board
   restarts as `CIRCUITPY`.
2. **Add the libraries.** From the
   [CircuitPython 10.x bundle](https://circuitpython.org/libraries), copy
   `adafruit_requests.mpy` and `adafruit_connection_manager.mpy` to `CIRCUITPY/lib`.
3. **Add your settings.** Copy `settings.toml.example` to `CIRCUITPY` as `settings.toml`.
   Fill in your Wi-Fi, `API_URL` and `API_CREDIT`.
4. **Copy the program:** `feed.py`, `screen.py`, then `code.py`.
5. **Press RESET.** You should see the credit, `LOADING`, then live data.

**Certificate error in the serial console?** On Windows, run this with your API's host name,
then copy the resulting `api_ca.pem` to `CIRCUITPY`:

    powershell -ExecutionPolicy Bypass -File .\tools\get_api_ca.ps1 api.example.com

## Reading the screen
![Boot, threats, large attack and quiet screens](docs/preview.png)

| Shown | Meaning |
|---|---|
| Green / yellow / red heading | No alert / yellow alert / red alert |
| `DRONE` | One report, number not given |
| `3+ DRONES` | At least three |
| `DRONES?` | The report is stale |
| `NEAR OBOLON` | Nearest district, estimated from coordinates |
| Drone icons | One per drone: red = Kyiv, amber = oblast. Above ten, eight icons and `+N` |
| Grey heading, or `NO DATA`, `NO ALERT DATA`, `NO THREAT DATA` | Nothing fresh for 90 seconds. **Not an all-clear** |

Long lines scroll. They pause while the Pico connects, normally for a moment and for up to
about 25 seconds if the connection stalls or Wi-Fi drops. During that pause the screen can't show `NO DATA`.

## Adjusting it
| Setting | File | Effect |
|---|---|---|
| `ROTATION` | `settings.toml` | `180` flips the picture |
| `SCROLL_STEP` | `code.py` | Milliseconds per pixel; higher is slower |
| `SCROLL_HOLD` | `code.py` | Pause before a long line scrolls |

## Troubleshooting
| Problem | Check |
|---|---|
| `SET API_URL` | `API_URL` is missing from `settings.toml` |
| `NO DATA` | Wi-Fi details, API address, certificate. The serial console shows the error |
| Dark panel | Serial console: usually a missing library or one from another CircuitPython version |

## Test on a PC
    python3 tests/test_feed.py
    python3 tests/simulate.py out      # needs Pillow
