# Monto de arbitraje definido en el torneo

Sin commit (por instrucción). Archivos tocados: `app/models.py`, `app/schemas.py`, `app/routers/partidos.py`, `app/routers/tournaments.py`. Se eliminó `MONTO_ARBITRAJE` de `app/config.py` (la constante era un cambio sin commit, así que `config.py` quedó igual que HEAD).

## SQL (ejecutar ANTES de desplegar el código)

Tablas reales: `torneo` y `partido_arbitraje` (no `torneos`).

```
ALTER TABLE torneo ADD COLUMN IF NOT EXISTS monto_arbitraje NUMERIC(10,2);

UPDATE torneo SET monto_arbitraje = 110 WHERE monto_arbitraje IS NULL;

-- Opcional: fijar en las filas existentes sin monto el monto de su torneo
UPDATE partido_arbitraje pa
SET monto = t.monto_arbitraje
FROM partido p
JOIN torneo t ON t.id = p.torneo_id
WHERE pa.partido_id = p.id
  AND pa.monto IS NULL
  AND t.monto_arbitraje IS NOT NULL;
```

Sin el ALTER, cualquier consulta a `Torneo` falla porque el modelo ya incluye la columna. El UPDATE opcional no es necesario: las filas con monto null siguen resolviéndose al monto del torneo al leer.

## Contrato para el front

### Torneo (POST /torneos, PUT /torneos/{id}, y en las respuestas GET /torneos, GET /torneos/{id}, POST, PUT)

Campo `monto_arbitraje`: número, opcional, no negativo, por equipo y por partido. Puede venir `null` si el torneo no lo tiene definido.

```json
PUT /torneos/12
{ "monto_arbitraje": 120 }

Respuesta (fragmento)
{ "id": 12, "nombre": "...", "monto_arbitraje": 120.0, "...": "..." }
```

### Crear partido individual (POST /partidos)

`monto_arbitraje` opcional. Si no viene, se usa el del torneo en ese momento.

```json
{
  "torneo_id": 12, "jornada_id": 40,
  "equipo_local_id": 51, "equipo_visitante_id": 53,
  "fecha_hora": "2026-09-02T18:00:00",
  "monto_arbitraje": 150
}
```

### Crear rol (POST /partidos/bulk)

Un solo `monto_arbitraje` opcional a nivel de la petición, válido para todos los partidos del rol. Si no viene, se usa el del torneo.

```json
{
  "jornada_id": 40,
  "monto_arbitraje": 150,
  "partidos": [
    { "equipo_local_id": 51, "equipo_visitante_id": 53, "fecha_hora": "2026-09-02T18:00:00", "ubicacion_id": 3, "tipo": "Oficial" }
  ]
}
```

Flujo del front: leer `monto_arbitraje` del torneo (GET /torneos/{id}), mostrarlo como propuesta al crear el rol; si el anfitrión lo acepta enviar ese valor (o no enviar nada); si pone otro, enviarlo en `monto_arbitraje`. Para cambiar el valor propuesto de forma permanente, PUT /torneos/{id}.

Un monto negativo responde 422. El monto se guarda en las dos filas de `partido_arbitraje` (local y visitante), por equipo.

### GET /torneos/{id}/pagos
Monto de cada arbitraje: el de la fila; si es null, el del torneo; si ambos son null, el arbitraje se omite. Cambiar el monto del torneo no modifica filas que ya tienen monto guardado.

## Qué no se pudo verificar sin PostgreSQL
- Que el `ALTER TABLE`/`UPDATE ... FROM` corran sobre la base real (el SQL no se ejecutó en ningún motor).
- Comportamiento de `Numeric(10,2)` en PostgreSQL (SQLite lo trata distinto); el código convierte con `float()`.
- Despliegue en Docker/EC2 con la columna ya creada.

## Qué se ejecutó
- `py_compile` de `config.py`, `models.py`, `schemas.py`, `partidos.py`, `tournaments.py`: sin errores.
- `import app.main`: ok.
- Script temporal fuera del repo (`%TEMP%\t.py`, TestClient sobre SQLite en memoria, con `httpx` instalado en un directorio temporal, no en el venv), 20 comprobaciones, todas OK:
  - partido sin monto: ambas filas = monto del torneo (110); con monto 150; con 0; con -1 da 422.
  - bulk sin monto (110/110 en cada partido), con 200, con -5 da 422.
  - otro anfitrión: 403 al crear partido, bulk y al editar el monto del torneo; el dueño edita (200) y GET devuelve el valor; -3 da 422.
  - filas ya guardadas no cambian al cambiar el monto del torneo.
  - pagos: fila con monto (77), fila null usa el torneo (120), ambos null se omite.
  - dashboard (partidos "Oficial"): pendientes 1737.0, igual a la suma esperada con la misma resolución.
  - PUT /partido-arbitraje/{id} sigue funcionando; POST /torneos con monto devuelve el valor.
- No quedan archivos nuevos en el repo (solo este informe).

## Supuestos pendientes de confirmación
1. Campo `monto_arbitraje` Numeric(10,2) nullable en `torneo`; los torneos existentes quedan en 110 con el SQL.
2. `POST /partidos` acepta `monto_arbitraje` opcional; `POST /partidos/bulk` acepta uno solo por rol (a nivel de la petición, no por partido). Si falta, se guarda el del torneo en ese momento. Negativo = 422. Cero es válido.
3. Filas existentes con monto null se resuelven al monto del torneo al leer; el UPDATE de respaldo es opcional. Cambiar el monto del torneo no toca filas con monto guardado.
4. En `get_pagos`: fila, si no torneo, si no se omite. Se eliminó `MONTO_ARBITRAJE`.
5. Solo el anfitrión dueño fija el monto, con las verificaciones de propiedad existentes.
6. El dashboard financiero usa la misma resolución; arbitrajes sin monto en fila ni torneo suman 0.

Nota previa al cambio, no modificada: `PUT /partido-arbitraje/{id}` no verifica que la fila sea de un torneo del anfitrión que llama (cualquier anfitrión puede editarla). Fuera del alcance; conviene corregirlo aparte.
