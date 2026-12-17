# -*- coding: utf-8 -*-
"""Que spotify_sync.py no pise una lista que el DJ toco desde el telefono.

POR QUE
-------
"Spotify manda, se actualiza hacia abajo" (el DJ, 2026-10-27): la lista de
Spotify es la verdad del set y el DJ la edita a mano. El sync la reemplazaba sin
leerla ni antes ni despues, y lo mismo ya habia pasado en YouTube: un script piso
la descripcion que el DJ habia escrito en Studio (youtube_canal.py).

Ahora el sync guarda lo ultimo que publico de cada lista y, antes de escribir,
lee Spotify: si no es lo que dejo, frena y muestra la diferencia. Despues de
escribir lee de vuelta y compara.

Todo con un Spotify falso en memoria: ninguna prueba habla con la API.
"""
import json
import re
import sys
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import spotify_sync as S  # noqa: E402
from spotify_sync import (  # noqa: E402
    Spotify,
    conflicto,
    diferencia,
    publicar,
    registrar_publicado,
)


def u(n: int) -> str:
    return f"spotify:track:{n:022d}"


def _http(codigo: int, ruta: str) -> requests.HTTPError:
    r = requests.Response()
    r.status_code = codigo
    return requests.HTTPError(f"{codigo} {ruta}", response=r)


class FalsoSpotify(Spotify):
    """Un Spotify en memoria con la forma de los endpoints nuevos.

    Pagina /items de a 100 como el de verdad y se niega a recibir mas de 100 por
    pedido, asi una prueba que rompe la paginacion falla aca y no en la API.
    """

    def __init__(self, listas: dict | None = None) -> None:  # noqa: D107
        self.h = {}
        self.yo = "dj"
        self.listas = {pid: {"name": lista["name"], "uris": list(lista["uris"])}
                       for pid, lista in (listas or {}).items()}
        self.escrituras: list[tuple[str, str, dict]] = []
        # Spotify "se come" el ultimo tema en cada escritura: simula una lista
        # que al leerla de vuelta no es lo que se mando.
        self.comerse = False

    def _ruta(self, ruta: str) -> tuple[str, bool]:
        m = re.fullmatch(r"/playlists/([^/]+)(/items)?", ruta)
        if not m or m.group(1) not in self.listas:
            raise _http(404, ruta)
        return m.group(1), bool(m.group(2))

    def get(self, ruta, **params):
        if ruta == "/me":
            return {"id": self.yo}
        if ruta == "/me/playlists":
            return {"items": [{"id": pid, "name": lista["name"], "owner": {"id": self.yo}}
                              for pid, lista in self.listas.items()], "next": None}
        pid, items = self._ruta(ruta)
        lista = self.listas[pid]
        if not items:
            return {"id": pid, "name": lista["name"]}
        off, lim = params.get("offset", 0), params.get("limit", 100)
        assert lim <= 100, "Spotify no da mas de 100 por pagina"
        pagina = lista["uris"][off:off + lim]
        return {"items": [{"item": {"uri": x, "name": f"Tema {x[-3:]}",
                                    "artists": [{"name": "Artista"}]}} for x in pagina],
                "next": "siguiente" if off + lim < len(lista["uris"]) else None}

    def _despues_de_escribir(self, pid: str) -> None:
        if self.comerse and self.listas[pid]["uris"]:
            self.listas[pid]["uris"].pop()

    def put(self, ruta, payload):
        self.escrituras.append(("PUT", ruta, payload))
        pid, items = self._ruta(ruta)
        if items:
            assert len(payload["uris"]) <= 100, "Spotify no acepta mas de 100 por pedido"
            self.listas[pid]["uris"] = list(payload["uris"])
            self._despues_de_escribir(pid)
        else:
            self.listas[pid]["name"] = payload["name"]
        return {}

    def post(self, ruta, payload):
        self.escrituras.append(("POST", ruta, payload))
        if ruta == "/me/playlists":
            pid = f"nueva{len(self.listas)}"
            self.listas[pid] = {"name": payload["name"], "uris": []}
            return {"id": pid}
        pid, items = self._ruta(ruta)
        assert items and len(payload["uris"]) <= 100
        self.listas[pid]["uris"] += payload["uris"]
        self._despues_de_escribir(pid)
        return {"snapshot_id": "x"}


