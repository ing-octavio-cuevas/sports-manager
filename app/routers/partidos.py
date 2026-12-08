from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database import get_db
from app.models import Partido, PartidoArbitraje, Torneo
from app.schemas import PartidoCreate, PartidoUpdate, PartidoResponse, PartidoBulkCreate, PartidoBulkResponse, ResultadosBulkRequest, ResultadosBulkResponse, ResultadoBulkError
from app.auth import require_role
from app.config import ROL_ANFITRION, ROL_JUGADOR
from app.audit import registrar_evento, TipoEvento

router = APIRouter(prefix="/partidos", tags=["Partidos"])


@router.post("", response_model=PartidoResponse, status_code=201)
def create_partido(partido: PartidoCreate, db: Session = Depends(get_db), usuario=Depends(require_role(ROL_ANFITRION))):
    """Crear un nuevo partido con sus registros de arbitraje para cada equipo."""
    if partido.equipo_local_id == partido.equipo_visitante_id:
        raise HTTPException(status_code=400, detail="Un equipo no puede jugar contra sí mismo")
    # Filtro anfitrión
    if ROL_ANFITRION in usuario.roles and ROL_JUGADOR not in usuario.roles and usuario.anfitrion_id:
        torneo = db.query(Torneo).filter(Torneo.id == partido.torneo_id).first()
        if not torneo or torneo.anfitrion_id != usuario.anfitrion_id:
            raise HTTPException(status_code=403, detail="No tienes acceso a este recurso")
    torneo_partido = db.query(Torneo).filter(Torneo.id == partido.torneo_id).first()
    monto = partido.monto_arbitraje if partido.monto_arbitraje is not None else (torneo_partido.monto_arbitraje if torneo_partido else None)
    db_partido = Partido(**partido.model_dump(exclude={"monto_arbitraje"}))
    db.add(db_partido)
    db.flush()  # Obtener el id del partido sin hacer commit

    # Crear arbitraje para equipo local y visitante
    for equipo_id in [partido.equipo_local_id, partido.equipo_visitante_id]:
        arbitraje = PartidoArbitraje(partido_id=db_partido.id, equipo_id=equipo_id, monto=monto)
        db.add(arbitraje)

    db.commit()
    db.refresh(db_partido)
    return db_partido


@router.post("/bulk", status_code=201)
def create_partidos_bulk(data: PartidoBulkCreate, db: Session = Depends(get_db), usuario=Depends(require_role(ROL_ANFITRION))):
    """Crear múltiples partidos en una jornada."""
    from app.schemas import PartidoBulkResponse
    from app.models import Jornada, Equipo as EquipoModel
    from sqlalchemy.orm import joinedload

    # Verificar jornada
    jornada = db.query(Jornada).filter(Jornada.id == data.jornada_id).first()
    if not jornada:
        raise HTTPException(status_code=404, detail="Jornada no encontrada")

    # Verificar acceso al torneo
    torneo = db.query(Torneo).filter(Torneo.id == jornada.torneo_id).first()
    if ROL_ANFITRION in usuario.roles and ROL_JUGADOR not in usuario.roles and usuario.anfitrion_id:
        if not torneo or torneo.anfitrion_id != usuario.anfitrion_id:
            raise HTTPException(status_code=403, detail="No tienes acceso a este recurso")

    # Monto del rol: el elegido por el anfitrión o, si no viene, el del torneo
    monto = data.monto_arbitraje if data.monto_arbitraje is not None else (torneo.monto_arbitraje if torneo else None)

    partidos_creados = []
    for item in data.partidos:
        if item.equipo_local_id == item.equipo_visitante_id:
            raise HTTPException(status_code=400, detail="Un equipo no puede jugar contra sí mismo")

        # Validar que los equipos pertenezcan al torneo
        equipo_local = db.query(EquipoModel).filter(EquipoModel.id == item.equipo_local_id).first()
        if not equipo_local or equipo_local.torneo_id != jornada.torneo_id:
            raise HTTPException(status_code=400, detail=f"El equipo con id {item.equipo_local_id} no pertenece al torneo")

        equipo_visitante = db.query(EquipoModel).filter(EquipoModel.id == item.equipo_visitante_id).first()
        if not equipo_visitante or equipo_visitante.torneo_id != jornada.torneo_id:
            raise HTTPException(status_code=400, detail=f"El equipo con id {item.equipo_visitante_id} no pertenece al torneo")

        db_partido = Partido(
            torneo_id=jornada.torneo_id,
            jornada_id=data.jornada_id,
            equipo_local_id=item.equipo_local_id,
            equipo_visitante_id=item.equipo_visitante_id,
            fecha_hora=item.fecha_hora,
            ubicacion_id=item.ubicacion_id,
            tipo=item.tipo,
            observaciones=item.observaciones,
            estatus="Por jugar",
        )
        db.add(db_partido)
        db.flush()

        # Crear arbitrajes
        for equipo_id in [item.equipo_local_id, item.equipo_visitante_id]:
            arbitraje = PartidoArbitraje(partido_id=db_partido.id, equipo_id=equipo_id, monto=monto)
            db.add(arbitraje)

        partidos_creados.append(db_partido)

    db.commit()
    for p in partidos_creados:
        db.refresh(p)

    return PartidoBulkResponse(
        creados=len(partidos_creados),
        partidos=partidos_creados,
    )


