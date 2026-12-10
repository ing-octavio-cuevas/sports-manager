"""
Schemas Pydantic para validación de entrada/salida.
"""

from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


# ─── Anfitrion ───────────────────────────────────────────────

class AnfitrionCreate(BaseModel):
    nombre_completo: str
    estatus: Optional[bool] = True


class AnfitrionResponse(BaseModel):
    id: int
    nombre_completo: str
    estatus: bool

    model_config = {"from_attributes": True}


# ─── Torneo Ubicaciones ─────────────────────────────────────

class TorneoUbicacionCreate(BaseModel):
    nombre: Optional[str] = None
    ubicacion: Optional[str] = None
    direccion: Optional[str] = None
    foto: Optional[str] = Field(None, max_length=255)


class TorneoUbicacionUpdate(BaseModel):
    nombre: Optional[str] = None
    ubicacion: Optional[str] = None
    direccion: Optional[str] = None
    foto: Optional[str] = Field(None, max_length=255)


class TorneoUbicacionResponse(BaseModel):
    id: int
    torneo_id: int
    nombre: Optional[str]
    ubicacion: Optional[str]
    direccion: Optional[str]
    imagen: Optional[str] = None
    foto: Optional[str] = None

    model_config = {"from_attributes": True}


# ─── Torneo ──────────────────────────────────────────────────

class TorneoCreate(BaseModel):
    nombre: str
    reglamento: Optional[str] = None
    logo: Optional[str] = None
    publicado: Optional[bool] = True
    periodo: Optional[str] = None
    categoria: Optional[str] = None
    anfitrion_id: int
    numero_vueltas: Optional[int] = 2
    fecha_inicio_asistencias: Optional[datetime] = None
    horas_limite_asistencia: Optional[int] = None
    asistencia_minima_porcentaje: Optional[float] = None
    mostrar_asistencia_publica: Optional[bool] = False
    monto_arbitraje: Optional[float] = None

    @field_validator("monto_arbitraje")
    @classmethod
    def monto_arbitraje_no_negativo(cls, v):
        if v is not None and v < 0:
            raise ValueError("El monto de arbitraje no puede ser negativo")
        return v


class TorneoUpdate(BaseModel):
    nombre: Optional[str] = None
    reglamento: Optional[str] = None
    logo: Optional[str] = None
    publicado: Optional[bool] = None
    periodo: Optional[str] = None
    categoria: Optional[str] = None
    anfitrion_id: Optional[int] = None
    numero_vueltas: Optional[int] = None
    fecha_inicio_asistencias: Optional[datetime] = None
    horas_limite_asistencia: Optional[int] = None
    asistencia_minima_porcentaje: Optional[float] = None
    mostrar_asistencia_publica: Optional[bool] = None
    monto_arbitraje: Optional[float] = None

    @field_validator("monto_arbitraje")
    @classmethod
    def monto_arbitraje_no_negativo(cls, v):
        if v is not None and v < 0:
            raise ValueError("El monto de arbitraje no puede ser negativo")
        return v

    @field_validator("fecha_inicio_asistencias", mode="before")
    @classmethod
    def empty_str_to_none(cls, v):
        if v == "" or v == "null":
            return None
        return v


class TorneoResponse(BaseModel):
    id: int
    nombre: str
    reglamento: Optional[str]
    logo: Optional[str]
    fecha_creacion: Optional[datetime]
    publicado: bool
    periodo: Optional[str]
    categoria: Optional[str]
    anfitrion_id: int
    numero_vueltas: Optional[int]
    fecha_inicio_asistencias: Optional[datetime]
    horas_limite_asistencia: Optional[int]
    asistencia_minima_porcentaje: Optional[float]
    mostrar_asistencia_publica: bool
    monto_arbitraje: Optional[float] = None
    anfitrion: AnfitrionResponse
    ubicaciones: list[TorneoUbicacionResponse] = []

    model_config = {"from_attributes": True}


# ─── Equipo ──────────────────────────────────────────────────

