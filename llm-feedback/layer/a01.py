"""Trucks that are delivering and have less than 20% of fuel."""

STATUS = "delivering"
MAX_FUEL_LEVEL = 20


def handle(twin, parameters) -> list[dict]:
    trucks = twin.read("Truck", "Get Status", "Get Fuel Level")
    return [
        truck
        for truck in trucks
        if truck["status"] == STATUS and truck["fuel_level"] < MAX_FUEL_LEVEL
    ]
