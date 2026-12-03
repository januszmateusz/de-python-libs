from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class ApiModel(BaseModel):
    """Baza modeli API: pola w JSON w camelCase, w kodzie w snake_case."""

    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True)
    # jeśli Twoja wersja nie zna validate_by_name: populate_by_name=True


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
