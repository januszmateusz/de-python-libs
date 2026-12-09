from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class ApiModel(BaseModel):
    """Baza modeli API: camelCase w JSON, snake_case w kodzie, rekordy niemodyfikowalne."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        validate_by_name=True,
        frozen=True,
        extra="ignore",  # świadoma decyzja: dostawca może dodawać pola
    )


class Airport(ApiModel):
    iata: str = Field(pattern=r"^[A-Z]{3}$")
    city: str


class Departure(ApiModel):
    flight_number: str
    destination: Airport
    scheduled_departure: AwareDatetime
    delay_minutes: int = Field(ge=-120)
    gate: str | None = None


class DeparturesResponse(ApiModel):
    """Odpowiedź endpointu /v1/departures."""

    airport: Airport
    departures: list[Departure]
