from concurrent.futures import ThreadPoolExecutor

from client import DittoClient
from model import Truck
from model import Boolean, Coordinate, Number, Polygon, String

ditto_client = DittoClient()

def get_all_trucks_inside_zone(zone: Polygon) -> list[Truck]:
    entities = ditto_client.query(Truck)
    matching_entities = []
    for entity in entities:
        if None in [entity.get_location()]:
            continue  # the Thing has not received this value yet
        if entity.get_location().within(zone):
            matching_entities.append(entity)
    return matching_entities

def get_all_trucks_near_place(place: Coordinate) -> list[Truck]:
    entities = ditto_client.query(Truck)
    matching_entities = []
    for entity in entities:
        if None in [entity.get_location()]:
            continue  # the Thing has not received this value yet
        if entity.get_location().withinDistance(200, place):
            matching_entities.append(entity)
    return matching_entities

def get_all_trucks_with_license_plate_ending(ending: String) -> list[Truck]:
    entities = ditto_client.query(Truck)
    matching_entities = []
    for entity in entities:
        if None in [entity.get_license_plate()]:
            continue  # the Thing has not received this value yet
        if entity.get_license_plate().endsWith(ending):
            matching_entities.append(entity)
    return matching_entities

def get_trucks_idle_for_15_min() -> list[Truck]:
    entities = ditto_client.query(Truck)

    def matches(entity: Truck) -> bool:
        return entity.get_location_history(15).unique().count() == 1

    # One request to the history of Ditto for each entity
    with ThreadPoolExecutor(16) as pool:
        return [entity for entity, match in zip(entities, pool.map(matches, entities)) if match]

