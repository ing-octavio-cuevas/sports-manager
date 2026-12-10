"""
Avisos e Información de un torneo (misma estructura, tablas distintas).
La lógica común está en helpers; cada recurso expone sus propios endpoints.
"""
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.auth import require_role
from app.config import ROL_ANFITRION, ROL_JUGADOR
from app.database import get_db
from app.models import Torneo, TorneoAviso, TorneoInformacion
from app.schemas import (
    AvisoCreate, AvisoUpdate, AvisoResponse, ListaAvisosResponse,
    InformacionCreate, InformacionUpdate, InformacionResponse, ListaInformacionResponse,
)
from app.storage import delete_key_if_orphan, validar_key_existente

router = APIRouter(prefix="/torneos", tags=["Avisos e Información"])


def _get_torneo(db: Session, torneo_id: int) -> Torneo:
    torneo = db.query(Torneo).filter(Torneo.id == torneo_id).first()
    if not torneo:
        raise HTTPException(status_code=404, detail="Torneo no encontrado")
    return torneo


def _verificar_propietario(torneo: Torneo, usuario) -> None:
    """Estricto: solo el anfitrión dueño del torneo (tener también rol jugador no exime)."""
    if (
        ROL_ANFITRION not in usuario.roles
        or usuario.anfitrion_id is None
        or torneo.anfitrion_id != usuario.anfitrion_id
    ):
        raise HTTPException(status_code=403, detail="No tienes acceso a este torneo")


def _validar_imagen(imagen_url, carpeta: str) -> None:
    # Las URL https:// se aceptan tal cual; solo se comprueba en S3 cuando es una key.
    if imagen_url and not imagen_url.startswith("https://"):
        validar_key_existente(imagen_url, carpeta)


def _listar(db, modelo, torneo_id):
    _get_torneo(db, torneo_id)
    return (
        db.query(modelo).filter(modelo.torneo_id == torneo_id)
        .order_by(modelo.orden, modelo.id).all()
    )


def _crear(db, modelo, carpeta, torneo_id, datos, usuario):
    torneo = _get_torneo(db, torneo_id)
    _verificar_propietario(torneo, usuario)
    valores = datos.model_dump()
    _validar_imagen(valores.get("imagen_url"), carpeta)
    if valores.get("orden") is None:
        maximo = db.query(func.coalesce(func.max(modelo.orden), 0)).filter(modelo.torneo_id == torneo_id).scalar()
        valores["orden"] = maximo + 1
    item = modelo(torneo_id=torneo_id, **valores)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def _editar(db, modelo, carpeta, no_encontrado, torneo_id, item_id, datos, usuario):
    torneo = _get_torneo(db, torneo_id)
    _verificar_propietario(torneo, usuario)
    item = db.query(modelo).filter(modelo.id == item_id, modelo.torneo_id == torneo_id).first()
    if not item:
        raise HTTPException(status_code=404, detail=no_encontrado)
    cambios = datos.model_dump(exclude_unset=True)
    anterior = item.imagen_url
    cambia_imagen = "imagen_url" in cambios and cambios["imagen_url"] != anterior
    if cambia_imagen:
        _validar_imagen(cambios["imagen_url"], carpeta)
    for campo, valor in cambios.items():
        setattr(item, campo, valor)
    db.commit()
    db.refresh(item)
    if cambia_imagen:
        delete_key_if_orphan(db, anterior)
    return item


def _eliminar(db, modelo, no_encontrado, torneo_id, item_id, usuario):
    torneo = _get_torneo(db, torneo_id)
    _verificar_propietario(torneo, usuario)
    item = db.query(modelo).filter(modelo.id == item_id, modelo.torneo_id == torneo_id).first()
    if not item:
        raise HTTPException(status_code=404, detail=no_encontrado)
    imagen = item.imagen_url
    db.delete(item)
    db.commit()
    delete_key_if_orphan(db, imagen)
    return Response(status_code=204)


# ─── Avisos ──────────────────────────────────────────────────

@router.get("/{torneo_id}/avisos", response_model=ListaAvisosResponse)
def list_avisos(torneo_id: int, db: Session = Depends(get_db), usuario=Depends(require_role(ROL_ANFITRION, ROL_JUGADOR))):
    """Listar avisos de un torneo (orden ascendente). Sin avisos devuelve []."""
    return {"torneo_id": torneo_id, "avisos": _listar(db, TorneoAviso, torneo_id)}


@router.post("/{torneo_id}/avisos", response_model=AvisoResponse, status_code=201)
def create_aviso(torneo_id: int, datos: AvisoCreate, db: Session = Depends(get_db), usuario=Depends(require_role(ROL_ANFITRION))):
    """Crear un aviso. Sin orden se asigna el siguiente número."""
    return _crear(db, TorneoAviso, "avisos", torneo_id, datos, usuario)


@router.put("/{torneo_id}/avisos/{aviso_id}", response_model=AvisoResponse)
def update_aviso(torneo_id: int, aviso_id: int, datos: AvisoUpdate, db: Session = Depends(get_db), usuario=Depends(require_role(ROL_ANFITRION))):
    """Editar un aviso. Los campos no enviados se conservan."""
    return _editar(db, TorneoAviso, "avisos", "Aviso no encontrado", torneo_id, aviso_id, datos, usuario)


@router.delete("/{torneo_id}/avisos/{aviso_id}", status_code=204)
def delete_aviso(torneo_id: int, aviso_id: int, db: Session = Depends(get_db), usuario=Depends(require_role(ROL_ANFITRION))):
    """Eliminar un aviso."""
    return _eliminar(db, TorneoAviso, "Aviso no encontrado", torneo_id, aviso_id, usuario)


# ─── Información ─────────────────────────────────────────────

@router.get("/{torneo_id}/informacion", response_model=ListaInformacionResponse)
def list_informacion(torneo_id: int, db: Session = Depends(get_db), usuario=Depends(require_role(ROL_ANFITRION, ROL_JUGADOR))):
    """Listar la información de un torneo (orden ascendente). Sin elementos devuelve []."""
    return {"torneo_id": torneo_id, "informacion": _listar(db, TorneoInformacion, torneo_id)}


@router.post("/{torneo_id}/informacion", response_model=InformacionResponse, status_code=201)
def create_informacion(torneo_id: int, datos: InformacionCreate, db: Session = Depends(get_db), usuario=Depends(require_role(ROL_ANFITRION))):
    """Crear un elemento de información. Sin orden se asigna el siguiente número."""
    return _crear(db, TorneoInformacion, "notas", torneo_id, datos, usuario)


@router.put("/{torneo_id}/informacion/{informacion_id}", response_model=InformacionResponse)
def update_informacion(torneo_id: int, informacion_id: int, datos: InformacionUpdate, db: Session = Depends(get_db), usuario=Depends(require_role(ROL_ANFITRION))):
    """Editar un elemento de información. Los campos no enviados se conservan."""
    return _editar(db, TorneoInformacion, "notas", "Información no encontrada", torneo_id, informacion_id, datos, usuario)


@router.delete("/{torneo_id}/informacion/{informacion_id}", status_code=204)
def delete_informacion(torneo_id: int, informacion_id: int, db: Session = Depends(get_db), usuario=Depends(require_role(ROL_ANFITRION))):
    """Eliminar un elemento de información."""
    return _eliminar(db, TorneoInformacion, "Información no encontrada", torneo_id, informacion_id, usuario)
