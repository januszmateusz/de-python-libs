from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from flights.api_schemas import Departure, DeparturesResponse

VALID_RESPONSE = """\
{
  "airport": {"iata": "WAW", "city": "Warsaw"},
  "departures": [
    {
      "flight_number": "LO123",
      "destination": {"iata": "KRK", "city": "Krakow"},
      "scheduled_departure": "2026-12-02T10:30:00Z",
      "delay_minutes": 10
    },
    {
      "flight_number": "LO456",
      "destination": {"iata": "GDN", "city": "Gdansk"},
      "scheduled_departure": "2026-12-02T11:00:00Z",
      "delay_minutes": 0
    }
  ]
}
"""


def test_departures_response_parses_nested_structure() -> None:
    response = DeparturesResponse.model_validate_json(VALID_RESPONSE)

    assert response.airport.iata == "WAW"
    assert [d.flight_number for d in response.departures] == ["LO123", "LO456"]
    assert response.departures[1].destination.city == "Gdansk"


def test_departures_response_reports_path_to_nested_error() -> None:
    broken = VALID_RESPONSE.replace('"iata": "GDN"', '"iata": "gdn"')

    with pytest.raises(ValidationError) as exc_info:
        DeparturesResponse.model_validate_json(broken)

    errors = exc_info.value.errors()

    assert len(errors) == 1
    assert errors[0]["loc"] == ("departures", 1, "destination", "iata")
    assert errors[0]["type"] == "string_pattern_mismatch"


@pytest.mark.parametrize(
    "raw_text",
    [
        pytest.param("I'm sorry, I can't help with that.", id="plain_text_refusal"),
        pytest.param(VALID_RESPONSE[:80], id="truncated_json"),
        pytest.param("Here is the JSON: " + VALID_RESPONSE, id="json_with_prefix"),
    ],
)
def test_departures_response_rejects_non_json_text(raw_text: str) -> None:
    with pytest.raises(ValidationError) as exc_info:
        DeparturesResponse.model_validate_json(raw_text)

    errors = exc_info.value.errors()

    assert len(errors) == 1
    assert errors[0]["type"] == "json_invalid"


def test_departures_response_strict_json_accepts_iso_dates_but_not_numeric_text() -> (
    None
):
    # VALID_RESPONSE przechodzi z strict=True:
    # model_validate_json dopuszcza parsowanie dat ISO 8601 z JSON-a
    # do datetime, nawet w trybie strict.
    response = DeparturesResponse.model_validate_json(
        VALID_RESPONSE,
        strict=True,
    )
    assert len(response.departures) == 2

    # Liczba zapisana jako tekst nie jest akceptowana w trybie strict.
    broken = VALID_RESPONSE.replace(
        '"delay_minutes": 10',
        '"delay_minutes": "10"',
    )

    with pytest.raises(ValidationError) as exc_info:
        DeparturesResponse.model_validate_json(broken, strict=True)

    errors = exc_info.value.errors()

    assert len(errors) == 1
    assert errors[0]["loc"] == ("departures", 0, "delay_minutes")
    assert errors[0]["type"] == "int_type"


CAMEL_RESPONSE = """\
{
  "airport": {"iata": "WAW", "city": "Warsaw"},
  "departures": [
    {
      "flightNumber": "LO123",
      "destination": {"iata": "KRK", "city": "Krakow"},
      "scheduledDeparture": "2026-12-02T10:30:00Z",
      "delayMinutes": 10
    }
  ]
}
"""


def test_departures_response_parses_camel_case_api_fields() -> None:
    response = DeparturesResponse.model_validate_json(CAMEL_RESPONSE)

    departure = response.departures[0]
    assert departure.flight_number == "LO123"
    assert departure.delay_minutes == 10


def test_departure_model_dump_uses_field_names_unless_aliases_requested() -> None:
    departure = DeparturesResponse.model_validate_json(CAMEL_RESPONSE).departures[0]

    assert set(departure.model_dump()) == {
        "flight_number",
        "destination",
        "scheduled_departure",
        "delay_minutes",
        "gate",
    }

    assert set(departure.model_dump(by_alias=True)) == {
        "flightNumber",
        "destination",
        "scheduledDeparture",
        "delayMinutes",
        "gate",
    }