@router.put("/resultados-bulk")
def update_resultados_bulk(data: ResultadosBulkRequest, db: Session = Depends(get_db), usuario=Depends(require_role(ROL_ANFITRION))):
    """Actualizar resultados de múltiples partidos en una jornada por nombre de equipo."""
    from app.models import Jornada, Equipo as EquipoModel

    # Verificar jornada
    jornada = db.query(Jornada).filter(Jornada.id == data.jornada_id).first()
    if not jornada:
        raise HTTPException(status_code=404, detail="Jornada no encontrada")

    # Verificar acceso al torneo
    torneo = db.query(Torneo).filter(Torneo.id == jornada.torneo_id).first()
    if ROL_ANFITRION in usuario.roles and ROL_JUGADOR not in usuario.roles and usuario.anfitrion_id:
        if not torneo or torneo.anfitrion_id != usuario.anfitrion_id:
            raise HTTPException(status_code=403, detail="No tienes acceso a este recurso")

    # Obtener todos los partidos de la jornada
    partidos_jornada = db.query(Partido).filter(Partido.jornada_id == data.jornada_id).all()

    # Obtener equipos del torneo para resolver nombres
    equipos_torneo = db.query(EquipoModel).filter(EquipoModel.torneo_id == jornada.torneo_id).all()
    # Mapa nombre (lower) -> equipo
    equipos_por_nombre = {e.nombre.lower().strip(): e for e in equipos_torneo}

    actualizados = 0
    errores = []

    for resultado in data.resultados:
        nombre_local = resultado.equipo_local.lower().strip()
        nombre_visitante = resultado.equipo_visitante.lower().strip()

        equipo_local = equipos_por_nombre.get(nombre_local)
        equipo_visitante = equipos_por_nombre.get(nombre_visitante)

        if not equipo_local or not equipo_visitante:
            errores.append(ResultadoBulkError(
                equipo_local=resultado.equipo_local,
                equipo_visitante=resultado.equipo_visitante,
                error=f"Partido no encontrado en jornada {jornada.numero if hasattr(jornada, 'numero') else data.jornada_id}",
            ))
            continue

        # Buscar el partido en la jornada con esos equipos
        partido = next(
            (p for p in partidos_jornada
             if p.equipo_local_id == equipo_local.id and p.equipo_visitante_id == equipo_visitante.id),
            None,
        )

        if not partido:
            errores.append(ResultadoBulkError(
                equipo_local=resultado.equipo_local,
                equipo_visitante=resultado.equipo_visitante,
                error=f"Partido no encontrado en jornada {jornada.numero if hasattr(jornada, 'numero') else data.jornada_id}",
            ))
            continue

        # Capturar score anterior para auditoría
        puntos_local_anterior = partido.puntos_local
        puntos_visitante_anterior = partido.puntos_visitante

        partido.puntos_local = resultado.puntos_local
        partido.puntos_visitante = resultado.puntos_visitante
        partido.estatus = "Jugado"
        actualizados += 1

        # Auditoría: registrar cambio de marcador
        registrar_evento(
            db,
            TipoEvento.SCORE_MODIFICACION,
            usuario_id=usuario.id,
            partido_id=partido.id,
            descripcion=f"Modificación de marcador del partido {partido.id} (carga masiva)",
            detalle={
                "anterior": {"puntos_local": puntos_local_anterior, "puntos_visitante": puntos_visitante_anterior},
                "nuevo": {"puntos_local": resultado.puntos_local, "puntos_visitante": resultado.puntos_visitante},
                "origen": "resultados_bulk",
                "jornada_id": data.jornada_id,
            },
        )

    db.commit()

    return ResultadosBulkResponse(
        actualizados=actualizados,
        errores=errores,
    )


