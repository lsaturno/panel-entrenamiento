"""Prueba traer.py contra un Garmin simulado en esta computadora. No usa ninguna llave real ni internet.
Las respuestas usan los nombres de campos de la documentación oficial. Uso: python prueba_traer.py"""
import csv
import datetime as dt
import json
import os
import io
import struct
import subprocess
import sys
import tempfile
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

AQUI = Path(__file__).resolve().parent
sys.stdout.reconfigure(encoding="utf-8")
lee = lambda r: list(csv.DictReader(open(r, encoding="utf-8", newline="")))
EJ = AQUI / "datos-ejemplo"
corre = dt.date.today() - dt.date.fromisoformat(json.loads((EJ / "perfil.json").read_text(encoding="utf-8"))["actualizado"])
mueve = lambda f: str(dt.date.fromisoformat(f) + corre)
ACTS = [{**a, "fecha": mueve(a["fecha"])} for a in lee(EJ / "actividades.csv")][::-1]
DIAS = [{**d, "fecha": mueve(d["fecha"])} for d in lee(EJ / "dias.csv")]
TIPO = {"correr": "trail_running", "bici": "road_biking", "nadar": "lap_swimming", "fuerza": "strength_training", "otro": "yoga"}
modo, pedidos = {"m": "bien"}, []
num = lambda x: float(x) if x else None
FUE = [{**f, "fecha": mueve(f["fecha"])} for f in lee(EJ / "fuerza.csv")]


