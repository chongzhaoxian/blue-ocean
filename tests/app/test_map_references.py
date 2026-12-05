from app.main import dashboard_html
from app.map_references import with_map_references


def test_public_map_reference_is_separate_from_analysis_coordinates():
    store = {"id": "S01", "lat": 3.158, "lon": 101.713}
    sales = {"stores": [store]}
    enriched = with_map_references(sales)["stores"][0]
    assert (enriched["lat"], enriched["lon"]) == (3.158, 101.713)
    assert enriched["map_reference"] == {"lat": 3.1573761, "lon": 101.7122049}
    assert "map_reference" not in store
    assert '"map_reference": {"lat": 3.1573761, "lon": 101.7122049}' in dashboard_html(sales)


def test_another_roster_with_the_same_store_id_keeps_its_own_pin():
    sales = {"stores": [{"id": "S01", "lat": 3.18, "lon": 101.7}, {"id": "S99", "lat": None, "lon": None}]}
    assert with_map_references(sales) == sales
