"""Run on a PC: python3 tests/test_feed.py   (sample data, not live)"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import feed as n


def chunks(o, size, ascii=False):
    b = (o if isinstance(o, str) else json.dumps(o, ensure_ascii=ascii, separators=(",", ":"))).encode()
    return (b[i:i + size] for i in range(0, len(b), size))


K, O = "м. Київ", "Київська область"
T = {"serverTime": "x", "threats": [
    dict(type="uav", region=K, district="Дарницький район", locality="", lat=50.4, lon=30.66, count=1, status="active", velocity={"speedKmh": 1}),
    dict(type="uav", region=O, locality="Бориспіль", lat=50.35, lon=30.95, count=2, status="active", explanationShort='дужки } ] { "лапки\\" [ \\'),
    dict(type="missile", region=O, district="Білоцерківський район", locality=None, count=0, status="active"),
    dict(type="uav", region="Одеська область", locality="Чорноморськ", lat=46.3, lon=30.6, status="active", explanationShort="курс на Київ"),
    dict(type="uav", region=K, locality="Київ", lat=50.45, lon=30.523, status="resolved"),
]}
for size in (1, 2, 7, 64, 1024):
    for esc in (False, True):
        c, o = n.read_threats(chunks(T, size, esc))
        assert c == [("uav", 1, "DARNYTSIA", False)], c
        assert o == [("uav", 2, "BORYSPIL", False), ("missile", 0, "BILOTSERKIVSKYI RAION", False)], o
assert n.lines("KYIV", 2, c) == ("KYIV: 1 DRONE", "DARNYTSIA", "red")
assert n.lines("OBLAST", 1, o)[:2] == ("OBLAST: MISSILE, 2 DRONES", "MISSILE BILOTSERKIVSKYI RAION, DRONE BORYSPIL 2")

# cut-off, empty or non-JSON responses must fail, not look like "no threats"
raw = json.dumps(T, ensure_ascii=False)
for bad in (raw[:len(raw) // 2], raw[:-1], "", "<html>"):
    try:
        n.read_threats(chunks(bad, 50))
        raise SystemExit("accepted bad data")
    except ValueError:
        pass

# placing
C = lambda **k: n.classify(k)
assert C(region=K, locality="Київ", lat=50.4501, lon=30.5234) == (n.CITY, "")          # default centre point
assert C(region=K, locality="Київ", lat=50.405, lon=30.66) == (n.CITY, "NEAR DARNYTSIA")
assert C(region=K, lat=50.405, lon=30.66, areaOnly=True) == (n.CITY, "")
assert C(region=K, lat=50.405, lon=30.66, uncertaintyKm=20) == (n.CITY, "")
assert C(region=O, locality="Київ")[0] == n.CITY
assert C(region=O, locality="Троєщина", district="м. Київ") == (n.CITY, "TROIESHCHYNA")
assert C(region=K, locality="Солом’янський район") == (n.CITY, "SOLOMIANKA")
assert C(region=O) == (n.OBLAST, "")
assert C(region=None, lat=50.4, lon=30.6)[0] == n.CITY
assert C(region=None, lat=46.0, lon=30.6)[0] is None
assert C(region="Черкаська область", locality="Канів")[0] is None
c, o = n.read_threats(chunks({"threats": [dict(type="new", lat=50.4, lon=30.66, status="stale")]}, 9))
assert n.lines("KYIV", 0, c)[0] == "KYIV: THREAT?"
c, _ = n.read_threats(chunks({"threats": [dict(type="uav", region="", lat=50.4, lon=30.66)]}, 9))
assert len(c) == 1

# counts
assert n.summary([("uav", 0, "", 0)]) == "DRONE"
assert n.summary([("uav", 0, "", 0), ("uav", 2, "", 0)]) == "3+ DRONES"

assert n.drones(None) == 0 and n.drones([]) == 0
assert n.drones([("uav", 0, "", 0), ("recon", 2, "", 0), ("missile", 5, "", 0)]) == 3

# alerts
A = {"raions": [dict(key="a", name="Бориспільський район", oblast=O, level="yellow"),
                dict(key="b", name="Бучанський район", oblast=O, level="yellow"),
                dict(key="c", name="Одеський район", oblast="Одеська область", level="red")],
     "oblasts": [dict(key="київ", name="м. Київ", oblast="м. Київ", level="red")]}
a = n.read_alerts(chunks(A, 5))
assert a == (2, 1, ["BORYSPILSKYI RAION", "BUCHANSKYI RAION"]), a
assert n.read_alerts(chunks({"raions": [], "oblasts": []}, 5)) == (0, 0, [])
assert n.read_alerts(chunks({"oblasts": [dict(name="Київська область", level="new")]}, 5))[1] == 2

# missing feeds never read as all clear
assert n.lines("KYIV", None, None)[0] == "KYIV: NO DATA"
assert n.lines("KYIV", None, [])[0] == "KYIV: NO ALERT DATA"
assert n.lines("KYIV", 0, None)[1] == "NO THREAT DATA"
assert n.lines("KYIV", 0, [])[0] == "KYIV: NO ALERT"

names = {"Згурівка": "ZGHURIVKA", "Яготин": "YAHOTYN", "Біла Церква": "BILA TSERKVA", "Ірпінь": "IRPIN", "Ґалаґани": "GALAGANY", "Вишгород": "VYSHHOROD"}
for k, v in names.items():
    assert n.place_name(k) == v, (k, n.place_name(k))
print("all tests pass")
