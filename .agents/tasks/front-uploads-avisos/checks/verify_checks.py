"""Checks con SQLite en memoria y boto3 simulado. Ejecutar: venv\\Scripts\\python.exe <este archivo>"""
import os, sys, types
os.environ["S3_BUCKET"] = "test-bucket"
os.environ["API_PUBLIC_URL"] = "https://api.example.test/"
sys.path.insert(0, os.getcwd())
from unittest import mock
from botocore.exceptions import ClientError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

from app.database import Base, get_db
from app import models
from app.auth import get_current_user
from app.main import app
from app.config import S3_URL_BASE, API_PUBLIC_URL

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
Base.metadata.create_all(engine)
Session = sessionmaker(bind=engine, autoflush=False)

class FakeS3:
    def __init__(self):
        self.objs, self.deleted, self.puts = {}, [], []
    def put_object(self, Bucket, Key, Body, ContentType=None):
        self.objs[Key] = (Body, ContentType); self.puts.append((Key, ContentType))
    def head_object(self, Bucket, Key):
        if Key not in self.objs:
            raise ClientError({"Error": {"Code": "404", "Message": "nf"}}, "HeadObject")
        return {}
    def delete_object(self, Bucket, Key):
        self.objs.pop(Key, None); self.deleted.append(Key)
s3 = FakeS3()
patcher = mock.patch("boto3.client", lambda *a, **k: s3); patcher.start()

def override_db():
    db = Session()
    try: yield db
    finally: db.close()
app.dependency_overrides[get_db] = override_db
cur = {}
app.dependency_overrides[get_current_user] = lambda: cur["u"]
def U(roles, anf): return types.SimpleNamespace(roles=roles, anfitrion_id=anf, id=1)
A = lambda: cur.__setitem__("u", U(["anfitrion"], 1))
B = lambda: cur.__setitem__("u", U(["anfitrion"], 2))
BOTH = lambda: cur.__setitem__("u", U(["anfitrion", "jugador"], 2))   # dueño de otro torneo
JUG = lambda: cur.__setitem__("u", U(["jugador"], None))

db = Session()
db.add_all([models.Anfitrion(id=1, nombre_completo="A"), models.Anfitrion(id=2, nombre_completo="B")]); db.commit()
ta = models.Torneo(nombre="TA", anfitrion_id=1); tb = models.Torneo(nombre="TB", anfitrion_id=2)
db.add_all([ta, tb]); db.commit(); TA, TB = ta.id, tb.id; db.close()

c = TestClient(app, follow_redirects=False)
ok = 0
def check(name, cond, extra=""):
    global ok
    if not cond:
        print("FAIL:", name, extra); sys.exit(1)
    ok += 1; print("ok  ", name)

JPG = b"\xff\xd8\xff\xe0" + b"0" * 100
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 100
WEBP = b"RIFF\x00\x00\x00\x00WEBPVP8 " + b"0" * 50

# ── Upload ──
A()
r = c.post("/uploads/imagen", files={"archivo": ("x.jpeg", JPG, "image/jpeg")}, data={"destino": "ubicaciones", "referencia_id": "45"})
check("upload 201", r.status_code == 201, r.text)
j = r.json()
check("upload key shape", j["key"].startswith("ubicaciones/45-") and j["key"].endswith(".jpg"), j)
check("upload url", j["url"] == f"https://api.example.test/{j['key']}" and API_PUBLIC_URL == "https://api.example.test", j)
check("upload content type", s3.puts[-1][1] == "image/jpeg")
r = c.post("/uploads/imagen", files={"archivo": ("x.bin", PNG, "application/octet-stream")}, data={"destino": "notas"})
check("png by magic, ext from format", r.status_code == 201 and r.json()["key"].startswith("notas/x-") and r.json()["key"].endswith(".png") and s3.puts[-1][1] == "image/png", r.text)
r = c.post("/uploads/imagen", files={"archivo": ("x.webp", WEBP, "image/webp")})
check("default destino general + webp", r.status_code == 201 and r.json()["key"].startswith("general/") and s3.puts[-1][1] == "image/webp", r.text)
n = len(s3.puts)
r = c.post("/uploads/imagen", files={"archivo": ("big.jpg", JPG + b"0" * (5 * 1024 * 1024), "image/jpeg")})
check("413 over 5MB", r.status_code == 413, r.text)
r = c.post("/uploads/imagen", files={"archivo": ("ok.jpg", JPG + b"0" * (5 * 1024 * 1024 - len(JPG)), "image/jpeg")})
check("exactly 5MB accepted", r.status_code == 201, r.text)
n = len(s3.puts)
for name, body in [("a.txt", b"hola"), ("a.png", b"MZ\x90\x00 exe"), ("a.jpg", b"not an image"), ("a.gif", b"GIF89a....")]:
    r = c.post("/uploads/imagen", files={"archivo": (name, body, "image/png")})
    check(f"415 {name}", r.status_code == 415, r.text)