class EquipoCreate(BaseModel):
    torneo_id: int
    nombre: str
    logo: Optional[str] = None
    estatus: Optional[bool] = True
    inscripcion_pagada: Optional[bool] = False
    monto_pagado: Optional[float] = None
    fecha_pago_inscripcion: Optional[datetime] = None
    metodo: Optional[Literal["Efectivo", "Transferencia", "Tarjeta", "Otro"]] = None
    observaciones: Optional[str] = None
    mostrar_publico: Optional[bool] = True
    permite_edicion_jugadores: Optional[bool] = True


class EquipoUpdate(BaseModel):
    nombre: Optional[str] = None
    logo: Optional[str] = None
    estatus: Optional[bool] = None
    inscripcion_pagada: Optional[bool] = None
    monto_pagado: Optional[float] = None
    fecha_pago_inscripcion: Optional[datetime] = None
    metodo: Optional[Literal["Efectivo", "Transferencia", "Tarjeta", "Otro"]] = None
    observaciones: Optional[str] = None
    mostrar_publico: Optional[bool] = None
    permite_edicion_jugadores: Optional[bool] = None


class EquipoResponse(BaseModel):
    id: int
    uuid: Optional[str] = None
    torneo_id: int
    nombre: str
    logo: Optional[str]
    fecha_creacion: Optional[datetime]
    estatus: bool
    inscripcion_pagada: bool
    monto_pagado: Optional[float]
    fecha_pago_inscripcion: Optional[datetime]
    metodo: Optional[str] = None
    observaciones: Optional[str] = None
    mostrar_publico: bool
    permite_edicion_jugadores: bool
    total_jugadores: Optional[int] = None
    tiene_capitan: Optional[bool] = None

    model_config = {"from_attributes": True}


# ─── Jugador ─────────────────────────────────────────────────

class JugadorCreate(BaseModel):
    equipo_id: int
    nombre: str
    numero: Optional[int] = None
    posicion: Optional[str] = None
    estatus: Optional[bool] = True
    es_capitan: Optional[bool] = False
    celular: Optional[str] = None
    email: Optional[str] = None
    foto: Optional[str] = None
    curp: Optional[str] = None


class JugadorUpdate(BaseModel):
    nombre: Optional[str] = None
    numero: Optional[int] = None
    posicion: Optional[str] = None
    estatus: Optional[bool] = None
    es_capitan: Optional[bool] = None
    celular: Optional[str] = None
    email: Optional[str] = None
    foto: Optional[str] = None
    curp: Optional[str] = None


class JugadorResponse(BaseModel):
    id: int
    equipo_id: int
    nombre: str
    numero: Optional[int]
    posicion: Optional[str]
    estatus: bool
    es_capitan: bool
    fecha_creacion: Optional[datetime]
    fecha_baja: Optional[datetime] = None
    foto: Optional[str]
    curp: Optional[str]
    codigo_qr: str
    usuario_id: Optional[int] = None
    celular: Optional[str] = None
    email: Optional[str] = None
    partidos_asistidos: Optional[int] = None
    total_partidos: Optional[int] = None
    porcentaje_asistencia: Optional[float] = None

    @field_validator("fecha_baja", mode="after")
    @classmethod
    def convert_fecha_baja_to_cdmx(cls, v):
        if v is None:
            return None
        from datetime import timezone, timedelta
        # Asumir UTC, convertir a CDMX
        utc_dt = v.replace(tzinfo=timezone.utc)
        cdmx = utc_dt.astimezone(timezone(timedelta(hours=-6)))
        return cdmx.replace(tzinfo=None)

    model_config = {"from_attributes": True}


# ─── Jornada ─────────────────────────────────────────────────

class JornadaCreate(BaseModel):
    torneo_id: int
    numero: int
    fecha: Optional[datetime] = None
    estatus: Optional[bool] = True


class JornadaUpdate(BaseModel):
    numero: Optional[int] = None
    fecha: Optional[datetime] = None
    estatus: Optional[bool] = None


class JornadaResponse(BaseModel):
    id: int
    torneo_id: int
    numero: int
    fecha: Optional[datetime]
    estatus: bool

    model_config = {"from_attributes": True}


# ─── Partido ─────────────────────────────────────────────────

