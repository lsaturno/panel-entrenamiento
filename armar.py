"""Arma panel.html con los archivos de una carpeta de datos. Solo Python, sin instalar nada y sin internet.
Uso: python armar.py [carpeta de datos] [archivo de salida]
Formato de los datos: LEEME.md. Lo que falte se esconde; nunca se rellena con un número inventado."""
import base64
import csv
import datetime as dt
import json
import statistics as st
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
MESES = "ene feb mar abr may jun jul ago sep oct nov dic".split()
# qué trabaja cada ejercicio de Garmin: principales (cuentan 1 por serie) y de apoyo (media)
MUSCULOS = {k: tuple(tuple(x.split()) for x in v.split("/")) for k, v in {
    "BENCH_PRESS": "pecho/triceps hombros", "PUSH_UP": "pecho/triceps hombros", "FLYE": "pecho/hombros", "TRICEPS_EXTENSION": "triceps/", "SHOULDER_PRESS": "hombros/triceps",
    "LATERAL_RAISE": "hombros/", "SHOULDER_STABILITY": "hombros/", "PULL_UP": "dorsales/biceps antebrazos", "ROW": "dorsales/trapecio biceps", "SHRUG": "trapecio/", "CURL": "biceps/antebrazos",
    "CARRY": "antebrazos/trapecio abdomen", "SQUAT": "cuadriceps gluteos/isquios", "LUNGE": "cuadriceps gluteos/isquios", "DEADLIFT": "isquios gluteos/lumbar", "HIP_RAISE": "gluteos/isquios",
    "HIP_STABILITY": "gluteos/", "HIP_SWING": "gluteos/isquios", "LEG_CURL": "isquios/", "CALF_RAISE": "pantorrillas/", "PLYO": "cuadriceps pantorrillas/gluteos", "OLYMPIC_LIFT": "cuadriceps gluteos/trapecio hombros",
    "HYPEREXTENSION": "lumbar/gluteos", "CORE": "abdomen/oblicuos", "CRUNCH": "abdomen/", "SIT_UP": "abdomen/", "LEG_RAISE": "abdomen/", "PLANK": "abdomen/oblicuos", "CHOP": "oblicuos/abdomen"}.items()}
DEPORTES = {"correr", "bici", "nadar", "fuerza", "otro"}
errores, avisos = [], []
for _s in (sys.stdout, sys.stderr):
    _s.reconfigure(encoding="utf-8")


def lee_csv(ruta, obligatorias, textos=()):
    if not ruta.exists():
        return []
    filas = []
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        r = csv.DictReader(f)
        faltan = [c for c in obligatorias if c not in (r.fieldnames or [])]
        if faltan:
            errores.append(f"{ruta.name}: faltan las columnas {', '.join(faltan)}")
            return []
        for n, fila in enumerate(r, 2):
            o = {}
            for k, v in fila.items():
                v = (v or "").strip() if isinstance(v, str) else ""
                if k is None:
                    errores.append(f"{ruta.name} línea {n}: hay más celdas que columnas")
                elif k == "fecha":
                    try:
                        o[k] = dt.date.fromisoformat(v)
                    except ValueError:
                        errores.append(f"{ruta.name} línea {n}: fecha '{v}' (va AAAA-MM-DD)")
                elif k in textos:
                    o[k] = v
                elif v == "":
                    o[k] = None
                else:
                    try:
                        o[k] = float(v)
                    except ValueError:
                        errores.append(f"{ruta.name} línea {n}: {k} = '{v}' no es un número")
            for k in obligatorias:
                if o.get(k) in (None, "") and k != "fecha":
                    errores.append(f"{ruta.name} línea {n}: falta {k}")
            filas.append(o)
    return filas


def seg(t):
    if not t:
        return None
    try:
        p = [int(x) for x in str(t).split(":")]
        return p[0] * 3600 + p[1] * 60 + (p[2] if len(p) > 2 else 0)
    except (ValueError, IndexError):
        errores.append(f"perfil.json: tiempo '{t}' (va H:MM:SS)")


