import csv
import logging
from dataclasses import dataclass
from pathlib import Path

from pydantic import ValidationError

from flights.schemas import FlightRecord

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS = frozenset(
    name for name, field in FlightRecord.model_fields.items() if field.is_required()
)


class FlightFileStructureError(Exception):
    """Plik ma niepoprawną strukturę (np. brak wymaganych kolumn) — nie da się go przetworzyć."""


@dataclass(frozen=True)
class RejectedRow:
    line_number: int
    raw: dict[str, str]
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class ParseResult:
    records: list[FlightRecord]
    rejected: list[RejectedRow]


def read_flight_records(path: Path) -> ParseResult:
    """Wczytuje rekordy lotów z CSV; błędne wiersze trafiają do `rejected` z opisem powodów."""
    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
        if missing:
            raise FlightFileStructureError(
                f"{path.name}: missing required columns {sorted(missing)}"
            )

        records: list[FlightRecord] = []
        rejected: list[RejectedRow] = []
        for line_number, row in enumerate(reader, start=2):
            try:
                records.append(FlightRecord.model_validate(row))
            except ValidationError as exc:
                reasons = tuple(
                    f"{'.'.join(str(part) for part in error['loc'])}: {error['type']}"
                    for error in exc.errors()
                )
                logger.warning(
                    "Rejected line %d in %s: %s",
                    line_number,
                    path.name,
                    "; ".join(reasons),
                )
                rejected.append(RejectedRow(line_number, dict(row), reasons))

    return ParseResult(records=records, rejected=rejected)