class PartidoSetCreate(BaseModel):
    numero_set: int
    marcador_local: Optional[int] = 0
    marcador_visitante: Optional[int] = 0
    puntos_local: Optional[int] = 0
    puntos_visitante: Optional[int] = 0


class PartidoSetUpdate(BaseModel):
    marcador_local: Optional[int] = None
    marcador_visitante: Optional[int] = None
    puntos_local: Optional[int] = None
    puntos_visitante: Optional[int] = None


class PartidoSetResponse(BaseModel):
    id: int
    partido_id: int
    numero_set: int
    marcador_local: int
    marcador_visitante: int
    puntos_local: int
    puntos_visitante: int

    model_config = {"from_attributes": True}


class PartidoCreate(BaseModel):
    torneo_id: int
    jornada_id: int
    equipo_local_id: int
    equipo_visitante_id: int
    puntos_local: Optional[int] = 0
    puntos_visitante: Optional[int] = 0
    ubicacion_id: Optional[int] = None
    fecha_hora: Optional[datetime] = None
    estatus: Optional[str] = None
    tipo: Optional[str] = None
    observaciones: Optional[str] = None
    monto_arbitraje: Optional[float] = None  # Si no viene, se usa el monto del torneo

    @field_validator("monto_arbitraje")
    @classmethod
    def monto_arbitraje_no_negativo(cls, v):
        if v is not None and v < 0:
            raise ValueError("El monto de arbitraje no puede ser negativo")
        return v


class PartidoUpdate(BaseModel):
    jornada_id: Optional[int] = None
    equipo_local_id: Optional[int] = None
    equipo_visitante_id: Optional[int] = None
    puntos_local: Optional[int] = None
    puntos_visitante: Optional[int] = None
    ubicacion_id: Optional[int] = None
    fecha_hora: Optional[datetime] = None
    estatus: Optional[str] = None
    tipo: Optional[str] = None
    observaciones: Optional[str] = None


class PartidoResponse(BaseModel):
    id: int
    torneo_id: int
    jornada_id: int
    equipo_local_id: int
    equipo_visitante_id: int
    puntos_local: int
    puntos_visitante: int
    ubicacion_id: Optional[int]
    fecha_hora: Optional[datetime]
    estatus: Optional[str]
    tipo: Optional[str]
    observaciones: Optional[str]
    sets: list["PartidoSetResponse"] = []
    arbitrajes: list["PartidoArbitrajeResponse"] = []

    model_config = {"from_attributes": True}


# ─── Partido Arbitraje ───────────────────────────────────────

class PartidoArbitrajeCreate(BaseModel):
    partido_id: int
    equipo_id: int
    pagado: Optional[bool] = False
    monto: Optional[float] = None
    fecha_pago: Optional[datetime] = None
    observaciones: Optional[str] = None


class PartidoArbitrajeUpdate(BaseModel):
    pagado: Optional[bool] = None
    monto: Optional[float] = None
    fecha_pago: Optional[datetime] = None
    metodo: Optional[Literal["Efectivo", "Transferencia", "Tarjeta", "Otro"]] = None
    observaciones: Optional[str] = None


class PartidoArbitrajeResponse(BaseModel):
    id: int
    partido_id: int
    equipo_id: int
    pagado: bool
    monto: Optional[float]
    fecha_pago: Optional[datetime]
    metodo: Optional[str] = None
    observaciones: Optional[str]

    model_config = {"from_attributes": True}


# ─── Combinaciones de partidos pendientes ────────────────────

class CombinacionPartido(BaseModel):
    equipo_local_id: int
    equipo_local_nombre: str
    equipo_visitante_id: int
    equipo_visitante_nombre: str


# ─── Tabla de posiciones ─────────────────────────────────────

class AdeudoEquipo(BaseModel):
    partido_id: int
    rival: str
    monto: Optional[float]
    fecha_partido: Optional[datetime]


class PosicionEquipo(BaseModel):
    equipo_id: int
    equipo_nombre: str
    equipo_logo: Optional[str] = None
    pj: int = 0   # Partidos jugados
    pg: int = 0   # Partidos ganados
    pp: int = 0   # Partidos perdidos
    sg: int = 0   # Sets ganados
    sp: int = 0   # Sets perdidos
    pts: int = 0  # Puntos
    inscripcion_pagada: bool = False
    monto_pagado: Optional[float] = None
    adeudos: list[AdeudoEquipo] = []


