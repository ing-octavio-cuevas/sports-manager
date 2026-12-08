# Review: GET /torneos/{torneo_id}/pagos (ronda 2)
Veredicto: APROBADO, sin bloqueos.

Evidencia
- Hallazgo previo (arbitrajes con monto null omitidos): corregido. `MONTO_ARBITRAJE = 110` en app/config.py, sin env ni columna. get_pagos usa `float(a.monto) if a.monto else float(MONTO_ARBITRAJE)` en pagados y pendientes y respeta un monto propio. create_partido y create_partidos_bulk no se tocaron.
- Contrato: forma de respuesta y schemas en app/schemas.py (PagosResponse y modelos asociados). Las fechas son DateTime naive en los modelos, así que salen en ISO sin zona. `moneda` es "MXN" y `resumen` se calcula en el servidor.
- Orden: pendientes por fecha del partido ascendente con los de sin partido o sin fecha al final. Pagados por fecha_pago descendente con los de fecha nula al final. Las naive datetimes evitan errores al comparar.
- Errores: 401 "No autenticado" viene de `_usuario_rol_activo`. 404 "Torneo no encontrado". 403 para quien no es anfitrión ni jugador activo en un equipo activo del torneo (misma regla que get_rol_activo, bloque duplicado, get_rol_activo intacto como permitía el plan). Todos usan `{"detail": ...}`.
- Rutas: `/{torneo_id}/pagos` tiene un segmento literal final y no choca con las otras rutas de `/torneos/{torneo_id}/...`. Las notas dicen que se comprobó en `app.routes`.
- Decisiones del plan: anfitrión sin `equipo_id` da 400; equipo de otro torneo da 404; el jugador usa el equipo de menor id o el `equipo_id` propio, y uno ajeno da 403; ids de inscripción = -equipo_id; metodo null; sin filtro por tipo; se omiten filas de arbitraje de equipos que ya no juegan el partido. Todo coincide con el código. Los supuestos 1 y 2 están marcados como pendientes de confirmar en notes.md, y ninguno contradice el contrato escrito.
- Restricciones: sin commits (HEAD sigue en 7f1f134), sin .sql, nada en scripts\, .env no tocado. Los cambios de upload_ubicacion_imagen, ubicacion_imagen y rol-activo/imagen son trabajo ajeno y no se juzgaron.
- Verificación registrada en notes.md: py_compile, `import app.main` y una comprobación temporal con SQLite y TestClient. Ronda 1 con 28 comprobaciones OK. Ronda 2: la primera corrida cubrió el comportamiento de 110 (pagado 110, pendiente 110, monto propio 150, resumen 1610/260, 401/403/404/400, ruta única). Las comprobaciones que fallaron en la reescritura fueron por la codificación del script, no por el endpoint. Se acepta.

Riesgos no bloqueantes: sin PostgreSQL real no se verificó Numeric/fechas con psycopg. Los totales del dashboard seguirán sin contar arbitrajes con monto null, a diferencia de este endpoint (documentado en las notas).
