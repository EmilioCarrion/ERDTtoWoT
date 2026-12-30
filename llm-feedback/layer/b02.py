"""Containers that go to a given port, weigh at least a minimum, and have a seal identifier that contains a text."""


def handle(twin, parameters) -> list[dict]:
    port = parameters["port"]
    minimum_weight = parameters["minimum_weight"]
    text = parameters["text"]
    containers = twin.read("Container", "Get Destination Port", "Get Weight", "Get Seal Id")
    return [
        container
        for container in containers
        if container["destination_port"] == port
        and container["weight"] >= minimum_weight
        and text in container["seal_id"]
    ]
