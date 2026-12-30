"""Containers near a place whose temperature is within a range."""
from common import distance

MAX_DISTANCE = 3_000  # metres


def handle(twin, parameters) -> list[dict]:
    """Return the containers at most 3 km away from the place with a temperature between minimum and maximum, included."""
    place = parameters["place"]
    minimum, maximum = parameters["minimum"], parameters["maximum"]
    return [
        container
        for container in twin.read("Container", "Get Location", "Get Temperature")
        if minimum <= container["temperature"] <= maximum
        and distance(container["location"], place) <= MAX_DISTANCE
    ]
