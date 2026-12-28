"""Baja tus datos de Garmin con tu llave personal oficial y arma el panel. Solo Python, sin instalar nada.
  python traer.py --llave     guarda tu llave (la pegas aquí, no en el chat)
  python traer.py             baja un año y crea mi-panel.html
  python traer.py --dias 90   baja menos días
Solo lee: no puede cambiar nada en Garmin. Tus datos quedan en esta computadora, en la carpeta datos/."""
import argparse
import csv
import datetime as dt
import getpass
import http.client
import io
import json
import math
import os
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
# misma ubicación que usa el cliente oficial de Garmin: fuera del proyecto, para que nunca se suba a git
LLAVE = Path.home() / ".config" / "garmin" / "connect-personal-api-key"
PAGINA = "https://connect.garmin.com/app/settings/personalApiToken"
BASE = os.environ.get("GARMIN_PERSONAL_API_BASE_URL", "https://personal.connectapi.garmin.com").rstrip("/")
YO = f'{Path(sys.executable).stem} "{Path(__file__).resolve()}"'  # cómo se llama este programa en esta computadora (python o python3)
COL_ACT = "fecha hora deporte nombre minutos km fc fc_max subida_m carga z1 z2 z3 z4 z5".split()
COL_DIA = "fecha sueno_min sueno_puntaje hrv fc_reposo body_battery estres pasos sueno_profundo sueno_rem sueno_ligero vo2".split()
COL_FUE = "fecha hora ejercicio series reps minutos".split()
ESPERAS = (5, 20, 60)
for _s in (sys.stdout, sys.stderr):
    _s.reconfigure(encoding="utf-8")


def alto(texto):
    sys.exit(f"ERROR  {texto}\nNo se cambió ningún dato.")


class SinDesvios(urllib.request.HTTPRedirectHandler):
    """La llave solo viaja a Garmin: si el servidor manda a otra dirección, no se sigue."""
    def redirect_request(self, *a, **k):
        return None


ABRE = urllib.request.build_opener(SinDesvios)


def pide(ruta, permiso, metodo="GET", crudo=False, **params):
    url = f"{BASE}{ruta}" + (f"?{urllib.parse.urlencode(params)}" if params else "")
    for intento in range(len(ESPERAS) + 1):
        espera = ESPERAS[min(intento, len(ESPERAS) - 1)]
        try:
            req = urllib.request.Request(url, method=metodo, headers={"User-Agent": "panel-entrenamiento/1.0", "Authorization": permiso, "Accept": "application/json" if metodo == "GET" and not crudo else "*/*"})
            with ABRE.open(req, timeout=60) as r:
                b = r.read()
                return b if crudo else b.decode("utf-8")
        except urllib.error.HTTPError as e:
            if e.code in (401, 403) and metodo == "POST":
                alto(f"Garmin no aceptó la llave. Puede estar vencida, borrada o mal copiada.\nCrea otra en {PAGINA} y guárdala con: {YO} --llave")
            if e.code != 429 and e.code < 500:
                alto(f"Garmin respondió {e.code} en {ruta}")
            motivo = "Garmin pide ir más despacio" if e.code == 429 else f"Garmin respondió {e.code}"
            pausa = e.headers.get("Retry-After") or ""
            if pausa.isdigit():
                espera = int(pausa)
        except (OSError, http.client.HTTPException) as e:
            if "CERTIFICATE_VERIFY_FAILED" in str(e):
                alto("Python no pudo comprobar que el sitio es Garmin. En Mac: abre Aplicaciones, Python, y ejecuta 'Install Certificates.command'.")
            motivo = "No hay conexión con Garmin"
        if intento == len(ESPERAS) or espera > 300:
            alto(f"{motivo}. Prueba más tarde.")
        print(f"  {motivo}; espero {espera} segundos...")
        time.sleep(espera)


def trae(ficha, ruta, **params):
    texto = pide(ruta, f"Bearer {ficha}", **params)
    if not texto.strip():
        return None
    try:
        return json.loads(texto)
    except ValueError:
        alto(f"Garmin mandó una respuesta que no se entiende en {ruta}")


