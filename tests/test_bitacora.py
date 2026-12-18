# -*- coding: utf-8 -*-
"""bitacora.py: la entrada nueva va arriba con su (N) y sus dos `---`, y revisar ve lo que se pierde a mano.

Todo sobre bitacoras chicas en memoria o en tmp_path: docs/BITACORA.md no se toca.
"""
import datetime as dt
import io
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))

import bitacora as B  # noqa: E402

INTRO = "# Bitácora\n\nQué pasó, por fecha. **Lo nuevo va arriba.**\n\n---\n\n"
HOY = dt.date(2026, 12, 18)


def armar(*entradas: tuple[str, str], seps: bool = True) -> str:
    sep = "\n---\n\n" if seps else "\n"
    return INTRO + sep.join(f"{t}\n\n{c}\n" for t, c in entradas)


def lineas(texto: str) -> list[str]:
    return texto.splitlines(keepends=True)


# ----------------------------------------------------------------- el numero del dia

@pytest.mark.unit
@pytest.mark.parametrize("titulos,esperado", [
    (["## 2026-12-18 (2) — b", "## 2026-12-18 (1) — a"], 3),
    (["## 2026-12-18 — sin numero"], 2),                       # una del dia sin numero cuenta como una
    (["## 2026-12-18 (noche, 6) — x", "## 2026-12-18 (tarde) — y"], 7),
    (["## 2026-12-17 (9) — ayer"], 1),
    (["## 2026-12-18 (empezado el 11 a la noche) — z"], 2),   # el 11 no es un numero de entrada
])
def test_siguiente_numero(titulos, esperado):
    assert B.siguiente_numero(lineas(armar(*[(t, "x") for t in titulos])), HOY) == esperado


# ----------------------------------------------------------------- nueva

@pytest.mark.unit
def test_nueva_va_arriba_con_separador_antes_y_despues():
    viejo = armar(("## 2026-12-18 (1) — primera", "texto uno"), ("## 2026-12-17 — ayer", "texto dos"))
    nuevo, encabezado = B.con_entrada_nueva(viejo, "segunda tanda", "- lo que se hizo\n", HOY)
    assert encabezado == "## 2026-12-18 (2) — segunda tanda"
    assert nuevo == INTRO + "## 2026-12-18 (2) — segunda tanda\n\n- lo que se hizo\n\n---\n\n" + viejo[len(INTRO):]
    assert not B.separadores_faltantes(lineas(nuevo))


@pytest.mark.unit
def test_nueva_respeta_los_fin_de_linea_del_archivo():
    viejo = armar(("## 2026-12-17 — ayer", "texto")).replace("\n", "\r\n")
    nuevo, _ = B.con_entrada_nueva(viejo, "hoy", "linea 1\nlinea 2", HOY)
    assert "\n" not in nuevo.replace("\r\n", "") and nuevo.endswith(viejo[len(INTRO.replace("\n", "\r\n")):])


@pytest.mark.unit
def test_nueva_sin_separador_en_la_intro_lo_agrega():
    viejo = "# Bitácora\n\nintro\n\n## 2026-12-17 — ayer\n\ntexto\n"
    nuevo, _ = B.con_entrada_nueva(viejo, "hoy", "algo", HOY)
    assert nuevo == "# Bitácora\n\nintro\n\n---\n\n## 2026-12-18 (1) — hoy\n\nalgo\n\n---\n\n## 2026-12-17 — ayer\n\ntexto\n"


@pytest.mark.unit
def test_nueva_en_bitacora_vacia_no_deja_separador_colgando():
    nuevo, _ = B.con_entrada_nueva("# Bitácora\n", "la primera", "algo", HOY)
    assert nuevo == "# Bitácora\n\n---\n\n## 2026-12-18 (1) — la primera\n\nalgo\n"


@pytest.mark.unit
def test_nueva_rechaza_un_texto_con_otro_encabezado():
    with pytest.raises(ValueError):
        B.con_entrada_nueva(armar(("## 2026-12-17 — ayer", "x")), "hoy", "algo\n## 2026-12-18 — otra\n", HOY)


@pytest.mark.unit
def test_nueva_sin_titulo_no_entra():
    with pytest.raises(ValueError):
        B.con_entrada_nueva(armar(("## 2026-12-17 — ayer", "x")), "  ", "algo", HOY)


# ----------------------------------------------------------------- revisar

@pytest.mark.unit
def test_ve_los_separadores_que_faltan():
    texto = armar(("## 2026-12-18 (2) — b", "x"), ("## 2026-12-18 (1) — a", "y"), ("## 2026-12-17 — c", "z"),
                  seps=False)
    faltan = B.separadores_faltantes(lineas(texto))
    assert [e.titulo for e in faltan] == ["## 2026-12-18 (1) — a", "## 2026-12-17 — c"]