check("nothing uploaded on 415", len(s3.puts) == n)
r = c.post("/uploads/imagen", data={"destino": "avisos"})
check("422 missing archivo", r.status_code == 422)
r = c.post("/uploads/imagen", files={"archivo": ("x.jpg", JPG, "image/jpeg")}, data={"destino": "x"})
check("422 bad destino", r.status_code == 422)
r = c.post("/uploads/imagen", files={"archivo": ("x.jpg", JPG, "image/jpeg")}, data={"referencia_id": "abc"})
check("422 bad referencia_id", r.status_code == 422)
JUG()
r = c.post("/uploads/imagen", files={"archivo": ("x.jpg", JPG, "image/jpeg")})
check("upload 403 for jugador", r.status_code == 403)

# ── Redirect publico / rutas ──
cur.pop("u")  # sin usuario: las rutas publicas no deben pedirlo
for carpeta in ("ubicaciones", "avisos", "notas", "general"):
    r = c.get(f"/{carpeta}/a-1b2c3d.jpg")
    check(f"redirect {carpeta}", r.status_code == 302 and r.headers["location"] == f"{S3_URL_BASE}/{carpeta}/a-1b2c3d.jpg", (r.status_code, r.headers))
check("redirect other folder not captured", c.get("/otra/a.jpg").status_code == 404)
check("redirect bad name 404", c.get("/ubicaciones/a%20b.jpg").status_code == 404)
r = c.get("/uploads/anything.jpg"); check("/uploads/x goes to StaticFiles (404, no redirect)", r.status_code == 404 and "location" not in r.headers)
app.dependency_overrides.pop(get_current_user)
r = c.get("/torneos"); check("/torneos not captured by redirect (auth required, no token)", r.status_code in (401, 403) and "location" not in r.headers, r.status_code)
app.dependency_overrides[get_current_user] = lambda: cur["u"]
cur["u"] = U(["anfitrion"], 1)
r = c.get("/torneos"); check("/torneos still works", r.status_code == 200, r.text)

