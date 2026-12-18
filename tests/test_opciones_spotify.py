"""opciones_spotify publica con spotify_sync.publicar y anota lo ofrecido solo si la lista quedo igual.

Antes hacia un PUT directo y anotaba las ofertas antes de verificar: una lista que el DJ habia
editado desde el telefono se pisaba, y una que quedaba distinta igual dejaba ofertas anotadas.
Todo con un Spotify falso en memoria."""
import json
import re
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ / "scripts")]

import opciones_spotify as O  # noqa: E402
from spotify_sync import Spotify  # noqa: E402


class Falso(Spotify):
    """Una lista con nombre, descripcion y temas; cuenta lo que se escribe."""

    def __init__(self, uris, descripcion="", nombre="168 · Opciones", comerse=False):  # noqa: D107
        self.h, self.yo = {}, "dj"
        self.lista = {"name": nombre, "description": descripcion, "uris": list(uris)}
        self.escrituras, self.comerse = [], comerse

    def get(self, ruta, **params):
        m = re.fullmatch(r"/playlists/pl(/items)?", ruta)
        assert m, ruta
        if not m.group(1):
            return {"id": "pl", "name": self.lista["name"],
                    "description": self.lista["description"].replace("'", "&#x27;")}
        off, lim = params.get("offset", 0), params.get("limit", 100)
        pagina = self.lista["uris"][off:off + lim]
        return {"items": [{"item": {"uri": x, "name": x, "artists": [{"name": "A"}]}} for x in pagina],
                "next": None}

    def put(self, ruta, payload):
        self.escrituras.append((ruta, payload))
        if ruta.endswith("/items"):
            self.lista["uris"] = list(payload["uris"])[: -1 if self.comerse else None]
        else:
            self.lista.update(payload)
        return {}

    def post(self, ruta, payload):
        raise AssertionError("no tenia que agregar de a 100")


URIS = ["spotify:track:1", "spotify:track:2"]
TEXTO = "Opciones del 168 v25. 1-2: en lugar de Inferno's (#12)."


def test_publica_la_lista_y_despues_la_descripcion():
    sp = Falso(["spotify:track:9"], descripcion="vieja")
    previo = {"set": "168 opciones", "nombre": "168 · Opciones", "uris": ["spotify:track:9"], "fecha": "x"}
    res, desc_ok, mensajes = O.publicar_opciones(sp, "pl", URIS, TEXTO, previo)
    assert res.estado == "actualizada" and list(res.leidos) == URIS and desc_ok
    assert sp.lista["description"] == TEXTO and sp.lista["name"] == "168 · Opciones"   # el nombre no se toca
    assert [r for r, _ in sp.escrituras] == ["/playlists/pl/items", "/playlists/pl"]


def test_frena_si_el_dj_la_toco_y_no_escribe_nada():
    sp = Falso(["spotify:track:7"])                                   # el DJ la cambio desde el telefono
    previo = {"set": "168 opciones", "nombre": "168 · Opciones", "uris": ["spotify:track:9"], "fecha": "x"}
    res, desc_ok, _ = O.publicar_opciones(sp, "pl", URIS, TEXTO, previo)
    assert res.estado == "frenada" and not desc_ok and sp.escrituras == []


def test_si_queda_distinta_no_pone_la_descripcion():
    sp = Falso(["spotify:track:9"], comerse=True)
    previo = {"set": "168 opciones", "nombre": "168 · Opciones", "uris": ["spotify:track:9"], "fecha": "x"}
    res, desc_ok, _ = O.publicar_opciones(sp, "pl", URIS, TEXTO, previo)
    assert res.estado == "distinta" and not desc_ok and len(sp.escrituras) == 1


def test_dry_lee_y_no_escribe():
    sp = Falso(["spotify:track:9"], descripcion="vieja")
    previo = {"set": "168 opciones", "nombre": "168 · Opciones", "uris": ["spotify:track:9"], "fecha": "x"}
    res, desc_ok, mensajes = O.publicar_opciones(sp, "pl", URIS, TEXTO, previo, dry=True)
    assert res.estado == "dry" and desc_ok and sp.escrituras == []
    assert any("descripcion: cambiaria" in m for m in mensajes)


def test_descripcion_igual_con_comillas_de_spotify_no_se_reescribe():
    sp = Falso(URIS, descripcion=TEXTO)                                # Spotify la devuelve con &#x27;
    assert O.poner_descripcion(sp, "pl", TEXTO, dry=False) == (True, "descripcion: ya estaba igual")
    assert sp.escrituras == []


def test_con_ofertas_suma_sin_repetir_y_no_toca_el_registro():
    receta = {"_nota": "v25 (x)", "tracks": [{"content_id": c} for c in ("a", "b")],
              "_opciones": {"lugares": [{"lugar": 2, "ids": ["x", "y"]}]}}
    pool = {c: {"artist": c.upper(), "title": c} for c in ("x", "y")}
    reg = {"ofrecidos": [{"set": "168", "lugar": 2, "content_id": "x", "en_lugar_de": "b", "elegido": False}]}
    nuevo = O.con_ofertas(reg, "168", receta, pool, "2026-12-18")
    assert [o["content_id"] for o in nuevo["ofrecidos"]] == ["x", "y"] and len(reg["ofrecidos"]) == 1
    assert nuevo["ofrecidos"][1] == {"set": "168", "lugar": 2, "content_id": "y", "titulo": "Y - y",
                                     "fecha": "2026-12-18", "version": "v25", "elegido": False, "en_lugar_de": "b"}


