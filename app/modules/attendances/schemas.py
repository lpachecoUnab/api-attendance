from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

# Código de sede tal como viene en el QR: sin espacios alrededor y con el mismo
# largo máximo que `units.code` (VARCHAR(10)), para que nunca falle en la BD.
UnitCode = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10)]


class AttendanceCreate(BaseModel):
    """Datos que envía la app: el código del QR escaneado y la posición GPS capturada."""

    # extra="forbid": rechaza campos desconocidos (p. ej. `user_id` o `clock_in`),
    # que el servidor toma del token y de su propio reloj, nunca del cliente.
    model_config = ConfigDict(extra="forbid")

    unit_code: UnitCode = Field(description="Código de la sede leído del QR", examples=["0001"])
    # Rangos geográficos válidos: Pydantic responde 422 si se salen.
    latitude: float = Field(ge=-90, le=90, description="Latitud en grados decimales", examples=[8.747981])
    longitude: float = Field(ge=-180, le=180, description="Longitud en grados decimales", examples=[-75.881428])
    # Obligatoria. El máximo (100 m por defecto) es configurable y lo valida el
    # caso de uso, por eso aquí solo se exige que no sea negativa.
    accuracy: float = Field(ge=0, description="Margen de error del GPS en metros", examples=[12.5])


class MyAttendancesFilter(BaseModel):
    """Filtros opcionales del listado de mis asistencias (vienen del query string).

    Las fechas son días en hora local de Colombia, igual que `clock_in`; ambos
    extremos son inclusivos.
    """

    # Sin extra="forbid": el query string trae también `limit` y `offset`
    # (de PageDep), y FastAPI se los pasaría a este model.
    date_from: date | None = Field(default=None, description="Desde este día, inclusive (AAAA-MM-DD)")
    date_to: date | None = Field(default=None, description="Hasta este día, inclusive (AAAA-MM-DD)")
    # None = todas; true = solo dentro del área; false = solo fuera del área.
    in_range: bool | None = Field(
        default=None, description="true: solo dentro del área; false: solo fuera; omitido: todas"
    )


class AttendanceRead(BaseModel):
    """Asistencia registrada, con los datos de la sede para mostrarlos en la app."""

    id: int
    user_id: int
    unit_id: int
    unit_code: str
    unit_name: str
    clock_in: datetime = Field(description="Hora local de la marca (America/Bogota)")
    # float y no Decimal: Pydantic serializa Decimal como texto en JSON.
    latitude: float
    longitude: float
    accuracy: float | None
    distance_m: float = Field(description="Distancia en metros entre la posición y el centro de la sede")
    # Resultado de la geocerca guardado en la BD: false si la marca quedó fuera
    # del radio de la sede (se registra igual).
    in_range: bool = Field(description="true si la posición quedó dentro del área permitida de la sede")