# ── Ubicaciones ──
A()
base = f"/torneos/{TA}/ubicaciones"
r = c.post(base, json={"nombre": "G1"})
check("ubic POST sin foto", r.status_code == 201 and r.json()["foto"] is None and r.json()["imagen"] is None, r.text)
u1 = r.json()["id"]
r = c.post(base, json={"nombre": "G2", "foto": None}); check("ubic POST foto null", r.status_code == 201 and r.json()["foto"] is None)
s3.objs["ubicaciones/1-aaaaaa.jpg"] = (b"x", "image/jpeg"); s3.objs["ubicaciones/2-bbbbbb.jpg"] = (b"x", "image/jpeg")
s3.objs["avisos/9-cccccc.jpg"] = (b"x", "image/jpeg"); s3.objs["notas/9-dddddd.jpg"] = (b"x", "image/jpeg")
r = c.post(base, json={"nombre": "G3", "foto": "ubicaciones/1-aaaaaa.jpg"})
check("ubic POST foto valida", r.status_code == 201 and r.json()["foto"] == "ubicaciones/1-aaaaaa.jpg", r.text)
u3 = r.json()["id"]
check("ubic POST prefijo malo 422", c.post(base, json={"foto": "avisos/9-cccccc.jpg"}).status_code == 422)
check("ubic POST key inexistente 422", c.post(base, json={"foto": "ubicaciones/nope.jpg"}).status_code == 422)
check("ubic POST foto >255 422", c.post(base, json={"foto": "ubicaciones/" + "a" * 260}).status_code == 422)
r = c.get(base); check("ubic GET incluye foto", r.status_code == 200 and all("foto" in x for x in r.json()) and len(r.json()) == 3, r.text)
r = c.get(f"/torneos/{TA}"); check("GET /torneos/{id} ubicaciones[] con foto", r.status_code == 200 and all("foto" in x for x in r.json()["ubicaciones"]), r.text)
# PUT
r = c.put(f"{base}/{u3}", json={"nombre": "G3b"}); check("PUT sin foto conserva", r.json()["foto"] == "ubicaciones/1-aaaaaa.jpg" and r.json()["nombre"] == "G3b", r.text)
check("PUT prefijo malo 422", c.put(f"{base}/{u3}", json={"foto": "notas/9-dddddd.jpg"}).status_code == 422)
check("PUT key inexistente 422", c.put(f"{base}/{u3}", json={"foto": "ubicaciones/zzz.jpg"}).status_code == 422)
s3.deleted.clear()
r = c.put(f"{base}/{u3}", json={"foto": "ubicaciones/2-bbbbbb.jpg"})
check("PUT reemplaza y borra la vieja", r.json()["foto"] == "ubicaciones/2-bbbbbb.jpg" and s3.deleted == ["ubicaciones/1-aaaaaa.jpg"], (r.text, s3.deleted))
s3.deleted.clear()
# otra ubicacion comparte la key -> no se borra hasta la ultima
r = c.put(f"{base}/{u1}", json={"foto": "ubicaciones/2-bbbbbb.jpg"}); check("PUT misma key en otra ubic", r.status_code == 200 and s3.deleted == [])
r = c.put(f"{base}/{u3}", json={"foto": None}); check("PUT null borra foto, key compartida no se borra", r.json()["foto"] is None and s3.deleted == [], s3.deleted)
r = c.put(f"{base}/{u1}", json={"foto": None}); check("PUT null ultima referencia borra objeto", s3.deleted == ["ubicaciones/2-bbbbbb.jpg"], s3.deleted)
s3.objs["ubicaciones/3-eeeeee.jpg"] = (b"x", "image/jpeg"); s3.deleted.clear()
r = c.put(f"{base}/{u1}", json={"foto": "ubicaciones/3-eeeeee.jpg"})
r = c.delete(f"{base}/{u1}"); check("DELETE ubic 204 y borra objeto", r.status_code == 204 and s3.deleted == ["ubicaciones/3-eeeeee.jpg"], s3.deleted)
check("DELETE ubic inexistente 404", c.delete(f"{base}/99999").status_code == 404)
# helper de imagen
from app.routers.tournaments import _imagen_ubicacion
check("_imagen_ubicacion foto -> url publica", _imagen_ubicacion(types.SimpleNamespace(foto="ubicaciones/1-a.jpg", imagen="https://old")) == "https://api.example.test/ubicaciones/1-a.jpg")
check("_imagen_ubicacion sin foto -> imagen", _imagen_ubicacion(types.SimpleNamespace(foto=None, imagen="https://old")) == "https://old")
check("_imagen_ubicacion None", _imagen_ubicacion(None) is None)
# permisos ubicaciones: existente, sin cambios
B(); check("ubic POST otro anfitrion 403 (existente)", c.post(base, json={"nombre": "x"}).status_code == 403)

