"""Configurable storage layout and licence plate formats."""
import pytest

from tsm.layout import DEFAULT_LAYOUT, LayoutError, build, default_layout, parse_values
from tsm.models import Settings, WheelSet
from tsm.positions import get_effective_positions
from tsm.utils import is_valid_license_plate

HALL = {"name": "Halle", "prefix": "H", "unit_label": "Halle Regal",
        "units": "1-2", "sides": "", "levels": "A, B", "slots": "1-3"}


def _form(*areas, **extra):
    data = {"action": "save_layout", **extra}
    for key in HALL:
        data[f"area_{key}"] = [a[key] for a in areas]
    return data


def _post(client, data):
    with client.session_transaction() as sess:
        sess["_csrf_token"] = "t"
    return client.post("/settings/positions", data={**data, "_csrf_token": "t"},
                       follow_redirects=True)


def test_default_layout_is_the_old_fixed_scheme():
    codes = default_layout().codes
    assert len(codes) == 216
    assert codes[0] == "C1ROLL" and codes[-1] == "GR8UR"


def test_ranges_and_lists():
    assert parse_values("1-3, a,B") == ["1", "2", "3", "A", "B"]
    with pytest.raises(LayoutError):
        parse_values("5-1")


@pytest.mark.parametrize("change", [
    {"prefix": "C"}, {"levels": []}, {"slots": ["<x>"]}, {"units": ["1", "1"]},
    {"units": [str(n) for n in range(6000)]},
])
def test_bad_layouts_are_refused(change):
    first = DEFAULT_LAYOUT["areas"][0]
    with pytest.raises(LayoutError):
        build([first, {**DEFAULT_LAYOUT["areas"][1], **change}])


def test_own_layout_is_used_everywhere(client, db_session, seed_settings):
    html = _post(client, _form(HALL)).data.decode()
    assert "H1A1" in html
    codes = get_effective_positions(db_session)
    assert len(codes) == 12 and codes[0] == "H1A1"
    form = client.get("/wheelsets/new").data.decode()
    assert 'optgroup label="Halle"' in form and "C1ROLL" not in form
    with client.session_transaction() as sess:
        sess["_csrf_token"] = "t"
    client.post("/wheelsets/new", data={
        "_csrf_token": "t", "customer_name": "Neu", "license_plate": "B-AB 1",
        "car_type": "Golf", "storage_position": "H2B3"})
    assert db_session.query(WheelSet).one().storage_position == "H2B3"
    listing = client.get("/wheelsets?filter_pos=H").data.decode()
    assert "Neu" in listing and "Nur Halle" in listing
    assert "Halle Regal 2" in client.get("/backups/inventory").data.decode()


def test_layout_cannot_drop_occupied_positions(client, db_session, seed_wheelset,
                                               seed_settings):
    position = seed_wheelset.storage_position
    html = _post(client, _form(HALL)).data.decode()
    assert position in html
    db_session.expire_all()
    assert db_session.query(Settings).one().storage_layout_json is None


@pytest.mark.parametrize("fmt,good,bad", [
    ("de", "B-TB 3005", "ZH 123456"),
    ("at", "W-12345A", "W-ABCDE"),
    ("ch", "ZH 123456", "XX 1"),
    ("free", "7-ABC-99", "<script>"),
])
def test_plate_formats(fmt, good, bad):
    assert is_valid_license_plate(good, fmt)
    assert not is_valid_license_plate(bad, fmt)


def test_stored_plate_stays_editable_after_format_change(client, db_session,
                                                         seed_wheelset):
    wid, plate, position = (seed_wheelset.id, seed_wheelset.license_plate,
                            seed_wheelset.storage_position)
    db_session.add(Settings(backup_interval_minutes=60, backup_copies=10,
                            plate_format="ch"))
    db_session.commit()
    with client.session_transaction() as sess:
        sess["_csrf_token"] = "t"
    client.post(f"/wheelsets/{wid}/edit", data={
        "_csrf_token": "t", "customer_name": "Geändert",
        "license_plate": plate, "car_type": "Golf",
        "storage_position": position})
    assert db_session.get(WheelSet, wid).customer_name == "Geändert"
