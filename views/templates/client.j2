from typing import Type, TypeVar
import requests

T = TypeVar("T")


class DittoClient:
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
