# -*- coding: utf-8 -*-
"""Lo que decide si un candidato de Spotify entra a la lista mientras se itera.

Spotify ya no da BPM, key ni energia: el filtro de mezcla corre con lo que dice
Muzpa. Un error aca mete un tema que no mezcla con sus vecinos, y el DJ lo
escucha como un salto.
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import select_set  # noqa: E402
import spotify_borrador as SB  # noqa: E402
from spotify_borrador import genero_ok, mezcla_ok, puntaje  # noqa: E402
from spotify_sync import Spotify  # noqa: E402


@pytest.mark.unit
class TestMezclaOk:
    VECINOS = [{"key": "6A", "bpm": 120}, {"key": "7A", "bpm": 123}]

    def test_mezcla_con_los_dos(self):
        assert mezcla_ok("6A", 121, self.VECINOS)

    def test_sin_tope_la_rueda_no_filtra(self):
        # desde las reglas 1.23.0 la rueda es costo: 8A contra 6A (dos pasos) entra y paga
        assert mezcla_ok("8A", 121, self.VECINOS)

    def test_con_tope_pedido_la_rueda_filtra(self):
        # el 159 pide max_camelot 1 en su config
        assert not mezcla_ok("8A", 121, self.VECINOS, max_cam=1)
        assert mezcla_ok("6A", 121, self.VECINOS, max_cam=1)

    def test_bpm_de_mas_de_dos_contra_un_vecino_no_entra(self):
        # 124 esta a 1 de 123 pero a 4 de 120.
        assert not mezcla_ok("6A", 124, self.VECINOS)

    def test_sin_dato_de_muzpa_no_entra(self):
        # Sin key o sin BPM no se puede saber si mezcla: mejor no proponerlo.
        assert not mezcla_ok(None, 121, self.VECINOS)
        assert not mezcla_ok("6A", None, self.VECINOS)

    def test_vecino_sin_dato_no_bloquea(self):
        assert mezcla_ok("6A", 121, [{"key": None, "bpm": None}])

    def test_primer_lugar_tiene_un_solo_vecino(self):
        assert mezcla_ok("4A", 122, [{"key": "4A", "bpm": 123}])


@pytest.mark.unit
class TestPuntaje:
    def test_la_coaparicion_pesa_mas_que_el_nombre(self):
        en_playlists = {"coaparicion": 1}
        del_mismo_sello_y_artista = {"por_sello": 1, "por_artista": 1}
        assert puntaje(en_playlists) > puntaje(del_mismo_sello_y_artista)

    def test_la_voz_probable_resta(self):
        # Es una lista para trabajar: "feat." o "Vocal Mix" en el titulo baja al candidato.
        assert puntaje({"coaparicion": 1, "voz_probable": True}) < puntaje({"coaparicion": 1})


@pytest.mark.unit
class TestGeneroOk:
    @pytest.mark.parametrize("cat", ["Organic House / Downtempo", "Progressive House", "Melodic House/Techno"])
    def test_generos_del_mundo_del_set(self, cat):
        assert genero_ok(cat)

    @pytest.mark.parametrize("cat", ["Techno (Peak Time/Driving/Hard)", "Trance", "Tech House", "", None])
    def test_fuera_del_set(self, cat):
        assert not genero_ok(cat)


@pytest.mark.unit
class TestSelloDeCopyright:
    # Spotify saco `label` del album en 2026: el sello sale del copyright.
    @pytest.mark.parametrize("texto,sello", [
        ("(C) 2026 Closure", "Closure"),
        ("℗ 2025 All Day I Dream", "All Day I Dream"),
        ("2024 Univack", "Univack"),
        ("(P) 2023 Enormous Tunes, A Division Of GNKP", "Enormous Tunes"),
    ])
    def test_saca_simbolo_anio_y_division(self, texto, sello):
        from spotify_borrador import sello_de_copyright
        assert sello_de_copyright([{"text": texto}]) == sello

    def test_sin_copyright(self):
        from spotify_borrador import sello_de_copyright
        assert sello_de_copyright([]) is None


# ----------------------------------------------------------------- la rueda como costo (reglas 1.23.0)


@pytest.mark.unit
class TestRuedaComoCosto:
    VECINOS = [{"key": "6A", "bpm": 120}, {"key": "7A", "bpm": 123}]

    def test_usa_la_funcion_de_select_set_no_una_copia(self):
        assert SB.costo_cam is select_set.costo_cam and SB.cam_dist is select_set.cam_dist

    def test_suma_lo_que_cuesta_cada_vecino(self):
        assert SB.costo_rueda("8A", self.VECINOS) == pytest.approx(select_set.costo_cam(2) + select_set.costo_cam(1))
        assert SB.costo_rueda("6A", [{"key": None}]) == 0.0      # vecino sin key no cobra
        assert SB.costo_rueda(None, self.VECINOS) == 0.0

    def test_el_valor_descuenta_la_rueda_al_puntaje(self):
        c = {"coaparicion": 2, "key": "12A"}
        assert SB.valor(c, self.VECINOS) == pytest.approx(SB.puntaje(c) - SB.costo_rueda("12A", self.VECINOS))
        assert SB.valor(c, self.VECINOS) < SB.valor({**c, "key": "6A"}, self.VECINOS)

    @pytest.mark.parametrize("pedido,tope", [(1, 1), (4, 4), (None, None)])
    def test_tope_como_select_set(self, monkeypatch, pedido, tope):
        # el 159 pide max_camelot 1; un set que no pide nada, con la regla blanda, no tiene tope
        monkeypatch.setattr(SB, "pedido_del_set", lambda num, campo: pedido)
        assert SB.tope_rueda(999) == tope

    def test_si_la_regla_vuelve_a_ser_dura_rige(self, monkeypatch):
        monkeypatch.setattr(SB, "pedido_del_set", lambda num, campo: None)
        monkeypatch.setattr(SB.R, "es_dura", lambda ruta: True)
        assert SB.tope_rueda(999) == SB.R.get("armonia.max_camelot_dist")

    def test_el_159_va_de_a_un_paso(self):
        # lo dice su config de verdad (data/set_configs/159_work_organic_brillo.json)
        assert SB.tope_rueda(159) == 1


@pytest.mark.unit
class TestMejores:
    VECINOS = [{"key": "6A", "bpm": 122}, {"key": "6A", "bpm": 122}]

    @staticmethod
    def cand(nombre, co):
        return {"spotify_id": nombre, "coaparicion": co, "por_sello": 0, "por_artista": 0}

    def test_ordena_por_valor_y_un_salto_de_rueda_baja_pero_no_sale(self):
        datos = {"lejos": {"key": "12A", "bpm": 122}, "cerca": {"key": "6A", "bpm": 122}}
        cands = [self.cand("lejos", 3), self.cand("cerca", 2)]           # por puntaje, lejos va primero
        buenos, casi = SB.mejores(cands, self.VECINOS, 5, lambda c: datos[c["spotify_id"]], None, 2.0, 3.0)
        assert [c["spotify_id"] for c in buenos] == ["cerca", "lejos"] and casi == []

    def test_corta_cuando_ya_no_puede_mejorar(self):
        consultados = []

        def info(c):
            consultados.append(c["spotify_id"])
            return {"key": "6A", "bpm": 122}
        cands = [self.cand(str(i), 10 - i) for i in range(10)]
        buenos, _ = SB.mejores(cands, self.VECINOS, 2, info, None, 2.0, 3.0)
        assert [c["spotify_id"] for c in buenos] == ["0", "1"] and consultados == ["0", "1"]

    def test_bpm_de_mas_va_a_casi_y_sin_dato_no_entra(self):
        datos = {"a": {"key": "6A", "bpm": 124.5}, "b": None, "c": {"key": "6A", "bpm": 130}}
        cands = [self.cand(x, 1) for x in "abc"]
        buenos, casi = SB.mejores(cands, self.VECINOS, 5, lambda c: datos[c["spotify_id"]], None, 2.0, 3.0)
        assert buenos == [] and [c["spotify_id"] for c in casi] == ["a"]


# ----------------------------------------------------------------- publicar lee antes de escribir


BORRADOR = {"num": 159, "playlist": "pl",
            "temas": [{"spotify_id": "1", "artista": "A", "titulo": "Uno"},
                      {"spotify_id": "2", "artista": "B", "titulo": "Dos"}]}
URIS = ["spotify:track:1", "spotify:track:2"]


class Falso(Spotify):
    """Una lista con nombre y temas en memoria; cuenta lo que se escribe."""

    def __init__(self, uris, nombre="159. Work"):  # noqa: D107
        self.h, self.yo = {}, "dj"
        self.lista = {"name": nombre, "uris": list(uris)}
        self.escrituras = []

    def get(self, ruta, **params):
        if ruta == "/playlists/pl":
            return {"id": "pl", "name": self.lista["name"]}
        assert ruta == "/playlists/pl/items", ruta
        return {"items": [{"item": {"uri": x, "name": x, "artists": [{"name": "X"}]}} for x in self.lista["uris"]],
                "next": None}

    def put(self, ruta, payload):
        self.escrituras.append((ruta, payload))
        self.lista["uris"] = list(payload["uris"])
        return {}

    def post(self, ruta, payload):
        raise AssertionError("no tenia que agregar de a 100")


@pytest.mark.unit
class TestPublicarEn:
    PREVIO = {"set": "159", "nombre": "159. Work", "uris": ["spotify:track:9"], "fecha": "2026-12-01"}

    def test_escribe_lo_del_borrador_sin_tocar_el_nombre(self):
        sp = Falso(["spotify:track:9"])
        res = SB.publicar_en(sp, BORRADOR, self.PREVIO)
        assert res.estado == "actualizada" and list(res.leidos) == URIS and sp.lista["name"] == "159. Work"

    def test_frena_si_el_dj_la_toco_desde_el_telefono(self):
        sp = Falso(["spotify:track:7"])
        res = SB.publicar_en(sp, BORRADOR, self.PREVIO)
        assert res.estado == "frenada" and sp.escrituras == []

    def test_pisar_la_reemplaza_igual(self):
        sp = Falso(["spotify:track:7"])
        res = SB.publicar_en(sp, BORRADOR, self.PREVIO, pisar=True)
        assert res.estado == "actualizada" and sp.lista["uris"] == URIS

    def test_dry_lee_y_no_escribe(self):
        sp = Falso(["spotify:track:9"])
        res = SB.publicar_en(sp, BORRADOR, self.PREVIO, dry=True)
        assert res.estado == "dry" and sp.escrituras == []

    def test_sin_registro_y_distinta_frena(self):
        res = SB.publicar_en(Falso(["spotify:track:7"]), BORRADOR, None)
        assert res.estado == "frenada"


def _publicar(tmp_path, monkeypatch, sp, previo=None, **kw):
    import spotify_sync
    (tmp_path / "data").mkdir(exist_ok=True)
    if previo is not None:
        (tmp_path / "data" / "spotify_publicado.json").write_text(json.dumps({"pl": previo}), encoding="utf-8")
    monkeypatch.setattr(SB, "RAIZ", tmp_path)
    monkeypatch.setattr(spotify_sync, "acceso", lambda: "token")
    monkeypatch.setattr(spotify_sync, "Spotify", lambda tok: sp)
    return SB.publicar(BORRADOR, **kw)


def _registro(tmp_path):
    f = tmp_path / "data" / "spotify_publicado.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None



@pytest.mark.unit
class TestPublicar:
    PREVIO = {"set": "159", "nombre": "159. Work", "uris": ["spotify:track:9"], "fecha": "2026-12-01"}

    def test_publica_y_anota_lo_que_leyo(self, tmp_path, monkeypatch):
        assert _publicar(tmp_path, monkeypatch, Falso(["spotify:track:9"]), self.PREVIO) is True
        assert _registro(tmp_path)["pl"]["uris"] == URIS and _registro(tmp_path)["pl"]["set"] == "159"

    def test_frenada_no_anota_ni_escribe(self, tmp_path, monkeypatch):
        sp = Falso(["spotify:track:7"])
        assert _publicar(tmp_path, monkeypatch, sp, self.PREVIO) is False
        assert sp.escrituras == [] and _registro(tmp_path)["pl"] == self.PREVIO

    def test_dry_no_anota(self, tmp_path, monkeypatch):
        sp = Falso(["spotify:track:9"])
        assert _publicar(tmp_path, monkeypatch, sp, self.PREVIO, dry=True) is True
        assert sp.escrituras == [] and _registro(tmp_path)["pl"] == self.PREVIO

    def test_sin_cuota_queda_pendiente(self, tmp_path, monkeypatch, capsys):
        import requests

        class SinCuota(Falso):
            def get(self, ruta, **params):
                r = requests.Response()
                r.status_code, r.headers["Retry-After"] = 429, "7200"
                raise requests.HTTPError(response=r)
        assert _publicar(tmp_path, monkeypatch, SinCuota([]), self.PREVIO) is False
        assert "vuelve en 2.0 h" in capsys.readouterr().out and _registro(tmp_path)["pl"] == self.PREVIO


@pytest.mark.unit
def test_candidatos_de_punta_a_punta_sin_spotify_ni_muzpa(tmp_path, monkeypatch, capsys):
    """El camino entero de `candidatos` con el pool, Spotify y Muzpa falsos: arma, ordena e imprime."""
    borr = tmp_path / "set_borradores"
    borr.mkdir()
    temas = [{"spotify_id": s, "artista": a, "titulo": t, "estado": "aprobado", "key": k, "bpm": 122}
             for s, a, t, k in (("v1", "A", "Antes", "6A"), ("sale", "B", "Sale", "6A"), ("v2", "C", "Despues", "7A"))]
    (borr / "999.json").write_text(json.dumps({"num": 999, "playlist": "pl", "temas": temas, "cambiados": [],
                                               "rondas": []}), encoding="utf-8")
    pool = {s: {"spotify_id": s, "artista": a, "titulo": a + " tema", "coaparicion": co, "por_sello": 0,
                "por_artista": 0, "voz_probable": False}
            for s, a, co in (("x", "Lejos", 3), ("y", "Cerca", 2), ("z", "Rapido", 1))}
    datos = {"Lejos": ("12A", 122), "Cerca": ("6A", 122), "Rapido": ("6A", 124.5)}
    monkeypatch.setattr(SB, "BORRADORES", borr)
    monkeypatch.setattr(SB, "pedido_del_set", lambda num, campo: None)
    monkeypatch.setattr(SB, "_spotify", lambda: None)
    monkeypatch.setattr(SB, "_pool_crudo", lambda s, b, r=False: pool)
    monkeypatch.setattr(SB, "_muzpa", lambda: (None, None))
    monkeypatch.setattr(SB, "muzpa_info", lambda sm, api, a, t: {
        "muzpa_id": 1, "muzpa_nombre": t, "key": datos[a][0], "bpm": datos[a][1],
        "genero": "Progressive House", "duracion": "7:00"})
    SB.cmd_candidatos(999, 2, top=5)
    out = capsys.readouterr().out
    assert "sin tope, cobra costo_por_distancia" in out
    assert out.index("Cerca - Cerca tema") < out.index("Lejos - Lejos tema")   # el salto de rueda baja, no sale
    assert "casi (BPM <= 3" in out and "Rapido - Rapido tema" in out
