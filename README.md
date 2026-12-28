# Panel de entrenamiento

`python armar.py` crea `panel.html` con los datos de ejemplo. `python armar.py datos mi-panel.html` lo crea con los datos de una carpeta `datos/` (git la ignora: son datos de salud). Solo Python, sin instalar nada y sin internet.

## Con tus datos de Garmin
En tu terminal, desde esta carpeta. Hace falta Python 3.9 o más nuevo; no se instala nada más. En Mac escribe `python3` donde dice `python`.
1. Entra a `connect.garmin.com/app/settings/personalApiToken`, acepta los términos, elige cuánto dura (de 30 días a 1 año) y copia la llave. Garmin la muestra una sola vez.
2. `python traer.py --llave` y pégala ahí. No se ve al pegarla. **Nunca la pegues en el chat:** es como una contraseña.
3. `python traer.py`. Baja un año, muestra los totales para compararlos con Garmin Connect y crea `mi-panel.html`.

Para actualizar, solo el paso 3: vuelve a bajar el año, y conserva tu carrera (`perfil.json`) y tus molestias. Si algo falla, no toca los datos que ya tenías. Para quitar el acceso, borra la llave en la misma página de Garmin.

- La llave queda en `.config/garmin/connect-personal-api-key` de tu usuario, fuera del proyecto. Solo se manda a Garmin.
- El triatlón cuenta como un solo entreno, "otro": sus kilómetros corriendo no suman a los de correr.
- Si un día no hay pulso en reposo, Garmin puede mandar el pulso mínimo en su lugar (lo dice su documentación).

| Archivo | Qué es |
|---|---|
| `traer.py` | Baja los datos con la llave oficial de Garmin; solo lee |
| `prueba_traer.py` | Prueba `traer.py` contra un Garmin simulado, sin llave ni internet |
| `armar.py` | Revisa los datos, calcula las señales y las frases, y crea el HTML |
| `plantilla.html` | El diseño y las animaciones. Los colores están al principio, en `:root`. Si la computadora tiene apagadas las animaciones, el panel se ve quieto |
| `ejemplo.py` | Crea al corredor inventado de `datos-ejemplo/` |
| `fuentes/` | Barlow Condensed, licencia abierta (OFL) |

## Datos
Celda vacía si no hay dato: nunca un 0 ni un número inventado. Lo que falte se esconde.
- `perfil.json`: solo `actualizado` es obligatorio. Opcionales: `nombre`, `objetivo` (en una frase corta), `lema`, `fuente`, `reloj`, `sueno_meta_h`, `metas` (`nombre`, `fecha`, `km`, `meta`, `mejor`, `principal`) y `fases` (`nombre`, `desde`, `hasta`).
- `actividades.csv`: `fecha,hora,deporte,nombre,minutos,km,fc,fc_max,subida_m,carga` y opcionales `z1` a `z5` (minutos en cada zona de pulso). Deportes: correr, bici, nadar, fuerza, otro.
- `dias.csv`: `fecha,sueno_min,sueno_puntaje,hrv,fc_reposo,body_battery,estres,pasos` y opcionales `sueno_profundo,sueno_rem,sueno_ligero` (minutos), `vo2` y `readiness_garmin` (solo por la vía no oficial).
- `fuerza.csv` (opcional): `fecha,hora,ejercicio,series,reps,minutos`, una fila por ejercicio, con el nombre en inglés que usa Garmin (`SQUAT`).
- `ruta.json` (opcional): el dibujo de la última carrera al aire libre. No guarda coordenadas ni los primeros y últimos 500 metros.
- `molestias.csv` (opcional): `fecha,zona,intensidad,nota`, de 0 a 10.

## Cómo decide
Son reglas propuestas por Claude (2026-12-28), ajustadas con datos reales de un corredor y sin validar con un profesional.
- **HRV y pulso en reposo:** contra el promedio de tus 60 días anteriores, más o menos una desviación. Mínimo 14 días de datos. Si la semana entera viene mal, la señal queda en aviso aunque hoy salga bien.
- **Sueño:** bien desde el 90 % de tu meta, alerta bajo el 70 %.
- **Carga:** promedio de 7 días entre el de 28. Aviso sobre 1.3, alerta sobre 1.5.
- **Fondo:** avisa si faltan menos de 16 semanas y el más largo de las últimas 12 no llega a la mitad de la carrera.
- **Cuerpo:** series de los últimos 28 días. El músculo principal cuenta 1 por serie y el de apoyo media; qué trabaja cada ejercicio está en `MUSCULOS`, en `armar.py`. Una sesión solo cuenta con 3 series o más y de 5 minutos o menos en promedio: si el reloj guardó todo como una sola serie, no se pinta nada y el panel explica cómo registrarlas.
- **Distancias raras:** si un ritmo no es posible, avisa y no lo muestra.
- **Frase de Hoy:** "Hoy baja un cambio" con dos avisos o una alerta; "Hoy toca descansar" con dos alertas o una molestia de 5 o más.
