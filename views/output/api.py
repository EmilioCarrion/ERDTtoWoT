from dataclasses import dataclass
from fastapi import FastAPI, Request, HTTPException
from application import get_all_trucks_inside_zone
from application import get_all_trucks_near_place
from application import get_all_trucks_with_license_plate_ending
from application import get_trucks_idle_for_15_min
from model import Truck
from model import Coordinate, Polygon, String

from security import has_permission

app = FastAPI()

@app.post("/get_all_trucks_inside_zone")
def get_all_trucks_inside_zone_view(request: Request, zone: Polygon) -> list[dict]:
    if not has_permission(request.client.host, "Truck::Get Location"):
        raise HTTPException(status_code=403, detail="Permission denied")

    entities = get_all_trucks_inside_zone(zone)
    # Only the values of the permitted interfaces are returned
    return [
        {
            "thing_id": entity.thing_id,
            "location": entity.get_location(),
        }
        for entity in entities
    ]

@app.post("/get_all_trucks_near_place")
def get_all_trucks_near_place_view(request: Request, place: Coordinate) -> list[dict]:
    if not has_permission(request.client.host, "Truck::Get Location"):
        raise HTTPException(status_code=403, detail="Permission denied")

    entities = get_all_trucks_near_place(place)
    # Only the values of the permitted interfaces are returned
    return [
        {
            "thing_id": entity.thing_id,
            "location": entity.get_location(),
        }
        for entity in entities
    ]

@app.post("/get_all_trucks_with_license_plate_ending")
def get_all_trucks_with_license_plate_ending_view(request: Request, ending: String) -> list[dict]:
    if not has_permission(request.client.host, "Truck::Get License Plate"):
        raise HTTPException(status_code=403, detail="Permission denied")

    entities = get_all_trucks_with_license_plate_ending(ending)
    # Only the values of the permitted interfaces are returned
    return [
        {
            "thing_id": entity.thing_id,
            "license_plate": entity.get_license_plate(),
        }
        for entity in entities
    ]

@app.post("/get_trucks_idle_for_15_min")
def get_trucks_idle_for_15_min_view(request: Request, ) -> list[dict]:
    if not has_permission(request.client.host, "Truck::Get Location History"):
        raise HTTPException(status_code=403, detail="Permission denied")

    entities = get_trucks_idle_for_15_min()
    # Only the values of the permitted interfaces are returned
    return [
        {
            "thing_id": entity.thing_id,
        }
        for entity in entities
    ]

