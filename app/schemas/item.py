from typing import Optional, Annotated
from pydantic import BaseModel, Field, ConfigDict

# ---- reusable constrained types ----
StripStr32  = Annotated[str, Field(strip_whitespace=True, max_length=32)]
StripStr128 = Annotated[str, Field(strip_whitespace=True, max_length=128)]
PosInt      = Annotated[int, Field(ge=0)]

# ---------- create / update ----------
class ItemCreate(BaseModel):
    item_code: StripStr32
    name: StripStr128
    description: Optional[str] = None
    supplier: Optional[str] = None
    reorder_threshold: PosInt = 0
    storage_temperature: Optional[str] = Field(
        None, max_length=16, description="RT, 4 °C, -20 °C, etc."
    )

class ItemUpdate(BaseModel):
    # all fields optional for PATCH
    name: Optional[StripStr128] = None
    description: Optional[str] = None
    supplier: Optional[str] = None
    reorder_threshold: Optional[PosInt] = None
    storage_temperature: Optional[str] = Field(None, max_length=16)

# ---------- read ----------
class ItemRead(BaseModel):
    id: int
    item_code: str
    name: str
    description: Optional[str]
    supplier: Optional[str]
    reorder_threshold: int
    storage_temperature: Optional[str]

    model_config = ConfigDict(from_attributes=True)
