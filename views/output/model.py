from dataclasses import dataclass
from math import asin, cos, radians, sin, sqrt
from shapely.geometry import Point, Polygon as ShapelyPolygon

### Value Sets

EARTH_RADIUS_METRES = 6_371_000


class ValueSet:
    def equals(self, other) -> bool:
        return self == other

    def notEquals(self, other) -> bool:
        return self != other


@dataclass
class Coordinate(ValueSet):
    latitude: float
    longitude: float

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


### Entities


@dataclass
class Truck:
    thing_id: str
    location: Coordinate
    license_plate: String

    @classmethod
    def from_ditto(cls, ditto_entity) -> "Truck":
        attributes = ditto_entity["attributes"]
        return Truck(
            thing_id=ditto_entity["thingId"],
            location=Coordinate(
                latitude=attributes["location"]["latitude"],
                longitude=attributes["location"]["longitude"],
            ),
            license_plate=String(attributes["license_plate"]),
        )

    def get_location(self):
        return self.location

    def get_license_plate(self):
        return self.license_plate
