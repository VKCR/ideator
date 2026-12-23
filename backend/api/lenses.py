from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from lenses import LENSES

router = APIRouter(prefix="/lenses", tags=["lenses"])


class LensOut(BaseModel):
    name: str
    label: str
    description: str
    # The JSON Schema of its parameters.
    parameters: dict[str, Any]


@router.get("")
def list_lenses() -> list[LensOut]:
    return [
        LensOut(
            name=lens.name,
            label=lens.label,
            description=lens.description,
            parameters=lens.Params.model_json_schema(),
        )
        for lens in LENSES.values()
    ]