# ─── Asistencia ──────────────────────────────────────────────

class AsistenciaCreate(BaseModel):
    partido_id: int
    jugador_ids: list[int]


class AsistenciaResponse(BaseModel):
    id: int
    partido_id: int
    jugador_id: int
    equipo_id: Optional[int] = None
    registrado_por: int
    metodo: str
    hora_registro: Optional[datetime]
    jugador_nombre: Optional[str] = None
    jugador_numero: Optional[int] = None
    jugador_foto: Optional[str] = None

    model_config = {"from_attributes": True}


class PartidoCapitanResponse(BaseModel):
    """Partidos disponibles para que el capitán registre asistencia."""
    id: int
    torneo_id: int
    torneo_nombre: Optional[str] = None
    torneo_periodo: Optional[str] = None
    torneo_categoria: Optional[str] = None
    jornada_id: int
    jornada_numero: Optional[int] = None
    jornada_fecha: Optional[datetime] = None
    mi_equipo_id: Optional[int] = None
    equipo_local_id: int
    equipo_visitante_id: int
    estatus: Optional[str]
    tipo: Optional[str]
    ubicacion_id: Optional[int]
    ubicacion_nombre: Optional[str] = None
    ubicacion_direccion: Optional[str] = None
    ubicacion_url: Optional[str] = None
    fecha_hora: Optional[datetime]
    horas_limite_asistencia: Optional[int] = None
    estado_registro: str = "pendiente"
    asistencia_registrada: bool = False

    model_config = {"from_attributes": True}


# ─── Usuario ─────────────────────────────────────────────────

class UsuarioCreate(BaseModel):
    celular: str
    email: Optional[str] = None
    password: str
    nombre: str
    roles: list[str]
    jugador_id: Optional[int] = None
    anfitrion_id: Optional[int] = None


class UsuarioUpdate(BaseModel):
    celular: Optional[str] = None
    email: Optional[str] = None
    nombre: Optional[str] = None
    roles: Optional[list[str]] = None
    estatus: Optional[bool] = None
    anfitrion_id: Optional[int] = None


class UsuarioResponse(BaseModel):
    id: int
    celular: str
    email: Optional[str]
    nombre: str
    roles: list[str]
    estatus: bool
    requiere_cambio_password: bool
    anfitrion_id: Optional[int]
    fecha_creacion: Optional[datetime]

    model_config = {"from_attributes": True}


class CambiarPassword(BaseModel):
    password_actual: str
    password_nueva: str


# ─── Auth ────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    celular: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    usuario: UsuarioResponse


# ─── Información completa del jugador (vista portal) ─────────

class PartidoArbitrajeInfo(BaseModel):
    id: int
    partido_id: int
    equipo_id: int
    pagado: bool
    monto: Optional[float]
    fecha_pago: Optional[datetime]
    observaciones: Optional[str]

    model_config = {"from_attributes": True}


class PartidoInfoJugador(BaseModel):
    id: int
    jornada_id: int
    jornada_numero: Optional[int] = None
    equipo_local_id: int
    equipo_visitante_id: int
    puntos_local: int
    puntos_visitante: int
    ubicacion_id: Optional[int]
    fecha_hora: Optional[datetime]
    estatus: Optional[str]
    tipo: Optional[str]
    arbitrajes: list[PartidoArbitrajeInfo] = []

    model_config = {"from_attributes": True}


class TorneoInfoJugador(BaseModel):
    torneo_id: int
    torneo_nombre: str
    torneo_logo: Optional[str] = None
    torneo_reglamento: Optional[str] = None
    torneo_publicado: bool = True
    torneo_periodo: Optional[str] = None
    torneo_categoria: Optional[str] = None
    equipo_id: int
    equipo_nombre: str
    jugador_id: int
    es_capitan: bool
    permite_edicion_jugadores: bool = True


class JugadorInfoCompleta(BaseModel):
    usuario_id: int
    nombre: str
    celular: str
    email: Optional[str] = None
    torneos: list[TorneoInfoJugador] = []


