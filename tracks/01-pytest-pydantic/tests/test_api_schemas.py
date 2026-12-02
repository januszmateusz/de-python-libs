
import pytest
from pydantic import ValidationError

from flights.api_schemas import DeparturesResponse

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


def test_departures_response_strict_json_accepts_iso_dates_but_not_numeric_text() -> None:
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
