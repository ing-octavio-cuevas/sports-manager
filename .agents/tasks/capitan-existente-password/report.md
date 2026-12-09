# Capitán ya existente: qué pasa con su contraseña y con `requiere_cambio_password`

Investigación de solo lectura. HEAD = `fd31c7d` (main). `git status --short` está limpio, sin cambios sin commitear.
Leyenda: **[C]** confirmado en el código, **[H]** hipótesis o dato que solo se confirma con datos reales.

## Respuesta corta

1. **No existe flujo de autorregistro** **[C]**. `app\routers\auth.py` solo tiene `/login`, `/login-correo`, `/me`, `/cambiar-password`, `/recuperar-password` y `/verificar-codigo-reset`. No hay `/registro/solicitar`, `/verificar` ni `/establecer-password`. Un grep de `registro` en `app\` solo encuentra asistencias y scheduler.
2. **Si el celular ya tiene Usuario, se reutiliza.** No falla y **no se toca `password_hash` ni `requiere_cambio_password`** **[C]**. Lo que sí se modifica: el campo `rol` (se agrega "jugador") y el `email` si viene en la petición. `nombre` no se sobrescribe.
3. **Si el Usuario es nuevo**, la contraseña inicial es el literal `"root"` para todos, con `requiere_cambio_password=True` **[C]**. Nadie recibe aviso: no hay email ni WhatsApp en ese flujo **[C]**.
4. Consecuencia: si un capitán existente nunca cambió su "root", la bandera sigue en `True` y la contraseña sigue siendo "root". Si ya la cambió, no se le pisa nada.

## Evidencia

### A. Crear jugador/capitán: `create_jugador` (`app\routers\jugadores.py` L19-113)
- L79: solo entra si `jugador.es_capitan and celular`. Un jugador no capitán nunca crea ni vincula Usuario aquí **[C]**.
- L80: `db.query(Usuario).filter(Usuario.celular == celular).first()`. La búsqueda es solo por celular. `Usuario.celular` es `unique=True` (`app\models.py` L258).
- **Usuario existente (L81-94):**
  - L83-87: recorre sus `Jugador` y, si alguno está en un equipo del mismo `torneo_id`, responde 400 "Este usuario ya tiene un jugador en este torneo".
  - L89-91: `roles_actuales = set(usuario_existente.roles); add("jugador"); rol = ",".join(...)`. Se conservan `anfitrion` y `arbitro` y se agrega `jugador`. El `set` pierde el orden de los roles (cosmético; todo el código usa `in usuario.roles`).
  - L92-93: `if email: usuario_existente.email = email`. **Pisa el email existente sin validar nada.**
  - L94: `db_jugador.usuario_id = usuario_existente.id`.
  - **No se toca** `password_hash`, `requiere_cambio_password`, `nombre`, `estatus` ni `anfitrion_id`.
- **Usuario nuevo (L95-107):** `Usuario(celular, email, password_hash=pwd_context.hash("root"), nombre=jugador.nombre, rol="jugador", requiere_cambio_password=True)`.
- L108-109: capitán sin celular responde 400.
- El `Jugador` se crea y se hace `flush` antes (L74-76). Si luego falla con 400 en L87, el `commit` no ocurre y la sesión se revierte al cerrar, así que no queda un jugador a medias **[H]** (depende de `get_db`, no lo abrí).

### B. Actualizar jugador: `update_jugador` (`app\routers\jugadores.py` L318-439)
- Si se marca `es_capitan=True` (L371-411): misma lógica que en la creación (L383-398 existente, L399-411 nuevo con "root" y bandera `True`). Mismo comportamiento: no toca password ni bandera de un usuario existente, y pisa el email.
- L426-433: **cualquier** PUT con `email` o `celular` sobre un jugador que ya tiene `usuario_id` sobrescribe `Usuario.email` y `Usuario.celular`, aunque el jugador no sea capitán en esa petición y aunque el usuario sea compartido con otro torneo. El `celular` se cambia sin revisar si ya existe otro Usuario con ese número. Con la restricción `unique` eso termina en `IntegrityError` y respuesta 500 **[H]**, porque no hay `try` ni validación previa.
- L346-348: con `es_capitan=false` en la petición se ignoran celular y email.
- L414-424 (deja de ser capitán): quita "jugador" de los roles. Si no queda ningún rol, hace `db.delete(usuario_jugador)`. Solo se pone en `None` el `usuario_id` de este jugador. Si ese Usuario estaba vinculado a otro `Jugador` (capitán en otro torneo), el delete puede chocar con la FK o dejar huérfano a ese jugador **[H]**, no probado.

### C. `POST /usuarios`: `create_usuario` (`app\routers\usuarios.py` L16-79, solo rol anfitrión)
- Celular existente y roles incluye "jugador" (L33-54): agrega el rol, vincula el `Jugador` (`usuario_id`) y **no toca password, bandera, email ni nombre**. Valida que el jugador no esté ligado a otro usuario (L43) y que no haya otro jugador del usuario en el mismo torneo (L46-50).
- Celular existente sin rol "jugador": 400 "El celular ya está registrado" (L55).
- Usuario nuevo (L58-66): `password_hash=hash(usuario.password)` con el password que manda el anfitrión. `requiere_cambio_password=(usuario.password == "root")`. Si el anfitrión manda otro password, la bandera queda en `False`, así que el usuario nunca es obligado a cambiarlo y el anfitrión lo conoce **[C]**.
- No hay endpoint de reseteo de contraseña por admin en `usuarios.py` (solo existe `POST`) **[C]**.
- No hay código que envíe email o WhatsApp al crear Usuario **[C]**. `app\email_service.py` solo se usa en `recuperar_password`.

### D. Dónde se lee y se limpia `requiere_cambio_password`
- **Se lee:** `auth.py` L76, en `_completar_login`, y lo devuelve en `TokenResponse.usuario.requiere_cambio_password` (`schemas.py` L489, `bool`). También lo expone `GET /auth/me` (L111-114, `response_model=UsuarioResponse`). Aplica a `/login` y a `/login-correo`.
- **Se limpia (`False`):**
  - `PUT /auth/cambiar-password` (L121-127). Sin password actual, solo token y `new_password`, sin validación de longitud.
  - `POST /auth/verificar-codigo-reset` (L197-236, L229-230), recuperación por código de 6 dígitos.
- **Se pone en `True`:** solo en las dos creaciones de `jugadores.py` y en `usuarios.py` L65.
- El backend **no obliga** nada: el login con bandera `True` devuelve token normal (L54-80). El front es quien debe redirigir a cambiar contraseña **[C]** para el backend; que el front lo haga es **[H]**, no revisé el front.
- El valor por defecto de la columna es `False` (`models.py` L272). Los usuarios anteriores a esta columna o creados por SQL pueden tener `NULL` o `False` **[H]**.

## Casos límite y riesgos

| Caso | Qué pasa hoy |
|---|---|
| Mismo celular, distinto nombre | Se reutiliza el Usuario con su nombre anterior. El `Jugador.nombre` es el nuevo. No hay aviso de discrepancia. **[C]** |
| Mismo celular, distinto email | El email del Usuario se **reemplaza** por el nuevo. **[C]** |
| Capitán registrado por dos anfitriones en equipos de torneos distintos | Funciona. El mismo Usuario queda ligado a dos `Jugador`. Se bloquea solo si es el mismo `torneo_id`. **[C]** |
| Capitán de un anfitrión que además es anfitrión/árbitro | Conserva roles y se agrega "jugador". El login con rol `anfitrion` omite la verificación de equipo activo (`auth.py` L45). **[C]** |
| Usuario existente que nunca cambió "root" | Sigue con "root" y bandera `True`. No se le notifica. **[C]** |
| Usuario con `estatus=False` | Se reutiliza sin reactivar. Al capitán le saldrá "Usuario inactivo" en login (L41-42). **[C]** |
| Mismo celular en dos jugadores del mismo torneo | Segundo registro bloqueado con 400 (L83-87), pero solo para capitanes. Un no capitán no genera Usuario. **[C]** |
| Celular con formato distinto (espacios, "+52", guiones) | La comparación es exacta (L80). No hay normalización en `JugadorCreate.celular` (`schemas.py` L187, `Optional[str]` sin validación), así que puede crearse un Usuario duplicado "lógico" con otro texto. **[C]** que no hay normalización; que haya duplicados reales es **[H]**. |

## Problemas de seguridad (aparte)

1. **Contraseña inicial fija y conocida ("root") para todo capitán nuevo** (`jugadores.py` L100 y L404) **[C]**. Quien conozca el celular (nombre y teléfono de un capitán son datos que ve cualquier anfitrión) puede entrar mientras no cambie la clave. El límite de `5/minute` por IP en `/login` frena fuerza bruta, pero no el uso de la clave conocida.
2. **Toma de cuenta por sobrescritura de email** **[C]** en el código; la explotación es **[H]**. Un anfitrión (o un jugador con rol jugador que crea jugadores en su equipo, ya que `create_jugador` admite `ROL_JUGADOR`) puede registrar a alguien con el celular de otro Usuario y un email propio. Eso reemplaza el email (L92-93, L396-397, L430-431). Luego llama a `POST /auth/recuperar-password` con ese celular, recibe el código en su correo (`auth.py` L154-194) y fija una contraseña nueva con `/verificar-codigo-reset`. Esto también aplica a una cuenta con rol `anfitrion`. No se necesita conocer la contraseña actual.
3. **El `PUT /jugadores/{id}` cambia el `celular` del Usuario ligado** (L432-433) sin comprobar duplicados ni autorización sobre ese Usuario. Un anfitrión puede mover el celular de un Usuario compartido con otro torneo/anfitrión **[C]**.
4. **`/auth/cambiar-password` no pide la contraseña actual ni valida complejidad** (L121-127). Con un token robado se puede cambiar la clave **[C]**.
5. **Códigos de recuperación en memoria** (`_codigos_reset`, `auth.py` L151). Con varios workers o reinicios, el código puede no encontrarse, y cada proceso tiene su propio diccionario **[H]** (depende del despliegue). El código de 6 dígitos tiene 5 intentos/minuto por IP, sin límite por usuario **[C]**.
6. **Recuperación por email busca `.first()` sobre un email no único** (L168 y L210). `Usuario.email` no es `unique` (`models.py` L259), así que con emails repetidos el código llega a un Usuario arbitrario **[C]**. `login-correo` ya maneja el duplicado, la recuperación no.
7. **Sin aviso al usuario existente** cuando alguien lo registra, le agrega un rol o le cambia el email **[C]**.

## Qué solo se confirma con datos reales

- Cuántos usuarios siguen con "root" y la bandera en `True`.
- Si hay `NULL` en `requiere_cambio_password`, celulares con formato distinto o emails repetidos.
- Si hay Usuarios con más de un `Jugador` (capitanes en varios torneos).
- Si el front obliga al cambio de contraseña al recibir `requiere_cambio_password: true`.
- Si `get_db` revierte la sesión ante un 400 (no revisé `app\database.py`).

## Consultas SQL para correr a mano (PostgreSQL)

```sql
-- 1) Cuántos usuarios aún deben cambiar contraseña
SELECT COUNT(*) FILTER (WHERE requiere_cambio_password IS TRUE)  AS con_bandera,
       COUNT(*) FILTER (WHERE requiere_cambio_password IS FALSE) AS sin_bandera,
       COUNT(*) FILTER (WHERE requiere_cambio_password IS NULL)  AS nulos
