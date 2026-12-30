#!/usr/bin/env python3
"""Pruebas de la voz de los guiones de video (tools/voz_video.py). No llaman a Google Cloud ni necesitan claves."""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import voz  # noqa: E402
import voz_video  # noqa: E402

R = {"id": 999, "cuerpo": "<h2>Resultados</h2><p>La mortalidad fue del 12.3% frente al 13.3% (riesgo relativo 0.94; IC 95% 0.49 a 1.78), sin diferencia significativa. "
     "Los secundarios, todos exploratorios, no mostraron diferencias claras.</p>"}
FRASE = "La mortalidad fue del 12.3% frente al 13.3% (riesgo relativo 0.94; IC 95% 0.49 a 1.78), sin diferencia significativa."
BUENO = [
    {"n": 1, "voz": "emilio", "texto": "Hola, soy Emilio, y esto es EMEICRÍTICA.", "origen": ""},
    {"n": 2, "voz": "narracion", "texto": FRASE, "origen": FRASE},
    {"n": 3, "voz": "narracion", "texto": "Los secundarios, todos exploratorios, no mostraron diferencias claras.",
     "origen": "Los secundarios, todos exploratorios, no mostraron diferencias claras."},
]
assert voz_video.revisar(BUENO, R) == [], voz_video.revisar(BUENO, R)


def con(n, **cambios):
    g = json.loads(json.dumps(BUENO))
    g[n - 1].update(cambios)
    return voz_video.revisar(g, R)


# Guardas de integridad: cada una debe frenar el guion.
assert any("cifras" in p for p in con(2, texto=FRASE.replace("12.3", "12"))), "una cifra redondeada se detecta"
assert any("origen" in p for p in con(2, origen=FRASE.replace("mortalidad", "muerte"), texto=FRASE.replace("mortalidad", "muerte"))), "un origen inventado se detecta"
assert any("matiz" in p for p in con(3, texto="Los secundarios no mostraron diferencias claras.")), "quitar «exploratorios» se detecta"
assert any("sin origen" in p for p in con(2, voz="narracion", origen="")), "una narración sin origen se detecta"
assert any("cifras" in p for p in con(1, texto="Hola, soy Emilio: 3 de cada 4 mejoran.")), "una línea nueva del personaje con cifras se detecta"
assert voz_video.revisar([], R) == ["el guion no es una lista de segmentos"]


class AlmacenFalso:
    def __init__(self, uso=None):
        self.objetos = {"estado/uso.json": json.dumps(uso or {}).encode()}

    def leer(self, clave):
        return self.objetos.get(clave)

    def escribir(self, clave, datos, tipo, cache):
        self.objetos[clave] = datos


TRAMA = b"\xff\xf3\x84\xc4" + bytes(188)
enviados = []


def sintetiza(x):
    enviados.append(x)
    return TRAMA * 125  # 3 segundos


coste = sum(len(voz_video.envio(s)) for s in BUENO)
with tempfile.TemporaryDirectory() as d:
    # Sin cupo: no se genera ni se cobra nada.
    falso = AlmacenFalso({"2026-12": 3_899_950})
    inf = voz_video.generar(BUENO, R, sintetiza, falso, {"tope_mensual": 3_900_000}, "2026-12-15T00:00:00Z", d)
    assert inf["estado"].startswith("en espera") and not enviados and json.loads(falso.objetos["estado/uso.json"]) == {"2026-12": 3_899_950}
    # Con cupo: un MP3 por segmento, duración medida y cuenta del mes compartida con el audio del sitio.
    falso = AlmacenFalso({"2026-12": 10})
    inf = voz_video.generar(BUENO, R, sintetiza, falso, {"tope_mensual": 3_900_000}, "2026-12-15T00:00:00Z", d)
    assert inf["estado"] == "generado" and len(enviados) == 3 and inf["segundos_total"] == 9.0
    assert sorted(p.name for p in Path(d).glob("*.mp3")) == ["001.mp3", "002.mp3", "003.mp3"]
    assert json.loads(falso.objetos["estado/uso.json"])["2026-12"] == 10 + coste
    assert all("<speak>" in x for x in enviados), "se envía SSML, como el audio del sitio"
    # Fuera de cupo solo con la orden explícita.
    enviados.clear()
    falso = AlmacenFalso({"2026-12": 3_899_950})
    inf = voz_video.generar(BUENO, R, sintetiza, falso, {"tope_mensual": 3_900_000}, "2026-12-15T00:00:00Z", d, fuera_de_cupo=True)
    assert inf["estado"] == "generado fuera de cupo" and len(enviados) == 3
    # Un guion con problemas no genera nada.
    enviados.clear()
    malo = json.loads(json.dumps(BUENO))
    malo[1]["texto"] = FRASE.replace("0.94", "0.9")
    inf = voz_video.generar(malo, R, sintetiza, AlmacenFalso(), {"tope_mensual": 3_900_000}, "2026-12-15T00:00:00Z", d)
    assert inf["estado"] == "guion con problemas" and not enviados

print("test_voz_video: OK")