def test_departures_response_error_location_for_aliased_field() -> None:
    broken = CAMEL_RESPONSE.replace('"delayMinutes": 10', '"delayMinutes": "abc"')

    with pytest.raises(ValidationError) as exc_info:
        DeparturesResponse.model_validate_json(broken)

    errors = exc_info.value.errors()
    assert len(errors) == 1
    assert errors[0]["loc"] == ("departures", 0, "delayMinutes")


def parse_first_departure(raw: str) -> Departure:
    return DeparturesResponse.model_validate_json(raw).departures[0]


def test_model_dump_keeps_python_types_and_json_mode_converts_them() -> None:
    departure = parse_first_departure(CAMEL_RESPONSE)

    python_dump = departure.model_dump()
    json_dump = departure.model_dump(mode="json")

    # Przewidywanie: w trybie JSON data będzie stringiem ISO 8601
    # ze strefą UTC zapisaną jako "Z".
    assert json_dump["scheduled_departure"] == "2026-12-02T10:30:00Z"

    # W trybie Python data pozostaje obiektem datetime.
    assert python_dump["scheduled_departure"] == datetime(
        2026, 12, 2, 10, 30, tzinfo=UTC
    )


def test_model_dump_selects_nested_fields_for_flat_export() -> None:
    departure = parse_first_departure(CAMEL_RESPONSE)

    exported = departure.model_dump(
        include={
            "flight_number": True,
            "delay_minutes": True,
            "destination": {"iata"},
        }  # TODO: flight_number, delay_minutes i TYLKO iata z destination
    )

    assert exported == {
        "flight_number": "LO123",
        "delay_minutes": 10,
        "destination": {"iata": "KRK"},
    }


def test_exclude_unset_distinguishes_missing_field_from_explicit_null() -> None:
    without_gate = parse_first_departure(CAMEL_RESPONSE)
    with_null_gate = parse_first_departure(
        CAMEL_RESPONSE.replace(
            '"delayMinutes": 10',
            '"delayMinutes": 10, "gate": null',
        )
    )

    # Oba obiekty mają gate == None:
    assert without_gate.gate is None
    assert with_null_gate.gate is None

    assert "gate" not in without_gate.model_dump(exclude_unset=True)
    assert "gate" in with_null_gate.model_dump(exclude_unset=True)

    assert "gate" not in without_gate.model_dump(exclude_none=True)
    assert "gate" not in with_null_gate.model_dump(exclude_none=True)


def test_departures_response_survives_json_round_trip() -> None:
    original = DeparturesResponse.model_validate_json(CAMEL_RESPONSE)

    serialized = original.model_dump_json(by_alias=True)
    restored = DeparturesResponse.model_validate_json(serialized)

    assert restored == original


def test_departure_is_immutable() -> None:
    departure = parse_first_departure(CAMEL_RESPONSE)

    with pytest.raises(ValidationError) as exc_info:
        departure.delay_minutes = 999  # type: ignore[misc]

    assert len(exc_info.value.errors()) == 1
    assert exc_info.value.errors()[0]["type"] == "frozen_instance"


def test_model_copy_update_skips_validation() -> None:
    """Demonstracja pułapki: model_copy(update=...) nie waliduje wartości."""
    departure = parse_first_departure(CAMEL_RESPONSE)

    broken_copy = departure.model_copy(update={"delay_minutes": "abc"})

    assert broken_copy.delay_minutes == "abc"  # type: ignore[comparison-overlap]


def test_departures_response_ignores_unknown_fields_from_provider() -> None:
    with_extra = CAMEL_RESPONSE.replace(
        '"delayMinutes": 10', '"delayMinutes": 10, "aircraftType": "A320"'
    )

    response = DeparturesResponse.model_validate_json(with_extra)

    assert "aircraftType" not in response.departures[0].model_dump()
