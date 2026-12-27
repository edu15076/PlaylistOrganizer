class Document:
    """
    The API answers in the JSON:API format, where related resources are in a separated
    list. This gives them back as if they were inside each other.
    """

    def __init__(self, document: dict):
        self.data = document["data"]
        self._included = {
            (resource["type"], resource["id"]): resource
            for resource in document.get("included", [])
        }

    def related(self, resource: dict, relationship: str) -> list[dict]:
        identifiers = (
            resource.get("relationships", {}).get(relationship, {}).get("data") or [])
        return [
            self._included[key]
            for identifier in identifiers
            if (key := (identifier["type"], identifier["id"])) in self._included
        ]
