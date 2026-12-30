"""Run with: cd views && python -m pytest test_views.py (needs fastapi, shapely, pyyaml, jinja2)"""
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from pydantic import ValidationError

from main import View

HERE = Path(__file__).parent


def make(permissions, query="Truck.get_location().within(zone)"):
    return View(entity="Truck", permissions=permissions, query=query)


def test_view_without_the_permission_it_needs_is_rejected():
    with pytest.raises(ValidationError, match="get_location"):
        make(["Truck::Get License Plate"])
    with pytest.raises(ValidationError, match="get_location"):
        make(["Driver::Get Location"])


def test_view_with_its_permissions_is_accepted():
    assert make(["Truck::Get Location"]).get_returned_values() == {"location": "entity.get_location()"}
    assert make(["Truck::Get Location"], "zone.contains(entity.get_location())")


@pytest.fixture(scope="module")
def generated(tmp_path_factory):
    folder = tmp_path_factory.mktemp("views")
    for name in ("main.py", "views.yaml"):
        shutil.copy(HERE / name, folder)
    for name in ("templates", "models"):
        shutil.copytree(HERE / name, folder / name)
    subprocess.run([sys.executable, "main.py"], cwd=folder, check=True)
    sys.path.insert(0, str(folder / "output"))
    import api
    import application
    from model import Truck

    truck = {"license_plate": "1111-AAA", "speed": 50, "maintenance_records": "brakes", "location": {"latitude": 1, "longitude": 1}}
    application.ditto_client.query = lambda _: [Truck.from_ditto({"thingId": "x:truck-1", "attributes": truck})]
    yield api
    sys.path.remove(str(folder / "output"))


REQUEST = SimpleNamespace(client=SimpleNamespace(host="user"))


def test_response_only_has_the_permitted_values(generated, monkeypatch):
    from model import String

    monkeypatch.setattr(generated, "has_permission", lambda user, permission: permission == "Truck::Get License Plate")
    result = generated.get_all_trucks_with_license_plate_ending_view(REQUEST, String("AAA"))
    assert jsonable_encoder(result) == [{"thing_id": "x:truck-1", "license_plate": {"value": "1111-AAA"}}]


def test_access_is_denied_until_security_is_completed(generated):
    from model import String

    with pytest.raises(HTTPException) as error:
        generated.get_all_trucks_with_license_plate_ending_view(REQUEST, String("AAA"))
    assert error.value.status_code == 403


def test_historical_attribute_is_read_from_the_history_of_the_platform(generated, monkeypatch):
    from client import DittoClient
    from model import Truck
    import application

    here, there = {"latitude": 1, "longitude": 1}, {"latitude": 2, "longitude": 1}
    past = {"x:idle": [here, here], "x:moving": [here, there], "x:returned": [here, there, here], "x:silent": []}
    asked = []
    monkeypatch.setattr(DittoClient, "history", lambda _, thing, attribute, minutes: asked.append((attribute, minutes)) or past[thing])
    monkeypatch.setattr(application.ditto_client, "query", lambda _: [Truck.from_ditto({"thingId": thing}) for thing in past])
    monkeypatch.setattr(generated, "has_permission", lambda user, permission: permission == "Truck::Get Location History")
    assert generated.get_trucks_idle_for_15_min_view(REQUEST) == [{"thing_id": "x:idle"}]
    assert set(asked) == {("location", 15)}


def test_history_needs_its_own_permission(generated, monkeypatch):
    with pytest.raises(ValidationError, match="get_location_history"):
        make(["Truck::Get Location"], "Truck.get_location_history(15).unique().count() == 1")
    monkeypatch.setattr(generated, "has_permission", lambda user, permission: permission == "Truck::Get Location")
    with pytest.raises(HTTPException):
        generated.get_trucks_idle_for_15_min_view(REQUEST)


def test_constants_and_history_with_a_value_not_received_yet(tmp_path):
    for name in ("templates", "models"):
        shutil.copytree(HERE / name, tmp_path / name)
    shutil.copy(HERE / "main.py", tmp_path)
    (tmp_path / "views.yaml").write_text("""
slow_and_idle:
  entity: Truck
  permissions: ["Truck::Get Speed", "Truck::Get Location History"]
  query: Truck.get_speed().lessThan(Number(5)) and Truck.get_location_history(15).unique().count() == 1
""")
    subprocess.run([sys.executable, "main.py"], cwd=tmp_path, check=True)
    code = """
import application
from client import DittoClient
from model import Truck
DittoClient.history = lambda *_: [{"latitude": 1, "longitude": 1}]
things = [{"thingId": "x:slow", "attributes": {"speed": 0}}, {"thingId": "x:fast", "attributes": {"speed": 50}}, {"thingId": "x:unknown"}]
application.ditto_client.query = lambda _: [Truck.from_ditto(t) for t in things]
assert [t.thing_id for t in application.slow_and_idle()] == ["x:slow"]
"""
    subprocess.run([sys.executable, "-c", code], cwd=tmp_path / "output", check=True)