# ─── Estado de asistencia de un partido ──────────────────────

class EstadoAsistenciaPartido(BaseModel):
    partido_id: int
    equipo_local_id: int
    equipo_visitante_id: int
    asistencia_local_completada: bool
    asistencia_visitante_completada: bool
    registrado_por_local: Optional[int] = None
    registrado_por_visitante: Optional[int] = None


# ─── Resumen de asistencia por equipo ────────────────────────

class AsistenciaResumenJugador(BaseModel):
    jugador_id: int
    jugador_nombre: str
    jugador_numero: Optional[int]
    es_capitan: bool
    partidos_asistidos: int
    total_partidos: int
    porcentaje_asistencia: float


class AsistenciaResumenEquipo(BaseModel):
    equipo_id: int
    equipo_nombre: str
    torneo_id: int
    total_partidos: int
    jugadores: list[AsistenciaResumenJugador] = []


# ─── Resumen completo de torneo ──────────────────────────────

class TorneoResumenInfo(BaseModel):
    id: int
    nombre: str
    periodo: Optional[str]
    categoria: Optional[str]
    logo: Optional[str]


class JugadorAsistenciaInfo(BaseModel):
    jugador_id: int
    nombre: str
    numero: Optional[int]
    foto: Optional[str]
    hora_registro: Optional[datetime] = None
    manual: bool = False
    es_capitan: bool = False


class AsistenciaResumenPartido(BaseModel):
    partido_id: int
    jornada_numero: Optional[int] = None
    fecha: Optional[datetime]
    rival: str
    tipo: Optional[str] = None
    jugadores_presentes: list[JugadorAsistenciaInfo] = []
    total_jugadores: int


class JugadorResumenPublico(BaseModel):
    id: int
    nombre: str
    numero: Optional[int]
    posicion: Optional[str]
    es_capitan: bool = False
    foto: Optional[str]
    estatus: bool = True
    fecha_baja: Optional[datetime] = None
    asistencia_partidos: Optional[int] = None
    asistencia_total_partidos: Optional[int] = None
    asistencia_porcentaje: Optional[float] = None
    asistencia_cumple: Optional[bool] = None


class EquipoResumenCompleto(BaseModel):
    id: int
    uuid: Optional[str] = None
    nombre: str
    logo: Optional[str]
    mostrar_publico: bool = True
    jugadores: list[JugadorResumenPublico] = []
    ultimas_asistencias: list[AsistenciaResumenPartido] = []
    estadisticas: Optional["EstadisticasEquipo"] = None


class TorneoResumenCompleto(BaseModel):
    torneo: TorneoResumenInfo
    tabla_posiciones: list[PosicionEquipo] = []
    equipos: list[EquipoResumenCompleto] = []
    rol: Optional["RolJornada"] = None


# ─── Asistencia manual por anfitrión ────────────────────────

class AsistenciaManualCreate(BaseModel):
    partido_id: int
    equipo_id: int
    jugador_ids: list[int]


# ─── Partidos paginados del jugador ──────────────────────────

class PartidosPaginados(BaseModel):
    partidos: list[PartidoInfoJugador] = []
    total: int
    page: int
    pages: int


# ─── Partidos capitán paginados ──────────────────────────────

class PartidosCapitanPaginados(BaseModel):
    partidos: list[PartidoCapitanResponse] = []
    total: int
    page: int
    pages: int


# ─── Estadísticas de equipo para resumen ─────────────────────

class EstadisticasEquipo(BaseModel):
    total_jugadores: int = 0
    partidos_jugados: int = 0
    partidos_ganados: int = 0
    partidos_perdidos: int = 0
    puntos_totales: int = 0
    porcentaje_victorias: float = 0.0
    promedio_puntos_partido: float = 0.0
    ultimos_resultados: list[str] = []
    puntos_acumulados: list[int] = []
    racha_actual: int = 0
    distribucion_posiciones: dict = {}


EquipoResumenCompleto.model_rebuild()


# ─── Creación masiva de partidos ─────────────────────────────