NOMBRE = "07. Prueba — 1h — 2026-12-17"
PUBLICADO = [u(1), u(2), u(3)]
RECETA = [u(1), u(2), u(4)]          # la vuelta nueva: sale el 3, entra el 4


def previo(uris=PUBLICADO, nombre=NOMBRE) -> dict:
    return {"set": "7", "nombre": nombre, "uris": list(uris), "fecha": "2026-12-16"}


def spotify_con(uris, nombre=NOMBRE) -> FalsoSpotify:
    return FalsoSpotify({"pl": {"name": nombre, "uris": uris}})


# --------------------------------------------------------------------- diferencia
@pytest.mark.unit
class TestDiferencia:
    def test_agregado_y_sacado(self) -> None:
        d = diferencia([u(1), u(2), u(3)], [u(1), u(3), u(9)])
        assert d.agregados == (u(9),)
        assert d.sacados == (u(2),)
        assert d.movidos == ()

    def test_mover_uno_reporta_solo_ese(self) -> None:
        # Mover un tema corre de lugar a todos los de en medio; el que se movio
        # es uno solo y es el que hay que mostrar.
        d = diferencia([u(1), u(2), u(3), u(4), u(5)], [u(1), u(3), u(4), u(2), u(5)])
        assert d.movidos == (u(2),)
        assert d.agregados == d.sacados == ()

    def test_iguales_no_tiene_diferencia(self) -> None:
        assert diferencia(PUBLICADO, list(PUBLICADO)).vacia


# ---------------------------------------------------------------------- conflicto
@pytest.mark.unit
class TestConflicto:
    def test_lista_igual_a_lo_publicado_no_es_conflicto(self) -> None:
        assert conflicto(PUBLICADO, NOMBRE, previo(), RECETA, NOMBRE) is None

    def test_lista_editada_es_conflicto(self) -> None:
        assert conflicto([u(1), u(3)], NOMBRE, previo(), RECETA, NOMBRE)

    def test_si_spotify_ya_tiene_la_receta_no_hay_nada_que_pisar(self) -> None:
        # spotify_borrador.py publica a la misma lista sin pasar por el registro:
        # si la receta ya bajo de Spotify, no hay nada que proteger.
        assert conflicto(RECETA, NOMBRE, previo(), RECETA, NOMBRE) is None

    def test_sin_registro_y_distinta_de_la_receta_es_conflicto(self) -> None:
        assert conflicto(PUBLICADO, NOMBRE, None, RECETA, NOMBRE)

    def test_sin_registro_y_vacia_no_es_conflicto(self) -> None:
        assert conflicto([], NOMBRE, None, RECETA, NOMBRE) is None

    def test_renombrada_por_el_dj_es_conflicto(self) -> None:
        assert conflicto(PUBLICADO, "Nombre del telefono", previo(), RECETA, NOMBRE)

    def test_renombrada_en_la_receta_no_es_conflicto(self) -> None:
        assert conflicto(PUBLICADO, NOMBRE, previo(), RECETA, "07. Nuevo nombre") is None


