"""renderizar_pases: que pases faltan, como se juntan en tiras, y que el render quede verificado.

Ningun test renderiza ni lanza procesos: el render y el lanzamiento se reemplazan por falsos."""
import json
import os
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ / "scripts")]

import renderizar_pases as RP  # noqa: E402
import revisar_set as R  # noqa: E402
from plomo import pases as registro  # noqa: E402


def _t(cid, title="T"):
    return {"content_id": cid, "title": title, "artist": "A"}


def _fuentes(recetas, arbol=None):
    return R.Fuentes(recetas, {}, arbol, "navidad" if arbol else None, frozenset(), None, None, None)


def test_tiras_juntan_los_pases_seguidos_que_faltan():
    secs = [("168v24", ["a", "b", "c", "d", "e", "f"], 123.0)]
    falta = {("b", "c"), ("c", "d"), ("e", "f")}
    assert RP.tiras(secs, falta) == [RP.Tira("168v24", ("b", "c", "d"), 123.0), RP.Tira("168v24", ("e", "f"), 123.0)]


def test_un_pase_va_en_una_sola_tira_la_primera_lista_que_lo_tiene():
    secs = [("168", ["a", "b", "c"], 123.0), ("camino", ["x", "b", "c", "y"], 124.0)]
    falta = {("b", "c"), ("x", "b")}
    assert RP.tiras(secs, falta) == [RP.Tira("168", ("b", "c"), 123.0), RP.Tira("camino", ("x", "b"), 124.0)]


def test_faltan_saca_lo_medido_y_lo_que_sono_en_el_cdj():
    pares = {("a", "b"): [], ("b", "c"): [], ("c", "d"): []}
    assert RP.faltan(pares, {("a", "b"): {}}, {("b", "c"): "pen"}) == {("c", "d")}


def test_secuencias_al_tempo_de_cada_set_y_cada_camino():
    recetas = {"168": {"_nota": "v24 (x)", "tracks": [_t("a"), _t("b"), _t("c")]}}
    arbol = {"ramas": [{"clave": "2A", "tracks": [_t("p"), _t("q")]}, {"clave": "3B", "tracks": [_t("b"), _t("c")]}],
             "caminos": {"AAA (= 165)": [["2A"]], "ABB": [["2A"], ["3B"]]},
             "puentes": [{"sale": "q", "entra": "c"}]}
    bpm = {"a": 122, "b": 123, "c": 123, "p": 124, "q": 124}
    secs = RP.secuencias(_fuentes(recetas, arbol), bpm)
    assert secs[0] == ("168v24", ["a", "b", "c"], 123.0)          # la mediana del set, no la de una tira
    assert secs[1] == ("navidad_AAA165", ["p", "q"], 124.0)
    assert secs[2] == ("navidad_ABB", ["p", "q", "b", "c"], 123.5)
    assert secs[3] == ("navidad_puente", ["q", "c"], 123.0)        # puente suelto: el tempo del primer set


def test_nombre_de_render_no_pisa_uno_anterior(tmp_path):
    t = RP.Tira("168v24", ("1", "2", "3"), 123.0)
    nombres = {"1": "Zanzibar (Sthlm Edit)", "3": "Inferno (Extended Mix)"}
    assert RP.nombre_de_render(t, nombres, tmp_path) == "pase_168v24_Zanzibar_Inferno"
    (tmp_path / "pase_168v24_Zanzibar_Inferno_mix.json").write_text("{}", encoding="utf-8")
    assert RP.nombre_de_render(t, nombres, tmp_path) == "pase_168v24_Zanzibar_Inferno_2"


def test_sin_importar_no_se_renderiza():
    assert RP.sin_importar(RP.Tira("x", ("12", "muzpa:9"), 123.0)) == ["muzpa:9"]


def test_lo_que_quedo_lee_el_registro_de_ese_render(tmp_path, monkeypatch):
    reg = tmp_path / "pases.json"
    render = tmp_path / "pase_x_mix.json"
    entradas = [registro.entrada("1", "2", "A - Uno", "B - Dos", {"flameo_ms": 0.0, "ok": True}, render, "2026-12-18")]
    registro.anotar(entradas, reg)
    monkeypatch.setattr(registro, "leer", lambda ruta=reg: json.loads(reg.read_text(encoding="utf-8"))["pases"])
    hechas, no = RP.lo_que_quedo(RP.Tira("x", ("1", "2", "3"), 123.0), "pase_x", tmp_path)
    assert [(e["sale"], e["entra"]) for e in hechas] == [("1", "2")] and no == [("2", "3")]
    assert "ok" in RP.fila(hechas[0]) and "golpe 0.0 ms" in RP.fila(hechas[0])


