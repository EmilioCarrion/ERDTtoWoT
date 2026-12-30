from common import inside


def handle(twin, parameters) -> list[dict]:
    """Containers outside the given zone with a relative humidity of 75% or more."""
    zone = parameters["zone"]
    return [
        {
            "thing_id": container["thing_id"],
            "location": container["location"],
            "humidity": container["humidity"],
        }
        for container in twin.read("Container", "Get Location", "Get Humidity")
        if container["humidity"] >= 75 and not inside(container["location"], zone)
    ]
