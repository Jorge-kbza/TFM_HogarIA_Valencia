from pydantic import BaseModel, field_validator
from typing import Optional

class ValuationRequest(BaseModel):
    # Ciudad — obligatorio para enrutar al modelo correcto
    city: str                        # "Madrid" | "Barcelona" | "Valencia"
    announced_price: int             # precio que pide el vendedor en €

    # Superficie — obligatorio
    sqm_built: int

    # Distribución — obligatorio
    rooms: int
    bathrooms: int

    # Ubicación — obligatorio para clustering de zona
    latitude: float
    longitude: float

    # Edificio — opcionales
    floor: Optional[str] = None
    has_elevator: Optional[bool] = False
    year_built: Optional[int] = None
    building_floors: Optional[int] = None
    building_units: Optional[int] = None

    # Extras — todos opcionales con False por defecto
    has_ac: bool = False
    has_terrace: bool = False
    has_parking: bool = False
    parking_included: bool = False
    has_storage_room: bool = False
    has_wardrobe: bool = False
    has_pool: bool = False
    has_doorman: bool = False
    has_garden: bool = False
    is_duplex: bool = False
    is_studio: bool = False
    is_top_floor: bool = False

    # Orientación
    orientation_south: bool = False
    orientation_north: bool = False
    orientation_east: bool = False
    orientation_west: bool = False

    # Calidad
    amenity_id: Optional[int] = 2
    cadastral_quality: Optional[int] = 5
    built_type_1: bool = False
    built_type_2: bool = False
    built_type_3: bool = False

    # Distancia al metro
    distance_metro: Optional[float] = None

    @field_validator("announced_price")
    @classmethod
    def validate_announced_price(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("El precio anunciado debe ser positivo")
        return v

class AnomalyRequest(ValuationRequest):
    announced_price: Optional[int] = None