#!/usr/bin/env python3
"""Voz de los guiones de video del canal EMEICRÍTICA.

Lee un guion de video (JSON: una lista de segmentos) hecho a partir de un resumen completo publicado y genera un MP3
por segmento con la misma voz, el mismo léxico y las mismas reglas de lectura que el audio del sitio (tools/voz.py).
No toca resumenes.json ni los audios del sitio.

Cada segmento lleva: "n" (número), "voz" ("narracion" o "emilio"), "texto" (lo que se dice) y "origen" (la frase del
resumen publicado de la que sale, idéntica; vacío solo en las líneas nuevas del personaje, que no llevan cifras).

Órdenes:
  python tools/voz_video.py comprobar GUION ID      pasa las guardas al guion del resumen ID (sale con 1 si falla)
  python tools/voz_video.py generar GUION ID --salida D [--fuera-de-cupo]
                                                    genera un MP3 por segmento en la carpeta D y un indice.json con
                                                    la duración de cada uno. Necesita GOOGLE_TTS_API_KEY y los
                                                    secretos de R2 (para llevar la cuenta del cupo mensual, que es la
                                                    misma del audio del sitio). Nunca pasa del tope del mes salvo con
                                                    --fuera-de-cupo, que solo se usa con la aprobación del editor.

La cuenta de caracteres se guarda en el mismo `estado/uso.json` que usa `voz.py generar`, así que el audio del sitio
y el de los videos nunca pasan juntos de la parte gratuita.
"""
import argparse
import datetime
import html
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import voz  # noqa: E402

_NUM = re.compile(r"[−-]?\d+(?:[.,]\d+)?")
_MATICES = ("significativ", "exploratori", "secundari", "no inferior", "se asoci", "redujo", "aument", "sin diferencia",
            "post hoc", "improbable", "no descarta", "hipótesis", "pareció", "no ajustado", "sin ajuste", "según los autores")


def _cifras(t):
    return sorted(n.replace("−", "-") for n in _NUM.findall(t))


def cuerpo_publicado(r):
    return html.unescape(re.sub(r"<[^>]+>", "", r.get("cuerpo") or ""))


def envio(segmento):
    """SSML que se envía a Google para un segmento (nombres de ensayos en inglés, como en el sitio)."""
    return voz.ssml(voz.leer(segmento["texto"], marcas=True))


def revisar(guion, r):
    """Problemas que impiden generar la voz del guion (lista vacía = se puede leer)."""
    problemas = []
    if not isinstance(guion, list) or not guion:
        return ["el guion no es una lista de segmentos"]
    cuerpo = cuerpo_publicado(r)
    vistos = set()
    for s in guion:
        n = s.get("n")
        texto, origen = str(s.get("texto") or ""), str(s.get("origen") or "")
        if n in vistos:
            problemas.append(f"segmento {n}: número repetido")
        vistos.add(n)
        if not texto.strip():
            problemas.append(f"segmento {n}: sin texto")
            continue
        if origen:
            if origen not in cuerpo:
                problemas.append(f"segmento {n}: el origen no está, tal cual, en el resumen publicado")
            if _cifras(texto) != _cifras(origen):
                problemas.append(f"segmento {n}: las cifras no son las del origen")
            for m in _MATICES:
                if (m in origen.lower()) != (m in texto.lower()):
                    problemas.append(f"segmento {n}: cambia el matiz «{m}»")
        else:
            if s.get("voz") != "emilio":
                problemas.append(f"segmento {n}: una frase narrada sin origen en el resumen")
            if _NUM.search(texto):
                problemas.append(f"segmento {n}: una línea nueva del personaje con cifras")
        leido = voz.leer(texto)
        if voz._cifras(voz.canonico(texto)) != voz._cifras(leido):
            problemas.append(f"segmento {n}: la lectura cambia las cifras")
        raros = sorted(set(voz._PERMITIDO.findall(leido)))
        if raros:
            problemas.append(f"segmento {n}: signos sin regla de lectura: {' '.join(raros)}")
        x = envio(s)
        if len(x.encode("utf-8")) > voz.LIMITE_SSML:
            problemas.append(f"segmento {n}: supera el límite de la API; pártelo")
        elif voz._junto(voz.texto_de_ssml(x)) != voz._junto(voz.sin_marcas(voz.leer(texto, marcas=True))):
            problemas.append(f"segmento {n}: el SSML no dice lo mismo que el texto")
    return problemas


