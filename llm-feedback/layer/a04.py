"""Trucks whose license plate ends with a given text and that are not out of service."""


def handle(twin, parameters) -> list[dict]:
    ending = parameters["ending"]
    return [
        truck
        for truck in twin.read("Truck", "Get License Plate", "Get Status")
        if truck["license_plate"].endswith(ending) and truck["status"] != "out of service"
    ]
