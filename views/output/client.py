import json
from datetime import datetime, timedelta, timezone
from typing import Type, TypeVar
import requests

T = TypeVar("T")


class DittoClient:
    def history(self, thing_id: str, attribute: str, minutes: float) -> list:
        """Return the values that an attribute has received in the last minutes, from the event journal of Ditto."""
        now = datetime.now(timezone.utc)
        values = []
        with requests.get(
            f"http://localhost:8080/api/2/things/{thing_id}",
            params={
                "from-historical-timestamp": (now - timedelta(minutes=minutes)).isoformat(),
                "to-historical-timestamp": now.isoformat(),
                "fields": f"attributes/{attribute}",
            },
            headers={
                "accept": "text/event-stream",
                "Authorization": "Basic ZGl0dG86MTIzNDU2Nzg=",
            },
            stream=True,
            timeout=60,
        ) as response:
            response.raise_for_status()
            for line in response.iter_lines():
                if line.startswith(b"data:") and line[5:].strip():
                    value = json.loads(line[5:]).get("attributes", {}).get(attribute)
                    if value is not None:
                        values.append(value)
        return values

    def query(self, return_type: Type[T]) -> list[T]:
        """Return all the Things created from the Thing Model of the given entity."""
        params = {"filter": f'like(definition,"*{return_type.__name__}.tm.jsonld")'}
        items, cursor = [], None
        while True:
            params["option"] = "size(200)" + (f",cursor({cursor})" if cursor else "")
            response = requests.get(
                "http://localhost:8080/api/2/search/things",
                params=params,
                headers={
                    "accept": "application/json",
                    "Authorization": "Basic ZGl0dG86MTIzNDU2Nzg=",
                },
            )
            response.raise_for_status()
            page = response.json()
            items += page["items"]
            cursor = page.get("cursor")
            if not cursor:
                return [return_type.from_ditto(item) for item in items]