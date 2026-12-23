from dataclasses import dataclass
from shapely.geometry import Point, Polygon as ShapelyPolygon

### Value Sets


@dataclass
class Coordinate:
    latitude: float
    longitude: float

    def within(self, polygon: "Polygon") -> bool:
        point = Point(self.longitude, self.latitude)
        return point.within(
            ShapelyPolygon([(c.longitude, c.latitude) for c in polygon.coordinates])
        )

    def withinDistance(self, distance: float, other: "Coordinate") -> bool:
        point1 = Point(self.longitude, self.latitude)
        point2 = Point(other.longitude, other.latitude)
        return point1.distance(point2) <= distance


@dataclass
class Polygon:
    coordinates: list[Coordinate]


@dataclass
class String:
    value: str

    def endsWith(self, ending: "String") -> bool:
        return self.value.endswith(ending.value)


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
