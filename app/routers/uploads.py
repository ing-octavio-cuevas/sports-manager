import re
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import RedirectResponse

from app.auth import require_role
from app.config import ROL_ANFITRION, S3_BUCKET, S3_URL_BASE
from app.storage import CARPETAS_PERMITIDAS, public_url, s3_client

router = APIRouter(prefix="/uploads", tags=["Uploads"])
# Router publico (sin autenticacion) que redirige GET /{carpeta}/{nombre} al objeto en S3.
public_router = APIRouter(include_in_schema=False)

MAX_IMAGE_SIZE = 5 * 1024 * 1024  # 5 MB
_NOMBRE_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def _detectar_formato(content: bytes):
    """Devuelve (extension, content_type) segun los magic bytes, o None."""
    if content[:3] == b"\xff\xd8\xff":
        return ".jpg", "image/jpeg"
    if content[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png", "image/png"
    if content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return ".webp", "image/webp"
    return None


@router.post("/imagen", status_code=201)
def subir_imagen(
    archivo: UploadFile = File(...),
    destino: str = Form("general"),
    referencia_id: Optional[int] = Form(None, ge=0),
    usuario=Depends(require_role(ROL_ANFITRION)),
):
    """Sube una imagen (JPG, PNG o WEBP, max 5 MB) a S3 y devuelve su key y URL publica."""
    if usuario.anfitrion_id is None:
        raise HTTPException(status_code=403, detail="Solo un anfitrión puede subir imágenes")
    if destino not in CARPETAS_PERMITIDAS:
        raise HTTPException(status_code=422, detail=f"Destino no válido. Usa: {', '.join(CARPETAS_PERMITIDAS)}")
    content = archivo.file.read(MAX_IMAGE_SIZE + 1)
    if len(content) > MAX_IMAGE_SIZE:
        raise HTTPException(status_code=413, detail="El archivo excede el límite de 5 MB")
    formato = _detectar_formato(content)
    if not formato:
        raise HTTPException(status_code=415, detail="Formato no permitido. Usa JPG, PNG o WEBP")
    if not S3_BUCKET:
        raise HTTPException(status_code=503, detail="Almacenamiento de imágenes no configurado")
    ext, content_type = formato
    ref = referencia_id if referencia_id is not None else "x"
    key = f"{destino}/{ref}-{uuid.uuid4().hex[:6]}{ext}"
    s3_client().put_object(Bucket=S3_BUCKET, Key=key, Body=content, ContentType=content_type)
    return {"key": key, "url": public_url(key)}


@public_router.get("/ubicaciones/{nombre}")
@public_router.get("/avisos/{nombre}")
@public_router.get("/notas/{nombre}")
@public_router.get("/general/{nombre}")
def servir_imagen(request: Request, nombre: str):
    """Publico: redirige a la imagen en S3 (el bucket debe permitir lectura publica)."""
    carpeta = request.url.path.split("/")[1]
    if carpeta not in CARPETAS_PERMITIDAS or not _NOMBRE_RE.match(nombre) or not S3_URL_BASE:
        raise HTTPException(status_code=404, detail="Imagen no encontrada")
    return RedirectResponse(f"{S3_URL_BASE}/{carpeta}/{nombre}", status_code=302)
