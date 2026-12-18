# -*- coding: utf-8 -*-
"""data/pen_pendiente.json y el diagnostico de cada corrida de sync_pen (plomo.pen_pendiente)."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "scripts"))

from plomo import pen_pendiente as pp  # noqa: E402
from plomo.pen import Nodo, comparar  # noqa: E402


def nodo(ruta: str, carpeta: bool = False, *temas: str) -> Nodo:
    return Nodo(ruta, tuple(ruta.split("/")), carpeta, temas)


ARBOL = "Pro DJ Library/Sets Armados/0 Fechas/NAVIDAD 2026/NAVIDAD 2026 · Árbol"
CARPETAS = [nodo("Pro DJ Library", True), nodo("Pro DJ Library/Sets Armados", True),
            nodo("Pro DJ Library/Sets Armados/0 Fechas", True),
            nodo("Pro DJ Library/Sets Armados/0 Fechas/NAVIDAD 2026", True), nodo(ARBOL, True)]
# Las 8 ramas como estan hoy en Rekordbox y en el pen, y como quedan en la proxima pasada (2026-12-18)
RAMAS = {"1 · Tronco · 17'": "1 · Tronco", "2A · 165 · Magma · 38'": "2A · 165 · Magma",
         "2B · 168 · Fogbows · 23'": "2B · 168 · Fogbows", "3A · 165 · Olimpo · 33'": "3A · 165 · Olimpo",
         "3B · 168 · Shimo Kitazawa · 33'": "3B · 168 · Shimo Kitazawa", "4A · 165 · Jumbo · 16'": "4A · 165 · Jumbo",
         "4B · 168 · Pulente · 49'": "4B · 168 · Pulente", "5 · Cierre · 9'": "5 · Cierre"}
SETS = {"168. NAVIDAD 2026 — 2h11": "168. NAVIDAD 2026 — 2h15",
        "169. NAVIDAD 2026 · tramo oscuro — 1h43": "169. NAVIDAD 2026 · tramo oscuro — 1h45"}
FECHA = "Pro DJ Library/Sets Armados/0 Fechas/NAVIDAD 2026"


def navidad(renombrada: bool) -> list[Nodo]:
    ramas = [nodo(f"{ARBOL}/{nuevo if renombrada else viejo}", False, f"t{i}", "x")
             for i, (viejo, nuevo) in enumerate(RAMAS.items())]
    sets = [nodo(f"{FECHA}/{nuevo if renombrada else viejo}", False, f"s{i}")
            for i, (viejo, nuevo) in enumerate(SETS.items())]
    return CARPETAS + ramas + sets


def lectura(nodos, cuando="2026-12-17 14:32:00", leida=True) -> pp.Lectura:
    return pp.Lectura(cuando, "prueba", RAIZ / "outputs" / "x" / "pen_01.json", tuple(nodos), leida)


@pytest.mark.unit
class TestNavidad:
    """El caso real: las 8 ramas pierden los minutos y el 168 y el 169 cambian de duracion. Una lista
    renombrada entra al pen como nueva y el Sync Manager no borra la vieja: van las 10 a borrar."""

    def test_las_renombradas_van_a_llevar_y_las_viejas_a_borrar(self):
        inf = comparar(navidad(False), navidad(True))
        solas = {n.nombre: "la borra sync_pen" for n in inf.viejas}
        p = pp.armar(inf, solas, lectura(navidad(False)), {}, "prueba", "2026-12-18 16:00:00")
        assert sorted(it["lista"].split(" / ")[-1] for it in p["llevar"]) == sorted([*RAMAS.values(), *SETS.values()])
        assert sorted(it["lista"].split(" / ")[-1] for it in p["borrar"]) == sorted([*RAMAS, *SETS])
        assert all(it["por"] == "falta" for it in p["llevar"])
        assert pp.resumen(pp.con_resumen(p)).startswith("pen: llevar 10, borrar 10 viejas (desde 18/12 16:00)")

    def test_sync_pen_las_borra_solas(self):
        # ni la rama vieja con la nueva, ni "2h11" con "2h15", se confunden por pantalla: no hay digitos iguales
        import sync_pen
        pen = navidad(False)
        borrar = sync_pen.como_borrar(pen, comparar(pen, navidad(True)))
        assert len(borrar) == 10 and set(borrar.values()) == {"la borra sync_pen"}

    def test_el_pen_al_dia_no_tiene_pendiente(self):
        inf = comparar(navidad(True), navidad(True))
        p = pp.con_resumen(pp.armar(inf, {}, lectura(navidad(True)), {}, "prueba", "2026-12-18 16:00:00"))
        assert not pp.hay_pendiente(p)
        assert p["resumen"] == "pen: al dia; pen leido el 17/12 14:32"


@pytest.mark.unit
class TestDesde:
    def test_lo_que_sigue_pendiente_conserva_su_fecha(self):
        viejo = {"borrar": [{"lista": "A", "desde": "2026-12-10 10:00:00"}]}
        nuevos = {"llevar": [{"lista": "B"}], "borrar": [{"lista": "A"}, {"lista": "C"}]}
        out = pp.con_desde(nuevos, viejo, "2026-12-18 16:00:00")
        assert [it["desde"] for it in out["borrar"]] == ["2026-12-10 10:00:00", "2026-12-18 16:00:00"]
        assert out["llevar"][0]["desde"] == "2026-12-18 16:00:00"

    def test_el_mismo_nombre_en_otra_seccion_es_otra_cosa(self):
        viejo = {"borrar": [{"lista": "A", "desde": "2026-12-10 10:00:00"}]}
        out = pp.con_desde({"llevar": [{"lista": "A"}]}, viejo, "2026-12-18 16:00:00")
        assert out["llevar"][0]["desde"] == "2026-12-18 16:00:00"


@pytest.mark.unit
class TestArchivo:
    def test_se_escribe_solo_si_cambia_algo(self, tmp_path):
        f = tmp_path / "pen_pendiente.json"
        p1 = pp.actualizar(lambda p: {**p, "borrar": [{"lista": "A", "desde": "2026-12-18 10:00:00"}]}, f)
        antes = f.read_text(encoding="utf-8")
        p2 = pp.actualizar(lambda p: {**p, "borrar": [{"lista": "A", "desde": "2026-12-18 10:00:00"}]}, f)
        assert f.read_text(encoding="utf-8") == antes and p2["cambio"] == p1["cambio"]
        datos = json.loads(antes)
        assert list(datos)[0] == "resumen" and datos["desde"] == "2026-12-18 10:00:00"

    def test_marcar_cambio_anota_sin_repetir_y_el_resumen_lo_dice(self, tmp_path):
        f = tmp_path / "pen_pendiente.json"
        pp.anotar_marcadas(["10", "20"], f, cuando="2026-12-18 16:00:00")
        p = pp.anotar_marcadas(["20", "30"], f, cuando="2026-12-18 16:05:00")
        assert [m["id"] for m in p["marcadas"]] == ["10", "20", "30"]
        assert p["resumen"].startswith("pen: 3 listas marcadas para el pen desde 18/12 16:00, sin recalcular")

    def test_recalcular_cuenta_las_marcas_de_antes_y_guarda_las_de_despues(self):
        viejo = {"marcadas": [{"id": "1", "cuando": "2026-12-18 15:00:00"}, {"id": "2", "cuando": "2026-12-18 17:00:00"}],
                 "ultima_corrida": {"estado": "termino"}}
        inf = comparar([], [])
        p = pp.armar(inf, {}, lectura([]), viejo, "prueba", "2026-12-18 16:00:00")
        assert p["marcadas"] == [{"id": "2", "cuando": "2026-12-18 17:00:00"}]
        assert p["ultima_corrida"] == {"estado": "termino"}

    def test_un_archivo_roto_o_que_falta_es_un_pendiente_vacio(self, tmp_path):
        assert pp.leer(tmp_path / "no.json") == {}
        (tmp_path / "roto.json").write_text("{", encoding="utf-8")
        assert pp.leer(tmp_path / "roto.json") == {}


@pytest.mark.unit
class TestResumen:
    def test_sin_nada(self):
        assert "sin pendiente calculado" in pp.resumen({})

    def test_corriendo(self):
        p = {"ultima_corrida": {"estado": "corriendo", "modo": "sync", "inicio": "2026-12-18 16:05:00",
                                "carpeta": "outputs/pen_diagnostico/x"}}
        assert pp.resumen(p) == ("pen: sync_pen sync corriendo desde 18/12 16:05; el resultado va a "
                                 "outputs/pen_diagnostico/x")

    def test_paro_y_sembrado(self):
        p = {"pen_leido": {"cuando": "2026-12-17 14:32:00", "leido": False},
             "ultima_corrida": {"estado": "paro", "fin": "2026-12-18 16:30:00", "carpeta": "outputs/pen_diagnostico/x"},
             "borrar": [{"lista": "A", "como": "a mano: se confunde", "desde": "2026-12-18 10:00:00"}]}
        txt = pp.resumen(p)
        assert txt.startswith("pen: borrar 1 viejas (1 a mano) (desde 18/12 10:00); pen sembrado, sin leer, el 17/12 14:32")
        assert txt.endswith("paro: outputs/pen_diagnostico/x/veredicto.txt")


@pytest.mark.unit
class TestVeredicto:
    def test_ok(self):
        pen = navidad(True)
        assert pp.veredicto(comparar(pen, pen)) == f"OK: el pen igual a la compu ({len(pen)} listas)"

    def test_falta_dice_que_y_lo_de_a_mano(self):
        txt = pp.veredicto(comparar(navidad(False), navidad(True)), ["la carpeta X va a mano"])
        primera, *resto = txt.splitlines()
        assert primera == "FALTA ARREGLAR: 10 por llevar, 10 viejas por borrar (5 iguales)"
        assert resto[0].endswith("; y 2 mas") and resto[-1] == "  a mano: la carpeta X va a mano"

    def test_paro_sin_lectura(self):
        assert pp.veredicto(None, error="Rekordbox no se cerro").splitlines() == [
            "PARO: Rekordbox no se cerro", "SIN LEER: en esta corrida no se leyo el pen"]


@pytest.mark.unit
class TestLecturas:
    def test_ida_y_vuelta(self, tmp_path):
        pen = navidad(False)
        guardada = pp.guardar_lectura(tmp_path / "pen_01_antes.json", pen, "2026-12-17 14:32:00", "sembrado", leida=False)
        leida = pp.leer_lectura(guardada.archivo)
        assert leida.nodos == tuple(pen) and leida.leida is False and leida.cuando == "2026-12-17 14:32:00"

    def test_la_ultima_es_la_de_la_corrida_mas_nueva_y_su_ultima_lectura(self, tmp_path):
        pp.guardar_lectura(tmp_path / "2026-12-17_143200_sync" / "pen_03_final.json", [], "a", "o")
        pp.guardar_lectura(tmp_path / "2026-12-18_100000_dry" / "pen_01_antes.json", [], "b", "o")
        pp.guardar_lectura(tmp_path / "2026-12-18_100000_dry" / "pen_02_x.json", [], "c", "o")
        (tmp_path / "2026-12-18_120000_pendiente").mkdir()          # sin lectura: no cuenta
        assert pp.ultima_lectura(tmp_path).cuando == "c"
        assert pp.ultima_lectura(tmp_path / "no_existe") is None

    def test_podar_deja_las_nuevas_y_la_de_la_ultima_lectura(self, tmp_path):
        pp.guardar_lectura(tmp_path / "2026-12-01_000000_sync" / "pen_01.json", [], "a", "o")
        for dia in range(2, 6):
            (tmp_path / f"2026-12-0{dia}_000000_pendiente").mkdir()
        borradas = pp.podar(tmp_path, guardar=2)
        assert sorted(d.name for d in borradas) == ["2026-12-02_000000_pendiente", "2026-12-03_000000_pendiente"]
        assert (tmp_path / "2026-12-01_000000_sync").exists()


@pytest.mark.unit
class TestDiagnostico:
    def test_una_lectura_guarda_lo_leido_lo_esperado_y_la_copia_del_pen(self, tmp_path):
        pen_usb = tmp_path / "PIONEER"
        pen_usb.mkdir()
        (pen_usb / "export.pdb").write_bytes(b"pdb")
        (pen_usb / "playlists3.sync").write_bytes(b"sync")
        d = pp.Diagnostico(pp.carpeta_nueva("sync", tmp_path / "diag"), "sync")
        d.etapa("sync 1")
        pen, compu = navidad(False), navidad(True)
        inf = comparar(pen, compu)
        lect = d.lectura(pen_usb, pen, compu, inf)
        assert lect.archivo.name == "pen_01_sync_1.json"
        comp = json.loads((d.carpeta / "comparacion_01_sync_1.json").read_text(encoding="utf-8"))
        assert comp["esperaba"] == len(compu) and comp["encontro"] == len(pen) and len(comp["sobran"]) == 10
        assert (d.carpeta / "export_01_sync_1.pdb").read_bytes() == b"pdb"
        assert (d.carpeta / "playlists3_01_sync_1.sync").read_bytes() == b"sync"
        assert d.ultima == (lect, inf)

    def test_las_capturas_quedan_con_lo_que_leyo_el_ocr(self, tmp_path):
        from PIL import Image
        from plomo.pen_ui import Texto
        d = pp.Diagnostico(tmp_path, "sync")
        d.etapa("borrado 1")
        d.captura(Image.new("RGB", (40, 20), (30, 30, 30)), (0, 0, 40, 20), [Texto(1, 2, "Delete Playlist")])
        d.captura(Image.new("RGB", (40, 20)), (0, 0, 40, 20), [], "fallo OneLibrary X")
        assert sorted(p.name for p in (tmp_path / "capturas").glob("*.png")) == [
            "0001_borrado_1.png", "0002_fallo_onelibrary_x.png"]
        ocr = (tmp_path / "capturas" / "ocr.txt").read_text(encoding="utf-8")
        assert "Delete Playlist" in ocr.splitlines()[0]

    def test_la_salida_va_a_la_consola_y_al_archivo(self, tmp_path, capsys):
        d = pp.Diagnostico(tmp_path, "dry")
        with d.copiar_salida():
            print("hola pen")
        assert "hola pen" in capsys.readouterr().out
        assert (tmp_path / "salida.txt").read_text(encoding="utf-8") == "hola pen\n"


@pytest.mark.unit
class TestUnaCorridaPorVez:
    def test_un_pid_muerto_no_ocupa(self, tmp_path):
        (tmp_path / "corriendo.json").write_text(json.dumps({"pid": 999999, "creado": 1.0}), encoding="utf-8")
        assert pp.corriendo(tmp_path) is None
        pp.ocupar(tmp_path / "x", tmp_path)                        # lo pisa
        assert pp.corriendo(tmp_path)["pid"] == os.getpid()

    def test_otro_vivo_no_deja_arrancar_y_liberar_solo_suelta_lo_propio(self, tmp_path):
        otro = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        try:
            pp.ocupar(tmp_path / "x", tmp_path, pid=otro.pid)
            with pytest.raises(SystemExit, match="ya hay un sync_pen corriendo"):
                pp.ocupar(tmp_path / "y", tmp_path)
            pp.liberar(tmp_path)                                    # no es el mio: queda
            assert pp.corriendo(tmp_path)["pid"] == otro.pid
            pp.liberar(tmp_path, pid=otro.pid)
            assert pp.corriendo(tmp_path) is None
        finally:
            otro.kill()


@pytest.mark.unit
class TestMarcarCambio:
    XML = ('<?xml version="1.0" encoding="UTF-8"?>\r\n<PLAYLISTS>\r\n'
           '<NODE Id="20" ParentId="0" Attribute="1" Timestamp="0" Lib_Type="0" CheckType="0"/>\r\n'
           '<NODE Id="21" ParentId="20" Attribute="0" Timestamp="0" Lib_Type="0" CheckType="0"/>\r\n</PLAYLISTS>\r\n')

    def test_el_xml_de_rekordbox_queda_anotado_en_el_pendiente(self, tmp_path, monkeypatch):
        from plomo import config, rekordbox_db
        xml = tmp_path / "masterPlaylists6.xml"
        xml.write_bytes(self.XML.encode("utf-8"))
        monkeypatch.setattr(config, "REKORDBOX_XML_PATH", xml)
        monkeypatch.setattr(pp, "ARCHIVO", tmp_path / "pen_pendiente.json")
        rekordbox_db.marcar_cambio([str(0x20)], xml)
        assert sorted(m["id"] for m in pp.leer()["marcadas"]) == [str(0x20), str(0x21)]

    def test_una_copia_del_xml_no_anota_nada(self, tmp_path, monkeypatch):
        from plomo import rekordbox_db
        xml = tmp_path / "copia.xml"
        xml.write_bytes(self.XML.encode("utf-8"))
        monkeypatch.setattr(pp, "ARCHIVO", tmp_path / "pen_pendiente.json")
        assert rekordbox_db.marcar_cambio([str(0x20)], xml) == 2
        assert not (tmp_path / "pen_pendiente.json").exists()

    def test_si_anotar_falla_la_marca_queda_igual(self, tmp_path, monkeypatch, capsys):
        from plomo import config, rekordbox_db
        xml = tmp_path / "masterPlaylists6.xml"
        xml.write_bytes(self.XML.encode("utf-8"))
        monkeypatch.setattr(config, "REKORDBOX_XML_PATH", xml)
        monkeypatch.setattr(pp, "anotar_marcadas", lambda ids: (_ for _ in ()).throw(OSError("disco lleno")))
        assert rekordbox_db.marcar_cambio([str(0x21)], xml) == 1
        assert 'Id="21" ParentId="20" Attribute="0" Timestamp="0"' not in xml.read_text(encoding="utf-8")
        assert "no pude anotarlo" in capsys.readouterr().out