FROM usuario;

-- 1b) Detalle de quiénes siguen con la bandera, con sus roles y equipos
SELECT u.id, u.celular, u.nombre, u.email, u.rol, u.estatus, u.fecha_creacion
FROM usuario u
WHERE u.requiere_cambio_password IS TRUE
ORDER BY u.fecha_creacion;

-- 2) Celulares (usuarios) ligados a más de un jugador
SELECT u.id, u.celular, u.nombre, u.rol, COUNT(j.id) AS num_jugadores,
       STRING_AGG(j.id::text || ' (equipo ' || j.equipo_id || ')', ', ') AS jugadores
FROM usuario u
JOIN jugador j ON j.usuario_id = u.id
GROUP BY u.id, u.celular, u.nombre, u.rol
HAVING COUNT(j.id) > 1
ORDER BY num_jugadores DESC;

-- 3) Usuarios con bandera True que además tienen rol anfitrion o arbitro (más riesgo)
SELECT id, celular, nombre, rol FROM usuario
WHERE requiere_cambio_password IS TRUE AND (rol LIKE '%anfitrion%' OR rol LIKE '%arbitro%');

-- 4) Emails repetidos entre usuarios (afecta recuperar-password)
SELECT lower(trim(email)) AS email, COUNT(*) AS n, STRING_AGG(celular, ', ') AS celulares
FROM usuario WHERE email IS NOT NULL AND trim(email) <> ''
GROUP BY lower(trim(email)) HAVING COUNT(*) > 1;

