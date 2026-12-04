from typing import Annotated

from pydantic import AfterValidator, StringConstraints

MAX_PATH_CHARS = 200
_PATH_PATTERN = r"^[\w@\-:$ \[\].]*$"


def _check_path(value: str) -> str:
    if ".." in value or value.startswith(".") or value.endswith("."):
        raise ValueError("path has an empty segment")
    if "[" in value.replace("[]", "") or "]" in value.replace("[]", ""):
        raise ValueError("only the [] wildcard may use brackets")
    return value


# A dotted path into the store's payload: keys, list indexes (items.0.name) and the [] wildcard.
FieldPath = Annotated[
    str,
    StringConstraints(max_length=MAX_PATH_CHARS, pattern=_PATH_PATTERN),
    AfterValidator(_check_path),
]
RequiredPath = Annotated[FieldPath, StringConstraints(min_length=1)]