@router.get("", response_model=list[PartidoResponse])
def list_partidos(
    torneo_id: int = None,
    jornada_id: int = None,
    db: Session = Depends(get_db),
    usuario=Depends(require_role(ROL_ANFITRION)),
):
    """Listar partidos. Filtrar por torneo_id y/o jornada_id."""
    from sqlalchemy.orm import joinedload
    query = db.query(Partido).options(joinedload(Partido.arbitrajes), joinedload(Partido.sets))
    # Filtro anfitrión
    if ROL_ANFITRION in usuario.roles and ROL_JUGADOR not in usuario.roles and usuario.anfitrion_id:
        torneos_ids = [t.id for t in db.query(Torneo).filter(Torneo.anfitrion_id == usuario.anfitrion_id).all()]
        query = query.filter(Partido.torneo_id.in_(torneos_ids))
    if torneo_id:
        query = query.filter(Partido.torneo_id == torneo_id)
    if jornada_id:
        query = query.filter(Partido.jornada_id == jornada_id)
    return query.order_by(Partido.ubicacion_id, Partido.fecha_hora).all()


@router.get("/equipo/{equipo_id}", response_model=list[PartidoResponse])
def list_partidos_equipo(equipo_id: int, torneo_id: int, db: Session = Depends(get_db), usuario=Depends(require_role(ROL_ANFITRION, ROL_JUGADOR))):
    """Listar todos los partidos de un equipo en un torneo."""
    from sqlalchemy.orm import joinedload
    from sqlalchemy import or_

    return db.query(Partido).options(
        joinedload(Partido.arbitrajes),
        joinedload(Partido.sets),
        joinedload(Partido.jornada),
    ).filter(
        Partido.torneo_id == torneo_id,
        or_(
            Partido.equipo_local_id == equipo_id,
            Partido.equipo_visitante_id == equipo_id,
        ),
    ).order_by(Partido.fecha_hora).all()


@router.get("/{partido_id}", response_model=PartidoResponse)
def get_partido(partido_id: int, db: Session = Depends(get_db), usuario=Depends(require_role(ROL_ANFITRION))):
    """Obtener un partido por ID."""
    partido = db.query(Partido).filter(Partido.id == partido_id).first()
    if not partido:
        raise HTTPException(status_code=404, detail="Partido no encontrado")
    # Filtro anfitrión
    if ROL_ANFITRION in usuario.roles and ROL_JUGADOR not in usuario.roles and usuario.anfitrion_id:
        torneo = db.query(Torneo).filter(Torneo.id == partido.torneo_id).first()
        if not torneo or torneo.anfitrion_id != usuario.anfitrion_id:
            raise HTTPException(status_code=403, detail="No tienes acceso a este recurso")
    return partido


@router.put("/{partido_id}", response_model=PartidoResponse)
def update_partido(partido_id: int, partido_data: PartidoUpdate, db: Session = Depends(get_db), usuario=Depends(require_role(ROL_ANFITRION))):
    """Actualizar un partido. Solo se actualizan los campos enviados."""
    partido = db.query(Partido).filter(Partido.id == partido_id).first()
    if not partido:
        raise HTTPException(status_code=404, detail="Partido no encontrado")
    # Filtro anfitrión
    if ROL_ANFITRION in usuario.roles and ROL_JUGADOR not in usuario.roles and usuario.anfitrion_id:
        torneo = db.query(Torneo).filter(Torneo.id == partido.torneo_id).first()
        if not torneo or torneo.anfitrion_id != usuario.anfitrion_id:
            raise HTTPException(status_code=403, detail="No tienes acceso a este recurso")
    data = partido_data.model_dump(exclude_unset=True)
    # Validar que no juegue contra sí mismo si se cambian equipos
    local = data.get("equipo_local_id", partido.equipo_local_id)
    visitante = data.get("equipo_visitante_id", partido.equipo_visitante_id)
    if local == visitante:
        raise HTTPException(status_code=400, detail="Un equipo no puede jugar contra sí mismo")

    # Capturar score anterior para auditoría
    puntos_local_anterior = partido.puntos_local
    puntos_visitante_anterior = partido.puntos_visitante

    for field, value in data.items():
        setattr(partido, field, value)

    # Auditoría: registrar si cambió el marcador
    cambio_score = (
        ("puntos_local" in data and data["puntos_local"] != puntos_local_anterior)
        or ("puntos_visitante" in data and data["puntos_visitante"] != puntos_visitante_anterior)
    )
    if cambio_score:
        registrar_evento(
            db,
            TipoEvento.SCORE_MODIFICACION,
            usuario_id=usuario.id,
            partido_id=partido.id,
            descripcion=f"Modificación de marcador del partido {partido.id}",
            detalle={
                "anterior": {"puntos_local": puntos_local_anterior, "puntos_visitante": puntos_visitante_anterior},
                "nuevo": {"puntos_local": partido.puntos_local, "puntos_visitante": partido.puntos_visitante},
                "origen": "update_partido",
            },
        )

    db.commit()
    db.refresh(partido)
    return partido


