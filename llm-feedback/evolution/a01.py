REQUIRED_PERMISSIONS = ("Truck::Get Status", "Truck::Get Fuel Level")

TARGET_STATUS = "delivering"
MAX_FUEL_LEVEL = 20


def handle(user, parameters, ditto, has_permission) -> list[dict]:
    for permission in REQUIRED_PERMISSIONS:
        if not has_permission(user, permission):
            raise PermissionError(f"Missing permission: {permission}")

    results = []
    for thing in ditto.things("Truck"):
        attributes = thing.get("attributes") or {}
        status = attributes.get("status")
        fuel_level = attributes.get("fuel_level")

        if status is None or fuel_level is None:
            continue

        if status == TARGET_STATUS and fuel_level < MAX_FUEL_LEVEL:
            results.append(
                {
                    "thing_id": thing["thingId"],
                    "status": status,
                    "fuel_level": fuel_level,
                }
            )

    return results
