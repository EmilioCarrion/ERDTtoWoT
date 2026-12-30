REQUIRED_PERMISSIONS = (
    "Truck::Get License Plate",
    "Truck::Get Status",
)

OUT_OF_SERVICE = "out of service"


def handle(user, parameters, ditto, has_permission) -> list[dict]:
    for permission in REQUIRED_PERMISSIONS:
        if not has_permission(user, permission):
            raise PermissionError(f"Missing permission: {permission}")

    ending = parameters["ending"]

    results = []
    for thing in ditto.things("Truck"):
        attributes = thing.get("attributes") or {}
        license_plate = attributes.get("license_plate")
        status = attributes.get("status")

        if license_plate is None or status is None:
            continue

        if license_plate.endswith(ending) and status != OUT_OF_SERVICE:
            results.append(
                {
                    "thing_id": thing["thingId"],
                    "license_plate": license_plate,
                    "status": status,
                }
            )

    return results
