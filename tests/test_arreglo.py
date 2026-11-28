"""Tests de scripts/arreglo.py: el loop se reparte por secciones sin perder ni duplicar notas."""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))

import arreglo  # noqa: E402
import numpy as np  # noqa: E402


def test_teselar_repite_el_ciclo_desde_el_arranque_de_la_seccion():
    notas = [[0.0, 1, 36, 100], [2.0, 1, 36, 100]]
    fuera = arreglo.teselar(notas, inicio=8.0, largo=6.0, ciclo=4.0)
    assert [n[0] for n in fuera] == [8.0, 10.0, 12.0]       # la de 14.0 cae afuera de la seccion


def test_patron_se_expande_sin_humanizar():
    pista = {"patron": {"pasos": [0, 8], "compases": 2, "altura": 36, "vel": 90},
             "humano": {"ms": 3, "semilla": 1}}
    crudas = arreglo.notas_crudas(pista)
    assert [n[0] for n in crudas] == [0.0, 2.0, 4.0, 6.0]
    assert all(n[0] % 1 == 0 for n in crudas)                # el jitter se aplica despues, al tema entero


def test_armar_pone_cada_pista_solo_en_sus_secciones():
    loop = {"nombre": "x", "bpm": 120, "compases": 1, "pistas": {
        "kick": {"patron": {"pasos": [0, 4, 8, 12], "compases": 1, "altura": 36}},
        "bajo": {"notas": [[0.5, 1, 26, 90]]}}}
    forma = {"nombre": "f", "secciones": [
        {"nombre": "intro", "compases": 2, "pistas": ["kick"]},
        {"nombre": "pleno", "compases": 1, "pistas": ["kick", "bajo"]}]}
    r = arreglo.armar(loop, forma)
    assert r["compases"] == 3 and r["circular"] is False
    assert len(r["pistas"]["kick"]["notas"]) == 12
    assert [n[0] for n in r["pistas"]["bajo"]["notas"]] == [8.5]
    assert "patron" not in r["pistas"]["kick"]


def test_variante_hereda_y_cambia():
    loop = {"nombre": "x", "bpm": 120, "compases": 1, "pistas": {
        "pad": {"notas": [[0, 4, 62, 90]], "ganancia_db": -13}}}
    forma = {"nombre": "f", "pistas": {"pad_bd": {"de": "pad", "cambios": {"ganancia_db": -6}}},
             "secciones": [{"nombre": "bd", "compases": 2, "pistas": ["pad_bd"]}]}
    r = arreglo.armar(loop, forma)
    assert r["pistas"]["pad_bd"]["ganancia_db"] == -6
    assert len(r["pistas"]["pad_bd"]["notas"]) == 2
    assert "pad" not in r["pistas"]


def test_pista_propia_de_la_forma_va_relativa_a_su_seccion():
    loop = {"nombre": "x", "bpm": 120, "compases": 1, "pistas": {}}
    forma = {"nombre": "f", "pistas": {"respiro": {"notas": [[2.0, 2, 60, 100]], "propia": True}},
             "secciones": [{"nombre": "a", "compases": 1, "pistas": []},
                           {"nombre": "agujero", "compases": 1, "pistas": ["respiro"]}]}
    r = arreglo.armar(loop, forma)
    assert [n[0] for n in r["pistas"]["respiro"]["notas"]] == [6.0]


def test_automatizacion_se_corre_con_cada_ciclo():
    autos = [{"objetivo": "volumen", "puntos": [[0, -60], [4, 0]]}]
    fuera = arreglo.teselar_autos(autos, arranques=[8.0, 12.0], ciclo=4.0)
    assert fuera[0]["puntos"] == [[8.0, -60], [12.0, 0], [12.0, -60], [16.0, 0]]