# ── Avisos / Informacion ──
for path, carpeta, lista, dmax in (("avisos", "avisos", "avisos", 2000), ("informacion", "notas", "informacion", 5000)):
    A(); b = f"/torneos/{TA}/{path}"
    r = c.get(b); check(f"{path} lista vacia 200", r.status_code == 200 and r.json() == {"torneo_id": TA, lista: []}, r.text)
    check(f"{path} GET torneo inexistente 404", c.get(f"/torneos/9999/{path}").json()["detail"] == "Torneo no encontrado")
    r = c.post(b, json={"descripcion": "uno"}); check(f"{path} orden auto 1", r.status_code == 201 and r.json()["orden"] == 1 and r.json()["titulo"] is None and r.json()["imagen_url"] is None, r.text)
    i1 = r.json()["id"]
    r = c.post(b, json={"descripcion": "dos", "titulo": "T"}); check(f"{path} orden auto 2", r.json()["orden"] == 2); i2 = r.json()["id"]
    r = c.post(b, json={"descripcion": "diez", "orden": 10}); check(f"{path} orden explicito", r.json()["orden"] == 10)
    r = c.post(b, json={"descripcion": "once"}); check(f"{path} orden tras 10 = 11", r.json()["orden"] == 11)
    r = c.post(b, json={"descripcion": "cero", "orden": 0}); i0 = r.json()["id"]
    r = c.get(b); check(f"{path} ordenado por orden, id", [x["orden"] for x in r.json()[lista]] == [0, 1, 2, 10, 11], r.text)
    r = c.post(b, json={"descripcion": "dup", "orden": 2}); r = c.get(b)
    check(f"{path} empate orden por id", [x["descripcion"] for x in r.json()[lista]][2:4] == ["dos", "dup"])
    for bad in ({"descripcion": ""}, {"descripcion": "x" * (dmax + 1)}, {"descripcion": "a", "titulo": "t" * 121},
                {"descripcion": "a", "imagen_url": "http://x.com/a.jpg"}, {"descripcion": "a", "imagen_url": "otra/a.jpg"},
                {"descripcion": "a", "imagen_url": "avisos/a.jpg" if carpeta == "notas" else "notas/a.jpg"},
                {"descripcion": "a", "imagen_url": "x" * 501}, {}):
        check(f"{path} POST 422 {str(bad)[:40]}", c.post(b, json=bad).status_code == 422)
    check(f"{path} descripcion max ok", c.post(b, json={"descripcion": "x" * dmax, "titulo": "t" * 120}).status_code == 201)
    check(f"{path} imagen key inexistente 422", c.post(b, json={"descripcion": "a", "imagen_url": f"{carpeta}/nope.jpg"}).status_code == 422)
    r = c.post(b, json={"descripcion": "a", "imagen_url": "https://cdn.example.com/a.jpg"}); check(f"{path} https aceptada sin S3", r.status_code == 201 and r.json()["imagen_url"].startswith("https://"), r.text)
    ih = r.json()["id"]
    k = f"{carpeta}/9-{'cccccc' if carpeta == 'avisos' else 'dddddd'}.jpg"
    r = c.post(b, json={"descripcion": "con img", "imagen_url": k}); check(f"{path} key valida", r.status_code == 201 and r.json()["imagen_url"] == k, r.text); ik = r.json()["id"]
    # PUT parcial
    r = c.put(f"{b}/{i2}", json={"descripcion": "nuevo"}); check(f"{path} PUT parcial conserva titulo/orden", r.json()["titulo"] == "T" and r.json()["orden"] == 2 and r.json()["descripcion"] == "nuevo" and r.json()["id"] == i2, r.text)
    r = c.put(f"{b}/{i2}", json={"titulo": None}); check(f"{path} PUT titulo null", r.json()["titulo"] is None and r.json()["descripcion"] == "nuevo")
    for bad in ({"descripcion": None}, {"orden": None}, {"descripcion": ""}):
        check(f"{path} PUT 422 {bad}", c.put(f"{b}/{i2}", json=bad).status_code == 422)
    check(f"{path} PUT imagen mala 422", c.put(f"{b}/{i2}", json={"imagen_url": f"{carpeta}/nope.jpg"}).status_code == 422)
    # huerfanos
    s3.deleted.clear()
    r = c.put(f"{b}/{i2}", json={"imagen_url": k}); check(f"{path} PUT pone imagen", r.json()["imagen_url"] == k and s3.deleted == [])
    r = c.put(f"{b}/{ik}", json={"imagen_url": None}); check(f"{path} PUT null quita imagen; key en uso por otro, no se borra", r.json()["imagen_url"] is None and s3.deleted == [], s3.deleted)
    r = c.put(f"{b}/{i2}", json={"imagen_url": None}); check(f"{path} PUT null ultima referencia borra objeto", r.json()["imagen_url"] is None and s3.deleted == [k], s3.deleted)
    check(f"{path} PUT de https no toca S3", c.put(f"{b}/{ih}", json={"imagen_url": None}).status_code == 200 and s3.deleted == [k])
    s3.objs[k] = (b"x", "image/jpeg"); s3.deleted.clear()
    c.put(f"{b}/{i2}", json={"imagen_url": k})
    r = c.delete(f"{b}/{i2}"); check(f"{path} DELETE 204 sin body, borra objeto", r.status_code == 204 and r.content == b"" and s3.deleted == [k], s3.deleted)
    check(f"{path} DELETE repetido 404", c.delete(f"{b}/{i2}").json()["detail"] in ("Aviso no encontrado", "Información no encontrada"))
    check(f"{path} PUT item inexistente 404", c.put(f"{b}/99999", json={"descripcion": "x"}).status_code == 404)
    check(f"{path} POST torneo inexistente 404", c.post(f"/torneos/9999/{path}", json={"descripcion": "x"}).json()["detail"] == "Torneo no encontrado")
    # item de otro torneo
    B(); rb = c.post(f"/torneos/{TB}/{path}", json={"descripcion": "de B"}); ib = rb.json()["id"]
    check(f"{path} B crea en su torneo", rb.status_code == 201 and rb.json()["orden"] == 1)
    A()
    check(f"{path} item de otro torneo -> 404 PUT", c.put(f"{b}/{ib}", json={"descripcion": "x"}).status_code == 404)
    check(f"{path} item de otro torneo -> 404 DELETE", c.delete(f"{b}/{ib}").status_code == 404)
    # propiedad estricta
    for who, name in ((B, "otro anfitrion"), (BOTH, "anfitrion+jugador de otro torneo")):
        who()
        check(f"{path} POST 403 {name}", c.post(b, json={"descripcion": "x"}).status_code == 403)
        check(f"{path} PUT 403 {name}", c.put(f"{b}/{i1}", json={"descripcion": "x"}).status_code == 403)
        check(f"{path} DELETE 403 {name}", c.delete(f"{b}/{i1}").status_code == 403)
    JUG()
    check(f"{path} GET jugador 200", c.get(b).status_code == 200)
    check(f"{path} POST jugador 403", c.post(b, json={"descripcion": "x"}).status_code == 403)
    BOTH(); check(f"{path} GET anfitrion+jugador 200", c.get(b).status_code == 200)
