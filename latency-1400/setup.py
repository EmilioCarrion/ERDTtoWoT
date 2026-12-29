"""1,400 trucks created in Ditto from the Thing Model, and one MQTT Connection for all of them."""
import json, random, sys, time, requests
from concurrent.futures import ThreadPoolExecutor
B = "http://localhost:8080/api/2"; A = ("ditto", "12345678"); NS = "org.latency"; N = 1400
s = requests.Session(); s.auth = A; s.mount("http://", requests.adapters.HTTPAdapter(pool_maxsize=16))
rw = {"grant": ["READ", "WRITE"], "revoke": []}
r = s.put(f"{B}/policies/{NS}:fleet", json={"entries": {"owner": {"subjects": {"nginx:ditto": {"type": "user"}, "connection:mqtt": {"type": "connection"}}, "resources": {"policy:/": rw, "thing:/": rw, "message:/": rw}}}}); print("policy", r.status_code)
def thing(i):
    r = s.put(f"{B}/things/{NS}:truck-{i}", json={"policyId": f"{NS}:fleet", "definition": "http://nginx/wot/Truck.tm.jsonld", "attributes": {"license_plate": f"{i:04d}-BCD", "speed": 0, "maintenance_records": "", "location": {"latitude": 39.0, "longitude": -0.4}}})
    return r.status_code if r.ok else (r.status_code, r.text[:300])
print(thing(0))
t = time.time()
with ThreadPoolExecutor(6) as p: res = list(p.map(thing, range(N)))
print({str(x): res.count(x) for x in res}, f"{time.time()-t:.0f} s")
js = """function mapToDittoProtocolMsg(headers, textPayload, bytePayload, contentType) {
  var id = headers['mqtt.topic'].split('/')[1], p = JSON.parse(textPayload);
  return Ditto.buildDittoProtocolMsg('org.latency', id, 'things', 'twin', 'commands', 'modify', '/attributes/location', {'content-type':'application/json'}, p);
}
function mapFromDittoProtocolMsg() { return null; }"""
conn = {"name": "trucks-mqtt", "connectionType": "mqtt-5", "connectionStatus": "open", "uri": "tcp://mosquitto:1883", "failoverEnabled": True,
  "sources": [{"addresses": ["trucks/+/gps"], "qos": 1, "authorizationContext": ["connection:mqtt"], "payloadMapping": ["gps"]}],
  "mappingDefinitions": {"gps": {"mappingEngine": "JavaScript", "options": {"incomingScript": js}}}}
r = requests.put(f"{B}/connections/e2e-latency", auth=("devops", "foobar"), json=conn); print("connection", r.status_code, r.text[:200] if not r.ok else "")
