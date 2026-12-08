# Review monto-arbitraje-torneo
Veredicto: APPROVED. Sin bloqueantes.
- models/schemas: monto_arbitraje Numeric(10,2) nullable en Torneo; Create/Update/Response lo incluyen, negativo da 422. PUT torneo ya pasa por _verificar_acceso_torneo (solo el anfitrion dueno).
- partidos.py: create_partido y bulk guardan el monto elegido o el del torneo en ambas filas PartidoArbitraje.
- get_pagos: fila, si no torneo, si no se omite. Dashboard usa la misma resolucion. MONTO_ARBITRAJE ya no aparece (git grep vacio).
- Sin .sql/scripts nuevos ni .env tocado; sin commits.
- report.md trae contrato front, SQL idempotente, huecos de PostgreSQL y supuestos. Evidencia registrada: py_compile, import y 20 comprobaciones OK.
