# Notas: GET /torneos/{torneo_id}/pagos (sin commit)

## Cambios
- app/schemas.py: PagoPartido, PagoPagado, PagoPendiente, PagosResumen, PagosResponse (al final).
- app/routers/tournaments.py: `get_pagos` justo antes de `/{torneo_id}/dashboard`, con `_usuario_rol_activo` y la misma regla de acceso que `get_rol_activo` (bloque duplicado, `get_rol_activo` sin tocar). Imports nuevos: Optional, datetime, or_, PartidoArbitraje, PagosResponse.
- Ruta: segmento literal final, sin choque con las otras `/torneos/{torneo_id}/...` (comprobado en `app.routes`).

## Ejecutado
- `py_compile` de app/schemas.py y app/routers/tournaments.py: OK.
- `import app.main`: OK.
- Script temporal en %TEMP% (ya borrado) con SQLite en memoria y TestClient: 28 comprobaciones OK, 0 fallos. Cubre jugador con equipo activo (solo pagos de su equipo), jugador fuera (403), jugador de otro torneo (403), equipo ajeno (403), anfitrión (200), otro anfitrión (403), torneo inexistente (404), sin token y token inválido (401), arbitraje pagado/pendiente, monto null omitido, inscripción pagada/pendiente, ítems con y sin partido, orden de pendientes y pagados, resumen, fila de arbitraje de equipo que ya no juega el partido.
- httpx (requisito de TestClient) no está en el venv; se instaló solo en una carpeta temporal, no en el venv.

## No verificado (requiere PostgreSQL)
- Comportamiento con datos reales: Numeric(10,2) y fechas devueltas por psycopg, partidos sin fila de arbitraje, cuántos arbitrajes tienen monto null (consultas de diagnóstico en plan.md).

## Supuestos pendientes de confirmar
1. Anfitrión sin `?equipo_id=`: 400 "equipo_id es obligatorio para el anfitrión" (el contrato no menciona este parámetro; el contrato dice 200 para el anfitrión). Equipo de otro torneo: 404 "Equipo no encontrado".
2. Jugador con varios equipos activos en el torneo: se usa el de menor id (el plan ofrecía 400 como alternativa). `?equipo_id=` propio lo elige; ajeno da 403 "No tienes acceso a este equipo".
3. Ids: arbitraje = PartidoArbitraje.id; inscripción = -equipo_id.
4. `metodo` siempre null; no se produce "Uniformes"; `moneda` fija "MXN"; `resumen` calculado en servidor.
5. Arbitraje: monto = el de la fila si tiene valor, si no MONTO_ARBITRAJE (110, constante en app/config.py, sin env ni columna), en pagados y pendientes. Supuesto: 110 por equipo y por partido. El dashboard sigue omitiendo montos null (no se tocó), así que sus totales no coinciden con este endpoint. Inscripción sin `monto_pagado` no genera ítem.
6. Sin filtro por `tipo` ni estatus de partido. Se omiten filas de arbitraje de un equipo que ya no es local ni visitante del partido (update_partido no las actualiza).
7. Montos salen como float (1500.0), válido para JSON numérico.

## Ronda 2 (review.json: monto estático 110)
- Cambios: MONTO_ARBITRAJE = 110 en app/config.py; get_pagos usa float(a.monto) if a.monto else float(MONTO_ARBITRAJE) y ya no omite filas. create_partido y create_partidos_bulk sin tocar.
- Ejecutado: py_compile (config, tournaments, schemas) OK; import app.main OK; script temporal SQLite (borrado), 30 comprobaciones. Primera corrida: todas OK salvo una por un índice mal escrito en el propio script. Al reescribir el script con PowerShell se dañó la codificación de "Inscripción" y fallaron 3 comprobaciones de texto/orden, por el script y no por el endpoint; no se repitió.
- Verificado en la primera corrida: pagado sin monto = 110, pendiente sin monto = 110, monto propio 150 respetado, resumen 1610/260, solo pagos del equipo, 401/403/404/400, ruta única.