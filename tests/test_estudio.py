"""Tests del estudio y del registro de aprendizaje que no necesitan plugins ni audio real."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))

from plomo import estudio, vst  # noqa: E402


class TestBase64DeJuce:
    def test_ida_y_vuelta_conserva_los_bytes(self):
        datos = bytes(range(256)) * 3 + b"sub3"
        assert vst.juce_a_bytes(vst.bytes_a_juce(datos)) == datos

    def test_lleva_el_largo_adelante(self):
        assert vst.bytes_a_juce(b"abc").startswith("3.")

    def test_estado_con_componente_reemplaza_solo_el_icomponent(self):
        xml = b'<?xml version="1.0"?><VST3PluginState><IComponent>3.' + \
            vst.bytes_a_juce(b"old")[2:].encode() + b"</IComponent><IEditController>X</IEditController></VST3PluginState>"
        crudo = b"VC2!" + len(xml + b"\x00").to_bytes(4, "little") + xml + b"\x00"
        nuevo = vst.estado_con_componente(crudo, b"sub3nuevo")
        xml2, m = vst._partir_estado(nuevo)
        assert vst.juce_a_bytes(m.group(1)) == b"sub3nuevo"
        assert "<IEditController>X</IEditController>" in xml2

    def test_rechaza_estado_sin_cabecera(self):
        with pytest.raises(ValueError):
            vst.estado_con_componente(b"nada", b"x")


class TestTiempo:
    def test_corchea_con_puntillo_a_122(self):
        assert estudio.duracion_musical("3/16", 122) == pytest.approx(4 * 60 / 122 * 3 / 16)
        assert estudio.duracion_musical("1/8d", 122) == pytest.approx(4 * 60 / 122 / 8 * 1.5)

    def test_numero_son_segundos(self):
        assert estudio.duracion_musical(0.25, 122) == 0.25

    def test_curva_interpola_lineal_en_pulsos(self):
        c = estudio.curva([[0, 0.0], [4, 1.0]], n=44100 * 3, bpm=120, sr=44100)
        assert c[0] == 0.0
        assert c[44100] == pytest.approx(0.5, abs=1e-4)      # pulso 2 a 120 BPM = 1 s
        assert c[-1] == 1.0                                    # despues del ultimo punto se queda


class TestNotas:
    def test_patron_repite_por_compas_con_acentos(self):
        notas = estudio.patron({"pasos": [0, 4], "compases": 2, "altura": 36, "vel": 100,
                                "acentos": {"4": 120}})
        assert [n.inicio for n in notas] == [0.0, 1.0, 4.0, 5.0]
        assert [n.vel for n in notas] == [100, 120, 100, 120]

    def test_humanizar_con_semilla_es_determinista(self):
        pista = {"_bpm": 122, "patron": {"pasos": [0, 4, 8, 12], "compases": 4, "altura": 36},
                 "humano": {"ms": 3, "vel": 8, "semilla": 7}}
        a, b = estudio.notas_de(pista), estudio.notas_de(pista)
        assert a == b
        assert any(n.inicio % 1 for n in a)                    # se movio de la grilla

    def test_transponer_y_altura_fija(self):
        base = {"_bpm": 122, "notas": [[0, 1, 50, 100]]}
        assert estudio.notas_de({**base, "transponer": 12})[0].altura == 62
        assert estudio.notas_de({**base, "altura_fija": 36})[0].altura == 36


class TestSidechain:
    def test_cae_al_piso_en_el_golpe_y_vuelve(self):
        sr = 1000
        g = estudio.sidechain(2000, [0.5], {"profundidad_db": 20, "release_ms": 200, "ataque_ms": 2},
                              sr, largo_ciclo=0)
        assert g[500] == pytest.approx(0.1, abs=1e-3)          # -20 dB
        assert g[499] < 1.0                                    # la rampa de ataque antes del golpe
        assert g[800] == 1.0                                   # ya volvio
        assert g[100] == 1.0

    def test_golpe_fuera_del_largo_no_rompe(self):
        g = estudio.sidechain(100, [0.2], {"profundidad_db": 6}, 1000, largo_ciclo=0)
        assert g.shape == (100,)
        assert (g == 1.0).all()

    def test_circular_trae_el_golpe_del_ciclo_anterior(self):
        sr = 1000
        g = estudio.sidechain(1000, [0.95], {"profundidad_db": 20, "release_ms": 200}, sr, largo_ciclo=1000)
        assert g[10] < 1.0                                     # la cola del golpe de 0.95 del loop anterior


class TestMezcla:
    def test_plegar_suma_la_cola_al_principio(self):
        x = np.zeros((2, 15), dtype=np.float32)
        x[:, 12] = 1.0
        y = estudio._plegar(x, 10)
        assert y.shape == (2, 10)
        assert y[0, 2] == 1.0

    def test_panear_centro_conserva_y_extremo_vacia_un_lado(self):
        x = np.ones((2, 4), dtype=np.float32)
        assert np.allclose(estudio.panear(x, 0.0), 1.0, atol=1e-6)
        izq = estudio.panear(x, -1.0)
        assert np.allclose(izq[1], 0.0, atol=1e-6)

    def test_ancho_cero_es_mono(self):
        x = np.vstack([np.ones(4), -np.ones(4)]).astype(np.float32)
        assert np.allclose(estudio.panear(x, 0.0, ancho=0.0), 0.0, atol=1e-6)


class TestCambios:
    def test_aplicar_cambios_no_toca_la_original(self):
        receta = {"pistas": {"bajo": {"ganancia_db": -4}}}
        rama = estudio.aplicar_cambios(receta, ["pistas.bajo.ganancia_db=-2",
                                                'pistas.bajo.fuente={"tipo": "surge"}'])
        assert receta["pistas"]["bajo"]["ganancia_db"] == -4
        assert rama["pistas"]["bajo"]["ganancia_db"] == -2
        assert rama["pistas"]["bajo"]["fuente"] == {"tipo": "surge"}

    def test_texto_que_no_es_json_queda_como_texto(self):
        rama = estudio.aplicar_cambios({"a": {}}, ["a.patch=Pads/Ghost Pad"])
        assert rama["a"]["patch"] == "Pads/Ghost Pad"


class TestRegistro:
    def test_prediccion_se_parsea_y_se_juzga(self):
        import aprender
        p = aprender._prediccion("bajo suena:+:0.85")
        base = {"bajo suena": {"propio": 0.57, "desvio": -3.7}}
        assert aprender._juzgar(p, base, {"bajo suena": {"propio": 0.90, "desvio": -0.4}})[0]
        assert not aprender._juzgar(p, base, {"bajo suena": {"propio": 0.80, "desvio": -1.4}})[0]
        assert aprender._juzgar(aprender._prediccion("distancia:-"),
                                {"distancia": {"propio": 1.5, "desvio": 1.5}},
                                {"distancia": {"propio": 1.2, "desvio": 1.2}})[0]

    def test_prediccion_mal_escrita_corta(self):
        import aprender
        with pytest.raises(SystemExit):
            aprender._prediccion("bajo suena sube")

    def test_laterales_marca_lo_que_entraba_y_salio(self):
        import aprender
        base = {"cola bajo": {"desvio": 0.2}, "bajo suena": {"desvio": -3.0}}
        rama = {"cola bajo": {"desvio": 1.8}, "bajo suena": {"desvio": -0.5}}
        assert aprender._laterales(base, rama) == ["cola bajo +0.2 -> +1.8"]

    def test_p_adivinando_de_la_prueba_ciega(self):
        import prueba_ciega
        assert prueba_ciega._p_adivinando(4, 4) == pytest.approx(1 / 16)
        assert prueba_ciega._p_adivinando(0, 4) == 1.0


class TestCombinar:
    BASE = {"pistas": {"kick": {"v": 1}, "bajo": {"v": 1}}, "master": {"lufs": -9}}

    def test_toma_de_cada_rama_lo_suyo(self):
        import combinar
        r1 = {**self.BASE, "pistas": {"kick": {"v": 2}, "bajo": {"v": 1}}}
        r2 = {**self.BASE, "pistas": {"kick": {"v": 1}, "bajo": {"v": 3}, "sub": {"v": 1}}}
        nueva, origen, choques = combinar.combinar(self.BASE, {"r1": r1, "r2": r2})
        assert not choques
        assert nueva["pistas"] == {"kick": {"v": 2}, "bajo": {"v": 3}, "sub": {"v": 1}}
        assert origen["pistas.sub"] == "r2"
        assert self.BASE["pistas"]["kick"] == {"v": 1}

    def test_dos_ramas_sobre_la_misma_pista_es_choque(self):
        import combinar
        r1 = {**self.BASE, "pistas": {"kick": {"v": 2}, "bajo": {"v": 1}}}
        r2 = {**self.BASE, "pistas": {"kick": {"v": 5}, "bajo": {"v": 1}}}
        _, _, choques = combinar.combinar(self.BASE, {"r1": r1, "r2": r2})
        assert choques == ["pistas.kick: r1 y r2"]

    def test_pista_sacada_se_saca(self):
        import combinar
        r1 = {**self.BASE, "pistas": {"kick": {"v": 1}}}
        nueva, _, _ = combinar.combinar(self.BASE, {"r1": r1})
        assert "bajo" not in nueva["pistas"]


class TestRuido:
    def test_un_cambio_dentro_del_rango_de_replicas_no_cuenta(self):
        import aprender
        p = aprender._prediccion("melodia ataques:-")
        base = {"melodia ataques": {"propio": 2.80, "desvio": 2.3}}
        rama = {"melodia ataques": {"propio": 1.80, "desvio": 1.1}}
        ruido = {"melodia ataques": {"rango": 3.33}}
        ok, texto = aprender._juzgar(p, base, rama, ruido)
        assert not ok and "dentro del ruido" in texto
        assert aprender._juzgar(p, base, rama, {})[0]


class TestExperimentosNoMusicales:
    def test_observados_arman_base_y_rama(self):
        import aprender
        base, rama = aprender._observados(["tokens=1450000:780000", "minutos=66:58"])
        assert base["tokens"]["propio"] == 1450000 and rama["tokens"]["propio"] == 780000
        ok, _ = aprender._juzgar(aprender._prediccion("tokens:-:800000"), base, rama)
        assert ok

    def test_un_agente_que_no_baja_lo_prometido_falla(self):
        import aprender
        base, rama = aprender._observados(["tokens=1450000:950000"])
        assert not aprender._juzgar(aprender._prediccion("tokens:-:800000"), base, rama)[0]


class TestMensajesMidi:
    """Bug de la ronda 1 (musico): un note-off y un note-on de la misma altura en el mismo
    instante mataban la nota nueva — un golpe perdido cada 16 compases."""

    def test_la_nota_que_termina_suelta_antes_de_que_entre_la_misma(self):
        notas = [estudio.Nota(0.0, 1.0, 60, 100), estudio.Nota(1.0, 1.0, 60, 100)]
        msgs = estudio._mensajes(notas, 120)
        off = next(t for m, t in msgs if m[0] == 0x80 and t < 0.6)
        on = next(t for m, t in msgs if m[0] == 0x90 and t > 0.4)
        assert off < on - 0.0005

    def test_alturas_distintas_no_se_tocan(self):
        notas = [estudio.Nota(0.0, 1.0, 60, 100), estudio.Nota(1.0, 1.0, 62, 100)]
        msgs = estudio._mensajes(notas, 120)
        assert [t for m, t in msgs if m[0] == 0x80][0] == 0.5


class TestCachePorPista:
    """P3 del arquitecto: una pista que no cambio entre base y rama sale identica, asi la
    diferencia que se mide es solo la del cambio (Surge no es determinista)."""

    def _receta(self, golpe):
        return {"nombre": "t", "bpm": 120, "compases": 1, "circular": True,
                "pistas": {"k": {"bus": "bateria", "fuente": {"tipo": "sample", "archivo": str(golpe)},
                                 "patron": {"pasos": [0, 8], "compases": 1, "altura": 36}}},
                "master": {"omitir": True}}

    def test_segundo_render_sale_del_cache_y_un_cambio_lo_invalida(self, tmp_path, monkeypatch):
        import soundfile as sf
        golpe = tmp_path / "g.wav"
        sf.write(golpe, (np.sin(np.arange(2000) / 5.0) * 0.5).astype(np.float32), 44100)
        monkeypatch.setattr(estudio, "CACHE_PISTAS", tmp_path / "cache")
        a = estudio.render(self._receta(golpe))["stems"]["bateria"]
        guardados = list((tmp_path / "cache").glob("*.npy"))
        assert len(guardados) == 1
        b = estudio.render(self._receta(golpe))["stems"]["bateria"]
        assert np.array_equal(a, b)
        otra = self._receta(golpe)
        otra["pistas"]["k"]["ganancia_db"] = -6
        estudio.render(otra)
        assert len(list((tmp_path / "cache").glob("*.npy"))) == 2

    def test_sin_cache_no_escribe(self, tmp_path, monkeypatch):
        import soundfile as sf
        golpe = tmp_path / "g.wav"
        sf.write(golpe, np.ones(100, dtype=np.float32) * 0.1, 44100)
        monkeypatch.setattr(estudio, "CACHE_PISTAS", tmp_path / "cache")
        estudio.render(self._receta(golpe), usar_cache=False)
        assert not (tmp_path / "cache").exists()


class TestEventosSolapados:
    """P5 del arquitecto: en la ronda 1 tres agentes construyeron el golpe de los pasos 6 y
    14 en tres pistas distintas, y combinar.py solo veia choques dentro de la misma pista."""

    def test_avisa_dos_ramas_con_el_mismo_contratiempo(self):
        import combinar
        base = {"bpm": 122, "pistas": {}}
        r1 = {"bpm": 122, "pistas": {"perc": {"patron": {"pasos": [6, 14], "compases": 4, "altura": 73}}}}
        r2 = {"bpm": 122, "pistas": {"stab": {"notas": [[1.5, 0.4, 62, 90], [3.5, 0.4, 62, 90]]}}}
        avisos = combinar.solapados(base, {"r1_bateria_c": r1, "r1_musico_b": r2})
        assert len(avisos) == 1 and "6" in avisos[0] and "14" in avisos[0]

    def test_coincidir_en_los_tiempos_no_es_solapar(self):
        import combinar
        base = {"bpm": 122, "pistas": {}}
        r1 = {"bpm": 122, "pistas": {"kick": {"patron": {"pasos": [0, 4, 8, 12], "compases": 1, "altura": 36}}}}
        r2 = {"bpm": 122, "pistas": {"pad": {"notas": [[0, 1, 50, 90], [2, 1, 50, 90]]}}}
        assert combinar.solapados(base, {"a": r1, "b": r2}) == []


class TestRonda2:
    def test_efecto_nulo_se_puede_predecir(self):
        import aprender
        p = aprender._prediccion("distancia:~")
        base = {"distancia": {"propio": 1.142, "desvio": 1.142}}
        ok, _ = aprender._juzgar(p, base, {"distancia": {"propio": 1.153, "desvio": 1.153}},
                                 {"distancia": {"rango": 0.033}})
        assert ok
        assert not aprender._juzgar(p, base, {"distancia": {"propio": 0.97, "desvio": 0.97}},
                                    {"distancia": {"rango": 0.033}})[0]

    def test_receta_por_nombre_o_por_ruta(self):
        import aprender
        assert aprender._nombre_receta("calco_interlocutor") == "calco_interlocutor"
        assert aprender._nombre_receta("data/estudio/calco_interlocutor.json") == "calco_interlocutor"

    def test_piso_agudo_ve_una_cama_de_aire(self):
        import comparar_calco as cc
        rng = np.random.default_rng(0)
        golpes = np.zeros(44100 * 2)
        golpes[::11025] = 1.0
        seco = cc.piso_agudo(golpes + rng.normal(0, 1e-5, golpes.size), 44100)
        con_cama = cc.piso_agudo(golpes + rng.normal(0, 3e-2, golpes.size), 44100)
        assert con_cama["6-12k"] > seco["6-12k"] + 6


class TestRuidoPorPista:
    """El ruido de una rama es el de las pistas que cambio: una rama del mezclador (buses y
    master) no re-renderiza nada y su ruido de render es cero."""

    def test_guardar_sella_un_hash_por_pista(self, tmp_path):
        receta = {"nombre": "t", "bpm": 120, "compases": 1,
                  "pistas": {"a": {"x": 1}, "b": {"x": 2}}}
        res = {"master": np.zeros((2, 10), dtype=np.float32), "stems": {}, "info": {}}
        estudio.guardar(res, tmp_path, "e", receta)
        import json as _j
        info = _j.loads((tmp_path / "e.json").read_text(encoding="utf-8"))
        assert set(info["pistas_hash"]) == {"a", "b"}
        assert info["pistas_hash"]["a"] != info["pistas_hash"]["b"]

    def test_ruido_de_rama_sale_de_las_pistas_cambiadas(self):
        import aprender
        por_pista = {"pad": {"melodia ataques": {"rango": 3.0}, "distancia": {"rango": 0.13}},
                     "bajo": {"distancia": {"rango": 0.02}}}
        assert aprender._ruido_de_rama(por_pista, cambiadas=set()) == {}
        r = aprender._ruido_de_rama(por_pista, cambiadas={"pad", "bajo"})
        assert r["distancia"]["rango"] == 0.13 and r["melodia ataques"]["rango"] == 3.0

    def test_rerender_salta_el_cache_solo_de_esa_pista(self, tmp_path, monkeypatch):
        import soundfile as sf
        g = tmp_path / "g.wav"
        sf.write(g, (np.sin(np.arange(2000) / 5.0) * 0.5).astype(np.float32), 44100)
        monkeypatch.setattr(estudio, "CACHE_PISTAS", tmp_path / "cache")
        receta = {"nombre": "t", "bpm": 120, "compases": 1, "master": {"omitir": True},
                  "pistas": {"k": {"bus": "bateria", "fuente": {"tipo": "sample", "archivo": str(g)},
                                   "patron": {"pasos": [0], "compases": 1, "altura": 36}}}}
        estudio.render(receta)
        antes = {p.name: p.stat().st_mtime_ns for p in (tmp_path / "cache").glob("*.npy")}
        estudio.render(receta, rerender={"k"})
        despues = {p.name: p.stat().st_mtime_ns for p in (tmp_path / "cache").glob("*.npy")}
        assert antes == despues          # no reescribe el cache: la pista se rindio de nuevo aparte


class TestLimitadorPropio:
    """El Limiter de pedalboard trae un compresor 4:1 fijo sobre -10 dBFS (mezclador, ronda 2):
    comprimia ~4 dB toda la mezcla siempre. El del estudio solo toca los picos."""

    def test_no_toca_lo_que_esta_debajo_del_techo(self):
        t = np.arange(44100) / 44100
        x = (0.3 * np.sin(2 * np.pi * 100 * t)).astype(np.float32)
        y = estudio.limitar(np.vstack([x, x]), 44100, techo=0.9)
        assert np.allclose(y, np.vstack([x, x]), atol=1e-6)

    def test_ningun_pico_pasa_el_techo(self):
        rng = np.random.default_rng(0)
        x = rng.normal(0, 0.5, (2, 44100)).astype(np.float32)
        x[:, 1000] = 3.0
        y = estudio.limitar(x, 44100, techo=0.8)
        assert np.abs(y).max() <= 0.8 + 1e-6

    def test_master_llega_al_lufs_con_poca_reduccion(self):
        t = np.arange(44100 * 4) / 44100
        golpes = np.sin(2 * np.pi * 55 * t) * np.exp(-((t % 0.5) * 12))
        x = np.vstack([golpes, golpes]).astype(np.float32) * 0.2
        out = estudio.masterizar(x, {"bpm": 120, "master": {"lufs": -12.0, "techo_dbtp": -1.0}}, 44100)
        assert abs(out["info"]["lufs"] + 12.0) < 0.3
        assert out["info"]["true_peak_dbtp"] <= -0.95


class TestEnvolventeDeSample:
    """Hernan sobre el kick 'brusco': pico a los 11 ms (sus temas 30-37) y cola de sub de 250 ms
    (121-147). La envolvente del sample ablanda el ataque y acorta la cola."""

    def test_ataque_arranca_abajo_y_llega_al_pico(self):
        x = np.ones((2, 4410), dtype=np.float32)
        y = estudio._envolvente(x, 44100, {"ms": 25, "desde_db": -12}, None)
        assert y[0, 0] == pytest.approx(10 ** (-12 / 20), rel=1e-3)
        assert y[0, int(0.025 * 44100)] == pytest.approx(1.0, rel=1e-3)

    def test_cola_cae_a_los_db_pedidos_y_corta(self):
        x = np.ones((2, 44100), dtype=np.float32)
        y = estudio._envolvente(x, 44100, None, {"desde_ms": 60, "hasta_ms": 160, "db": -30})
        assert y[0, int(0.05 * 44100)] == 1.0
        assert 20 * np.log10(y[0, int(0.159 * 44100)]) == pytest.approx(-30, abs=0.5)
        assert y.shape[1] == int(0.16 * 44100)


class TestLimitadorSinEscalones:
    def test_true_peak_bajo_el_techo_con_golpes_fuertes(self):
        t = np.arange(44100 * 6) / 44100
        # banda ancha como una mezcla: un seno de 50 Hz solo no llega a -8 LUFS ni limitado al
        # techo (la ponderacion K casi no cuenta los graves): pedirle eso era pedir lo imposible
        golpe = np.sin(2 * np.pi * 50 * t) * np.exp(-((t % 0.49) * 9)) * 0.9
        ruido = np.random.default_rng(1).normal(0, 0.12, t.size)
        x = np.vstack([golpe + ruido, golpe - ruido]).astype(np.float32)
        out = estudio.masterizar(x, {"bpm": 122, "master": {"lufs": -8.0, "techo_dbtp": -1.0}}, 44100)
        assert out["info"]["true_peak_dbtp"] <= -0.95
        assert abs(out["info"]["lufs"] + 8.0) < 0.2


class TestCacheDePistas:
    """2026-11-28: el cache llego a 14.5 GB, lleno el disco, y un .npy escrito a medias se leyo
    despues como bueno y corto el render."""

    def test_un_archivo_roto_se_descarta_y_no_corta(self, tmp_path):
        ruta = tmp_path / "x.npy"
        ruta.write_bytes(b"\x93NUMPY roto")
        assert estudio._leer_cache(ruta) is None
        assert not ruta.exists()

    def test_escribe_y_lee_lo_mismo(self, tmp_path):
        x = np.arange(12, dtype=np.float32).reshape(2, 6)
        estudio._escribir_cache(tmp_path / "a.npy", x)
        assert np.array_equal(estudio._leer_cache(tmp_path / "a.npy"), x)
        assert not list(tmp_path.glob("*.tmp"))

    def test_poda_lo_menos_usado_hasta_el_limite(self, tmp_path):
        import os
        x = np.zeros((2, 1000), dtype=np.float32)
        for i, nombre in enumerate(("viejo", "medio", "nuevo")):
            np.save(tmp_path / f"{nombre}.npy", x)
            os.utime(tmp_path / f"{nombre}.npy", (1000 + i, 1000 + i))
        tam = (tmp_path / "viejo.npy").stat().st_size
        borrados = estudio.podar_cache(tmp_path, limite=2 * tam)
        assert [p.stem for p in borrados] == ["viejo"]
        assert sorted(p.stem for p in tmp_path.glob("*.npy")) == ["medio", "nuevo"]


class TestMasterPorVentana:
    """a3: con -9 LUFS sobre el tema entero y el drop contra el techo, el master subia la intro
    y el breakdown hasta el drop (el bd quedo 1 dB MAS fuerte que el drop; en el real, 3 dB
    menos). Bajar 5 dB el breakdown antes del master no cambiaba nada despues."""

    @staticmethod
    def _tema(sr: int) -> np.ndarray:
        rng = np.random.default_rng(3)
        fuerte = rng.normal(0, 0.25, (2, sr * 8))          # "drop", 8 s
        suave = rng.normal(0, 0.25 * 10 ** (-8 / 20), (2, sr * 8))   # "breakdown", 8 dB abajo
        return np.concatenate([suave, fuerte], axis=1).astype(np.float32)

    def test_el_objetivo_se_mide_en_la_ventana_mas_fuerte(self):
        from plomo.mezcla_motor import lufs_integrado
        sr = 44100
        x = self._tema(sr)
        out = estudio.masterizar(x, {"bpm": 120, "master": {"lufs": -14.0, "techo_dbtp": -1.0,
                                                            "lufs_ventana_compases": 2}}, sr)
        y = out["master"]
        assert lufs_integrado(y[:, sr * 8:].T, sr) == pytest.approx(-14.0, abs=0.3)
        assert out["info"]["lufs_ventana"] == pytest.approx(-14.0, abs=0.3)

    def test_objetivo_inalcanzable_se_queda_cerca_del_codo(self):
        """a4, primer render: el drop se satura en -8.9 LUFS, el objetivo era -8.8, y la
        biseccion se fue al tope (+30 dB): limitador bajando 37 dB y la intro tan fuerte como
        el drop. Con `saturacion_db` el objetivo pasa a ser lo saturado menos ese margen."""
        sr = 44100
        t = np.arange(sr * 8) / sr
        golpes = np.sin(2 * np.pi * 50 * t) * np.exp(-((t % 0.5) * 10))   # puro grave: satura bajo
        x = np.vstack([golpes, golpes]).astype(np.float32) * 0.1
        out = estudio.masterizar(x, {"bpm": 120, "master": {"lufs": -3.0, "techo_dbtp": -1.0,
                                                            "lufs_ventana_compases": 2,
                                                            "saturacion_db": 1.0}}, sr)
        info = out["info"]
        assert info["lufs_saturacion"] < -3.0
        assert info["lufs_ventana"] == pytest.approx(info["lufs_saturacion"] - 1.0, abs=0.25)

    def test_la_seccion_suave_conserva_su_distancia(self):
        from plomo.mezcla_motor import lufs_integrado
        sr = 44100
        x = self._tema(sr)
        out = estudio.masterizar(x, {"bpm": 120, "master": {"lufs": -14.0, "techo_dbtp": -1.0,
                                                            "lufs_ventana_compases": 2}}, sr)
        y = out["master"]
        distancia = lufs_integrado(y[:, sr * 8:].T, sr) - lufs_integrado(y[:, :sr * 8].T, sr)
        assert distancia == pytest.approx(8.0, abs=0.5)


class TestFiltroEmpinado:
    """El HighpassFilter de pedalboard es de 6 dB/oct: a 28 Hz no le sacaba nada al sub de
    18 y 37 Hz del bajo (2026-11-28, a4b). El LadderFilter en HPF24 si corta."""

    def test_el_modo_se_escribe_como_texto(self):
        fx = estudio.efecto({"tipo": "LadderFilter", "mode": "HPF24", "cutoff_hz": 50}, 122)
        assert fx.mode == estudio.pedalboard.LadderFilter.Mode.HPF24

    def test_hpf24_corta_una_octava_abajo_mucho_mas_que_el_de_6db(self):
        sr = 44100
        t = np.arange(sr) / sr
        x = np.vstack([np.sin(2 * np.pi * 36.7 * t)] * 2).astype(np.float32)

        def nivel(spec):
            y = estudio.cadena(x, [spec], [], 122, sr)[:, sr // 2:]
            return 20 * np.log10(np.sqrt((y ** 2).mean()) / np.sqrt((x[:, sr // 2:] ** 2).mean()))

        suave = nivel({"tipo": "HighpassFilter", "cutoff_frequency_hz": 73})
        empinado = nivel({"tipo": "LadderFilter", "mode": "HPF24", "cutoff_hz": 73})
        assert empinado < suave - 8


class TestFuenteRuido:
    """2026-11-29: el agujero del real son 2 compases sin grave con los agudos 2-3 dB ARRIBA
    del drop (un riser). El ruido sale del motor con semilla, sin un wav suelto que no esta en git."""

    def test_suena_lo_que_dura_la_nota_y_nada_fuera(self):
        f = {"tipo": "ruido", "semilla": 3}
        notas = [estudio.Nota(4.0, 4.0, 60, 127)]
        y = estudio.fuente_ruido(f, notas, int(estudio.segundos(12, 120) * 44100), 120, 44100)
        a, b = int(estudio.segundos(4, 120) * 44100), int(estudio.segundos(8, 120) * 44100)
        assert np.abs(y[:, :a]).max() == 0
        assert np.sqrt((y[:, a:b] ** 2).mean()) > 0.1
        assert np.abs(y[:, b + 10:]).max() == 0

    def test_misma_semilla_mismo_ruido_y_estereo_decorrelado(self):
        f = {"tipo": "ruido", "semilla": 7}
        notas = [estudio.Nota(0.0, 2.0, 60, 100)]
        a = estudio.fuente_ruido(f, notas, 44100, 120, 44100)
        b = estudio.fuente_ruido(f, notas, 44100, 120, 44100)
        assert np.array_equal(a, b)
        assert abs(np.corrcoef(a[0, :22050], a[1, :22050])[0, 1]) < 0.1


class TestMonoGrave:
    """Simon Vuarambon mide 0.99 de correlacion L/R en 60-250 Hz (24 temas, 2026-11-29); vu2
    0.95, porque los sintes de Surge (Melon, Oberheim) traen chorus estereo hasta el grave.
    `mono_hasta_hz` en un bus filtra el LADO debajo de esa frecuencia: el grave queda mono y
    el resto conserva su ancho."""

    @staticmethod
    def _corr(x, a, b, sr):
        from scipy.signal import butter, sosfilt
        sos = butter(4, [a, b], "bandpass", fs=sr, output="sos")
        return float(np.corrcoef(sosfilt(sos, x[0]), sosfilt(sos, x[1]))[0, 1])

    def test_el_grave_queda_mono_y_el_agudo_conserva_el_ancho(self):
        sr = 44100
        rng = np.random.default_rng(1)
        x = rng.standard_normal((2, sr)).astype(np.float32) * 0.1     # L y R independientes
        y = estudio.mono_grave(x, 200, sr)
        assert self._corr(y, 60, 120, sr) > 0.97
        assert abs(self._corr(y, 2000, 8000, sr) - self._corr(x, 2000, 8000, sr)) < 0.05

    def test_el_centro_no_se_toca(self):
        sr = 44100
        t = np.arange(sr) / sr
        x = np.vstack([np.sin(2 * np.pi * 50 * t)] * 2).astype(np.float32)
        assert np.allclose(estudio.mono_grave(x, 200, sr), x, atol=1e-6)

    def test_un_bus_con_mono_hasta_hz_lo_aplica(self):
        receta = {"bpm": 122, "compases": 1, "circular": False, "master": {"omitir": True},
                  "buses": {"melodico": {"mono_hasta_hz": 200}},
                  "pistas": {"r": {"bus": "melodico", "fuente": {"tipo": "ruido", "semilla": 2},
                                   "notas": [[0, 4, 60, 127]]}}}
        y = estudio.render(receta, usar_cache=False)["stems"]["melodico"]
        assert self._corr(y, 60, 120, 44100) > 0.97


class TestFuenteAudio:
    """Una toma de Ableton entra entera desde el compas 0 y la pista le pone ganancia y curvas."""

    def test_suena_desde_el_cero_salteando_desde_s_y_con_el_largo_del_render(self, tmp_path):
        import soundfile as sf
        sr = 8000
        x = np.zeros((sr * 3, 2), dtype=np.float32)
        x[sr // 2] = 1.0                                   # un impulso en 0.5 s
        sf.write(tmp_path / "toma.wav", x, sr)
        y = estudio.fuente_audio({"archivo": str(tmp_path / "toma.wav"), "desde_s": 0.25}, sr * 2, sr)
        assert y.shape == (2, sr * 2)
        assert int(np.argmax(np.abs(y[0]))) == sr // 4    # 0.5 s - 0.25 s
        z = estudio.fuente_audio({"archivo": str(tmp_path / "toma.wav"), "ganancia_db": -6.0206}, sr, sr)
        assert np.isclose(np.abs(z).max(), 0.5, atol=1e-3)

    def test_una_toma_no_se_cachea(self, tmp_path, monkeypatch):
        monkeypatch.setattr(estudio, "CACHE_PISTAS", tmp_path / "_cache")
        monkeypatch.setattr(estudio, "render_pista", lambda *a, **k: np.zeros((2, 10), dtype=np.float32))
        estudio._pista({"fuente": {"tipo": "audio", "archivo": "x.wav"}}, [], None, {}, 10, 0, 8000, True)
        assert not (tmp_path / "_cache").exists()
