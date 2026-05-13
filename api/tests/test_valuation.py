from fastapi.testclient import TestClient
from api.main import app

client = TestClient(app)

# Payload de prueba — piso realista en Valencia
VALID_PAYLOAD = {
    "city":              "Valencia",
    "announced_price":   350_000,
    "sqm_built":         80,
    "rooms":             3,
    "bathrooms":         2,
    "latitude":          40.4530,
    "longitude":         -3.6883,
    "has_elevator":      True,
    "has_ac":            True,
    "has_terrace":       False,
    "has_parking":       False,
    "has_pool":          False,
    "has_doorman":       False,
    "has_garden":        False,
    "has_storage_room":  False,
    "has_wardrobe":      True,
    "is_duplex":         False,
    "is_studio":         False,
    "is_top_floor":      False,
    "year_built":        1995,
    "floor_num":             3,
    "building_floors":   8,
    "building_units":    40,
    "amenity_id":        2,
    "cadastral_quality": 5,
    "orientation_south": True,
    "orientation_north": False,
    "orientation_east":  False,
    "orientation_west":  False,
    "built_type_1":      False,
    "built_type_2":      True,
    "built_type_3":      False,
    "distance_metro":    0.3,
}

def test_valuation_ok():
    """Petición válida devuelve 200 y campos obligatorios."""
    response = client.post("/api/v1/valuation", json=VALID_PAYLOAD)
    assert response.status_code == 200
    data = response.json()
    assert "predicted_price_sqm" in data
    assert "predicted_price_total" in data
    assert "verdict" in data
    assert data["verdict"] in ["ganga", "precio_justo", "sobrevalorado"]
    assert "top_factors" in data
    assert len(data["top_factors"]) > 0

def test_valuation_ciudad_invalida():
    """Ciudad no soportada devuelve 400."""
    payload = {**VALID_PAYLOAD, "city": "Sevilla"}
    response = client.post("/api/v1/valuation", json=payload)
    assert response.status_code == 400

def test_valuation_sin_precio():
    """Sin announced_price devuelve 422 (validación Pydantic)."""
    payload = {k: v for k, v in VALID_PAYLOAD.items() if k != "announced_price"}
    response = client.post("/api/v1/valuation", json=payload)
    assert response.status_code == 422

def test_valuation_sin_coordenadas():
    """Sin latitud/longitud devuelve 422."""
    payload = {k: v for k, v in VALID_PAYLOAD.items()
               if k not in ["latitude", "longitude"]}
    response = client.post("/api/v1/valuation", json=payload)
    assert response.status_code == 422

def test_valuation_precio_negativo():
    """Precio negativo devuelve error de validación."""
    payload = {**VALID_PAYLOAD, "announced_price": -1000}
    response = client.post("/api/v1/valuation", json=payload)
    assert response.status_code in [400, 422]   