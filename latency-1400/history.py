"""Query on the past: trucks that have not moved for the last minutes, with the generated API and 1,400 trucks.
Argument: length of the window in minutes (the published query uses 15). Run after setup.py, from any folder."""
import json, pathlib, random, shutil, statistics as st, subprocess, sys, tempfile, threading, time, requests, paho.mqtt.client as mqtt
N, PERIOD, W = 1400, 10, float(sys.argv[1]); random.seed(1)
END = 40 + W * 60  # the window starts when the trucks of the group "stopped" have been still for more than 10 s
VIEWS = pathlib.Path(__file__).resolve().parent.parent / "views"
gen = pathlib.Path(tempfile.mkdtemp())
for d in ("templates", "models"): shutil.copytree(VIEWS / d, gen / d)
shutil.copy(VIEWS / "main.py", gen)
(gen / "views.yaml").write_text((VIEWS / "views.yaml").read_text().replace("get_location_history(15)", f"get_location_history({W:g})"))
subprocess.run([sys.executable, "main.py"], cwd=gen, check=True)
(gen / "output/security.py").write_text('def has_permission(user, permission):\n    return permission == "Truck::Get Location History"\n')
api = subprocess.Popen([sys.executable, "-m", "uvicorn", "api:app", "--port", "8125", "--log-level", "warning"], cwd=gen / "output")
def group(i): return "always idle" if i < 200 else "stopped before the window" if i < 300 else "stopped inside the window" if i < 400 else "left and returned" if i < 500 else "moving"
def moves(i, t):
    g = group(i)
    return g == "moving" or (g == "stopped before the window" and t < 20) or (g == "stopped inside the window" and t < END - W * 20)
home = {i: (round(39.3 + random.random() * .3, 6), round(-.5 + random.random() * .2, 6)) for i in range(N)}; pos = dict(home)
c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2); c.max_inflight_messages_set(2000); c.connect("localhost", 1883); c.loop_start()
stop, away, sent = threading.Event(), set(), 0
def fleet():
    global sent; t0 = time.time()
    while not stop.is_set():
        i, t = sent % N, time.time() - t0
        if moves(i, t): pos[i] = (round(39.3 + random.random() * .3, 6), round(-.5 + random.random() * .2, 6))
        p = pos[i]
        if group(i) == "left and returned" and t > END - W * 30 and i not in away: away.add(i); p = (40.0, -.4)
        c.publish(f"trucks/truck-{i}/gps", json.dumps({"latitude": p[0], "longitude": p[1]}), 1); sent += 1
        d = t0 + sent * PERIOD / N - time.time()
        if d > 0: time.sleep(d)
try:
    threading.Thread(target=fleet, daemon=True).start(); time.sleep(END); times = []
    for k in range(5):
        t = time.time(); r = requests.post("http://localhost:8125/get_trucks_idle_for_15_min", timeout=120); times.append(time.time() - t); r.raise_for_status()
        if k == 0: first = {int(e["thing_id"].split("-")[1]) for e in r.json()}
    stop.set()
    expected = {i for i in range(N) if group(i) in ("always idle", "stopped before the window")}
    print(f"window {W:g} min | positions sent {sent} | expected {len(expected)} | returned {len(first)} | missing {len(expected - first)} | wrong {len(first - expected)}")
    print({g: sum(group(i) == g for i in first) for g in dict.fromkeys(map(group, range(N)))})
    print(f"response time of 5 queries: median {st.median(times):.2f} s, max {max(times):.2f} s")
finally: api.terminate()