def test_correr_renderiza_de_a_uno_y_cuenta_lo_que_no_quedo(tmp_path, monkeypatch, capsys):
    hechos = []
    monkeypatch.setattr(RP, "CANDADO", tmp_path / ".lock")
    monkeypatch.setattr(RP, "esperar_turno", lambda: None)
    monkeypatch.setattr(RP, "nombre_de_render", lambda t, n: f"pase_{t.ids[0]}")
    monkeypatch.setattr(RP, "renderizar", lambda t, nombre: hechos.append(nombre) or 0)
    quedo = {"pase_1": ([{"sale": "1", "entra": "2", "sale_tema": "U", "entra_tema": "D", "ok": True}], []),
             "pase_5": ([], [("5", "6")])}
    monkeypatch.setattr(RP, "lo_que_quedo", lambda t, nombre: quedo[nombre])
    with RP.candado(tmp_path / "otro.lock"):
        pass
    fallas = RP.correr([RP.Tira("168", ("1", "2"), 123.0), RP.Tira("168", ("5", "6"), 123.0)], {})
    assert hechos == ["pase_1", "pase_5"] and fallas == 1
    assert "sin anotar: 5 > 6" in capsys.readouterr().out
    assert not (tmp_path / ".lock").exists()                    # el candado se suelta al terminar


def test_un_candado_de_un_proceso_muerto_se_saca_solo(tmp_path, monkeypatch):
    lock = tmp_path / ".lock"
    lock.write_text("999999", encoding="utf-8")
    monkeypatch.setattr(RP, "_vivo", lambda pid: False)
    with RP.candado(lock):
        assert lock.read_text(encoding="utf-8") == str(os.getpid())
    assert not lock.exists()


def test_comando_de_fondo():
    cmd = RP.comando(["168", "169"], "navidad")
    assert Path(cmd[1]).name == "renderizar_pases.py" and cmd[2:] == ["168", "169", "--arbol", "navidad"]
    assert RP.comando(["170"], None)[2:] == ["170"]


# --- cambiar_tema despues de --escribir

@pytest.fixture
def ct_real(monkeypatch):
    import cambiar_tema as ct
    monkeypatch.setattr(ct, "DATA", RAIZ / "data")
    return ct


def test_cambiar_tema_lanza_los_que_faltan_en_segundo_plano(ct_real, monkeypatch, capsys):
    lanzados = []
    tira = RP.Tira("168v25", ("1", "2"), 123.0)
    monkeypatch.setattr(RP, "pendientes", lambda sets, arbol: ([tira], {"1": "Uno", "2": "Dos"}))
    monkeypatch.setattr(RP, "lanzar_en_fondo", lambda sets, arbol: lanzados.append((sets, arbol)) or 4321)
    ct_real.pases_sin_render(["168", "169"], "navidad", lanzar=True)
    salida = capsys.readouterr().out
    assert lanzados == [(["168", "169"], "navidad")] and "Uno > Dos" in salida and "pid 4321" in salida


def test_cambiar_tema_sin_render_solo_dice_el_comando(ct_real, monkeypatch, capsys):
    monkeypatch.setattr(RP, "pendientes", lambda sets, arbol: ([RP.Tira("168", ("1", "2"), 123.0)], {}))
    monkeypatch.setattr(RP, "lanzar_en_fondo", lambda *a: pytest.fail("no tenia que lanzar"))
    ct_real.pases_sin_render(["168"], "navidad", lanzar=False)
    assert "python scripts/renderizar_pases.py 168 --arbol navidad" in capsys.readouterr().out


def test_cambiar_tema_con_datos_de_prueba_no_lanza_nada(monkeypatch, tmp_path, capsys):
    import cambiar_tema as ct
    monkeypatch.setattr(ct, "DATA", tmp_path)
    monkeypatch.setattr(RP, "pendientes", lambda *a: pytest.fail("no tenia que calcular"))
    ct.pases_sin_render(["9"], None, lanzar=True)
    assert "datos de prueba" in capsys.readouterr().out
