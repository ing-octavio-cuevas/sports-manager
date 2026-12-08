# coder-notes: imagen de ubicacion

## Cambios
- app/models.py: TorneoUbicacion.imagen = Column(String(500), nullable=True)
- app/schemas.py: TorneoUbicacionResponse.imagen, RolActivoCancha.imagen, PartidoRolItem.ubicacion_imagen (todos Optional, default None)
- app/routers/tournaments.py: POST /torneos/{torneo_id}/ubicaciones/{ubicacion_id}/imagen (campo multipart "imagen"); imagen en la cancha de rol-activo y ubicacion_imagen en el rol de /resumen.

## Defaults asumidos
1. Columna `imagen` String(500) nullable, guarda la URL completa S3_URL_BASE/key (igual que logo).
2. POST /torneos/{torneo_id}/ubicaciones/{ubicacion_id}/imagen, campo multipart `imagen`.
3. Solo ANFITRION dueno del torneo (require_role + _verificar_acceso_torneo); ubicacion debe pertenecer al torneo.
4. jpg/jpeg/png/webp, 5 MB, errores 400 en espanol.
5. Se borra la imagen anterior en S3 al reemplazar. Sin DELETE.
6. imagen en TorneoUbicacionResponse, en cancha de rol-activo y como ubicacion_imagen en el rol del /resumen.
Nota: como el upload del logo, usa solo S3 (no la rama local USE_S3=False).

## Verificacion
- py_compile de models.py, schemas.py, tournaments.py: OK
- import app.main: OK
- Check desechable en %TEMP%\check_ub.py (SQLite en memoria, boto3 mockeado, httpx instalado en %TEMP%\httpx_pkg): todo PASS
  owner 200 + valor guardado, GET lista expone imagen, otro anfitrion 403, ubicacion inexistente 404, extension invalida 400, >5MB 400, reemplazo borra la anterior, sin token 403 (HTTPBearer devuelve 403, igual que el resto de endpoints).
- No se creo nada en uploads/ (S3 mockeado). Sin commit.
