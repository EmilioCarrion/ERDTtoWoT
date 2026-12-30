"""Containers with the door closed that have had more than one temperature in the last 10 minutes."""

MINUTES = 10


def handle(twin, parameters) -> list[dict]:
    containers = twin.read("Container", "Get Door Open", "Get Temperature History", minutes=MINUTES)
    result = []
    for container in containers:
        temperatures = {value for value in container["temperature_history"] if value is not None}
        if not container["door_open"] and len(temperatures) > 1:
            result.append(container)
    return result