@pytest.mark.unit
def test_marca_solo_la_entrada_metida_mal_y_dice_donde_va():
    # como el 2026-12-18: una del 12-01 entre las del 11-28, con otra del 12-01 mas arriba
    texto = armar(("## 2026-12-02 — d", "4"), ("## 2026-12-01 — c", "3"), ("## 2026-11-29 — b", "2"),
                  ("## 2026-11-28 (2) — a2", "1b"), ("## 2026-12-01 — tarde", "tarde"),
                  ("## 2026-11-28 — a", "1"))
    malas = B.fuera_de_orden(lineas(texto))
    assert [(m.titulo, d.titulo) for m, d in malas] == [("## 2026-12-01 — tarde", "## 2026-12-01 — c")]


@pytest.mark.unit
def test_arreglar_mueve_la_entrada_entera_y_agrega_separadores_sin_tocar_el_texto():
    texto = INTRO + ("## 2026-12-02 — d\n\n4\n\n---\n\n## 2026-12-01 — c\n\n3\n\n---\n\n## 2026-11-29 — b\n\n2\n\n"
                     "---\n\n## 2026-12-01 — tarde\n\n- tarde\n  sigue\n\n## 2026-11-28 — a\n\n1\n"
                     "## 2026-11-27 — z\n\n0\n")
    arreglado = B.arreglar(texto)
    assert arreglado == INTRO + ("## 2026-12-02 — d\n\n4\n\n---\n\n## 2026-12-01 — tarde\n\n- tarde\n  sigue\n\n---\n\n"
                                 "## 2026-12-01 — c\n\n3\n\n---\n\n## 2026-11-29 — b\n\n2\n\n---\n\n"
                                 "## 2026-11-28 — a\n\n1\n\n---\n\n## 2026-11-27 — z\n\n0\n")
    assert B.solo_formato(texto, arreglado)
    assert B.arreglar(arreglado) == arreglado                  # una segunda pasada no cambia nada


@pytest.mark.unit
def test_solo_formato_ve_una_letra_cambiada():
    texto = armar(("## 2026-12-17 — ayer", "texto"))
    assert not B.solo_formato(texto, texto.replace("texto", "textp"))
    assert B.solo_formato(texto, texto.replace("\n---\n", "\n"))


# ----------------------------------------------------------------- la linea de comandos

@pytest.mark.unit
def test_revisar_sale_con_1_si_hay_algo_y_con_0_si_esta_bien(tmp_path):
    mal, bien = tmp_path / "mal.md", tmp_path / "bien.md"
    mal.write_text(armar(("## 2026-12-18 — b", "x"), ("## 2026-12-17 — a", "y"), seps=False), encoding="utf-8")
    bien.write_text(armar(("## 2026-12-18 — b", "x"), ("## 2026-12-17 — a", "y")), encoding="utf-8")
    for ruta, codigo in ((mal, 1), (bien, 0)):
        with pytest.raises(SystemExit) as fin:
            B.main(["revisar", "--bitacora", str(ruta)])
        assert fin.value.code == codigo


@pytest.mark.unit
def test_revisar_arreglar_escribe_y_relee(tmp_path):
    ruta = tmp_path / "b.md"
    ruta.write_text(armar(("## 2026-12-18 — b", "x"), ("## 2026-12-17 — a", "y"), seps=False), encoding="utf-8")
    with pytest.raises(SystemExit) as fin:
        B.main(["revisar", "--arreglar", "--bitacora", str(ruta)])
    assert fin.value.code == 0
    assert ruta.read_text(encoding="utf-8") == armar(("## 2026-12-18 — b", "x"), ("## 2026-12-17 — a", "y"))


@pytest.mark.unit
def test_nueva_por_linea_de_comandos(tmp_path, monkeypatch):
    ruta, texto = tmp_path / "b.md", tmp_path / "t.md"
    ruta.write_text(armar(("## 2026-12-18 (1) — a", "x")), encoding="utf-8")
    texto.write_text("- hecho\n", encoding="utf-8")
    B.main(["nueva", "dry", "--archivo", str(texto), "--fecha", "2026-12-18", "--bitacora", str(ruta), "--dry"])
    assert "(2) — dry" not in ruta.read_text(encoding="utf-8")
    B.main(["nueva", "la b", "--archivo", str(texto), "--fecha", "2026-12-18", "--bitacora", str(ruta)])
    assert B.entradas(lineas(ruta.read_text(encoding="utf-8")))[0].titulo == "## 2026-12-18 (2) — la b"
    monkeypatch.setattr(sys, "stdin", io.StringIO("desde stdin\n"))
    B.main(["nueva", "la c", "--fecha", "2026-12-18", "--bitacora", str(ruta)])
    final = ruta.read_text(encoding="utf-8")
    assert final.startswith(INTRO + "## 2026-12-18 (3) — la c\n\ndesde stdin\n\n---\n\n## 2026-12-18 (2) — la b")