# ----------------------------------------------------------------------- publicar
@pytest.mark.unit
class TestPublicar:
    def test_lista_editada_frena_y_no_escribe(self) -> None:
        sp = spotify_con([u(1), u(3), u(9)])          # el DJ saco el 2 y agrego el 9
        r = publicar(sp, "pl", NOMBRE, RECETA, previo())
        assert not r.ok
        assert r.estado == "frenada"
        assert sp.escrituras == []
        assert sp.listas["pl"]["uris"] == [u(1), u(3), u(9)]
        texto = "\n".join(r.mensajes)
        assert "Tema 009" in texto                    # lo que agrego, con nombre
        assert u(2)[-3:] in texto                     # lo que saco

    def test_lista_igual_a_lo_publicado_sigue(self) -> None:
        sp = spotify_con(PUBLICADO)
        r = publicar(sp, "pl", NOMBRE, RECETA, previo())
        assert r.ok
        assert r.estado == "actualizada"
        assert sp.listas["pl"]["uris"] == RECETA
        assert list(r.leidos) == RECETA

    def test_lectura_posterior_distinta_da_error(self) -> None:
        sp = spotify_con(PUBLICADO)
        sp.comerse = True
        r = publicar(sp, "pl", NOMBRE, RECETA, previo())
        assert not r.ok
        assert r.estado == "distinta"
        # lo que se registra es lo que QUEDO, para que la proxima vuelta reintente
        # en vez de creer que el DJ la toco
        assert list(r.leidos) == RECETA[:-1]

    def test_pisar_pasa_y_avisa_que_piso(self) -> None:
        sp = spotify_con([u(1), u(3), u(9)])
        r = publicar(sp, "pl", NOMBRE, RECETA, previo(), pisar=True)
        assert r.ok
        assert sp.listas["pl"]["uris"] == RECETA
        assert any("--pisar" in m for m in r.mensajes)

    def test_sin_registro_y_coincide_con_la_receta_sigue_sin_escribir(self) -> None:
        sp = spotify_con(RECETA)
        r = publicar(sp, "pl", NOMBRE, RECETA, None)
        assert r.ok
        assert r.estado == "sin cambios"
        assert sp.escrituras == []

    def test_sin_registro_y_distinta_frena(self) -> None:
        sp = spotify_con(PUBLICADO)
        r = publicar(sp, "pl", NOMBRE, RECETA, None)
        assert not r.ok and r.estado == "frenada"
        assert sp.escrituras == []

    def test_sin_registro_y_vacia_publica(self) -> None:
        sp = spotify_con([])
        r = publicar(sp, "pl", NOMBRE, RECETA, None)
        assert r.ok
        assert sp.listas["pl"]["uris"] == RECETA

    def test_renombrada_por_el_dj_frena(self) -> None:
        sp = spotify_con(PUBLICADO, nombre="Lo que le puso el DJ")
        r = publicar(sp, "pl", NOMBRE, RECETA, previo())
        assert not r.ok
        assert sp.escrituras == []
        assert sp.listas["pl"]["name"] == "Lo que le puso el DJ"

    def test_receta_renombrada_renombra(self) -> None:
        sp = spotify_con(PUBLICADO)
        r = publicar(sp, "pl", "07. Nuevo nombre", RECETA, previo())
        assert r.ok
        assert sp.listas["pl"]["name"] == "07. Nuevo nombre"
        assert r.nombre_leido == "07. Nuevo nombre"

    def test_mas_de_100_va_en_pedidos_de_100_y_se_lee_entera(self) -> None:
        viejos = [u(i) for i in range(1, 151)]
        nuevos = [u(i) for i in range(1000, 1230)]
        sp = spotify_con(viejos)
        r = publicar(sp, "pl", NOMBRE, nuevos, previo(viejos))
        assert r.ok
        assert [(m, len(p["uris"])) for m, _, p in sp.escrituras] == [
            ("PUT", 100), ("POST", 100), ("POST", 30)]
        assert sp.listas["pl"]["uris"] == nuevos
        assert list(r.leidos) == nuevos

    def test_dry_no_escribe(self) -> None:
        sp = spotify_con(PUBLICADO)
        r = publicar(sp, "pl", "07. Otro", RECETA, previo(), dry=True)
        assert r.ok and r.estado == "dry"
        assert sp.escrituras == []


@pytest.mark.unit
def test_registrar_no_muta_el_registro() -> None:
    antes = {"pl": previo()}
    despues = registrar_publicado(antes, "pl", 7, NOMBRE, RECETA, "2026-12-17")
    assert antes["pl"]["uris"] == PUBLICADO
    assert despues["pl"] == {"set": "7", "nombre": NOMBRE, "uris": RECETA, "fecha": "2026-12-17"}


# ---------------------------------------------------------------- main, de punta a punta
@pytest.fixture
def raiz(tmp_path, monkeypatch):
    data = tmp_path / "data"
    (data / "set_targets").mkdir(parents=True)
    temas = [{"content_id": f"c{i}", "artist": "A", "title": f"T{i}"} for i in (1, 2, 4)]
    (data / "set_targets" / "set_7.json").write_text(
        json.dumps({"name": NOMBRE, "tracks": temas}), encoding="utf-8")
    (data / "pool.json").write_text(
        json.dumps([{"id": f"c{i}", "dur_seg": 400} for i in (1, 2, 4)]), encoding="utf-8")
    (data / "spotify_matches.json").write_text(json.dumps(
        {f"c{i}": {"uri": u(i), "nombre": f"A - T{i}"} for i in (1, 2, 4)}), encoding="utf-8")
    (data / "spotify_playlists.json").write_text(json.dumps({"7": "pl"}), encoding="utf-8")
    monkeypatch.setattr(S, "RAIZ", tmp_path)
    monkeypatch.setattr(S, "acceso", lambda: "token")
    return tmp_path


