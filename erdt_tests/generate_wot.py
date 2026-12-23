#!/usr/bin/env python3
"""Generate one WoT Thing Model file per entity of the logistics ERDT model.

Run from the repository root: python -m erdt_tests.generate_wot
"""

import json

from .models.industries import logistics
from .transformation import erdt_to_wot as wot_transform


def main():
    thing_models = wot_transform.transform_erdt_to_wot(logistics.create_logistics_model())
    for entity_name, thing_model in thing_models.items():
        output_file = f"{entity_name}.tm.jsonld"
        with open(output_file, "w") as f:
            json.dump(thing_model, f, indent=2)
        print(f"Saved {output_file}")


if __name__ == "__main__":
    main()
