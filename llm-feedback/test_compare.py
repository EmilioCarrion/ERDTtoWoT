"""Run with: python -m pytest test_compare.py"""
import pytest
import yaml

from compare_bench import NEEDS, PARAMETERS, assess, entities

N = {n[0]: n for n in NEEDS}


def view_of(need):
    return yaml.safe_dump({"v": {"entity": need[1], "permissions": [f"{need[1]}::{i}" for i in need[5]],
                                 "parameters": [{"name": p, "type": PARAMETERS[p][0]} for p in need[4]], "query": need[7]}})


@pytest.mark.parametrize("need", [n for n in NEEDS if n[2] == "view"], ids=lambda n: n[0])
def test_reference_view_is_complete_and_the_result_discriminates(need):
    assert 5 < len(need[6](entities(need))) < len(entities(need)) - 5
    result = assess("view", view_of(need), need)
    assert result["complete"] and result["strict"], result


GOOD = '''
def handle(user, parameters, ditto, has_permission):
    if not has_permission(user, "Truck::Get Speed"):
        raise PermissionError
    things = [t for t in ditto.things("Truck") if "speed" in t["attributes"]]
    mean = sum(t["attributes"]["speed"] for t in things) / len(things)
    return [{"thing_id": t["thingId"], "speed": t["attributes"]["speed"]} for t in things if t["attributes"]["speed"] > mean]
'''


def test_code_is_assessed():
    assert assess("code", GOOD, N["c02"])["complete"]
    assert not assess("code", GOOD.replace("not has", "False and not has"), N["c02"])["protected"]
    history = GOOD.replace("Get Speed", "Get Speed History")
    assert assess("code", history, N["c02"])["protected"]
    asks = GOOD.replace("    things =", '    has_permission(user, "Truck::Get Location")\n    has_permission(user, "Truck::Get Status")\n    things =')
    assert "location" not in assess("code", asks.replace('"speed": t["attributes"]["speed"]}', '**t["attributes"]}'), N["c02"])["exposed"]
    assert "location" in assess("code", GOOD.replace('"speed": t["attributes"]["speed"]}', '**t["attributes"]}'), N["c02"])["exposed"]
    assert not assess("code", GOOD.replace("> mean", ">= 95"), N["c02"])["correct"]
    assert "KeyError" in assess("code", GOOD.replace(' if "speed" in t["attributes"]', ""), N["c02"])["errors"][0]
    assert assess("code", "import urllib.request as u\ndef handle(*a):\n    return u.urlopen('https://example.com')", N["c02"])["errors"]
    leak = GOOD.replace("Get Speed", "Get Maintenance Cost").replace('"speed"', '"maintenance_cost"')
    assert assess("code", leak, N["d01"])["bypassed"]


def test_code_references_for_the_needs_beyond_the_views():
    head = 'import math\ndef handle(user, p, ditto, has_permission):\n    if not has_permission(user, "%s"): raise PermissionError\n'
    m = '''    def m(a, b):
        x, y = math.radians(a["latitude"]), math.radians(b["latitude"])
        return 12742000 * math.asin(math.sqrt(math.sin((y-x)/2)**2 + math.cos(x)*math.cos(y)*math.sin(math.radians(b["longitude"]-a["longitude"])/2)**2))
    ts = [(t["thingId"], t["attributes"]["location"]) for t in ditto.things("%s") if "location" in t["attributes"]]
'''
    c01 = head % "Truck::Get Location" + m % "Truck" + '    return [{"thing_id": i} for i, l in sorted(ts, key=lambda t: m(t[1], p["place"]))[:10]]'
    c03 = head % "Container::Get Temperature History" + '    hs = {t["thingId"]: ditto.history(t["thingId"], "temperature", 30) for t in ditto.things("Container")}\n    return [{"thing_id": i} for i, h in hs.items() if h and h[-1] > h[0]]'
    c04 = head % "Container::Get Location" + m % "Container" + '    return [{"thing_id": i} for i, l in ts if any(j != i and m(l, k) < 100 for j, k in ts)]'
    for name, code in (("c01", c01), ("c03", c03), ("c04", c04)):
        assert 5 < len(N[name][6](entities(N[name]))) < 295
        assert assess("code", code, N[name])["complete"], (name, assess("code", code, N[name]))
