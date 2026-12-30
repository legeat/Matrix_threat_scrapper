"""Threat and alert feeds -> short text for Kyiv and Kyiv Oblast.
The expected JSON is described in README.md. No hardware imports: also runs on a PC.
"""
import json

CITY = 0
OBLAST = 1

# type -> (singular, plural), most urgent first
TYPES = (
    ("ballistic", "BALLISTIC", "BALLISTIC"),
    ("missile", "MISSILE", "MISSILES"),
    ("kab", "GLIDE BOMB", "GLIDE BOMBS"),
    ("mig31k", "MIG-31K", "MIG-31K"),
    ("uav", "DRONE", "DRONES"),
    ("recon", "RECON DRONE", "RECON DRONES"),
    ("unknown", "THREAT", "THREATS"),
)
ORDER = {t[0]: i for i, t in enumerate(TYPES)}

# Kyiv districts: (word stem, text on screen, approximate centre)
DISTRICTS = (
    ("голосі", "HOLOSIIV", 50.365, 30.520),
    ("дарниц", "DARNYTSIA", 50.405, 30.660),
    ("деснян", "DESNIANSKYI", 50.515, 30.615),
    ("дніпровськ", "DNIPROVSKYI", 50.460, 30.610),
    ("оболон", "OBOLON", 50.510, 30.490),
    ("печерськ", "PECHERSK", 50.425, 30.550),
    ("поділ", "PODIL", 50.485, 30.440),
    ("святошин", "SVIATOSHYN", 50.455, 30.360),
    ("солом'ян", "SOLOMIANKA", 50.430, 30.460),
    ("шевченківськ", "SHEVCHENKIVSKYI", 50.465, 30.480),
)
CENTRE = (50.4501, 30.5234)

LATIN = {
    "а": "A", "б": "B", "в": "V", "г": "H", "ґ": "G", "д": "D", "е": "E",
    "є": "IE", "ж": "ZH", "з": "Z", "и": "Y", "і": "I", "ї": "I", "й": "I",
    "к": "K", "л": "L", "м": "M", "н": "N", "о": "O", "п": "P", "р": "R",
    "с": "S", "т": "T", "у": "U", "ф": "F", "х": "KH", "ц": "TS", "ч": "CH",
    "ш": "SH", "щ": "SHCH", "ь": "", "ю": "IU", "я": "IA", "'": "",
}
LATIN_FIRST = {"є": "YE", "ї": "YI", "й": "Y", "ю": "YU", "я": "YA"}


def low(s):
    """Lower case incl. Ukrainian letters (CircuitPython's lower() is ASCII only)."""
    out = []
    for ch in s:
        o = ord(ch)
        if 0x41 <= o <= 0x5A or 0x410 <= o <= 0x42F:
            o += 32
        elif 0x400 <= o <= 0x40F:
            o += 0x50
        elif o == 0x490:
            o = 0x491
        out.append(chr(o))
    return "".join(out)


def norm(s):
    s = low(s or "").replace("\u2019", "'").replace("\u02bc", "'").strip()
    for prefix in ("м.", "місто "):
        if s.startswith(prefix):
            s = s[len(prefix):].strip()
    return s.replace("область", "").replace("обл.", "").strip()


def translit(s):
    """Official Ukrainian romanisation, upper case."""
    out = []
    first = True
    prev = ""
    for ch in low(s).replace("\u2019", "'").replace("\u02bc", "'"):
        if ch == "г" and prev == "з":
            out.append("GH")
        elif first and ch in LATIN_FIRST:
            out.append(LATIN_FIRST[ch])
        elif ch in LATIN:
            out.append(LATIN[ch])
        else:
            out.append(ch.upper())
        first = ch in " -("
        prev = ch
    return "".join(out)


