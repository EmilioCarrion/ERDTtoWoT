# Query Views: language reference

A view is a question about all the entities of one type. It is written in YAML, and the generator turns it into a service.

```yaml
get_all_trucks_near_place:        # name of the view and of the service
  entity: Truck                   # type of the entities that it ranges over
  permissions:                    # one for each interface that the query uses
    - Truck::Get Location
  parameters:                     # optional
    - name: place
      type: Coordinate
  query: Truck.get_location().withinDistance(200, place)
```

## Meaning
- The query is a condition. The view returns the entities for which it is true.
- Inside the query, the name of the entity type (`Truck`) stands for the entity that is being evaluated. `entity` means the same.
- The data are only accessible through the query interfaces of the ERDT model: `get_` followed by the attribute, or
  `get_<attribute>_history(minutes)` for the past values of a historical attribute.
- The generator rejects a query that uses an interface without declaring its permission. `Truck::Get Location` and
  `Truck::get_location` are the same permission.
- The service answers only if the user has all the permissions of the view. It returns the identifier of each entity and the
  current values that the permissions allow.
- An entity that has not received yet one of the current values that the query uses is not returned.

## Types and operations

| Type | Operations |
|---|---|
| All the types | `equals(other)`, `notEquals(other)` |
| `Coordinate` | `within(Polygon)`, `withinDistance(metres, Coordinate)` |
| `Polygon` | `within(Polygon)`, `contains(Coordinate or Polygon)` |
| `String` | `endsWith(String)`, `contains(String)` |
| `Number` | `greaterThan`, `lessThan`, `greaterThanOrEqual`, `lessThanOrEqual`, all with a `Number` |
| `Boolean` | only the common ones |
| `History` | `unique()`, the history without repeated values; `count()`, a plain number |

- Conditions are combined with `and`, `or`, `not`, and parentheses.
- Constants are written as `Number(80)`, `String("text")`, or `Boolean(True)`. Metres, minutes, and the result of `count()` are
  plain numbers, and the last one is compared with `==`, `!=`, `<`, `<=`, `>`, `>=`.
- `zone.contains(Truck.get_location())` and `Truck.get_location().within(zone)` are equivalent.

## What a view cannot express
Rankings, averages and other aggregations, comparisons between entities, and conditions on several entity types.