@router.delete("/{partido_id}", status_code=204)
def delete_partido(partido_id: int, db: Session = Depends(get_db), usuario=Depends(require_role(ROL_ANFITRION))):
    """Eliminar un partido. No permite si tiene asistencias registradas."""
    from app.models import Asistencia, EventoAuditoria

    partido = db.query(Partido).filter(Partido.id == partido_id).first()
    if not partido:
        raise HTTPException(status_code=404, detail="Partido no encontrado")
    # Filtro anfitrión
    if ROL_ANFITRION in usuario.roles and ROL_JUGADOR not in usuario.roles and usuario.anfitrion_id:
        torneo = db.query(Torneo).filter(Torneo.id == partido.torneo_id).first()
        if not torneo or torneo.anfitrion_id != usuario.anfitrion_id:
            raise HTTPException(status_code=403, detail="No tienes acceso a este recurso")
    # No permitir si tiene asistencias
    tiene_asistencias = db.query(Asistencia).filter(Asistencia.partido_id == partido_id).first()
    if tiene_asistencias:
        raise HTTPException(status_code=400, detail="No se puede eliminar, el partido tiene asistencias registradas")
    # Conservar el historial de auditoria: desvincular los eventos del partido
    db.query(EventoAuditoria).filter(EventoAuditoria.partido_id == partido_id).update({EventoAuditoria.partido_id: None}, synchronize_session=False)
    try:
        db.delete(partido)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="No se puede eliminar el partido porque tiene registros relacionados")


# ─── Combinaciones pendientes ────────────────────────────────

from itertools import combinations
from app.models import Equipo, Torneo
from app.schemas import CombinacionPartido


@router.get("/torneo/{torneo_id}/combinaciones-pendientes", response_model=list[CombinacionPartido])
def get_combinaciones_pendientes(torneo_id: int, vueltas: int = 2, db: Session = Depends(get_db), usuario=Depends(require_role(ROL_ANFITRION))):
    """
    Obtener todas las combinaciones de partidos pendientes para un torneo.

    - vueltas: número de veces que cada par de equipos debe enfrentarse (default 2).
    - A 1 vuelta: A vs B cuenta como 1 enfrentamiento (sin importar quién fue local).
    - A 2 vueltas: A vs B debe jugarse 2 veces (ida y vuelta).
    - Descuenta los partidos ya existentes.
    """
    # Verificar torneo
    torneo = db.query(Torneo).filter(Torneo.id == torneo_id).first()
    if not torneo:
        raise HTTPException(status_code=404, detail="Torneo no encontrado")
    # Filtro anfitrión
    if ROL_ANFITRION in usuario.roles and ROL_JUGADOR not in usuario.roles and usuario.anfitrion_id:
        if torneo.anfitrion_id != usuario.anfitrion_id:
            raise HTTPException(status_code=403, detail="No tienes acceso a este recurso")

    # Obtener equipos activos del torneo
    equipos = db.query(Equipo).filter(
        Equipo.torneo_id == torneo_id,
        Equipo.estatus == True,
    ).all()

    if len(equipos) < 2:
        return []

    # Obtener partidos ya creados en este torneo (solo tipo Oficial)
    partidos_existentes = db.query(Partido).filter(
        Partido.torneo_id == torneo_id,
        Partido.tipo == "Oficial",
    ).all()

    # Contar enfrentamientos entre cada par (sin importar quién fue local/visitante)
    conteo = {}
    for p in partidos_existentes:
        # Normalizar el par: siempre el menor id primero
        key = (min(p.equipo_local_id, p.equipo_visitante_id), max(p.equipo_local_id, p.equipo_visitante_id))
        conteo[key] = conteo.get(key, 0) + 1

    # Generar combinaciones pendientes
    pendientes = []
    for equipo_a, equipo_b in combinations(equipos, 2):
        key = (min(equipo_a.id, equipo_b.id), max(equipo_a.id, equipo_b.id))
        veces_jugado = conteo.get(key, 0)
        veces_pendientes = vueltas - veces_jugado
        for _ in range(veces_pendientes):
            pendientes.append(CombinacionPartido(
                equipo_local_id=equipo_a.id,
                equipo_local_nombre=equipo_a.nombre,
                equipo_visitante_id=equipo_b.id,
                equipo_visitante_nombre=equipo_b.nombre,
            ))

    return pendientes


