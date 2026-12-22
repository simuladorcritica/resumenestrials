"""La conclusión de las tarjetas es texto literal del resumen y sale igual en Python (HTML) y en JavaScript (índice)."""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from site_templates import CONCLUSION_LEAD, conclusion, plain  # noqa: E402

records = json.loads((ROOT / "resumenes.json").read_text(encoding="utf-8"))
index = {r["id"]: r for r in json.loads((ROOT / "datos/indice.json").read_text(encoding="utf-8"))}
squash = lambda text: re.sub(r"\s+", " ", text).strip()

for r in records:
    text = conclusion(r)
    if not r.get("corto"):
        assert text == "" == index[r["id"]]["_concl"], r["id"]
        continue
    if not text:  # Sin negrita en «Conclusión»: la tarjeta y la página usan el título.
        assert index[r["id"]]["_concl"] == "", (r["id"], "Python y JavaScript difieren")
        print(f"AVISO: el resumen {r['id']} no tiene negrita en la conclusión breve; se muestra su título")
        continue
    section = squash(html.unescape(plain(re.search(r"<h2[^>]*>\s*Conclusi[oó]n[^<]*</h2>(.*?)(?=<h2|$)", r["corto"], re.S)[1])))
    assert text[1:] in section, (r["id"], "no es literal", text)
    assert text == index[r["id"]]["_concl"], (r["id"], "Python y JavaScript difieren")
    # Oración completa: lo que sigue en la sección empieza una oración nueva, así no se pierde ningún matiz.
    after = section[section.index(text[1:]) + len(text) - 1:]
    assert after == "" or re.match(r"\s", after), (r["id"], after[:40])
    before = section[: section.index(text[1:]) - 1].rstrip()
    assert before == "" or before.endswith(".") or CONCLUSION_LEAD.sub("", re.split(r"(?<=\.)\s+", before)[-1] + " ") == "", (r["id"], before[-60:])

caso = {"corto": "<h2>Conclusión</h2><p>Otra. En resumen, <strong>el fármaco salvó vidas</strong>: según una estimación. Más.</p>"}
assert conclusion(caso) == "El fármaco salvó vidas: según una estimación."
assert conclusion({"corto": "<h2>Conclusión</h2><p>Sin negrita.</p>"}) == ""
assert conclusion({}) == ""
print(f"OK · {len(records)} conclusiones literales")