# ubicaciones de otro anfitrion+jugador: helper existente sin cambios (pasa)
BOTH(); check("helper existente _verificar_acceso_torneo sin cambios (BOTH pasa en ubicaciones)", c.post(base, json={"nombre": "legacy"}).status_code == 201)
# upload estricto sin anfitrion_id
cur["u"] = U(["anfitrion", "jugador"], None)
check("upload 403 sin anfitrion_id", c.post("/uploads/imagen", files={"archivo": ("x.jpg", JPG, "image/jpeg")}).status_code == 403)

# ── Existente: /imagen de ubicacion sigue con 400 ──
A()
r = c.post(base, json={"nombre": "L"}); ul = r.json()["id"]
r = c.post(f"{base}/{ul}/imagen", files={"imagen": ("a.gif", b"GIF89a", "image/gif")})
check("endpoint existente /imagen sigue 400", r.status_code == 400, r.text)
r = c.post(f"{base}/{ul}/imagen", files={"imagen": ("a.png", PNG, "image/png")})
check("endpoint existente /imagen sigue 200 y guarda imagen", r.status_code == 200 and r.json()["imagen"].startswith(S3_URL_BASE) and r.json()["foto"] is None, r.text)

# ── Borrar torneo con avisos/informacion ──
t3 = models.Torneo(nombre="TD", anfitrion_id=1); d = Session(); d.add(t3); d.commit(); TD = t3.id; d.close()
s3.objs["ubicaciones/7-fffff1.jpg"] = s3.objs["avisos/7-fffff2.jpg"] = s3.objs["notas/7-fffff3.jpg"] = (b"x", "image/jpeg")
check("setup ub", c.post(f"/torneos/{TD}/ubicaciones", json={"foto": "ubicaciones/7-fffff1.jpg"}).status_code == 201)
check("setup av", c.post(f"/torneos/{TD}/avisos", json={"descripcion": "a", "imagen_url": "avisos/7-fffff2.jpg"}).status_code == 201)
check("setup in", c.post(f"/torneos/{TD}/informacion", json={"descripcion": "a", "imagen_url": "notas/7-fffff3.jpg"}).status_code == 201)
s3.deleted.clear()
r = c.delete(f"/torneos/{TD}"); check("DELETE torneo 204", r.status_code == 204, r.text)
d = Session()
check("avisos/informacion/ubicaciones eliminados", d.query(models.TorneoAviso).filter_by(torneo_id=TD).count() == 0 and d.query(models.TorneoInformacion).filter_by(torneo_id=TD).count() == 0 and d.query(models.TorneoUbicacion).filter_by(torneo_id=TD).count() == 0)
check("objetos S3 del torneo borrados", sorted(s3.deleted) == ["avisos/7-fffff2.jpg", "notas/7-fffff3.jpg", "ubicaciones/7-fffff1.jpg"], s3.deleted)
d.close()
# torneo con equipos sigue con su 400 (guardas existentes)
d = Session(); d.add(models.Equipo(torneo_id=TA, nombre="E")); d.commit(); d.close()
check("delete torneo con equipos sigue 400", c.delete(f"/torneos/{TA}").status_code == 400)

# ── Rutas ──
paths = [(r.path, sorted(getattr(r, "methods", []) or [])) for r in app.routes]
names = [p for p, _ in paths]
check("POST /uploads/imagen antes del mount /uploads", names.index("/uploads/imagen") < names.index("/uploads"))
sigs = [(p, tuple(m)) for p, m in paths]
check("sin rutas duplicadas path+metodo", len(set((p, m) for p, ms in paths for m in ms)) == sum(len(ms) for _, ms in paths))
print("\nNEW ROUTES:")
for p, m in paths:
    if any(s in p for s in ("/avisos", "/informacion", "/uploads", "/ubicaciones/{nombre}", "/notas", "/general")) and "ubicaciones/{ubicacion_id}" not in p:
        print("  ", m, p)
print(f"\nALL {ok} CHECKS PASSED")