# ─── Tabla de posiciones ─────────────────────────────────────

from app.models import PartidoSet
from app.schemas import PosicionEquipo


@router.get("/torneo/{torneo_id}/tabla-posiciones", response_model=list[PosicionEquipo])
def get_tabla_posiciones(torneo_id: int, db: Session = Depends(get_db), usuario=Depends(require_role(ROL_ANFITRION, ROL_JUGADOR))):
    """
    Tabla de posiciones de un torneo.
    Solo considera partidos con estatus 'Jugado'.
    PJ, PG, PP, SG, SP, Pts.
    Puntos se toman del campo puntos_local/puntos_visitante de cada partido.
    """
    torneo = db.query(Torneo).filter(Torneo.id == torneo_id).first()
    if not torneo:
        raise HTTPException(status_code=404, detail="Torneo no encontrado")
    # Filtro anfitrión
    if ROL_ANFITRION in usuario.roles and ROL_JUGADOR not in usuario.roles and usuario.anfitrion_id:
        if torneo.anfitrion_id != usuario.anfitrion_id:
            raise HTTPException(status_code=403, detail="No tienes acceso a este recurso")

    # Equipos del torneo (solo activos)
    equipos = db.query(Equipo).filter(Equipo.torneo_id == torneo_id, Equipo.estatus == True).all()
    if not equipos:
        return []

    # Partidos jugados del torneo
    partidos = db.query(Partido).filter(
        Partido.torneo_id == torneo_id,
        Partido.estatus == "Jugado",
        Partido.tipo == "Oficial",
    ).all()

    # Inicializar stats por equipo
    stats = {}
    for equipo in equipos:
        stats[equipo.id] = {
            "equipo_id": equipo.id,
            "equipo_nombre": equipo.nombre,
            "equipo_logo": equipo.logo,
            "pj": 0,
            "pg": 0,
            "pp": 0,
            "sg": 0,
            "sp": 0,
            "pts": 0,
        }

    for partido in partidos:
        local_id = partido.equipo_local_id
        visitante_id = partido.equipo_visitante_id

        if local_id not in stats or visitante_id not in stats:
            continue

        # Partidos jugados
        stats[local_id]["pj"] += 1
        stats[visitante_id]["pj"] += 1

        # Puntos (del campo en partido)
        stats[local_id]["pts"] += partido.puntos_local or 0
        stats[visitante_id]["pts"] += partido.puntos_visitante or 0

        # Ganador/perdedor: solo por puntos del partido
        if (partido.puntos_local or 0) > (partido.puntos_visitante or 0):
            stats[local_id]["pg"] += 1
            stats[visitante_id]["pp"] += 1
        elif (partido.puntos_visitante or 0) > (partido.puntos_local or 0):
            stats[visitante_id]["pg"] += 1
            stats[local_id]["pp"] += 1

    # Ordenar por puntos desc, luego por sets ganados desc
    tabla = sorted(stats.values(), key=lambda x: (-x["pts"], -x["sg"]))

    # Agregar inscripción y adeudos por equipo
    from app.models import PartidoArbitraje
    from app.schemas import AdeudoEquipo

    resultado = []
    for row in tabla:
        equipo = next(e for e in equipos if e.id == row["equipo_id"])

        # Adeudos: arbitrajes no pagados de este equipo
        adeudos_db = db.query(PartidoArbitraje).filter(
            PartidoArbitraje.equipo_id == equipo.id,
            PartidoArbitraje.pagado == False,
        ).all()

        adeudos = []
        for a in adeudos_db:
            partido_a = db.query(Partido).filter(Partido.id == a.partido_id).first()
            if partido_a and partido_a.torneo_id == torneo_id:
                rival_id = partido_a.equipo_visitante_id if partido_a.equipo_local_id == equipo.id else partido_a.equipo_local_id
                rival = next((e.nombre for e in equipos if e.id == rival_id), "Desconocido")
                adeudos.append(AdeudoEquipo(
                    partido_id=partido_a.id,
                    rival=rival,
                    monto=float(a.monto) if a.monto else None,
                    fecha_partido=partido_a.fecha_hora,
                ))

        resultado.append(PosicionEquipo(
            **row,
            inscripcion_pagada=equipo.inscripcion_pagada,
            monto_pagado=float(equipo.monto_pagado) if equipo.monto_pagado else None,
            adeudos=adeudos,
        ))

    return resultado
