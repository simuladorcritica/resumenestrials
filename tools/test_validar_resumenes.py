#!/usr/bin/env python3
import unittest

from validar_resumenes import (
    CUERPO_OPCIONAL,
    SECCIONES_CUERPO,
    SUBESPECIALIDADES,
    Hallazgos,
    es_lista_ordenada_valida,
    huella,
    validar_constancia,
    validar_contenido,
    validar_estilo_lexico,
)


def revisar(texto):
    hallazgos = Hallazgos()
    validar_estilo_lexico({"cuerpo": texto}, hallazgos, 999)
    return hallazgos


class ContratoEditorialContextualTests(unittest.TestCase):
    def assert_no_error(self, hallazgos, fragmento):
        self.assertFalse(
            any(fragmento in mensaje for _, mensaje in hallazgos.errores),
            hallazgos.errores,
        )

    def test_significacion_estadistica_es_variante_no_bloqueante(self):
        casos = [
            "El desenlace alcanzó significación estadística (p = 0,025).",
            "El resultado no alcanzó significación estadística, p = 0,132.",
            "El efecto quedó en el límite de la significación (p = 0,05).",
            "Se fijó un nivel de significación alfa de 0,05.",
        ]
        for texto in casos:
            with self.subTest(texto=texto):
                hallazgos = revisar(texto)
                self.assert_no_error(hallazgos, "significación")
                self.assertTrue(any("variante estadística válida" in m for _, m in hallazgos.avisos))

    def test_significacion_sin_contexto_estadistico_sigue_bloqueada(self):
        hallazgos = revisar("La significación del hallazgo no fue explicada.")
        self.assertTrue(any("uso ambiguo" in m for _, m in hallazgos.errores))

    def test_significacion_sin_tilde_sigue_bloqueada(self):
        hallazgos = revisar("El resultado alcanzó significacion estadística, p = 0,03.")
        self.assertTrue(any("debe escribirse con tilde" in m for _, m in hallazgos.errores))

    def test_norepinefrina_es_denominacion_medica_no_bloqueante(self):
        hallazgos = revisar("La dosis de norepinefrina fue de 0,2 mcg/kg/min.")
        self.assert_no_error(hallazgos, "norepinefrina")
        self.assertTrue(any("denominación médica válida" in m for _, m in hallazgos.avisos))

    def test_equivalencia_erronea_de_catecolaminas_sigue_bloqueada(self):
        for texto in (
            "Se administró norepinefrina (adrenalina) como vasopresor.",
            "La epinefrina = noradrenalina se mantuvo durante seis horas.",
            "La norepinefrina, también llamada adrenalina, se mantuvo durante seis horas.",
        ):
            with self.subTest(texto=texto):
                hallazgos = revisar(texto)
                self.assertTrue(any("equipara incorrectamente" in m for _, m in hallazgos.errores))

    def test_referencias_suplementarias_estructuradas_son_validas(self):
        casos = [
            "Los parámetros se detallan en el Material Suplementario S3.",
            "La edad se presenta en la Tabla Suplementaria 5.",
            "Los análisis constan en las Tablas Suplementarias 3 y 4.",
            "La curva aparece en la Figura Suplementaria S2A.",
        ]
        for texto in casos:
            with self.subTest(texto=texto):
                hallazgos = revisar(texto)
                self.assert_no_error(hallazgos, "referencia documental")

    def test_referencia_suplementaria_sin_sustantivo_sigue_bloqueada(self):
        hallazgos = revisar("La cifra procede del suplementario S3.")
        self.assertTrue(any("incorrecta o ambigua" in m for _, m in hallazgos.errores))

    def test_identificador_suplementario_malformado_sigue_bloqueado(self):
        hallazgos = revisar("La cifra figura en la Tabla Suplementaria XX.")
        self.assertTrue(any("incorrecta o ambigua" in m for _, m in hallazgos.errores))

    def test_referencia_documental_ordinaria_sigue_bloqueada(self):
        hallazgos = revisar("Como se observa en la Figura 2, el efecto fue estable.")
        self.assertTrue(any("incorrecta o ambigua" in m for _, m in hallazgos.errores))

    def test_pico_es_alias_explicito_de_pregunta_de_investigacion(self):
        secciones = list(SECCIONES_CUERPO)
        secciones[1] = "Pregunta de investigación (PICO)"
        self.assertTrue(es_lista_ordenada_valida(secciones, SECCIONES_CUERPO, CUERPO_OPCIONAL))

    def test_alias_pico_no_relaja_otros_encabezados(self):
        secciones = list(SECCIONES_CUERPO)
        secciones[1] = "Pregunta clínica"
        self.assertFalse(es_lista_ordenada_valida(secciones, SECCIONES_CUERPO, CUERPO_OPCIONAL))

    def test_oftalmologia_es_subespecialidad_canonica(self):
        self.assertIn("Oftalmología", SUBESPECIALIDADES)


