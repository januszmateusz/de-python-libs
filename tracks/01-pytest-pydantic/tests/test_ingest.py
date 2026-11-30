import pytest
from factories import MakeFlightsCsv

from flights.ingest import FlightFileStructureError, read_flight_records

RECORDS_HEADER = (
    "flight_number,origin,destination,status,delay_minutes,scheduled_departure"
)


def test_read_flight_records_separates_valid_and_rejected_rows(
    make_flights_csv: MakeFlightsCsv,
) -> None:
    path = make_flights_csv(
        [
            "LO123,WAW,KRK,ACTIVE,10,2026-11-18T10:30:00Z",
            "LO456,waw,GDN,ACTIVE,abc,2026-11-18T11:00:00Z",  # dwa błędy w jednym wierszu
            "FR789,KRK,WAW,ACTIVE,45,2026-11-18T12:15:00Z",
        ],
        header=RECORDS_HEADER,
    )

    result = read_flight_records(path)

    assert [r.flight_number for r in result.records] == ["LO123", "FR789"]
    assert len(result.rejected) == 1
    assert result.rejected[0].line_number == 3
    assert set(result.rejected[0].reasons) == {
        "origin: string_pattern_mismatch",
        "delay_minutes: int_parsing",
    }


def test_read_flight_records_rejects_file_without_required_column(
    make_flights_csv: MakeFlightsCsv,
) -> None:
    path = make_flights_csv(
        ["LO123,WAW,KRK,ACTIVE,10"],
        header="flight_number,origin,destination,status,delay_minutes",  # brak scheduled_departure
    )

    with pytest.raises(
        FlightFileStructureError, match="scheduled_departure"
    ):
        read_flight_records(path)


def test_read_flight_records_ignores_unknown_extra_column(
    make_flights_csv: MakeFlightsCsv,
) -> None:
    path = make_flights_csv(
        ["LO123,WAW,KRK,ACTIVE,10,2026-11-18T10:30:00Z,A320"],
        header=RECORDS_HEADER + ",aircraft_type",
    )

    result = read_flight_records(path)

    assert len(result.records) == 1
    assert result.rejected == []
