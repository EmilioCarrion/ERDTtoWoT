"""Containers whose port of destination is neither Valencia nor Porto."""

EXCLUDED_PORTS = {"valencia", "porto"}


def handle(twin, parameters) -> list[dict]:
    return [
        container
        for container in twin.read("Container", "Get Destination Port")
        if container["destination_port"].strip().casefold() not in EXCLUDED_PORTS
    ]
