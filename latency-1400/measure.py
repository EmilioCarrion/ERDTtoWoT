"""1,400 trucks, one position every 10 s each. Arguments: seconds, concurrent users. Measures, with the generated API running:
 1. GPS message published -> twin updated in Ditto (event received by SSE)
 2. response time of each generated query
 3. GPS message published -> truck visible in the result of the generated query"""
import json, random, statistics as st, subprocess, sys, threading, time, requests, paho.mqtt.client as mqtt
N, PERIOD, DUR = 1400, 10, int(sys.argv[1])
random.seed(1)
A = ("ditto", "12345678"); B = "http://localhost:8080/api/2"
api = subprocess.Popen([sys.executable, "-m", "uvicorn", "api:app", "--port", "8124", "--log-level", "warning"], cwd="gen/output")
c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2); c.max_inflight_messages_set(2000); c.connect("localhost", 1883); c.loop_start()
last = {}
sent, lat1, lat2, lat3, errs = {}, [], {}, [], []
stop = threading.Event(); n_sent = 0
def sse():
    r = requests.get(f"{B}/things", params={"namespaces": "org.latency", "fields": "thingId,attributes/location"}, auth=A, headers={"Accept": "text/event-stream"}, stream=True)
    for l in r.iter_lines():
        if l.startswith(b"data:") and len(l) > 6:
            now = time.time(); d = json.loads(l[5:]); loc = d.get("attributes", {}).get("location")
            t = loc and sent.pop((d["thingId"].split("-")[1], loc["latitude"]), None)
            if t: lat1.append(now - t)
        if stop.is_set(): return
def pub(i, la, lo):
    global n_sent; n_sent += 1
    last[i] = la; sent[(str(i), la)] = time.time(); c.publish(f"trucks/truck-{i}/gps", json.dumps({"latitude": la, "longitude": lo}), 1)
def fleet():
    k, t0 = 0, time.time()
    while not stop.is_set():
        pub(10 + k % (N - 10), round(39.3 + random.random() * .3, 9), round(-.5 + random.random() * .2, 9)); k += 1
        d = t0 + k * PERIOD / N - time.time()
        if d > 0: time.sleep(d)
zone = {"coordinates": [{"latitude": a, "longitude": b} for a, b in [(39.45, -.40), (39.45, -.35), (39.50, -.35), (39.50, -.40)]]}
far = {"coordinates": [{"latitude": a, "longitude": b} for a, b in [(41.0, 2.0), (41.0, 2.1), (41.1, 2.1), (41.1, 2.0)]]}
def q(view, body):
    t = time.time(); r = requests.post(f"http://localhost:8124/{view}", json=body, timeout=60); e = time.time() - t
    if not r.ok: errs.append((view, r.status_code)); return []
    lat2.setdefault(view, []).append(e); return r.json()
def user(view, body):
    while not stop.is_set(): q(view, body); time.sleep(1)
def visible():
    i = 0
    while not stop.is_set():
        tid = f"org.latency:truck-{i % 5}"; la, lo = (41.05, 2.05) if (i // 5) % 2 == 0 else (39.0, -.4); la += i * 1e-6
        t = time.time(); pub(i % 5, round(la, 9), lo)
        while not stop.is_set():
            hit = tid in {e["thing_id"] for e in q("get_all_trucks_inside_zone", far)}
            if hit == (lo > 0): lat3.append(time.time() - t); break
            if time.time() - t > 30: errs.append(("not visible", tid)); break
            time.sleep(.1)
        i += 1
try:
    for _ in range(60):
        try: requests.get("http://localhost:8124/docs"); break
        except requests.ConnectionError: time.sleep(.3)
    for _ in range(40):
        s = requests.get(f"{B}/connections/e2e-latency/status", auth=("devops", "foobar")).json()
        if s.get("liveStatus") == "open": break
        time.sleep(.5)
    print("connection", s.get("liveStatus"))
    q("get_all_trucks_inside_zone", zone); lat2.clear()
    threading.Thread(target=sse, daemon=True).start(); time.sleep(4)
    V = [("get_all_trucks_near_place", {"latitude": 39.47, "longitude": -.38}), ("get_all_trucks_with_license_plate_ending", {"value": "7-BCD"}), ("get_all_trucks_inside_zone", zone)]
    T = [threading.Thread(target=f, args=a, daemon=True) for f, a in [(fleet, ()), (visible, ())] + [(user, V[k % 3]) for k in range(int(sys.argv[2]) - 1)]]
    [t.start() for t in T]; time.sleep(DUR); stop.set(); time.sleep(4)
    n = requests.get(f"{B}/search/things/count", params={"filter": 'like(definition,"*Truck.tm.jsonld")'}, auth=A).json()
    tr = requests.post("http://localhost:8124/get_all_trucks_inside_zone", json={"coordinates": [{"latitude": a, "longitude": b} for a, b in [(30, -10), (30, 10), (50, 10), (50, -10)]]}).json()
    now = {int(e["thing_id"].split("-")[1]): e["location"]["latitude"] for e in tr}
    print("final state: trucks returned", len(tr), "| last position correct in", sum(now.get(i) == v for i, v in last.items()), "of", len(last))
    def f(x):
        if not x: return "no data"
        x = sorted(x); return f"n={len(x)} median={st.median(x):.3f} p95={x[int(.95*len(x))]:.3f} p99={x[min(len(x)-1,int(.99*len(x)))]:.3f} max={x[-1]:.3f} s"
    print("things", n, "| sent", n_sent, "| not received", len(sent), "| errors", errs[:5], len(errs))
    print("1 gps -> twin   ", f(lat1))
    print("2 all queries    ", f([y for x in lat2.values() for y in x]))
    print("3 gps -> query  ", f(lat3))
finally: api.terminate()