-- 5) Celulares que parecen el mismo número con distinto formato
SELECT regexp_replace(celular, '\D', '', 'g') AS solo_digitos, COUNT(*) AS n, STRING_AGG(celular, ' | ') AS variantes
FROM usuario GROUP BY 1 HAVING COUNT(*) > 1;
```
(La consulta 2 usa la tabla `jugador` por `Jugador.usuario_id`. Si el nombre real de las tablas difiere, `usuario` está confirmado en `models.py` L255; el de `jugador` no lo verifiqué.)

## Recomendaciones (no implementadas)

1. Para un Usuario existente, **no sobrescribir el email** si ya tiene uno distinto. Rechazar o ignorar el cambio, o exigir verificación. Cierra el riesgo 2.
2. Reemplazar la clave fija "root" por una contraseña aleatoria de un solo uso, entregada al usuario por WhatsApp/email, manteniendo `requiere_cambio_password=True`. Un flujo de verificación por código (el que pensabas como `/registro/...`) es la alternativa más segura, pero hoy no existe.
3. Si el Usuario existente tiene `requiere_cambio_password=True` y sigue con "root", mantener la bandera. Si ya la cambió, dejarla como está (comportamiento actual correcto). No resetear la contraseña al registrar un capitán existente.
4. Que el backend rechace con 403 todo endpoint salvo `/auth/cambiar-password` y `/auth/me` mientras la bandera esté en `True`, o confirmar que el front lo fuerza.
5. Quitar el cambio de `celular` y `email` de `update_jugador` (L426-433) para usuarios compartidos, o validar unicidad y devolver 400 en vez de 500.
6. Hacer `Usuario.email` único (o resolver duplicados en `recuperar_password`), normalizar celulares y pedir la contraseña actual en `/cambiar-password`.