def objects(chunks):
    """Yield (array_name, raw_json) for each object directly inside an array.
    Streams, so the whole response never sits in RAM. Raises ValueError if the
    response is cut short, so partial data is never shown as complete."""
    buf = bytearray()
    pos = 0
    in_str = False
    s0 = 0                      # opening quote of the current string
    last = b""                  # last string seen outside a collected object
    stack = []
    start = -1
    depth = 0
    section = ""
    opened = False
    for chunk in chunks:
        buf += chunk
        n = len(buf)
        while pos < n:
            if in_str:
                q = buf.find(b'"', pos)
                if q < 0:
                    pos = n
                    break
                k = q - 1
                while k > s0 and buf[k] == 0x5C:      # count backslashes
                    k -= 1
                pos = q + 1
                if (q - 1 - k) & 1:
                    continue                          # escaped quote
                in_str = False
                if start < 0:
                    last = bytes(buf[s0 + 1:q])
                continue
            q = buf.find(b'"', pos)
            end = n if q < 0 else q
            for i in range(pos, end):
                c = buf[i]
                if c == 0x7B or c == 0x5B:            # { [
                    opened = True
                    if start < 0:
                        if c == 0x5B:
                            section = last.decode("utf-8")
                        elif stack and stack[-1] == 0x5B:
                            start = i
                            depth = len(stack)
                    stack.append(c)
                elif c == 0x7D or c == 0x5D:          # } ]
                    if not stack:
                        raise ValueError("bad JSON")
                    stack.pop()
                    if start >= 0 and len(stack) == depth:
                        yield section, bytes(buf[start:i + 1])
                        start = -1
            if q < 0:
                pos = n
            else:
                s0 = q
                pos = q + 1
                in_str = True
        # drop what is already handled
        cut = start if start >= 0 else (s0 if in_str else pos)
        if cut > 0:
            buf = buf[cut:]
            pos -= cut
            s0 -= cut
            if start >= 0:
                start = 0
    if stack or not opened:
        raise ValueError("incomplete response")


def mentions_kyiv(raw):
    """Cheap test before parsing: 'иїв' in UTF-8, or \\u-escaped text."""
    return raw.find("иїв".encode("utf-8")) >= 0 or raw.find(b"\\u04") >= 0


def km(lat1, lon1, lat2, lon2):
    dy = (lat1 - lat2) * 111.2
    dx = (lon1 - lon2) * 70.8                         # at 50.45 N
    return (dx * dx + dy * dy) ** 0.5


def district_name(text):
    s = norm(text)
    for stem, name, _, _ in DISTRICTS:
        if s.startswith(stem):
            return name
    return None


def place_name(text):
    s = norm(text)
    if s.endswith(" район"):
        return translit(s[:-6]) + " RAION"
    return translit(s)


# ---------------------------------------------------------------- alerts
def read_alerts(chunks):
    """-> [city_level, oblast_level, [alerted raions]]; 0 none, 1 yellow, 2 red"""
    levels = [0, 0]
    raions = []
    for section, raw in objects(chunks):
        if section not in ("raions", "oblasts") or not mentions_kyiv(raw):
            continue
        o = json.loads(raw.decode("utf-8"))
        # An unfamiliar level is treated as red: never understate an alert.
        level = 1 if o.get("level") == "yellow" else 2
        name = norm(o.get("name"))
        region = norm(o.get("oblast"))
        if name == "київ" or region == "київ" or norm(o.get("key")) == "київ":
            levels[CITY] = max(levels[CITY], level)
        elif name == "київська" or region == "київська":
            levels[OBLAST] = max(levels[OBLAST], level)
            if section == "raions":
                raions.append(place_name(o.get("name")))
    return levels[0], levels[1], raions