class PartidoBulkItem(BaseModel):
    equipo_local_id: int
    equipo_visitante_id: int
    fecha_hora: Optional[datetime] = None
    ubicacion_id: Optional[int] = None
    tipo: Optional[str] = None
    observaciones: Optional[str] = None


class PartidoBulkCreate(BaseModel):
    jornada_id: int
    partidos: list[PartidoBulkItem]
    monto_arbitraje: Optional[float] = None  # Monto de arbitraje del rol; si no viene, se usa el del torneo

    @field_validator("monto_arbitraje")
    @classmethod
    def monto_arbitraje_no_negativo(cls, v):
        if v is not None and v < 0:
            raise ValueError("El monto de arbitraje no puede ser negativo")
        return v


class PartidoBulkResponse(BaseModel):
    creados: int
    partidos: list[PartidoResponse] = []


# ─── Actualización masiva de resultados ──────────────────────

class ResultadoBulkItem(BaseModel):
    equipo_local: str
    equipo_visitante: str
    puntos_local: int
    puntos_visitante: int


class ResultadosBulkRequest(BaseModel):
    jornada_id: int
    resultados: list[ResultadoBulkItem]


class ResultadoBulkError(BaseModel):
    equipo_local: str
    equipo_visitante: str
    error: str


class ResultadosBulkResponse(BaseModel):
    actualizados: int
    errores: list[ResultadoBulkError] = []


# ─── Resultados públicos de un equipo ────────────────────────

class ResultadoPartidoPublico(BaseModel):
    partido_id: int
    jornada_numero: Optional[int] = None
    fecha: Optional[datetime] = None
    tipo: Optional[str] = None
    equipo_local: str
    equipo_local_logo: Optional[str] = None
    equipo_visitante: str
    equipo_visitante_logo: Optional[str] = None
    puntos_local: Optional[int] = None
    puntos_visitante: Optional[int] = None
    resultado: Optional[str] = None  # "G", "P", "E"


class ResultadosEquipoPublicoResponse(BaseModel):
    equipo_id: int
    equipo_nombre: str
    equipo_logo: Optional[str] = None
    torneo_nombre: Optional[str] = None
    resultados: list[ResultadoPartidoPublico] = []


# ─── Rol (jornada activa) para resumen público ───────────────

class PartidoRolItem(BaseModel):
    equipo_local_nombre: str
    equipo_local_logo: Optional[str] = None
    equipo_visitante_nombre: str
    equipo_visitante_logo: Optional[str] = None
    fecha_hora: Optional[datetime]
    ubicacion_nombre: Optional[str] = None
    ubicacion_direccion: Optional[str] = None
    ubicacion_url: Optional[str] = None
    ubicacion_imagen: Optional[str] = None


class RolJornada(BaseModel):
    jornada_numero: Optional[int] = None
    jornada_fecha: Optional[datetime] = None
    partidos: list[PartidoRolItem] = []


# ─── Auditoría ───────────────────────────────────────────────

class EventoAuditoriaResponse(BaseModel):
    id: int
    tipo_evento: str
    usuario_id: Optional[int] = None
    usuario_nombre: Optional[str] = None
    partido_id: Optional[int] = None
    equipo_id: Optional[int] = None
    jugador_id: Optional[int] = None
    descripcion: Optional[str] = None
    detalle: Optional[dict] = None
    ip: Optional[str] = None
    fecha: Optional[datetime] = None

    model_config = {"from_attributes": True}


class EventosAuditoriaPaginados(BaseModel):
    eventos: list[EventoAuditoriaResponse] = []
    total: int
    page: int
    pages: int


# ─── Dashboard del torneo (anfitrión) ────────────────────────

class DashboardTorneoInfo(BaseModel):
    id: int
    nombre: str
    periodo: Optional[str] = None
    categoria: Optional[str] = None
    logo: Optional[str] = None


class DashboardKpis(BaseModel):
    equipos: int = 0
    jugadores_total: int = 0
    jugadores_activos: int = 0
    jugadores_baja: int = 0
    partidos_jugados: int = 0
    partidos_programados: int = 0
    jornadas_completadas: int = 0
    jornadas_total: int = 0
    avance_porcentaje: int = 0


