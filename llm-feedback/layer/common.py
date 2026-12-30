"""What all the services share: permissions, access to the platform, values not received yet, and geometry."""
import importlib
from math import asin, cos, radians, sin, sqrt

from shapely.geometry import Point, Polygon


class Twin:
    def __init__(self, user, ditto, has_permission):
        self.user, self.ditto, self.has_permission = user, ditto, has_permission

    def read(self, entity, *interfaces, minutes=0):
        """Return the entities as dictionaries with their thing_id and the values of the given query interfaces.

        twin.read("Drone", "Get Model Name", "Get Position History", minutes=60) returns
        [{"thing_id": ..., "model_name": ..., "position_history": [...]}]. The history has one value per minute, from the
        oldest to the current one. Raise PermissionError if the user lacks a permission. The entities without one of
        the values are left out.
        """
        for interface in interfaces:
            if not self.has_permission(self.user, f"{entity}::{interface}"):
                raise PermissionError(f"{entity}::{interface}")
        result = []
        for thing in self.ditto.things(entity):
            values = {name: self._value(thing, name, minutes) for name in map(self._name, interfaces)}
            if not any(value is None or value == [] for value in values.values()):
                result.append({"thing_id": thing["thingId"], **values})
        return result

    @staticmethod
    def _name(interface):
        return interface.lower().replace(" ", "_").removeprefix("get_")

    def _value(self, thing, name, minutes):
        if name.endswith("_history"):
            return self.ditto.history(thing["thingId"], name.removesuffix("_history"), minutes)
        return thing["attributes"].get(name)


def distance(a, b):
    """Metres between two coordinates."""
    lat1, lat2 = radians(a["latitude"]), radians(b["latitude"])
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin(radians(b["longitude"] - a["longitude"]) / 2) ** 2
    return 2 * 6_371_000 * asin(min(1, sqrt(h)))


def inside(coordinate, zone):
    """Whether a coordinate is inside a zone, given as a list of coordinates."""
    return Point(coordinate["longitude"], coordinate["latitude"]).within(Polygon([(c["longitude"], c["latitude"]) for c in zone]))


def run(service, user, parameters, ditto, has_permission):
    """Entry point of all the services. service is the name of the module."""
    return importlib.import_module(service).handle(Twin(user, ditto, has_permission), parameters)