def _cargar(ruta_guion, id_resumen):
    guion = json.loads(Path(ruta_guion).read_text(encoding="utf-8"))
    r = next((x for x in voz.resumenes() if str(x.get("id")) == str(id_resumen)), None)
    if r is None:
        raise SystemExit(f"No existe el resumen {id_resumen}.")
    return guion, r


def cmd_comprobar(args):
    guion, r = _cargar(args.guion, args.id)
    problemas = revisar(guion, r)
    total = sum(len(envio(s)) for s in guion if str(s.get("texto") or "").strip())
    print(f"{len(guion)} segmentos · {total} caracteres para Google")
    for p in problemas:
        print("✗", p)
    return 1 if problemas else 0


def generar(guion, r, sintetiza, almacen, plan, ahora, salida, fuera_de_cupo=False):
    """Genera un MP3 por segmento en `salida`. Devuelve el informe. No genera nada si el guion no pasa las guardas o si
    no cabe en el cupo del mes (salvo `fuera_de_cupo`)."""
    salida = Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    informe = {"fecha": ahora, "resumen": r.get("id"), "voz": voz.VOZ, "version_lectura": voz.VERSION, "segmentos": [], "caracteres": 0,
               "estado": "", "problemas": []}
    problemas = revisar(guion, r)
    if problemas:
        informe.update(estado="guion con problemas", problemas=problemas)
        return informe
    envios = [(s, envio(s)) for s in guion]
    coste = sum(len(x) for _, x in envios)
    mes = ahora[:7]
    uso = json.loads((almacen.leer("estado/uso.json") or b"{}").decode("utf-8"))
    uso.setdefault(mes, 0)
    tope = int(plan.get("tope_mensual", 0))
    informe.update(caracteres=coste, caracteres_mes_antes=uso[mes], tope_mensual=tope)
    if tope and uso[mes] + coste > tope and not fuera_de_cupo:
        informe["estado"] = "en espera del cupo del mes siguiente"
        return informe
    pagado = 0
    try:
        for s, x in envios:
            audio = sintetiza(x)
            pagado += len(x)
            nombre = f"{int(s['n']):03d}.mp3"
            (salida / nombre).write_bytes(audio)
            informe["segmentos"].append({"n": s["n"], "voz": s.get("voz"), "archivo": nombre, "segundos": round(voz.segundos_mp3(audio), 3)})
    finally:
        if pagado:
            uso[mes] += pagado
            almacen.escribir("estado/uso.json", json.dumps(uso, indent=1).encode("utf-8"), "application/json; charset=utf-8", voz.CACHE_FICHA)
    informe["caracteres_mes_despues"] = uso[mes]
    informe["segundos_total"] = round(sum(x["segundos"] for x in informe["segmentos"]), 3)
    informe["estado"] = "generado" + (" fuera de cupo" if tope and uso[mes] > tope else "")
    return informe


def cmd_generar(args):
    nombres = ("GOOGLE_TTS_API_KEY", "R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET")
    valores = {k: os.environ.get(k, "") for k in nombres}
    faltan = [k for k, v in valores.items() if not v]
    if faltan:
        raise SystemExit("Faltan variables de entorno: " + ", ".join(faltan))
    guion, r = _cargar(args.guion, args.id)
    almacen = voz.Almacen(valores["R2_ACCOUNT_ID"], valores["R2_ACCESS_KEY_ID"], valores["R2_SECRET_ACCESS_KEY"], valores["R2_BUCKET"])
    plan = json.loads((voz.ROOT / "tools" / "voz_plan.json").read_text(encoding="utf-8"))
    ahora = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    informe = generar(guion, r, lambda x: voz.sintetizar(x, voz.VOZ, "es-US", valores["GOOGLE_TTS_API_KEY"], es_ssml=True),
                      almacen, plan, ahora, args.salida, args.fuera_de_cupo)
    Path(args.salida, "indice.json").write_text(json.dumps(informe, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Estado: {informe['estado']} · {informe['caracteres']} caracteres · segmentos: {len(informe['segmentos'])}")
    for p in informe["problemas"]:
        print("✗", p)
    return 1 if informe["problemas"] else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="orden", required=True)
    c = sub.add_parser("comprobar")
    c.add_argument("guion")
    c.add_argument("id")
    c.set_defaults(func=cmd_comprobar)
    g = sub.add_parser("generar")
    g.add_argument("guion")
    g.add_argument("id")
    g.add_argument("--salida", required=True)
    g.add_argument("--fuera-de-cupo", action="store_true")
    g.set_defaults(func=cmd_generar)
    args = ap.parse_args()
    sys.exit(args.func(args))


if __name__ == "__main__":
    main()
