"""
Utilidades de almacenamiento en S3 para imagenes subidas con POST /uploads/imagen.
"""
import boto3
from fastapi import HTTPException

from app.config import API_PUBLIC_URL, S3_BUCKET, S3_REGION
from app.models import TorneoAviso, TorneoInformacion, TorneoUbicacion

CARPETAS_PERMITIDAS = ("ubicaciones", "avisos", "notas", "general")


def s3_client():
    return boto3.client("s3", region_name=S3_REGION)


def public_url(key: str) -> str:
    """URL publica (sin token) de una key subida."""
    return f"{API_PUBLIC_URL}/{key}"


def key_exists(key: str) -> bool:
    """True si la key existe en el bucket. Cualquier error se trata como inexistente."""
    if not key or not S3_BUCKET:
        return False
    try:
        s3_client().head_object(Bucket=S3_BUCKET, Key=key)
        return True
    except Exception:
        return False


def validar_key_existente(key: str, carpeta: str) -> None:
    """422 si la key no empieza con carpeta/ o no existe en S3."""
    if not key.startswith(f"{carpeta}/") or len(key) <= len(carpeta) + 1:
        raise HTTPException(status_code=422, detail=f"La imagen debe ser una key que empiece con {carpeta}/")
    if not key_exists(key):
        raise HTTPException(status_code=422, detail="La imagen no existe")


def key_en_uso(db, key: str) -> bool:
    return bool(
        db.query(TorneoUbicacion.id).filter(TorneoUbicacion.foto == key).first()
        or db.query(TorneoAviso.id).filter(TorneoAviso.imagen_url == key).first()
        or db.query(TorneoInformacion.id).filter(TorneoInformacion.imagen_url == key).first()
    )


def delete_key_if_orphan(db, key) -> None:
    """
    Borra el objeto de S3 si ningun registro lo usa. Llamar despues del commit.
    Ignora URLs https y keys fuera de las carpetas permitidas. Ignora errores de S3.
    """
    if not key or not S3_BUCKET:
        return
    if not any(key.startswith(f"{c}/") for c in CARPETAS_PERMITIDAS):
        return
    if key_en_uso(db, key):
        return
    try:
        s3_client().delete_object(Bucket=S3_BUCKET, Key=key)
    except Exception:
        pass
