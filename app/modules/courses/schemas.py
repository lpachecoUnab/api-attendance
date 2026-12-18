import datetime as dt

from pydantic import BaseModel, ConfigDict


class CourseAssignedRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    name: str
    # Reemplaza al antiguo `date`, que no existe en la tabla: el horario es
    # semanal y se identifica por el día de la semana.
    day: str | None
    day_name: str | None
    time_ini: dt.time
    time_end: dt.time
