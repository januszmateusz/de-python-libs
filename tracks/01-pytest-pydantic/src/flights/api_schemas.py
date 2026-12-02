from pydantic import AwareDatetime, BaseModel, Field


class Airport(BaseModel):
    iata: str = Field(pattern=r"^[A-Z]{3}$")
    city: str


class Departure(BaseModel):
    flight_number: str
    destination: Airport
    scheduled_departure: AwareDatetime
    delay_minutes: int = Field(ge=-120)


class DeparturesResponse(BaseModel):
    """Odpowiedź endpointu /v1/departures."""

    airport: Airport
    departures: list[Departure]