# ---------------------------------------------------------------- threats
def classify(t):
    """-> (CITY | OBLAST | None, place text or '')"""
    region = norm(t.get("region"))
    district = norm(t.get("district"))
    locality = norm(t.get("locality"))
    lat, lon = t.get("lat"), t.get("lon")
    exact = lat is not None and lon is not None and not t.get("areaOnly")

    if region == "київ" or (region == "київська" and (
            locality == "київ" or district == "київ"
            or (not district and district_name(locality)))):
        area = CITY
    elif region == "київська":
        area = OBLAST
    elif not region and exact:
        d = km(lat, lon, CENTRE[0], CENTRE[1])
        area = CITY if d < 14 else OBLAST if d < 60 else None
    else:
        area = None
    if area is None:
        return None, ""

    if area == CITY:
        for s in (locality, district):
            if s and s != "київ":
                return area, district_name(s) or place_name(s)
        # Only "Kyiv" was named. A point in the very centre is just the city's
        # default position, so don't turn it into a district.
        if exact and (t.get("uncertaintyKm") or 0) <= 5 \
                and km(lat, lon, CENTRE[0], CENTRE[1]) > 2.5:
            best = min(DISTRICTS, key=lambda d: km(lat, lon, d[2], d[3]))
            return area, "NEAR " + best[1]
        return area, ""
    s = locality or district
    return area, place_name(s) if s and s != "київська" else ""


def read_threats(chunks, show_advisory=False):
    """-> ([city entries], [oblast entries]); entry = (type, count, place, stale)"""
    found = ([], [])
    for _, raw in objects(chunks):
        # keep records without a region: they are placed by coordinates
        if not mentions_kyiv(raw) and raw.find(b'"region":"') >= 0 \
                and raw.find(b'"region":""') < 0:
            continue
        t = json.loads(raw.decode("utf-8"))
        status = t.get("status", "active")
        if status == "resolved" or (t.get("advisory") and not show_advisory):
            continue
        area, place = classify(t)
        if area is None:
            continue
        kind = t.get("type")
        if kind not in ORDER:
            kind = "unknown"
        found[area].append((kind, int(t.get("count") or 0), place, status == "stale"))
    return found


def summary(entries):
    """'2 DRONES, 1 MISSILE'. '+' = at least; '?' = no recent confirmation."""
    parts = []
    for kind, one, many in TYPES:
        group = [e for e in entries if e[0] == kind]
        if not group:
            continue
        total = sum(max(e[1], 1) for e in group)
        vague = any(e[1] == 0 for e in group)
        if vague and total == 1:
            s = one
        else:
            s = "%d%s %s" % (total, "+" if vague else "", one if total == 1 else many)
        if all(e[3] for e in group):
            s += "?"
        parts.append(s)
    return ", ".join(parts)


def drones(entries):
    """Number of drones to draw; a report without a number counts as one."""
    return sum(max(e[1], 1) for e in entries or () if e[0] in ("uav", "recon"))


def places(entries):
    """'DARNYTSIA 2, OBOLON'; the type is added when there are several types."""
    mixed = len({e[0] for e in entries}) > 1
    out = []
    totals = {}
    for kind, count, place, _ in sorted(entries, key=lambda e: ORDER[e[0]]):
        if place:
            key = (TYPES[ORDER[kind]][1] + " " if mixed else "") + place
            if key not in totals:
                out.append(key)
                totals[key] = 0
            totals[key] += max(count, 1)
    return ", ".join(k + (" %d" % totals[k] if totals[k] > 1 else "") for k in out)


def lines(label, level, entries, raions=()):
    """Two screen lines + colour name for one area.
    level / entries are None when that feed has no fresh data."""
    if level is None and entries is None:
        return label + ": NO DATA", "", "grey"
    colour = "grey" if level is None else ("green", "yellow", "red")[level]
    if entries:
        return label + ": " + summary(entries), places(entries), colour
    detail = "" if entries is not None else "NO THREAT DATA"
    if level is None:
        return label + ": NO ALERT DATA", "", colour
    if level == 0:
        return label + ": NO ALERT", detail, colour
    return label + ": ALERT", detail or ", ".join(raions), colour