def ritmo(s):
    s = round(s)
    return f"{s // 60}:{s % 60:02d}"


def hm(m):
    m = round(m)
    return f"{m // 60} h {m % 60:02d}"


def fecha(d):
    return f"{d.day} {MESES[d.month - 1]}"


def num(x):
    return f"{x:,.1f}".rstrip("0").rstrip(".") if x % 1 else f"{x:,.0f}"


def lunes(d):
    return d - dt.timedelta(d.weekday())


def veces(n, uno, varios):
    return f"{n} {uno if n == 1 else varios}"


def main():
    datos = Path(sys.argv[1]) if len(sys.argv) > 1 else AQUI / "datos-ejemplo"
    salida = Path(sys.argv[2]) if len(sys.argv) > 2 else AQUI / "panel.html"
    if not (datos / "perfil.json").exists():
        sys.exit(f"ERROR  no existe {datos / 'perfil.json'}")
    perfil = json.loads((datos / "perfil.json").read_text(encoding="utf-8-sig"))
    acts = lee_csv(datos / "actividades.csv", ["fecha", "deporte", "minutos"], ("hora", "deporte", "nombre"))
    dias = lee_csv(datos / "dias.csv", ["fecha"])
    mol = lee_csv(datos / "molestias.csv", ["fecha", "zona", "intensidad"], ("zona", "nota"))
    fuerza = lee_csv(datos / "fuerza.csv", ["fecha", "ejercicio", "series"], ("hora", "ejercicio"))
    try:
        ruta = json.loads((datos / "ruta.json").read_text(encoding="utf-8-sig")) if (datos / "ruta.json").exists() else None
    except ValueError:
        errores.append("ruta.json está dañado: bórralo y vuelve a correr traer.py")
    try:
        # si alguien reescribe el perfil y pierde la fecha, vale el último día con datos
        hoy = dt.date.fromisoformat(perfil["actualizado"]) if perfil.get("actualizado") else max(f["fecha"] for f in acts + dias if f.get("fecha"))
    except (TypeError, ValueError):
        sys.exit("ERROR  perfil.json: 'actualizado' va como AAAA-MM-DD")
    metas = []
    for g in perfil.get("metas", []):
        try:
            metas.append({**g, "f": dt.date.fromisoformat(g["fecha"]), "seg": seg(g.get("meta")), "mejorSeg": seg(g.get("mejor"))})
        except (KeyError, ValueError):
            errores.append(f"perfil.json: la meta '{g.get('nombre', '?')}' necesita fecha AAAA-MM-DD")
    vistos = set()
    for a in acts:
        if a.get("deporte") not in DEPORTES:
            errores.append(f"actividades.csv: deporte '{a.get('deporte')}' (usa {', '.join(sorted(DEPORTES))})")
        k = (a.get("fecha"), a.get("hora"), a.get("minutos"))
        if k in vistos:
            avisos.append(f"entreno repetido el {k[0]}: revisa que no esté dos veces")
        vistos.add(k)
        if a.get("fecha") and a["fecha"] > hoy:
            errores.append(f"actividades.csv: {a['fecha']} es una fecha futura")
    if len({d.get("fecha") for d in dias}) != len(dias):
        errores.append("dias.csv: hay un día repetido")
    if errores:
        for e in dict.fromkeys(errores):
            print("ERROR ", e)
        sys.exit("No se armó nada. Corrige los datos, no la plantilla.")
    for a in acts:
        a["ritmo"] = a["minutos"] * 60 / a["km"] if a["deporte"] == "correr" and a.get("km") else None
        if a["ritmo"] and not 150 <= a["ritmo"] <= 1500:
            avisos.append(f"{a['fecha']}, {a.get('nombre') or 'correr'}: {num(a['km'])} km en {round(a['minutos'])} min no cuadra. Corrige la distancia en Garmin; mientras, no muestro su ritmo.")
            a["ritmo"] = None
    for a in dict.fromkeys(avisos):
        print("REVISA", a)

    acts.sort(key=lambda a: (a["fecha"], a.get("hora") or ""))
    dias.sort(key=lambda d: d["fecha"])
    por_dia = {d["fecha"]: d for d in dias}
    hoy_d = por_dia.get(hoy, {})
    metas = sorted((g for g in metas if g["f"] >= hoy), key=lambda g: g["f"])
    princ = next((g for g in metas if g.get("principal")), metas[0] if metas else None)
    atras = lambda n: hoy - dt.timedelta(n)

    # ---------- carga: promedio diario de 7 días contra el de 28
    carga = {}
    for a in acts:
        if a.get("carga") is not None:
            carga[a["fecha"]] = carga.get(a["fecha"], 0) + a["carga"]
    curva = []
    if carga and (hoy - min(carga)).days >= 28:
        prom = lambda f, n: sum(carga.get(f - dt.timedelta(k), 0) for k in range(n)) / n
        f = max(min(carga) + dt.timedelta(27), atras(180))
        while f <= hoy:
            curva.append({"d": str(f), "a": round(prom(f, 7), 1), "c": round(prom(f, 28), 1), "l": round(carga.get(f, 0))})
            f += dt.timedelta(1)
    razon = curva[-1]["a"] / curva[-1]["c"] if curva and curva[-1]["c"] else None

    # ---------- rango normal: promedio y desviación de los 60 días anteriores a hoy
    # el mínimo evita que alguien muy estable reciba una alarma por un solo latido
    def banda(campo, piso):
        v = [d[campo] for d in dias if atras(60) <= d["fecha"] < hoy and d.get(campo) is not None]
        return (st.mean(v), max(st.stdev(v), piso(st.mean(v)))) if len(v) >= 14 else None

    def media(campo, n):
        v = [d[campo] for d in dias if d["fecha"] > atras(n) and d.get(campo) is not None]
        return st.mean(v) if v else None

    bandas = {"hrv": banda("hrv", lambda m: m * .06), "fc_reposo": banda("fc_reposo", lambda m: 2)}
    # tendencia: una semana corrida fuera de lo tuyo pesa aunque hoy salga bien
    semana = {}
    for campo, sube in (("hrv", -1), ("fc_reposo", 1)):
        m7, b = media(campo, 7), bandas[campo]
        malas = sum((d[campo] - b[0]) * sube > 0 for d in dias if d["fecha"] > atras(7) and d.get(campo) is not None) if b else 0
        if m7 and b and malas >= 5 and (m7 - b[0]) * sube > b[1] * .6:
            semana[campo] = f"Promedio de 7 días: {m7:.0f}. En 60 días: {b[0]:.0f}. Ya no es una noche suelta: baja la intensidad unos días."
    factores = []

    def factor(id, nombre, valor, txt, ref, estado, lectura, lo, hi):
        ancho = hi - lo
        factores.append(dict(id=id, nombre=nombre, txt=txt, ref=ref, estado=estado, lectura=lectura, v=valor, lo=lo, hi=hi,
                             min=min(lo - ancho, valor), max=max(hi + ancho, valor)))

    v, b = hoy_d.get("hrv"), bandas["hrv"]
    if v is not None and b:
        z = (v - b[0]) / b[1]
        e = "bien" if v >= round(b[0] - b[1]) else "mal" if z < -2 else "ojo"
        e = "ojo" if e == "bien" and "hrv" in semana else e
        factor("hrv", "HRV de anoche", v, f"{v:.0f} ms", f"lo tuyo: {b[0] - b[1]:.0f} a {b[0] + b[1]:.0f}", e,
               "Baja toda la semana" if "hrv" in semana and e != "mal" else {"bien": "En tu rango" if z <= 1 else "Por encima de tu rango", "ojo": "Por debajo de tu rango", "mal": "Muy por debajo de tu rango"}[e], round(b[0] - b[1]), round(b[0] + b[1]))
    v, b = hoy_d.get("fc_reposo"), bandas["fc_reposo"]
    if v is not None and b:
        z = (v - b[0]) / b[1]
        e = "bien" if v <= round(b[0] + b[1]) else "mal" if z > 2 else "ojo"
        e = "ojo" if e == "bien" and "fc_reposo" in semana else e
        factor("fc", "Pulso en reposo", v, f"{v:.0f} ppm", f"lo tuyo: {b[0] - b[1]:.0f} a {b[0] + b[1]:.0f}", e,
               "Alto toda la semana" if "fc_reposo" in semana and e != "mal" else {"bien": "En tu rango" if z >= -1 else "Más bajo que tu rango", "ojo": "Más alto que tu rango", "mal": "Mucho más alto que tu rango"}[e], round(b[0] - b[1]), round(b[0] + b[1]))
    meta_s = float(perfil.get("sueno_meta_h") or 8) * 60
    v = hoy_d.get("sueno_min")
    if v is not None:
        e = "mal" if v < meta_s * .7 else "ojo" if v < meta_s * .9 else "bien"
        factor("sueno", "Sueño de anoche", v, hm(v), f"tu meta: {num(meta_s / 60)} h", e,
               {"bien": "Cerca de tu meta o más", "ojo": f"Te faltaron {hm(meta_s - v)}", "mal": f"Te faltaron {hm(meta_s - v)}"}[e], meta_s * .9, meta_s * 1.15)
    if razon is not None:
        e = "mal" if razon > 1.5 else "ojo" if razon > 1.3 else "bien"
        factor("carga", "Carga de 7 días", razon, f"{razon:.2f}", "contra tus 28 días", e,
               {"bien": "Subiendo, dentro de lo normal" if razon > 1.15 else "Pareja con lo que venías haciendo" if razon >= .8 else "Más suave que lo que venías haciendo", "ojo": "Subiste rápido", "mal": "Subiste muy rápido"}[e], .8, 1.3)

    # ---------- molestias de los últimos 28 días
    mol = [m for m in mol if atras(27) <= m["fecha"] <= hoy]
    zonas = {}
    for m in mol:
        zonas.setdefault(m["zona"], {})[m["fecha"]] = m["intensidad"]
    zonas = {z: v for z, v in zonas.items() if any(v.values())}
    peor = max(((v[hoy], z) for z, v in zonas.items() if v.get(hoy)), default=None)
    if peor and peor[0] >= 3:
        factores.append(dict(id="mol", nombre=peor[1], txt=f"{num(peor[0])} de 10", ref="la anotaste hoy", estado="mal" if peor[0] >= 5 else "ojo",
                             lectura="Molestia fuerte" if peor[0] >= 5 else "Molestia leve", v=peor[0], lo=0, hi=2, min=0, max=10))
    est = [f["estado"] for f in factores]
    fuera = [f for f in factores if f["estado"] != "bien"]
    nivel = None
    if len(factores) >= 2:
        nivel = "mal" if est.count("mal") >= 2 or (peor and peor[0] >= 5) else "ojo" if est.count("mal") or est.count("ojo") >= 2 else "bien"

    # ---------- semanas y carreras a pie
    corridas = [a for a in acts if a["deporte"] == "correr" and a.get("km")]
    semanas = []
    if corridas:
        f = max(lunes(corridas[0]["fecha"]), lunes(hoy) - dt.timedelta(7 * 15))
        while f <= hoy:
            c = [a["km"] for a in corridas if lunes(a["fecha"]) == f]
            semanas.append({"d": str(f), "km": round(sum(c), 1), "fondo": round(max(c, default=0), 1), "n": len(c), "curso": f == lunes(hoy) and hoy.weekday() < 6})
            f += dt.timedelta(7)
    cerradas = [s for s in semanas if not s["curso"]]
    suma = lambda desde, hasta, campo, lista: sum(a.get(campo) or 0 for a in lista if desde <= a["fecha"] <= hasta)
    siete = {"km": round(suma(atras(6), hoy, "km", corridas), 1), "kmAntes": round(suma(atras(13), atras(7), "km", corridas), 1),
             "min": round(suma(atras(6), hoy, "minutos", acts)), "n": sum(a["fecha"] >= atras(6) for a in acts),
             "dias": [{"d": str(atras(k)), "min": round(suma(atras(k), atras(k), "minutos", acts)),
                       "que": ", ".join(a.get("nombre") or a["deporte"] for a in acts if a["fecha"] == atras(k))} for k in range(6, -1, -1)]}

    # ---------- fases hasta la carrera principal
    fases = []
    if princ:
        if perfil.get("fases"):
            fases = [{**x, "sugerida": False} for x in perfil["fases"]]
        else:
            fin, quedan = princ["f"], max(1, -(-((princ["f"] - hoy).days + 1) // 7))
            for nom, n in (("Descarga", 2 if (princ.get("km") or 0) > 30 else 1), ("Específica", 4), ("Construcción", 6), ("Base", 999)):
                n = min(n, quedan)
                if n <= 0:
                    break
                quedan -= n
                ini = hoy if quedan <= 0 else fin - dt.timedelta(7 * n - 1)
                fases.insert(0, {"nombre": nom, "desde": str(ini), "hasta": str(fin), "sugerida": True})
                fin = ini - dt.timedelta(1)
    fase = next((x["nombre"] for x in fases if x["desde"] <= str(hoy) <= x["hasta"]), None)

    # ---------- zonas de pulso corriendo, fases del sueño, VO2 máx y ruta
    zfc, conz = [0] * 5, [a for a in acts if a["deporte"] == "correr" and a["fecha"] > atras(28) and a.get("z1") is not None]
    for a in conz:
        zfc = [t + (a.get(f"z{i}") or 0) for i, t in enumerate(zfc, 1)]
    zonas_fc = {"min": [round(x) for x in zfc], "n": len(conz)} if sum(zfc) >= 1 else None
    con_fases = [d for d in dias if d["fecha"] > atras(28) and all(d.get(f"sueno_{k}") is not None for k in ("profundo", "rem", "ligero"))]
    tres = lambda l: [round(st.mean(d[f"sueno_{k}"] for d in l)) for k in ("profundo", "rem", "ligero")]
    suenof = {"d": str(con_fases[-1]["fecha"]), "ult": tres(con_fases[-1:]), "media": tres(con_fases), "n": len(con_fases)} if len(con_fases) >= 7 else None
    vo2 = [{"d": str(d["fecha"]), "v": d["vo2"]} for d in dias if d["fecha"] > atras(365) and d.get("vo2")]
    dib = None
    if ruta and len(ruta.get("puntos") or []) >= 20:
        a = next((a for a in acts if str(a["fecha"]) == ruta.get("fecha") and (a.get("hora") or "") == (ruta.get("hora") or "")), None)
        dib = {"p": ruta["puntos"], "a": a} if a else None

    # ---------- fuerza: el cuerpo solo se enciende con series de verdad. Una "serie" de 40 minutos es el reloj sin tocar
    ses28 = sum(a["deporte"] == "fuerza" and a["fecha"] > atras(28) for a in acts)
    por_ses, musculos, sirven = {}, {}, 0
    for e in fuerza:
        if atras(28) < e["fecha"] <= hoy:
            por_ses.setdefault((e["fecha"], e.get("hora")), []).append(e)
    for l in por_ses.values():
        n = sum(e["series"] for e in l)
        l = [e for e in l if e["ejercicio"] in MUSCULOS]
        if n < 3 or not l or sum(e.get("minutos") or 0 for e in l) / sum(e["series"] for e in l) > 5:
            continue
        sirven += 1
        for e in l:
            for peso, grupo in zip((1, .5), MUSCULOS[e["ejercicio"]]):
                for m in grupo:
                    musculos[m] = musculos.get(m, 0) + e["series"] * peso
    cuerpo = {"ses": ses28, "sirven": sirven, "m": musculos} if ses28 else None

    ritmos = None
    if princ and princ["seg"] and princ.get("km"):
        rm = princ["seg"] / princ["km"]
        rec = [a for a in corridas if a["fecha"] > atras(28)]
        rapidos = [a for a in rec if a["ritmo"] and a["ritmo"] <= rm + 5]
        ritmos = {"meta": ritmo(rm), "metaSeg": round(rm), "mejor": ritmo(princ["mejorSeg"] / princ["km"]) if princ["mejorSeg"] else None,
                  "dif": round(princ["mejorSeg"] / princ["km"] - rm) if princ["mejorSeg"] else None,
                  "kmRapidos": round(sum(a["km"] for a in rapidos), 1), "nRapidos": len(rapidos), "km28": round(sum(a["km"] for a in rec), 1)}

    # ---------- frases de arranque y "qué vigilar"
    F, V = {}, {k: [] for k in ("hoy", "carrera", "entrenos", "cuerpo")}
    ojo = lambda p, prio, t, d: V[p].append((prio, {"t": t, "d": d}))
    if nivel:
        cuenta = f"{len(factores) - len(fuera)} de {len(factores)} señales en orden."
        F["hoy"] = {"a": {"bien": "Tu cuerpo está listo.", "ojo": "Hoy baja un cambio.", "mal": "Hoy toca descansar."}[nivel], "b": cuenta}
    elif acts:
        F["hoy"] = {"a": f"Llevas {num(siete['km'])} km en 7 días." if siete["km"] else f"{veces(siete['n'], 'entreno', 'entrenos')} en 7 días.", "b": ""}
    textos = {"hrv": "Una noche suelta no dice mucho. Si sigue baja dos o tres días, cambia lo fuerte por algo suave.",
              "fc": "Puede ser cansancio, calor, alcohol o que te vas a enfermar. Mira si mañana vuelve a su sitio.",
              "sueno": "Es lo más fácil de arreglar de esta lista. Acuéstate antes hoy, sobre todo si mañana toca algo fuerte.",
              "carga": "Tus últimos 7 días pesan bastante más que tu promedio de 28. Mantén la próxima semana igual o más suave.",
              "mol": "Si sube mientras entrenas, corta ahí. Si no baja en una semana, que te la vea un profesional."}
    titulos = {"hrv": "HRV baja", "fc": "Pulso en reposo alto", "sueno": "Dormiste poco", "carga": "Subiste rápido la carga"}
    for id, campo, tit in (("hrv", "hrv", "HRV baja toda la semana"), ("fc", "fc_reposo", "Pulso en reposo alto toda la semana")):
        if campo in semana:
            titulos[id], textos[id] = tit, semana[campo]
    for x in fuera:
        ojo("hoy", (2 if x["estado"] == "mal" else 1) + (x["id"] in ("mol", "carga")) * .5, titulos.get(x["id"], f"{x['nombre']}: {x['txt']}"), textos[x["id"]])

    if princ:
        faltan = (princ["f"] - hoy).days
        F["carrera"] = {"a": f"Faltan {faltan} días." if faltan > 1 else "Mañana es el día." if faltan == 1 else "Hoy es el día.",
                        "b": f"Tu meta pide {ritmos['meta']} por km." if ritmos else ""}
    elif semanas:
        F["carrera"] = {"a": "Sin carrera por ahora.", "b": "Tu base también cuenta." if perfil.get("objetivo") else "Si te apuntas a una, dile a Claude cuál es."}
    if princ and princ.get("km") and 14 < faltan <= 112 and corridas:
        largo = max((a["km"] for a in corridas if a["fecha"] > atras(84)), default=0)
        if largo < princ["km"] / 2:
            ojo("carrera", 3, "Tu fondo está lejos de la carrera", f"El más largo en 12 semanas fue de {num(round(largo, 1))} km y la carrera es de {num(princ['km'])}. Quedan {faltan} días: revisa con tu coach cómo llegar.")
    if len(cerradas) >= 5:
        ult, prev = cerradas[-1]["km"], max(s["km"] for s in cerradas[-5:-1])
        if prev and ult > prev * 1.15:
            ojo("carrera", 2, "Tu última semana fue la más alta del mes", f"{num(ult)} km, un {round((ult / prev - 1) * 100)} % más que la mayor de las 4 anteriores ({num(prev)}). Repite ese volumen o baja antes de volver a subir.")
        if cerradas[-1]["n"] >= 3 and cerradas[-1]["fondo"] > ult * .4:
            ojo("carrera", 1, f"El fondo fue el {round(cerradas[-1]['fondo'] / ult * 100)} % de la semana", "Pesa mucho sobre el total. Reparte más kilómetros en los otros días.")
        pr = st.mean(s["km"] for s in cerradas[-4:])
        if all(s["km"] > pr * .85 for s in cerradas[-4:]):
            ojo("carrera", 1, "Cuatro semanas seguidas sin bajar", "Una semana más suave cada 3 o 4 ayuda a asimilar lo que hiciste.")
    if ritmos and ritmos["dif"] and ritmos["dif"] > 0:
        ojo("carrera", .5, f"Te faltan {ritmos['dif']} segundos por km", f"De tu mejor marca ({ritmos['mejor']}) a tu meta ({ritmos['meta']}). En 28 días hiciste {num(ritmos['kmRapidos'])} km en entrenos a ese ritmo o más rápido.")

    if acts:
        m28 = [a for a in acts if a["fecha"] > atras(28)]
        F["entrenos"] = {"a": f"{veces(len(m28), 'entreno', 'entrenos')} en 28 días.",
                         "b": "" if razon is None else "La carga va pareja." if .8 <= razon <= 1.15 else "La carga viene subiendo." if 1.15 < razon <= 1.3 else "La carga viene bajando." if razon < .8 else "La carga subió rápido."}
        con = {a["fecha"] for a in acts}
        racha = next(k for k in range(400) if atras(k) not in con)
        hasta = ""
        if racha == 0:
            racha, hasta = next(k for k in range(1, 400) if atras(k) not in con) - 1, " hasta ayer"
        if racha >= 6:
            ojo("entrenos", 1.5, f"{racha} días seguidos entrenando{hasta}", "Un día libre también es parte del plan.")
        if razon and razon > 1.3:
            ojo("entrenos", 2, "La línea de 7 días se separó de la de 28", f"Va en {razon:.2f} veces. Cuando pasa de 1.3 conviene que las líneas se vuelvan a juntar antes de subir más.")
        if razon and razon < .8:
            ojo("entrenos", 1, "Vienes entrenando menos", "Si fue a propósito, bien. Si no, vuelve poco a poco y no de golpe.")
        if not any(a["deporte"] == "fuerza" for a in m28) and any(a["deporte"] == "fuerza" for a in acts):
            ojo("entrenos", 1, "Sin fuerza en 28 días", "Antes la hacías. Puede que falte registrarla en el reloj.")

    noches = [d["sueno_min"] for d in dias if d["fecha"] > atras(28) and d.get("sueno_min") is not None]
    if noches:
        F["cuerpo"] = {"a": f"Duermes {hm(st.mean(noches))}.", "b": f"Tu meta es {num(meta_s / 60)} h."}
        cortas = sum(n < 390 for n in noches)
        if cortas >= 5:
            ojo("cuerpo", 1.5, f"{cortas} noches de menos de 6 h 30", "En los últimos 28 días. Tu cuerpo asimila el entreno mientras duermes.")
    elif any(d.get("hrv") is not None for d in dias):
        F["cuerpo"] = {"a": "Así viene tu cuerpo.", "b": ""}
    elif cuerpo and not zonas:
        F["cuerpo"] = {"a": "Tu fuerza, músculo por músculo.", "b": ""}
    elif zonas:
        F["cuerpo"] = {"a": "Tus molestias, día a día.", "b": ""}
    for campo, tit in (("hrv", "HRV baja toda la semana"), ("fc_reposo", "Pulso en reposo alto toda la semana")):
        if campo in semana:
            ojo("cuerpo", 2, tit, semana[campo])
    for z, v in zonas.items():
        r = [x for f, x in v.items() if f > atras(5)]
        a = [x for f, x in v.items() if atras(12) < f <= atras(5)]
        if r and max(r) >= 2 and st.mean(r) > (st.mean(a) if a else 0) + 1:
            ojo("cuerpo", 2.5, f"{z} va subiendo", f"Llegó a {num(max(r))} de 10 en los últimos 5 días. Lo importante es la tendencia, no un día suelto.")
    vig = {k: [x for _, x in sorted(l, key=lambda q: -q[0])[:3]] for k, l in V.items()}

    corto = lambda a: {"d": str(a["fecha"]), "dep": a["deporte"], "n": a.get("nombre") or a["deporte"].capitalize(), "min": round(a["minutos"]), "km": a.get("km"),
                       "r": ritmo(a["ritmo"]) if a["ritmo"] else None, "fc": a.get("fc"), "c": a.get("carga"), "s": a.get("subida_m")}
    D = {
        "hoy": str(hoy), "ejemplo": bool(perfil.get("ejemplo")), "nombre": perfil.get("nombre"), "objetivo": perfil.get("objetivo"), "lema": perfil.get("lema") or "A romperla en 2027",
        "fuente": perfil.get("fuente") or "tus archivos", "reloj": perfil.get("reloj"), "frases": F, "vigilar": vig, "nivel": nivel, "factores": factores,
        "readiness": hoy_d.get("readiness_garmin"), "ultimo": corto(acts[-1]) if acts else None, "siete": siete if acts else None,
        "metas": [{"nombre": g["nombre"], "fecha": str(g["f"]), "km": g.get("km"), "meta": g.get("meta"), "mejor": g.get("mejor"), "dias": (g["f"] - hoy).days, "principal": g is princ} for g in metas],
        "fases": fases, "fase": fase, "semanas": semanas, "ritmos": ritmos, "curva": curva, "acts": [corto(a) for a in acts if a["fecha"] > atras(371)][::-1],
        "dias": [{"d": str(d["fecha"]), "s": d.get("sueno_min"), "h": d.get("hrv"), "r": d.get("fc_reposo"), "bb": d.get("body_battery"), "e": d.get("estres"), "p": d.get("pasos")} for d in dias if d["fecha"] > atras(90)],
        "zonasFc": zonas_fc, "suenoF": suenof, "vo2": vo2 if len(vo2) >= 5 else [], "ruta": {**corto(dib["a"]), "p": dib["p"]} if dib else None, "fuerza": cuerpo,
        "bandas": {k: [round(b[0] - b[1]), round(b[0] + b[1])] if b else None for k, b in bandas.items()}, "suenoMeta": meta_s,
        "zonas": [{"z": z, "v": [v.get(atras(k)) for k in range(27, -1, -1)]} for z, v in zonas.items()],
        "carga28": [round(carga.get(atras(k), 0)) for k in range(27, -1, -1)] if carga else None,
    }
    txt = json.dumps(D, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c").replace("\u2028", " ").replace("\u2029", " ")
    letra = base64.b64encode((AQUI / "fuentes" / "barlow-condensed-600.woff2").read_bytes()).decode()
    html = (AQUI / "plantilla.html").read_text(encoding="utf-8").replace("/*LETRA*/", letra).replace("/*DATOS*/null", txt)
    salida.write_text(html, encoding="utf-8")
    print(f"Listo: {salida}")
    print(f"{len(acts)} entrenos" + (f" del {acts[0]['fecha']} al {acts[-1]['fecha']}" if acts else "") + f", {num(round(sum(a['km'] for a in corridas), 1))} km corriendo, {len(dias)} días de salud.")
    print(f"Hoy: {F['hoy']['a']} {F['hoy']['b']}")
    for donde in vig:
        for x in vig[donde]:
            print(f"Vigilar ({donde}): {x['t'] if isinstance(x, dict) else x[0]}. {x['d'] if isinstance(x, dict) else x[1]}")


main()