class DashboardProximoPartido(BaseModel):
    fecha_hora: Optional[datetime] = None
    local_nombre: str
    local_logo: Optional[str] = None
    visitante_nombre: str
    visitante_logo: Optional[str] = None
    cancha: Optional[str] = None


class DashboardPosicion(BaseModel):
    equipo_id: int
    equipo_nombre: str
    equipo_logo: Optional[str] = None
    pj: int = 0
    pg: int = 0
    pp: int = 0
    pf: int = 0   # Puntos a favor
    pc: int = 0   # Puntos en contra
    pts: int = 0


class DashboardActividad(BaseModel):
    tipo: str  # resultado | inscripcion | pago | jugador | jornada
    descripcion: str
    fecha: Optional[datetime] = None


class DashboardEstadisticasGenerales(BaseModel):
    sets_jugados: int = 0
    puntos_totales: int = 0
    promedio_por_set: float = 0.0
    partidos_por_jugar: int = 0
    tendencia_puntos: list[int] = []


class DashboardFinanzas(BaseModel):
    ingresos_totales: float = 0.0
    pendientes: float = 0.0
    porcentaje_pagado: int = 0


class DashboardAsistenciaPartido(BaseModel):
    partido_id: int
    rival: Optional[str] = None
    fecha_hora: Optional[datetime] = None
    estado: str  # presente | ausente | justificado | na


class DashboardAsistenciaJornada(BaseModel):
    jornada: int
    estado: str  # presente | ausente | parcial | na  (resumen de la jornada)
    asistencias: int = 0          # partidos de la jornada a los que asistió
    total_partidos: int = 0       # partidos que el equipo jugó en la jornada
    partidos: list[DashboardAsistenciaPartido] = []


class DashboardAsistenciaJugador(BaseModel):
    id: int
    nombre: str
    numero: Optional[int] = None
    posicion: Optional[str] = None
    foto: Optional[str] = None
    asistencias: int = 0
    total: int = 0
    porcentaje: float = 0.0
    por_jornada: list[DashboardAsistenciaJornada] = []


class DashboardAsistenciaEquipoResumen(BaseModel):
    """Resumen ligero por equipo para el dashboard (sin jugadores)."""
    equipo_id: int
    equipo_nombre: str
    equipo_logo: Optional[str] = None
    promedio_asistencia: float = 0.0


class DashboardAsistenciaEquipo(BaseModel):
    equipo_id: int
    equipo_nombre: str
    equipo_logo: Optional[str] = None
    jornadas: list[int] = []
    promedio_asistencia: float = 0.0
    asistencias_totales: int = 0
    asistencias_posibles: int = 0
    jugadores: list[DashboardAsistenciaJugador] = []


class DashboardTorneoResponse(BaseModel):
    torneo: DashboardTorneoInfo
    kpis: DashboardKpis
    proximos_partidos: list[DashboardProximoPartido] = []
    tabla_posiciones: list[DashboardPosicion] = []
    actividad_reciente: list[DashboardActividad] = []
    estadisticas_generales: DashboardEstadisticasGenerales
    finanzas: DashboardFinanzas
    asistencias_por_equipo: list[DashboardAsistenciaEquipoResumen] = []


# ─── Rol activo (jugador / anfitrión) ────────────────────────────

class RolActivoCancha(BaseModel):
    id: int
    nombre: Optional[str] = None
    direccion: Optional[str] = None
    url: Optional[str] = None
    imagen: Optional[str] = None


class RolActivoEquipo(BaseModel):
    id: int
    nombre: str
    logo: Optional[str] = None


class RolActivoPartido(BaseModel):
    partido_id: int
    fecha_hora: Optional[datetime] = None
    tipo: Optional[str] = None
    estatus: Optional[str] = None
    puntos_local: int = 0
    puntos_visitante: int = 0
    cancha: Optional[RolActivoCancha] = None
    local: RolActivoEquipo
    visitante: RolActivoEquipo


class RolActivoJornada(BaseModel):
    jornada_id: int
    numero: int
    fecha: Optional[date] = None
    partidos: list[RolActivoPartido] = []