def lista(x, ruta, campo=None):
    if x is None:
        return []
    if campo and isinstance(x, dict):
        x = x.get(campo) or []
    if not isinstance(x, list):
        alto(f"Garmin cambió el formato de {ruta}. Hay que actualizar traer.py.")
    return x


def tramos(desde, hasta, n):
    while desde <= hasta:
        fin = min(desde + dt.timedelta(n - 1), hasta)
        yield desde, fin
        desde = fin + dt.timedelta(1)


def hay_teclado():
    if os.name != "nt":
        return sys.stdin.isatty()
    import ctypes  # en Windows isatty() dice que sí aunque no haya nadie, y el programa se quedaría colgado
    import msvcrt
    try:
        return bool(ctypes.windll.kernel32.GetConsoleMode(ctypes.c_void_p(msvcrt.get_osfhandle(sys.stdin.fileno())), ctypes.byref(ctypes.c_ulong())))
    except (OSError, ValueError):
        return False


def guarda_llave():
    if not hay_teclado():
        alto("Esto se corre en tu terminal, no desde el chat: la llave es como una contraseña.")
    print(f"1. Abre {PAGINA}\n2. Crea la llave y cópiala (Garmin la muestra una sola vez).\n3. Pégala aquí y presiona Enter. No se va a ver en la pantalla: es normal.")
    k = getpass.getpass("Llave: ").strip()
    if len(k) < 10 or any(c.isspace() for c in k) or not k.isascii():
        alto("Eso no parece una llave completa. Cópiala otra vez.")
    LLAVE.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(LLAVE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(k)
    if os.name == "posix":
        LLAVE.chmod(0o600)
    print(f"Guardada en {LLAVE}\nListo. Vuelve al chat y dile a Claude: ya la guardé")


def red(x, n=0):
    """Número o vacío. Un dato que falta nunca se vuelve 0."""
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return ""
    return round(x) if n == 0 else round(x, n)


def positivo(x, n=0):
    return red(x, n) if isinstance(x, (int, float)) and x > 0 else ""


def deporte(clave, padres):
    familia, k = [], clave
    while k and k not in familia:
        familia.append(k)
        k = padres.get(k)
    for nuestro, suyos in (("correr", {"running"}), ("bici", {"cycling"}), ("nadar", {"swimming"}), ("fuerza", {"strength_training"})):
        if suyos & set(familia):
            return nuestro
    return "otro"


def baja_actividades(ficha, desde, hoy):
    ruta = "/activity-service/activity/activityTypes/simple"
    padres = {t["key"]: t.get("parent") for t in lista(trae(ficha, ruta), ruta) if t.get("key")}
    ruta, filas, vistos, inicio = "/activitylist-service/activities/search/activities", [], set(), 0
    fuerza, ruta_de = [], None
    while True:
        pag = lista(trae(ficha, ruta, start=inicio, limit=99, startDate=desde, endDate=hoy), ruta)
        nuevas = [a for a in pag if a.get("activityId") not in vistos]
        if not nuevas:
            break
        inicio += len(pag)
        for a in nuevas:
            vistos.add(a.get("activityId"))
            cuando, seg = str(a.get("startTimeLocal") or ""), a.get("duration")
            if len(cuando) < 16 or not seg:
                print("  Se saltó una actividad sin fecha o sin duración.")
                continue
            m = a.get("distance")
            filas.append([cuando[:10], cuando[11:16], deporte((a.get("activityType") or {}).get("typeKey"), padres), " ".join(str(a.get("activityName") or "").split()),
                          round(seg / 60, 2), positivo(m / 1000 if m else None, 3), positivo(a.get("averageHR")), positivo(a.get("maxHR")), red(a.get("elevationGain")), red(a.get("activityTrainingLoad"))]
                         + [red(z / 60 if isinstance(z, (int, float)) else None, 1) for z in (a.get(f"hrTimeInZone_{i}") for i in range(1, 6))])
            f = filas[-1]
            if f[2] == "fuerza":
                for e in a.get("summarizedExerciseSets") or []:
                    if e.get("category") and e.get("sets"):
                        fuerza.append([f[0], f[1], e["category"], red(e["sets"]), positivo(e.get("reps")), positivo((e.get("duration") or 0) / 60000, 1)])
            if f[2] == "correr" and a.get("startLatitude") is not None and (m or 0) >= 3000 and (not ruta_de or f[:2] > ruta_de[1][:2]):
                ruta_de = (a["activityId"], f)
    return sorted(filas, key=lambda f: (f[0], f[1])), sorted(fuerza), ruta_de


def lee_fit(b):
    """Del archivo del reloj (formato FIT) saca, segundo a segundo: latitud, longitud, metros recorridos y altura."""
    pos, fin, defs, puntos = b[0], b[0] + struct.unpack_from("<I", b, 4)[0], {}, []
    while pos < fin:
        h = b[pos]
        pos += 1
        if not h & 0x80 and h & 0x40:  # definición: qué campos trae cada tipo de registro
            orden = ">" if b[pos + 1] else "<"
            msg, n = struct.unpack_from(orden + "HB", b, pos + 2)
            pos += 5
            campos = [(b[pos + 3 * i], b[pos + 3 * i + 1]) for i in range(n)]
            pos += 3 * n
            if h & 0x20:
                campos += [(-1, b[pos + 1 + 3 * i + 1]) for i in range(b[pos])]
                pos += 1 + 3 * b[pos]
            defs[h & 15] = (orden, msg, campos)
            continue
        orden, msg, campos = defs[(h >> 5) & 3 if h & 0x80 else h & 15]
        v = {}
        for num, tam in campos:
            if msg == 20 and num in (0, 1, 2, 5, 78):
                v[num] = struct.unpack_from(orden + {0: "i", 1: "i", 2: "H", 5: "I", 78: "I"}[num], b, pos)[0]
            pos += tam
        if v.get(0, 0x7FFFFFFF) != 0x7FFFFFFF and v.get(1, 0x7FFFFFFF) != 0x7FFFFFFF and v.get(5, 0xFFFFFFFF) != 0xFFFFFFFF:
            alt = v[78] / 5 - 500 if v.get(78, 0xFFFFFFFF) != 0xFFFFFFFF else v[2] / 5 - 500 if v.get(2, 0xFFFF) != 0xFFFF else None
            puntos.append((v[0] * 180 / 2**31, v[1] * 180 / 2**31, v[5] / 100, alt))
    return puntos


def forma(puntos, quita=500, n=240):
    """Solo el dibujo: sin coordenadas y sin los primeros ni los últimos 500 metros, para no mostrar dónde vives."""
    if not puntos:
        return []
    total = puntos[-1][2]
    p = [x for x in puntos if quita <= x[2] <= total - quita]
    if len(p) < 20:
        return []
    p = [p[round(i * (len(p) - 1) / (n - 1))] for i in range(n)] if len(p) > n else p
    c = math.cos(math.radians(p[0][0]))
    xs, ys = [x[1] * c for x in p], [-x[0] for x in p]
    lado = max(max(xs) - min(xs), max(ys) - min(ys)) or 1
    base = min((x[3] for x in p if x[3] is not None), default=0)
    return [[round((x - min(xs)) / lado * 1000), round((y - min(ys)) / lado * 1000), None if q[3] is None else round(q[3] - base)] for x, y, q in zip(xs, ys, p)]


def baja_ruta(ficha, ruta_de):
    """La ruta es un adorno: si falla, el panel sigue sin ella."""
    try:
        z = zipfile.ZipFile(io.BytesIO(pide(f"/download-service/files/activity/{ruta_de[0]}", f"Bearer {ficha}", crudo=True)))
        f, p = ruta_de[1], forma(lee_fit(z.read(next(x for x in z.namelist() if x.lower().endswith(".fit")))))
        return {"fecha": f[0], "hora": f[1], "puntos": p} if p else None
    except (SystemExit, zipfile.BadZipFile, StopIteration, struct.error, KeyError, IndexError):
        print("  No se pudo bajar el dibujo de tu última ruta; sigo sin él.")


def baja_dias(ficha, desde, hoy):
    dias = {}

    def pon(fecha, **campos):
        if fecha and str(desde) <= str(fecha)[:10] <= str(hoy):
            dias.setdefault(str(fecha)[:10], {}).update({k: v for k, v in campos.items() if v != ""})

    ruta = "/sleep-service/sleep/dailySleepSummariesByDate"
    for a, b in tramos(desde, hoy, 31):  # máximo de Garmin: 31 días
        for d in lista(trae(ficha, ruta, startDate=a, endDate=b), ruta):
            s = d.get("sleepTimeSeconds")
            total = (d.get("sleepScores") or {}).get("overall")
            pon(d.get("calendarDate"), sueno_min=positivo(s / 60 if s else None), sueno_puntaje=positivo(total.get("value") if isinstance(total, dict) else None),
                **({k: red(d[c] / 60) for k, c in (("sueno_profundo", "deepSleepSeconds"), ("sueno_rem", "remSleepSeconds"), ("sueno_ligero", "lightSleepSeconds")) if isinstance(d.get(c), (int, float))} if s else {}))
    for a, b in tramos(desde, hoy, 31):
        ruta = f"/hrv-service/hrv/daily/{a}/{b}"
        for d in lista(trae(ficha, ruta), ruta, "hrvSummaries"):
            pon(d.get("calendarDate"), hrv=positivo(d.get("lastNightAvg")))
    ruta = "/usersummary-service/v2/dailysummaries"
    for a, b in tramos(desde, hoy, 90):  # máximo de Garmin: 1 año
        for d in lista(trae(ficha, ruta, startDate=a, endDate=b), ruta, "data"):
            g = lambda x, y: (d.get(x) or {}).get(y)
            pon(d.get("calendarDate"), fc_reposo=positivo(g("heartRate", "restingValue")), body_battery=positivo(g("bodyBattery", "maxValue")),
                estres=positivo(g("stress", "avgLevel")), pasos=positivo((g("movement", "steps") or {}).get("value")))
    for a, b in tramos(desde, hoy, 365):
        ruta = f"/metrics-service/metrics/maxmet/daily/{a}/{b}"
        for d in lista(trae(ficha, ruta), ruta):
            g = d.get("generic") or {}
            pon(g.get("calendarDate"), vo2=positivo(g.get("vo2MaxPreciseValue") or g.get("vo2MaxValue"), 1))
    return [[f] + [dias[f].get(c, "") for c in COL_DIA[1:]] for f in sorted(dias) if dias[f]]


def tenia(ruta):
    """Cuántos datos hay por columna, para no pisar un archivo bueno con uno vacío."""
    if not ruta.exists():
        return {}
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        filas = list(csv.DictReader(f))
    return {c: sum(bool(x.get(c)) for x in filas) for c in (filas[0] if filas else [])}


def escribe(ruta, texto):
    tmp = ruta.with_name(ruta.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="") as f:  # write_text(newline=) no existe en el Python 3.9 de las Mac
        f.write(texto)
    os.replace(tmp, ruta)


def como_csv(cab, filas):
    b = io.StringIO()
    csv.writer(b).writerows([cab] + filas)
    return b.getvalue()


def main():
    p = argparse.ArgumentParser(description="Baja tus datos de Garmin y arma tu panel.")
    p.add_argument("--llave", action="store_true", help="guardar la llave personal de Garmin")
    p.add_argument("--dias", type=int, default=365, help="cuántos días bajar (365 si no dices nada)")
    p.add_argument("--datos", type=Path, default=AQUI / "datos", help=argparse.SUPPRESS)
    p.add_argument("--salida", type=Path, default=AQUI / "mi-panel.html", help=argparse.SUPPRESS)
    o = p.parse_args()
    if o.llave:
        return guarda_llave()
    if not 28 <= o.dias <= 1500:
        alto("--dias va de 28 a 1500")
    u = urllib.parse.urlparse(BASE)
    if not (u.scheme == "https" and (u.hostname or "").endswith((".garmin.com", ".garmin.cn"))) and u.hostname != "127.0.0.1":
        alto("GARMIN_PERSONAL_API_BASE_URL no apunta a Garmin. La llave no se manda a otro sitio.")
    llave = os.environ.get("GARMIN_PERSONAL_API_KEY", "").strip() or (LLAVE.read_text(encoding="utf-8-sig").strip() if LLAVE.exists() else "")
    if not llave:
        alto(f"Todavía no hay llave. La persona la guarda en su terminal con: {YO} --llave")
    perfil_r = o.datos / "perfil.json"
    try:
        perfil = json.loads(perfil_r.read_text(encoding="utf-8-sig")) if perfil_r.exists() else {}
    except ValueError as e:
        alto(f"perfil.json tiene un error de escritura: {e}")
    if perfil.get("ejemplo"):
        alto(f"{o.datos} tiene los datos del corredor inventado. Usa otra carpeta.")

    hoy = dt.date.today()
    desde = hoy - dt.timedelta(o.dias - 1)
    print("Conectando con Garmin...")
    ficha = pide("/personalapitoken-service/personal-api/personal-api-key/token", f"ApiKey {llave}", "POST").strip().strip('"')
    print("Bajando entrenos...")
    acts, fuerza, ruta_de = baja_actividades(ficha, desde, hoy)
    print("Bajando sueño, HRV, pulso y VO2 máx...")
    dias = baja_dias(ficha, desde, hoy)
    if not acts and not dias:
        alto("Garmin contestó, pero sin ningún dato en esas fechas.")
    dibujo = baja_ruta(ficha, ruta_de) if ruta_de else None
    for nombre, cab, filas in (("actividades.csv", COL_ACT, acts), ("dias.csv", COL_DIA, dias)):
        antes = tenia(o.datos / nombre)
        for i, c in enumerate(cab):
            if antes.get(c, 0) >= 5 and not any(f[i] != "" for f in filas):
                alto(f"Garmin dejó de mandar '{c}', que antes sí llegaba. Guardé lo anterior como estaba.")

    o.datos.mkdir(parents=True, exist_ok=True)
    escribe(o.datos / "actividades.csv", como_csv(COL_ACT, acts))
    escribe(o.datos / "dias.csv", como_csv(COL_DIA, dias))
    escribe(o.datos / "fuerza.csv", como_csv(COL_FUE, fuerza))
    if dibujo:
        escribe(o.datos / "ruta.json", json.dumps(dibujo))
    perfil = {"nombre": "", "sueno_meta_h": 8, "metas": [], **perfil, "fuente": "Garmin", "actualizado": str(hoy)}
    escribe(perfil_r, json.dumps(perfil, ensure_ascii=False, indent=2))

    n = lambda filas, i: sum(f[i] != "" for f in filas)
    correr = [f for f in acts if f[2] == "correr"]
    mes = str(hoy - dt.timedelta(27))
    print(f"\nCompara esto con Garmin Connect, del {desde} al {hoy}:")
    print(f"  Entrenos: {len(acts)} ({len(correr)} corriendo); en los últimos 28 días, {sum(f[0] >= mes for f in acts)}")
    print(f"  Km corriendo: {sum(f[5] or 0 for f in correr):,.1f} en total, {sum(f[5] or 0 for f in correr if f[0] >= mes):,.1f} en los últimos 28 días")
    print(f"  Con carga: {n(acts, 9)} de {len(acts)}")
    print(f"  Noches con sueño: {n(dias, 1)}, con HRV: {n(dias, 3)}. Días con pulso en reposo: {n(dias, 4)}")
    print(f"  Con fases del sueño: {n(dias, 8)}. Días con VO2 máx: {n(dias, 11)}. Entrenos con zonas de pulso: {n(acts, 10)}\n")
    if not perfil["metas"]:
        print("Sin carrera en datos/perfil.json. Está bien si la persona dijo que no tiene; si no le has preguntado, pregúntale.\n")
    sys.stdout.flush()
    sys.exit(subprocess.run([sys.executable, str(AQUI / "armar.py"), str(o.datos), str(o.salida)]).returncode)


if __name__ == "__main__":
    main()