def test_auto_seccion_dura_la_seccion_y_no_se_reinicia_cada_ciclo():
    """a3: el fade de los hats del breakdown (0 -> -60 en 68 pulsos) se cortaba en 64, se
    repetia y entre ciclos interpolaba de -22 a 0: la bateria volvia a subir y se cortaba."""
    loop = {"nombre": "x", "bpm": 120, "compases": 1, "pistas": {
        "hat": {"patron": {"pasos": [2], "compases": 1, "altura": 42}}}}
    autos = [{"objetivo": "volumen", "puntos": [[0, 0], [6, -22], [10, -60]]}]
    forma = {"nombre": "f",
             "pistas": {"hat_sale": {"de": "hat", "auto_seccion": True,
                                     "cambios": {"automatizacion": autos}}},
             "secciones": [{"nombre": "a", "compases": 1, "pistas": []},
                           {"nombre": "bd", "compases": 3, "pistas": ["hat_sale"]}]}
    r = arreglo.armar(loop, forma)
    assert r["pistas"]["hat_sale"]["automatizacion"][0]["puntos"] == [[4.0, 0], [10.0, -22], [14.0, -60]]
    assert "auto_seccion" not in r["pistas"]["hat_sale"]


def test_sin_auto_seccion_la_automatizacion_sigue_al_ciclo_del_loop():
    loop = {"nombre": "x", "bpm": 120, "compases": 1, "pistas": {
        "hat": {"patron": {"pasos": [2], "compases": 1, "altura": 42},
                "automatizacion": [{"objetivo": "volumen", "puntos": [[0, -6], [4, 0]]}]}}}
    forma = {"nombre": "f", "secciones": [{"nombre": "a", "compases": 2, "pistas": ["hat"]}]}
    r = arreglo.armar(loop, forma)
    assert r["pistas"]["hat"]["automatizacion"][0]["puntos"] == [[0.0, -6], [4.0, 0], [4.0, -6], [8.0, 0]]


def test_la_forma_ajusta_el_master_sin_tocar_el_loop():
    loop = {"nombre": "x", "bpm": 120, "compases": 1, "pistas": {},
            "master": {"lufs": -9.0, "techo_dbtp": -1.0}}
    forma = {"nombre": "f", "master": {"lufs": -8.8, "lufs_ventana_compases": 16},
             "secciones": [{"nombre": "a", "compases": 1, "pistas": []}]}
    r = arreglo.armar(loop, forma)
    assert r["master"] == {"lufs": -8.8, "techo_dbtp": -1.0, "lufs_ventana_compases": 16}
    assert loop["master"] == {"lufs": -9.0, "techo_dbtp": -1.0}


def test_rango_de_pulsos_deja_solo_parte_de_la_seccion():
    loop = {"nombre": "x", "bpm": 120, "compases": 1, "pistas": {
        "kick": {"patron": {"pasos": [0, 4, 8, 12], "compases": 1, "altura": 36}}}}
    forma = {"nombre": "f",
             "pistas": {"kick_pick": {"de": "kick", "rango_pulsos": [[2, 4]]},
                        "kick_bloques": {"de": "kick", "rango_pulsos": [[0, 2], [8, 9]]}},
             "secciones": [{"nombre": "pickup", "compases": 1, "pistas": ["kick_pick"]},
                           {"nombre": "bd", "compases": 3, "pistas": ["kick_bloques"]}]}
    r = arreglo.armar(loop, forma)
    assert [n[0] for n in r["pistas"]["kick_pick"]["notas"]] == [2.0, 3.0]
    assert [n[0] for n in r["pistas"]["kick_bloques"]["notas"]] == [4.0, 5.0, 12.0]


def test_fidelidad_de_forma_premia_seguir_la_curva():
    import fidelidad_forma as ff
    real = {"drums": np.array([-20., -30, -40, -60]), "bass": np.array([-20., -70, -20, -70]),
            "other": np.array([-25., -24, -23, -22])}
    igual = {"bateria": real["drums"] - 5, "bajo": real["bass"], "melodico": real["other"]}
    al_reves = {"bateria": real["drums"][::-1], "bajo": real["bass"][::-1], "melodico": real["other"][::-1]}
    assert ff.comparar(real, igual)["bateria"]["correlacion"] == 1.0
    assert ff.comparar(real, al_reves)["bateria"]["correlacion"] < 0
