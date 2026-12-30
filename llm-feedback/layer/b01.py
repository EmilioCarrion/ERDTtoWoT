"""Containers with the door open and a temperature above a given limit."""


def handle(twin, parameters) -> list[dict]:
    limit = parameters["temperature_limit"]
    return [
        container
        for container in twin.read("Container", "Get Door Open", "Get Temperature")
        if container["door_open"] and container["temperature"] > limit
    ]