class FechaPublicacionResumenTests(unittest.TestCase):
    def setUp(self):
        import json
        from pathlib import Path
        datos = json.loads((Path(__file__).resolve().parent.parent / "resumenes.json").read_text(encoding="utf-8"))
        self.base = {k: v for k, v in datos[0].items() if k not in ("fecha_publicacion_resumen", "fecha_revision")}

    def errores(self, entrada):
        from validar_resumenes import validar_entrada
        hallazgos = Hallazgos()
        validar_entrada(entrada, hallazgos, {})
        return [m for _, m in hallazgos.errores if "campo" in m or "fecha_publicacion_resumen" in m]

    def test_campo_opcional_al_final_es_valido(self):
        self.assertEqual(self.errores(self.base), [])
        self.assertEqual(self.errores({**self.base, "fecha_publicacion_resumen": "2026-10-24"}), [])

    def test_formato_y_fecha_futura_se_rechazan(self):
        self.assertTrue(self.errores({**self.base, "fecha_publicacion_resumen": "24/10/2026"}))
        self.assertTrue(self.errores({**self.base, "fecha_publicacion_resumen": "2026-02-30"}))
        self.assertTrue(self.errores({**self.base, "fecha_publicacion_resumen": "2999-01-01"}))

    def test_campo_fuera_de_lugar_o_desconocido_se_rechaza(self):
        movido = {"fecha_publicacion_resumen": "2026-10-24", **self.base}
        self.assertTrue(any("orden" in m or "no esperados" in m for m in self.errores(movido)))
        self.assertTrue(any("no esperados" in m for m in self.errores({**self.base, "otro": 1})))


class FechaRevisionTests(unittest.TestCase):
    def setUp(self):
        import json
        from pathlib import Path
        datos = json.loads((Path(__file__).resolve().parent.parent / "resumenes.json").read_text(encoding="utf-8"))
        self.base = {k: v for k, v in datos[0].items() if k not in ("fecha_publicacion_resumen", "fecha_revision")}

    def errores(self, entrada):
        from validar_resumenes import validar_entrada
        hallazgos = Hallazgos()
        validar_entrada(entrada, hallazgos, {})
        return [m for _, m in hallazgos.errores if "campo" in m or "fecha_" in m]

    def test_revision_tras_publicacion_es_valida(self):
        self.assertEqual(self.errores({**self.base, "fecha_publicacion_resumen": "2026-10-24", "fecha_revision": "2026-11-04"}), [])
        self.assertEqual(self.errores({**self.base, "fecha_revision": "2026-11-04"}), [])

    def test_revision_invalida_futura_o_anterior_se_rechaza(self):
        self.assertTrue(self.errores({**self.base, "fecha_publicacion_resumen": "2026-10-24", "fecha_revision": "04/11/2026"}))
        self.assertTrue(self.errores({**self.base, "fecha_publicacion_resumen": "2026-10-24", "fecha_revision": "2999-01-01"}))
        self.assertTrue(self.errores({**self.base, "fecha_publicacion_resumen": "2026-10-24", "fecha_revision": "2026-10-01"}))

    def test_orden_de_las_fechas_finales_es_fijo(self):
        invertido = {**self.base, "fecha_revision": "2026-11-04", "fecha_publicacion_resumen": "2026-10-24"}
        self.assertTrue(any("orden" in m for m in self.errores(invertido)))


class ContenidoTests(unittest.TestCase):
    BASE = {"cuerpo": "<h2>Resultados</h2><p>El 12.5% frente al 14.1% en los dos grupos.</p>", "corto": "<h2>Hallazgo principal</h2><p>El 12.5% frente al 14.1% en los grupos.</p>",
            "hallazgo": "12.5% frente a 14.1%", "financiacion": "x", "tipo_estudio": "x", "temas": ["x"], "registro": "x", "fecha": "2026-01-01"}

    def errores(self, **cambios):
        h = Hallazgos()
        validar_contenido({**self.BASE, **cambios}, h, 1)
        return [m for _, m in h.errores]

    def test_resumen_coherente_pasa(self):
        self.assertEqual(self.errores(), [])

    def test_cifra_ajena_al_cuerpo_se_rechaza(self):
        self.assertTrue(self.errores(hallazgo="99.9% frente a 14.1%"))
        self.assertTrue(self.errores(corto=self.BASE["corto"].replace("12.5", "125")))

    def test_seccion_vacia_dato_ausente_y_fecha_futura_se_rechazan(self):
        self.assertTrue(self.errores(cuerpo=self.BASE["cuerpo"] + "<h2>Conclusión</h2><p></p>"))
        self.assertTrue(self.errores(financiacion=""))
        self.assertTrue(self.errores(fecha="2999-01-01"))

    def test_alta_sin_constancia_o_con_otro_texto_se_rechaza(self):
        def con(e, c):
            h = Hallazgos()
            validar_constancia(e, h, 453, c)
            return h.errores
        self.assertTrue(con(self.BASE, {}))
        self.assertTrue(con(self.BASE, {"453": {"huella": "otra"}}))
        self.assertEqual(con(self.BASE, {"453": {"huella": huella(self.BASE)}}), [])


if __name__ == "__main__":
    unittest.main()
