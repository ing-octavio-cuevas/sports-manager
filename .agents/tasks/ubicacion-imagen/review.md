# Review: imagen de ubicacion

Veredicto: APPROVED. Sin blockers.

Evidencia:
- Diff limitado a models.py, schemas.py y tournaments.py. No hay .sql nuevos, cambios en scripts/ ni .env, ni reverts o reformateos. El diff no trae los cambios no relacionados (delete_partido), asi que no hay nada que juzgar de ellos.
- Columna `imagen` String(500) nullable en TorneoUbicacion. Expuesta como Optional en TorneoUbicacionResponse, en la cancha de rol-activo (RolActivoCancha y el dict de get_rol_activo) y como ubicacion_imagen en el rol de /resumen.
- Endpoint POST /torneos/{id}/ubicaciones/{id}/imagen sigue el patron de upload_logo: require_role ANFITRION, _verificar_acceso_torneo, ubicacion filtrada por torneo_id (evita IDOR), validacion de extension y 5 MB, borrado de la imagen previa, URL S3 guardada.
- El coder registro py_compile, import de app.main y un check con S3 mockeado (200, 403, 404, 400 por extension, 400 por tamano, reemplazo) en PASS.

Nota (no bloqueante): create_all esta comentado en main.py, asi que la columna debe agregarse a la BD a mano (ALTER TABLE torneo_ubicacion ADD imagen VARCHAR(500) NULL; verificar el nombre real de la tabla) antes del despliegue. El usuario dijo que corre sus scripts, y no se debe crear un .sql.
