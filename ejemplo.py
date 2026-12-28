"""Crea datos-ejemplo/: un corredor inventado, para ver el panel sin conectar nada. Ningún dato es de una persona real.
Uso: python ejemplo.py"""
import csv
import datetime as dt
import json
import math
import random
from pathlib import Path

random.seed(27)
OTRO = random.Random(28)  # aparte, para no mover los datos que ya estaban
SALIDA = Path(__file__).resolve().parent / "datos-ejemplo"
SALIDA.mkdir(exist_ok=True)
HOY = dt.date(2026, 12, 28)
N = 371

# día de la semana -> sesiones (deporte, nombre, km o minutos, minutos por km, carga por minuto, pulso)
PLAN = {
    1: ("correr", "Intervalos", 9.5, 5.15, 1.75, 161),
    2: ("bici", "Bici suave", 50, None, 0.75, 128),
    3: ("correr", "Rodaje suave", 8, 6.05, 1.0, 142),
    4: ("fuerza", "Fuerza", 45, None, 0.5, 112),
    5: ("correr", "Tempo", 11, 5.55, 1.6, 158),
    6: ("correr", "Fondo largo", 17, 6.0, 1.2, 149),
}
acts, carga_dia, fuerza = [], {}, []
ZONAS = {"Intervalos": (22, 30, 14, 22, 12), "Tempo": (14, 30, 24, 28, 4), "Rodaje suave": (38, 54, 8, 0, 0), "Fondo largo": (26, 60, 13, 1, 0), "Bici suave": (62, 36, 2, 0, 0), "Fuerza": (84, 14, 2, 0, 0)}
RUTINAS = ((("SQUAT", 4, 8), ("LUNGE", 3, 10), ("DEADLIFT", 3, 8), ("CALF_RAISE", 4, 15), ("PLANK", 3, 1)),
           (("SQUAT", 3, 10), ("HIP_RAISE", 4, 10), ("PUSH_UP", 3, 12), ("ROW", 3, 10), ("CALF_RAISE", 3, 15), ("CRUNCH", 3, 15)))
for i in range(N - 1, -1, -1):
    d = HOY - dt.timedelta(i)
    sem = (d - dt.timedelta(d.weekday())).toordinal() // 7
    p = PLAN.get(d.weekday())
    # bloques de 3 semanas de subida y 1 de descarga, con un parón en verano
    f = [0.9, 1.0, 1.12, 0.68][sem % 4] * (0.72 + 0.28 * min(1, (N - i) / 200))
    if dt.date(2026, 7, 6) <= d <= dt.date(2026, 7, 26):
        f *= 0.4
    if i < 8:
        f = 1.2
    if not p or random.random() < (0.12 if i > 8 else 0):
        continue
    dep, nom, cant, ritmo, cpm, fc = p
    if dep == "correr":
        km = round(cant * f * random.uniform(0.95, 1.05), 2)
        mejora = 1 + 0.05 * i / N
        mins = round(km * ritmo * mejora * random.uniform(0.98, 1.02), 1)
    else:
        mins = round(cant * random.uniform(0.85, 1.15), 1)
        km = round(mins * 0.42, 1) if dep == "bici" else ""
    c = round(mins * cpm)
    carga_dia[d] = carga_dia.get(d, 0) + c
    hora = "05:%02d" % random.randint(20, 55)
    zs = [max(0, z + (OTRO.uniform(-4, 4) if z else 0)) for z in ZONAS[nom]]
    if dep == "fuerza":
        fuerza += [[d, hora, e, s, s * r, round(s * OTRO.uniform(.6, 1.1), 1)] for e, s, r in RUTINAS[sem % 2]]
    acts.append([d, hora, dep, nom, mins, km, fc + random.randint(-4, 4),
                 fc + random.randint(16, 26), random.randint(15, 90) if dep != "fuerza" else "", c] + [round(mins * z / sum(zs), 1) for z in zs])