class RolActivoResponse(BaseModel):
    torneo_id: int
    jornadas: list[RolActivoJornada] = []

class PagoPartido(BaseModel):
    partido_id: int
    jornada: Optional[int] = None
    rival: str
    fecha_hora: Optional[datetime] = None
class PagoPagado(BaseModel):
    id: int
    concepto: str
    monto: float
    fecha_pago: Optional[datetime] = None
    metodo: Optional[str] = None
    partido: Optional[PagoPartido] = None
    observaciones: Optional[str] = None
class PagoPendiente(BaseModel):
    id: int
    concepto: str
    monto: float
    partido: Optional[PagoPartido] = None
    observaciones: Optional[str] = None
class PagosResumen(BaseModel):
    total_pagado: float = 0
    total_pendiente: float = 0
class PagosResponse(BaseModel):
    torneo_id: int
    equipo_id: Optional[int] = None
    moneda: str = "MXN"
    monto_arbitraje: Optional[float] = None
    resumen: PagosResumen
    pagados: list[PagoPagado] = []
    pendientes: list[PagoPendiente] = []


# ─── Avisos e Información del torneo ─────────────────────────────
def _validar_imagen_url(v, carpeta: str):
    """Acepta null, una URL https:// o una key con la carpeta indicada."""
    if v is None:
        return v
    if v.startswith("https://") and len(v) > len("https://"):
        return v
    if v.startswith(f"{carpeta}/") and len(v) > len(carpeta) + 1:
        return v
    raise ValueError(f"imagen_url debe ser una URL https:// o una key que empiece con {carpeta}/")


class AvisoCreate(BaseModel):
    titulo: Optional[str] = Field(None, max_length=120)
    descripcion: str = Field(min_length=1, max_length=2000)
    imagen_url: Optional[str] = Field(None, max_length=500)
    orden: Optional[int] = None

    @field_validator("imagen_url")
    @classmethod
    def _imagen(cls, v):
        return _validar_imagen_url(v, "avisos")


class AvisoUpdate(BaseModel):
    titulo: Optional[str] = Field(None, max_length=120)
    descripcion: Optional[str] = Field(None, min_length=1, max_length=2000)
    imagen_url: Optional[str] = Field(None, max_length=500)
    orden: Optional[int] = None

    @field_validator("imagen_url")
    @classmethod
    def _imagen(cls, v):
        return _validar_imagen_url(v, "avisos")

    @field_validator("descripcion", "orden", mode="before")
    @classmethod
    def _no_nulo(cls, v):
        if v is None:
            raise ValueError("No puede ser null")
        return v


class AvisoResponse(BaseModel):
    id: int
    titulo: Optional[str] = None
    descripcion: str
    imagen_url: Optional[str] = None
    orden: int
    model_config = {"from_attributes": True}


class ListaAvisosResponse(BaseModel):
    torneo_id: int
    avisos: list[AvisoResponse]


class InformacionCreate(BaseModel):
    titulo: Optional[str] = Field(None, max_length=120)
    descripcion: str = Field(min_length=1, max_length=5000)
    imagen_url: Optional[str] = Field(None, max_length=500)
    orden: Optional[int] = None

    @field_validator("imagen_url")
    @classmethod
    def _imagen(cls, v):
        return _validar_imagen_url(v, "notas")


class InformacionUpdate(BaseModel):
    titulo: Optional[str] = Field(None, max_length=120)
    descripcion: Optional[str] = Field(None, min_length=1, max_length=5000)
    imagen_url: Optional[str] = Field(None, max_length=500)
    orden: Optional[int] = None

    @field_validator("imagen_url")
    @classmethod
    def _imagen(cls, v):
        return _validar_imagen_url(v, "notas")

    @field_validator("descripcion", "orden", mode="before")
    @classmethod
    def _no_nulo(cls, v):
        if v is None:
            raise ValueError("No puede ser null")
        return v


class InformacionResponse(BaseModel):
    id: int
    titulo: Optional[str] = None
    descripcion: str
    imagen_url: Optional[str] = None
    orden: int
    model_config = {"from_attributes": True}


class ListaInformacionResponse(BaseModel):
    torneo_id: int
    informacion: list[InformacionResponse]
