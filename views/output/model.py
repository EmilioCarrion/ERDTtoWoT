from dataclasses import dataclass
from math import asin, cos, radians, sin, sqrt
from shapely.geometry import Point, Polygon as ShapelyPolygon

from client import DittoClient

### Value Sets

EARTH_RADIUS_METRES = 6_371_000

class ValueSet:
    @classmethod
    def from_json(cls, value):
        return None if value is None else cls(value)

    def equals(self, other) -> bool:
        return self == other

    def notEquals(self, other) -> bool:
        return self != other


@dataclass
class Coordinate(ValueSet):
    latitude: float
    longitude: float

    @classmethod
    def from_json(cls, value):
        return cls(value["latitude"], value["longitude"]) if value else None

    def within(self, polygon: "Polygon") -> bool:
        point = Point(self.longitude, self.latitude)
        return point.within(polygon._shape())

    def withinDistance(self, distance: float, other: "Coordinate") -> bool:
        """Compare the great-circle distance between both coordinates, in metres."""
        lat1, lat2 = radians(self.latitude), radians(other.latitude)
        a = (
            sin((lat2 - lat1) / 2) ** 2
            + cos(lat1)
            * cos(lat2)
            * sin(radians(other.longitude - self.longitude) / 2) ** 2
        )
        return 2 * EARTH_RADIUS_METRES * asin(min(1, sqrt(a))) <= distance


@dataclass
class Polygon(ValueSet):
    coordinates: list[Coordinate]

    @classmethod
    def from_json(cls, value):
        return cls([Coordinate.from_json(c) for c in value]) if value else None

    def within(self, polygon: "Polygon") -> bool:
        return self._shape().within(polygon._shape())

    def contains(self, other: "Coordinate | Polygon") -> bool:
        return other.within(self)

    def _shape(self) -> ShapelyPolygon:
        return ShapelyPolygon([(c.longitude, c.latitude) for c in self.coordinates])


@dataclass
class String(ValueSet):
    value: str

    def endsWith(self, ending: "String") -> bool:
        return self.value.endswith(ending.value)

    def contains(self, other: "String") -> bool:
        return other.value in self.value


@dataclass
class Number(ValueSet):
    value: float

    def greaterThan(self, other: "Number") -> bool:
        return self.value > other.value

    def lessThan(self, other: "Number") -> bool:
        return self.value < other.value

    def greaterThanOrEqual(self, other: "Number") -> bool:
        return self.value >= other.value

    def lessThanOrEqual(self, other: "Number") -> bool:
        return self.value <= other.value


@dataclass
class Boolean(ValueSet):
    value: bool


class History(list):
    """Past values of a historical attribute, from the oldest to the most recent."""

    def unique(self) -> "History":
        return History(value for i, value in enumerate(self) if value not in self[:i])

    def count(self) -> int:
        return len(self)



### Entities

@dataclass
class Truck:
    thing_id: str
    license_plate: String | None
    speed: Number | None
    maintenance_records: String | None
    location: Coordinate | None

    @classmethod
    def from_ditto(cls, ditto_entity) -> "Truck":
        attributes = ditto_entity.get("attributes", {})
        return cls(
            thing_id=ditto_entity["thingId"],
            license_plate=String.from_json(attributes.get("license_plate")),
            speed=Number.from_json(attributes.get("speed")),
            maintenance_records=String.from_json(attributes.get("maintenance_records")),
            location=Coordinate.from_json(attributes.get("location")),
        )

    def get_location(self):
        return self.location

    def get_license_plate(self):
        return self.license_plate

    def get_location_history(self, minutes: float) -> History:
        values = DittoClient().history(self.thing_id, "location", minutes)
        return History(Coordinate.from_json(value) for value in values)