def correr(monkeypatch, sp: FalsoSpotify, *args: str) -> None:
    monkeypatch.setattr(S, "Spotify", lambda tok: sp)
    S.main(["7", *args])


def registro(raiz: Path) -> dict:
    f = raiz / "data" / "spotify_publicado.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


@pytest.mark.unit
class TestMain:
    def test_publica_y_registra(self, raiz, monkeypatch) -> None:
        sp = spotify_con([])
        correr(monkeypatch, sp)
        assert sp.listas["pl"]["uris"] == RECETA
        assert registro(raiz)["pl"]["uris"] == RECETA
        assert registro(raiz)["pl"]["nombre"] == NOMBRE

    def test_lista_editada_sale_con_error_y_no_toca_nada(self, raiz, monkeypatch) -> None:
        (raiz / "data" / "spotify_publicado.json").write_text(
            json.dumps({"pl": previo()}), encoding="utf-8")
        sp = spotify_con([u(1), u(3), u(9)])
        with pytest.raises(SystemExit) as fin:
            correr(monkeypatch, sp)
        assert fin.value.code not in (0, None)
        assert sp.escrituras == []
        assert registro(raiz)["pl"]["uris"] == PUBLICADO

    def test_pisar_reemplaza_y_registra(self, raiz, monkeypatch) -> None:
        (raiz / "data" / "spotify_publicado.json").write_text(
            json.dumps({"pl": previo()}), encoding="utf-8")
        sp = spotify_con([u(1), u(3), u(9)])
        correr(monkeypatch, sp, "--pisar")
        assert sp.listas["pl"]["uris"] == RECETA
        assert registro(raiz)["pl"]["uris"] == RECETA

    def test_lectura_distinta_sale_con_error(self, raiz, monkeypatch) -> None:
        sp = spotify_con([])
        sp.comerse = True
        with pytest.raises(SystemExit) as fin:
            correr(monkeypatch, sp)
        assert fin.value.code not in (0, None)
        assert registro(raiz)["pl"]["uris"] == RECETA[:-1]

    def test_archivo_no_escribe_en_spotify(self, raiz, monkeypatch) -> None:
        # El help de --archivo dice "no escribe en Spotify", y escribia igual.
        sp = spotify_con([u(9)])
        correr(monkeypatch, sp, "--archivo")
        assert sp.escrituras == []
        assert (raiz / "data" / "spotify" / "set_7.txt").exists()

    def test_dry_no_escribe_nada(self, raiz, monkeypatch) -> None:
        sp = spotify_con([])
        correr(monkeypatch, sp, "--dry")
        assert sp.escrituras == []
        assert registro(raiz) == {}

    def test_lista_borrada_se_crea(self, raiz, monkeypatch) -> None:
        sp = FalsoSpotify({})                         # el id guardado da 404
        correr(monkeypatch, sp)
        nuevas = [pid for pid in sp.listas]
        assert len(nuevas) == 1
        assert sp.listas[nuevas[0]]["uris"] == RECETA
        assert registro(raiz)[nuevas[0]]["uris"] == RECETA

    def test_error_que_no_es_404_no_crea_otra_lista(self, raiz, monkeypatch) -> None:
        # Un 500 o un corte de red al confirmar el id guardado no es "la borro":
        # crear otra lista con el mismo nombre deja al DJ con el link viejo.
        sp = spotify_con(PUBLICADO)
        original = sp.get

        def get_que_falla(ruta, **params):
            if ruta == "/playlists/pl":
                raise _http(500, ruta)
            return original(ruta, **params)

        sp.get = get_que_falla
        with pytest.raises(SystemExit):
            correr(monkeypatch, sp)
        assert sp.escrituras == []