def _main(tmp_path, monkeypatch, sp, *args, previo=None):
    data = tmp_path / "data"
    (data / "set_targets").mkdir(parents=True)
    receta = {"_nota": "v25 (x)", "tracks": [{"content_id": c} for c in ("a", "b")],
              "_opciones": {"playlist": "pl", "lugares": [{"lugar": 2, "ids": ["x", "y"]}]}}
    (data / "set_targets" / "set_168.json").write_text(json.dumps(receta), encoding="utf-8")
    (data / "opciones_ofrecidas.json").write_text(json.dumps({"ofrecidos": []}), encoding="utf-8")
    (data / "spotify_matches.json").write_text(json.dumps({"x": {"uri": URIS[0], "nombre": "X"},
                                                            "y": {"uri": URIS[1], "nombre": "Y"}}), encoding="utf-8")
    if previo is not None:
        (data / "spotify_publicado.json").write_text(json.dumps({"pl": previo}), encoding="utf-8")
    pool = {c: {"artist": c.upper(), "title": c.upper()} for c in ("a", "b", "x", "y")}
    monkeypatch.setattr(O, "DATA", data)
    monkeypatch.setattr(O, "REGISTRO", data / "opciones_ofrecidas.json")
    monkeypatch.setattr(O, "por_id", lambda _d: pool)
    import spotify_sync
    monkeypatch.setattr(spotify_sync, "acceso", lambda: "token")
    monkeypatch.setattr(spotify_sync, "Spotify", lambda tok: sp)
    monkeypatch.setattr(sys, "argv", ["opciones_spotify.py", "168", *args])
    O.main()
    return data


def test_main_anota_las_ofertas_y_el_registro_de_spotify_si_quedo_igual(tmp_path, monkeypatch):
    sp = Falso(["spotify:track:9"])
    data = _main(tmp_path, monkeypatch, sp, previo={"set": "168 opciones", "nombre": "168 · Opciones",
                                                    "uris": ["spotify:track:9"], "fecha": "x"})
    ofertas = json.loads((data / "opciones_ofrecidas.json").read_text(encoding="utf-8"))["ofrecidos"]
    assert [o["content_id"] for o in ofertas] == ["x", "y"]
    publicado = json.loads((data / "spotify_publicado.json").read_text(encoding="utf-8"))
    assert publicado["pl"]["uris"] == URIS and publicado["pl"]["set"] == "168 opciones"


def test_main_frenada_no_anota_ninguna_oferta(tmp_path, monkeypatch):
    sp = Falso(["spotify:track:7"])
    with pytest.raises(SystemExit, match="no se anoto ninguna oferta"):
        _main(tmp_path, monkeypatch, sp, previo={"set": "168 opciones", "nombre": "168 · Opciones",
                                                 "uris": ["spotify:track:9"], "fecha": "x"})
    ofertas = json.loads((tmp_path / "data" / "opciones_ofrecidas.json").read_text(encoding="utf-8"))
    assert ofertas == {"ofrecidos": []} and sp.escrituras == []


def test_main_dry_no_escribe_ningun_archivo(tmp_path, monkeypatch, capsys):
    sp = Falso(["spotify:track:9"])
    data = _main(tmp_path, monkeypatch, sp, "--dry", previo={"set": "168 opciones", "nombre": "168 · Opciones",
                                                            "uris": ["spotify:track:9"], "fecha": "x"})
    assert sp.escrituras == [] and "dry: no se publico" in capsys.readouterr().out
    assert json.loads((data / "opciones_ofrecidas.json").read_text(encoding="utf-8")) == {"ofrecidos": []}
    assert json.loads((data / "spotify_publicado.json").read_text(encoding="utf-8"))["pl"]["fecha"] == "x"


def test_si_falla_la_descripcion_la_lista_igual_queda_registrada(tmp_path, monkeypatch):
    sp = Falso(["spotify:track:9"], descripcion="vieja")
    original = sp.put

    def put(ruta, payload):
        if "description" in payload:
            raise RuntimeError("500")
        return original(ruta, payload)
    sp.put = put
    with pytest.raises(SystemExit) as e:
        _main(tmp_path, monkeypatch, sp, previo={"set": "168 opciones", "nombre": "168 · Opciones",
                                                 "uris": ["spotify:track:9"], "fecha": "x"})
    assert e.value.code == 1
    data = tmp_path / "data"
    assert len(json.loads((data / "opciones_ofrecidas.json").read_text(encoding="utf-8"))["ofrecidos"]) == 2
    assert json.loads((data / "spotify_publicado.json").read_text(encoding="utf-8"))["pl"]["uris"] == URIS
