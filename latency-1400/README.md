# Latency with 1,400 simulated trucks

Scripts and results of the simulation with a fleet of 1,400 trucks, one position every 10 seconds each, on Eclipse Ditto 3.8.0.

- `setup.py`: creates the trucks from the Thing Model and one MQTT connection for all of them.
- `measure.py <seconds> <users>`: sends the positions, runs the generated API and measures the latency.
- `history.py <minutes>`: checks the query `get_trucks_idle_for_15_min`, which uses the history of Ditto, against the expected trucks. It generates its own API and takes about one minute more than the window.
- `mqtt.override.yml`, `memory.override.yml`: additions to the Docker Compose deployment of Ditto (MQTT broker and 1 GB of memory for each service).
- `v2-*.log`: results with 1, 3 and 10 concurrent users, 40 seconds each.
- `history-*.log`: results of `history.py` with windows of 1 and 15 minutes.

## Requirements
- The Docker Compose deployment of Ditto on `localhost:8080`, with its default demo credentials and the two override files. For local tests only.
- `Truck.tm.jsonld` served at `http://nginx/wot/`, inside the Docker network.
- The API generated from the views (see `views/`) in `gen/output`, relative to the folder from which `measure.py` is run, with the permission check completed by hand.
- Python with `requests`, `paho-mqtt`, `fastapi` and `uvicorn`.

## Measures
1. From the sending of a position to its storage in the twin.
2. Response time of each generated query.
3. From the sending of a position until the truck appears in, or disappears from, the result of a query. It follows a few trucks one after another, so it has far fewer samples (32, 20 and 6).