def archivo_fit():
    """Un entreno inventado de 6 km en formato FIT, con un campo de fabricante y un registro sin señal."""
    gr = lambda g: int(g * 2**31 / 180)
    d = struct.pack("<BBBHB", 0x60, 0, 0, 20, 4) + bytes([0, 4, 0x85, 1, 4, 0x85, 5, 4, 0x86, 78, 4, 0x86]) + bytes([1, 0, 2, 0])
    for i in range(601):
        lat = 0x7FFFFFFF if i == 300 else gr(9 + i / 10000)
        d += struct.pack("<BiiIIH", 0, lat, gr(-79.5 + (i % 50) / 9000), i * 1000, (520 + i // 10) * 5, 7)
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("1_ACTIVITY.fit", struct.pack("<BBHI4sH", 14, 32, 0, len(d), b".FIT", 0) + d + b"\0\0")
    return z.getvalue()


class Garmin(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def manda(self, codigo, cuerpo=None, **cab):
        b = b"" if cuerpo is None else cuerpo if isinstance(cuerpo, bytes) else (cuerpo if isinstance(cuerpo, str) else json.dumps(cuerpo)).encode()
        self.send_response(codigo)
        for k, v in cab.items():
            self.send_header(k.replace("_", "-"), v)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_POST(self):
        if modo["m"] == "desvio":
            return self.manda(302, Location="/robo")
        ok = self.headers["Authorization"] == "ApiKey llave-de-mentira" and self.path.endswith("/personal-api-key/token")
        self.manda(200, "ficha.de.mentira") if ok else self.manda(401)

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        pedidos.append(u.path)
        if self.headers["Authorization"] != "Bearer ficha.de.mentira":
            return self.manda(401)
        if modo["m"] == "lento" and pedidos.count(u.path) == 1 and "search" in u.path:
            return self.manda(429, Retry_After="1")
        if modo["m"] == "se_cae" and "hrv" in u.path:
            return self.manda(404)
        if "activityTypes" in u.path:
            return self.manda(200, [{"key": "running", "parent": None}, {"key": "trail_running", "parent": "running"}, {"key": "road_biking", "parent": "cycling"},
                                    {"key": "lap_swimming", "parent": "swimming"}, {"key": "strength_training", "parent": "fitness_equipment"}, {"key": "yoga", "parent": "fitness_equipment"}])
        if "search" in u.path:
            s = [a for a in ACTS if q["startDate"] <= a["fecha"] <= q["endDate"]]
            i, n = int(q["start"]), min(int(q["limit"]), 50)  # manda menos de lo pedido, a propósito
            return self.manda(200, [{"activityId": i + k, "activityName": a["nombre"], "startTimeLocal": f"{a['fecha']} {a['hora']}:00", "activityType": {"typeKey": TIPO[a["deporte"]]},
                                     "duration": num(a["minutos"]) * 60, "distance": num(a["km"]) * 1000 if a["km"] else 0.0, "averageHR": num(a["fc"]), "maxHR": num(a["fc_max"]),
                                     "elevationGain": num(a["subida_m"]), "activityTrainingLoad": num(a["carga"]), "startLatitude": 9.0 if a["deporte"] == "correr" else None,
                                     **{f"hrTimeInZone_{z}": float(a[f"z{z}"]) * 60 for z in range(1, 6)},
                                     "summarizedExerciseSets": [{"category": f["ejercicio"], "sets": int(f["series"]), "reps": int(f["reps"]), "duration": float(f["minutos"]) * 60000} for f in FUE if (f["fecha"], f["hora"]) == (a["fecha"], a["hora"])] or None} for k, a in enumerate(s[i:i + n])])
        if "sleep" in u.path:
            dias = (dt.date.fromisoformat(q["endDate"]) - dt.date.fromisoformat(q["startDate"])).days + 1
            if dias > 31:
                return self.manda(400)
            return self.manda(200, [{"calendarDate": d["fecha"], "sleepTimeSeconds": int(d["sueno_min"]) * 60 if d["sueno_min"] else None,
                                     "deepSleepSeconds": int(d["sueno_profundo"]) * 60, "remSleepSeconds": int(d["sueno_rem"]) * 60, "lightSleepSeconds": int(d["sueno_ligero"]) * 60,
                                     "sleepScores": {"overall": {"value": num(d["sueno_puntaje"])}}} for d in DIAS if q["startDate"] <= d["fecha"] <= q["endDate"]])
        if "hrv" in u.path:
            a, b = u.path.split("/")[-2:]
            s = [{"calendarDate": d["fecha"], "lastNightAvg": num(d["hrv"])} for d in DIAS if a <= d["fecha"] <= b]
            return self.manda(204) if modo["m"] == "sin_hrv" else self.manda(200, {"hrvSummaries": s})
        if "maxmet" in u.path:
            a, b = u.path.split("/")[-2:]
            return self.manda(200, [{"generic": {"calendarDate": d["fecha"], "vo2MaxPreciseValue": float(d["vo2"])}, "cycling": None} for d in DIAS if d["vo2"] and a <= d["fecha"] <= b])
        if "download" in u.path:
            return self.manda(404) if modo["m"] == "sin_ruta" else self.manda(200, archivo_fit())
        if "dailysummaries" in u.path:
            return self.manda(200, {"data": [{"calendarDate": d["fecha"], "heartRate": {"restingValue": num(d["fc_reposo"])}, "bodyBattery": {"maxValue": num(d["body_battery"])},
                                              "stress": {"avgLevel": num(d["estres"])}, "movement": {"steps": {"value": num(d["pasos"])}}} for d in DIAS if q["startDate"] <= d["fecha"] <= q["endDate"]]})
        self.manda(404)


srv = ThreadingHTTPServer(("127.0.0.1", 0), Garmin)
threading.Thread(target=srv.serve_forever, daemon=True).start()
tmp = Path(tempfile.mkdtemp())
fallos = 0


def corrida(m, llave="llave-de-mentira", base=None, datos="datos"):
    modo["m"] = m
    pedidos.clear()
    env = {**os.environ, "GARMIN_PERSONAL_API_BASE_URL": base or f"http://127.0.0.1:{srv.server_port}", "GARMIN_PERSONAL_API_KEY": llave, "USERPROFILE": str(tmp), "HOME": str(tmp)}
    r = subprocess.run([sys.executable, str(AQUI / "traer.py"), "--datos", str(tmp / datos), "--salida", str(tmp / "p.html")], env=env, capture_output=True, encoding="utf-8", stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout + r.stderr


def revisa(que, bien, detalle=""):
    global fallos
    fallos += not bien
    print("bien " if bien else "FALLA", que, "" if bien else detalle)


cod, txt = corrida("bien")
print(txt)
revisa("baja todo y arma el panel", cod == 0 and (tmp / "p.html").exists(), txt)
D = tmp / "datos"
desde = str(dt.date.today() - dt.timedelta(364))
val = lambda x: float(x) if x not in ("", None) else None
esp = sorted((a for a in ACTS if a["fecha"] >= desde), key=lambda a: (a["fecha"], a["hora"]))
got = lee(D / "actividades.csv")
revisa("los entrenos son idénticos a los enviados", len(esp) == len(got) and all(a[c] == b[c] for a, b in zip(esp, got) for c in ("fecha", "hora", "deporte", "nombre"))
       and all(val(a[c]) == val(b[c]) or (c == "minutos" and abs(val(a[c]) - val(b[c])) < .01) for a, b in zip(esp, got) for c in ("minutos", "km", "fc", "fc_max", "subida_m", "carga", "z1", "z2", "z3", "z4", "z5")))
como = lambda l: sorted(tuple(f.values()) for f in l)
revisa("los ejercicios de fuerza son idénticos a los enviados", como(f for f in FUE if f["fecha"] >= desde) == como(lee(D / "fuerza.csv")))
r = json.loads((D / "ruta.json").read_text(encoding="utf-8"))["puntos"]
revisa("la ruta queda sin coordenadas y sin los extremos", len(r) == 240 and min(x for x, _, _ in r) == 0 and max(max(x, y) for x, y, _ in r) == 1000 and r[-1][2] == 50 and "79.5" not in (D / "ruta.json").read_text(encoding="utf-8"), str(r[:2] + r[-2:]))
esp = [d for d in DIAS if d["fecha"] >= desde]
got = lee(D / "dias.csv")
revisa("sueño, HRV y pulso son idénticos a los enviados", len(esp) == len(got) and all(val(a[c]) == val(b[c]) for a, b in zip(esp, got) for c in a if c != "fecha"))

pf = json.loads((D / "perfil.json").read_text(encoding="utf-8"))
pf.update(nombre="Prueba", metas=[{"nombre": "Mi carrera", "fecha": str(dt.date.today() + dt.timedelta(90)), "km": 42.195, "meta": "3:45:00"}])
(D / "perfil.json").write_text(json.dumps(pf), encoding="utf-8")
(D / "molestias.csv").write_text(f"fecha,zona,intensidad,nota\n{dt.date.today()},Rodilla,2,\n", encoding="utf-8")
foto = lambda: {f.name: f.read_bytes() for f in D.iterdir()}
cod, txt = corrida("lento")
revisa("si Garmin pide ir despacio, espera y termina", cod == 0 and "más despacio" in txt, txt)
revisa("al actualizar conserva la carrera y las molestias", json.loads((D / "perfil.json").read_text(encoding="utf-8"))["metas"] == pf["metas"] and b"Rodilla" in foto()["molestias.csv"])

antes = foto()
for que, args, busca in (("se cae a la mitad", {"m": "se_cae"}, "404"), ("deja de mandar HRV", {"m": "sin_hrv"}, "dejó de mandar"), ("llave mala", {"m": "bien", "llave": "llave-vencida"}, "no aceptó"),
                         ("desvío a otra dirección", {"m": "desvio"}, "302"), ("dirección que no es Garmin", {"m": "bien", "base": "https://garmin.com.ejemplo.test"}, "no apunta"), ("sin llave", {"m": "bien", "llave": ""}, "no hay llave")):
    cod, txt = corrida(**args)
    revisa(f"{que}: avisa y no toca los datos", cod != 0 and busca in txt and foto() == antes and "Traceback" not in txt and "vencida\n" not in txt.replace("vencida, ", ""), txt)
cod, txt = corrida("sin_hrv", datos="nuevo")
revisa("un reloj sin HRV igual arma su panel", cod == 0, txt)
cod, txt = corrida("sin_ruta", datos="otro")
revisa("si la ruta falla, el panel sale sin ella", cod == 0 and "sigo sin él" in txt and not (tmp / "otro" / "ruta.json").exists(), txt)
srv.shutdown()
print(f"{fallos} fallas" if fallos else "Todo bien")
sys.exit(bool(fallos))