dias, fatiga = [], 40.0
for i in range(N - 1, -1, -1):
    d = HOY - dt.timedelta(i)
    ayer = carga_dia.get(d - dt.timedelta(1), 0)
    fatiga += (ayer - fatiga) / 5
    z = (fatiga - 60) / 30
    sue = 447 + random.gauss(0, 30) - (35 if d.weekday() in (1, 5) else 0)
    hrv = 58 - 2.2 * z + 2.5 * math.sin(i / 23) + random.gauss(0, 3)
    rep = 49 + 1.0 * z + random.gauss(0, 1.1)
    if i == 0:
        sue, hrv, rep = 371, 55, 51
    if i == 1:
        sue = 402
    bb = max(25, min(98, 35 + sue / 9 + (hrv - 55)))
    dias.append([d, round(sue), round(max(35, min(97, sue / 5.6 + random.gauss(0, 4)))), round(hrv), round(rep), round(bb),
                 round(30 + 5 * z + random.gauss(0, 4)), "" if i == 0 else round(9000 + ayer * 40 + random.gauss(0, 1500))])
    prof, rem = round(sue * OTRO.uniform(.13, .21)), round(sue * OTRO.uniform(.17, .25))
    corrio = any(a[0] == d and a[2] == "correr" for a in acts)
    dias[-1] += [prof, rem, round(sue) - prof - rem, round(49.2 + 3.1 * (1 - i / N) + .5 * math.sin(i / 17) + OTRO.gauss(0, .15), 1) if corrio else ""]

mol = []
for i in range(27, -1, -1):
    d = HOY - dt.timedelta(i)
    v = {"Pantorrilla izq.": 0, "Rodilla der.": 0}
    if 17 <= i <= 21:
        v["Rodilla der."] = [1, 2, 3, 2, 1][i - 17]
    if i <= 4:
        v["Pantorrilla izq."] = [3, 2, 2, 1, 1][i]
    mol += [[d, z, n, ""] for z, n in v.items()]


def guarda(nombre, cab, filas):
    with open(SALIDA / nombre, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cab)
        w.writerows(filas)


guarda("actividades.csv", "fecha hora deporte nombre minutos km fc fc_max subida_m carga z1 z2 z3 z4 z5".split(), acts)
guarda("fuerza.csv", "fecha hora ejercicio series reps minutos".split(), fuerza)
# una ruta que no existe: una curva cerrada con ondas
punto = lambda k: (math.cos(k) * (1 + .22 * math.sin(3 * k) + .1 * math.cos(5 * k)), .72 * math.sin(k) * (1 + .18 * math.cos(2 * k) + .08 * math.sin(7 * k)))
curva = [punto(.35 + 5.7 * i / 239) for i in range(240)]
x0, y0 = min(p[0] for p in curva), min(p[1] for p in curva)
lado = max(max(p[0] for p in curva) - x0, max(p[1] for p in curva) - y0)
fondo = [a for a in acts if a[2] == "correr"][-1]
(SALIDA / "ruta.json").write_text(json.dumps({"fecha": str(fondo[0]), "hora": fondo[1], "puntos": [[round((x - x0) / lado * 1000), round((y - y0) / lado * 1000), round(38 + 30 * math.sin(i / 38) + 9 * math.sin(i / 9))] for i, (x, y) in enumerate(curva)]}), encoding="utf-8")
guarda("dias.csv", "fecha sueno_min sueno_puntaje hrv fc_reposo body_battery estres pasos sueno_profundo sueno_rem sueno_ligero vo2".split(), dias)
guarda("molestias.csv", "fecha zona intensidad nota".split(), mol)
(SALIDA / "perfil.json").write_text(json.dumps({
    "ejemplo": True, "actualizado": str(HOY), "nombre": "Dani", "objetivo": "Bajar de 3:45 en el maratón", "lema": "A romperla en 2027",
    "fuente": "Garmin", "reloj": "Forerunner 965", "sueno_meta_h": 8,
    "metas": [
        {"nombre": "Maratón de ejemplo", "fecha": "2027-05-16", "km": 42.195, "meta": "3:45:00", "mejor": "3:58:10", "principal": True},
        {"nombre": "Media de ejemplo", "fecha": "2027-03-07", "km": 21.0975, "meta": "1:46:00"},
    ],
}, ensure_ascii=False, indent=2), encoding="utf-8")
print(len(acts), "entrenos,", len(dias), "días")
