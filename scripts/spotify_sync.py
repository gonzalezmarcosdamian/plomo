# -*- coding: utf-8 -*-
"""Publica un set en Spotify, en orden, y lo vuelve a sincronizar en cada vuelta.

POR QUE
-------
"Haceme las listas en el orden en Spotify, las podes editar en cada iteracion?"
Si: la lista se busca por nombre y se REEMPLAZA su contenido, asi que conserva
la misma URL, el mismo lugar en la carpeta y lo que el DJ le haya puesto de
portada o descripcion. Cada iteracion del set es un `spotify_sync.py NNN` mas,
no una lista nueva.

QUE NO PUEDE
------------
Poner un tema que no esta en Spotify. La biblioteca es de Extended Mixes de
sellos chicos y una parte no llega al streaming; el script dice cuales faltaron
en vez de poner cualquier otra version. Un tema que no aparece no se reemplaza
por el radio edit ni por otro remix: seria una lista que suena distinto de lo
que el DJ va a tocar.

LOS ENDPOINTS VIEJOS DEVUELVEN 403, Y PARECE OTRA COSA
------------------------------------------------------
Spotify deprecó `/users/{id}/playlists` y `/playlists/{id}/tracks`, y en vez de
404 o de un mensaje que lo diga, devuelve **403 Forbidden** con el cuerpo vacio.
Eso se lee como "no tenes permiso" y manda a buscar el problema donde no esta:
scopes, cuenta, modo desarrollo, Extended Quota. Perdi una tarde en eso.

Los que andan son los nuevos:

    POST /me/playlists                 crear          -> 201
    POST /playlists/{id}/items         agregar        -> 201
    PUT  /playlists/{id}/items         reemplazar     -> 200
    GET  /playlists/{id}/items         leer           -> 200

Regla para la proxima: un 403 sin cuerpo en una API que uno cree conocer es
sospechoso de endpoint viejo antes que de permisos. Se descarta probando la
version nueva del mismo endpoint.

COMO BUSCA
----------
Primero `artist:"X" track:"Y"` con el titulo limpio de "(Extended Mix)" y
parecidos; si no hay, busca el titulo con el remixer, que es lo que distingue
dos versiones del mismo tema; si tampoco, titulo y artista sueltos. Se queda con
el candidato cuyo titulo y artista se parecen mas, y nunca con uno que apenas
comparta una palabra.

SI EL DJ LA TOCO EN SPOTIFY, NO SE PISA (2026-12-17)
----------------------------------------------------
"Spotify manda, se actualiza hacia abajo" (el DJ, 2026-10-27): el edita las
listas desde el telefono y lo que queda ahi es la verdad del set. Este script
reemplazaba el contenido sin mirarlo, igual que youtube_canal.py piso el texto
que el DJ habia escrito en Studio el 2026-09-28.

Ahora anota en data/spotify_publicado.json lo ultimo que publico en cada lista
(por id: nombre y temas en orden) y antes de escribir lee Spotify:
  - si esta como la dejamos, o ya es la receta, sigue;
  - si no, FRENA sin tocar nada, muestra que se agrego, que se saco y que se
    movio, y sale con error. El cambio se baja a la receta y se vuelve a
    correr; `--pisar` reemplaza igual;
  - si no hay registro (lista publicada antes de esto), compara con la receta:
    igual o vacia sigue, distinta pide `--pisar`.
Despues de escribir lee de vuelta, y si no quedo lo que se mando es error.

USO
---
    python scripts/spotify_auth.py            # una sola vez
    python scripts/spotify_sync.py 143
    python scripts/spotify_sync.py 139 140 141 142 143 144 145
    python scripts/spotify_sync.py 143 --dry     # que cambiaria, sin escribir
    python scripts/spotify_sync.py 143 --pisar   # aunque la hayan tocado en Spotify
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import difflib
import json
import os
import re
import sys
import unicodedata
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import requests
from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ / ".env")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

class CuotaAgotada(RuntimeError):
    """Spotify devolvio 429. NO es que el tema no exista."""


TOKEN_F = RAIZ / "data" / "spotify_token.json"
API = "https://api.spotify.com/v1"
# Lo ultimo que se publico en cada lista, por id de Spotify. Vive bajo
# RAIZ/data y se resuelve en main(), no aca, para que las pruebas lo muevan.
PUBLICADO_ARCHIVO = "spotify_publicado.json"
# Spotify no acepta mas de 100 temas por pedido ni devuelve mas por pagina.
TOPE_PEDIDO = 100
RUIDO = re.compile(r"\s*[\(\[](original|extended|radio|club|vocal|instrumental)[^\)\]]*[\)\]]",
                   re.I)
# Un remix DE VERDAD, o sea con alguien acreditado. "(Original Mix)" y
# "(Extended Mix)" contienen la palabra "mix" y no son remixes: tratarlos como
# tales hacia que el buscador castigara al candidato correcto por no decir
# "mix" en el titulo, y Juri de Parra for Cuva caia de 0.63 a 0.48 y quedaba
# como "no esta en Spotify" estando.
PARENTESIS = re.compile(r"[\(\[][^\)\]]*[\)\]]")
# "Cosita - Mixed" es el corte de una compilacion mezclada, no el tema.
MIXED = re.compile(r"(?:^|[-(\[ ])mixed\b", re.I)
# "Muse feat. Kate Morgan" es "Muse": el invitado va acreditado aparte en
# Spotify, y dejarlo adentro del titulo hundia el parecido de 0.9 a 0.5.
FEAT = re.compile(r"\s*[(\[]?\b(feat|ft|featuring)\b[.]?[^)\]]*[)\]]?", re.I)
# palabras que NO son el nombre del remixer dentro del parentesis
VERSIONES = re.compile(r"\b(extended|original|radio|club|vocal|instrumental|remix|rework|edit|mix|version|feat|ft|featuring)\b", re.I)
def remixer_ajeno(nombre_spotify: str) -> bool:
    """El candidato de Spotify acredita un remix con nombre ("- X Remix", "(X Rework)").

    Spotify pone la version despues de " - " o entre parentesis. Si ahi dice
    remix/rework y, sacando las palabras de version, queda un nombre, es el
    remix de alguien: "Radio Edit" o "Extended Mix" no cuentan."""
    partes = re.split(r"\s+-\s+|[\(\[]", nombre_spotify)[1:]
    for p in partes:
        if re.search(r"\b(remix|rework)\b", p, re.I) and norm(VERSIONES.sub("", p)):
            return True
    return False


REMIX = re.compile(
    r"[\(\[]\s*(?!(?:original|extended|radio|club|vocal|instrumental))"
    r"([^\)\]]*(?:remix|rework|edit|mix)[^\)\]]*)[\)\]]", re.I)


def limpiar(s: str) -> str:
    return RUIDO.sub("", s or "").strip(" -")


def norm(s: str) -> str:
    s = "".join(c for c in unicodedata.normalize("NFD", s or "")
                if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def parecido(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, norm(a), norm(b)).ratio()


def acceso() -> str:
    if not TOKEN_F.exists():
        sys.exit("falta el permiso de usuario: corre primero python scripts/spotify_auth.py")
    ref = json.loads(TOKEN_F.read_text(encoding="utf-8"))["refresh_token"]
    b = base64.b64encode(
        f"{os.environ['SPOTIFY_CLIENT_ID']}:{os.environ['SPOTIFY_CLIENT_SECRET']}".encode()).decode()
    r = requests.post("https://accounts.spotify.com/api/token",
                      data={"grant_type": "refresh_token", "refresh_token": ref},
                      headers={"Authorization": f"Basic {b}"}, timeout=20)
    r.raise_for_status()
    return r.json()["access_token"]


class Spotify:
    def __init__(self, tok: str):
        self.h = {"Authorization": f"Bearer {tok}"}
        self.yo = self.get("/me")["id"]

    def get(self, ruta, **params):
        r = requests.get(API + ruta, headers=self.h, params=params, timeout=20)
        r.raise_for_status()
        return r.json()

    def post(self, ruta, payload):
        r = requests.post(API + ruta, headers=self.h, json=payload, timeout=20)
        r.raise_for_status()
        return r.json()

    def put(self, ruta, payload):
        r = requests.put(API + ruta, headers=self.h, json=payload, timeout=20)
        r.raise_for_status()
        return r.json() if r.text else {}

    def buscar(self, artista: str, titulo: str,
               dur_seg: int | None = None) -> tuple[str | None, str]:
        """El tema que el DJ va a tocar, no otro con el mismo nombre.

        Tres cosas hunden a un candidato, y las tres aparecieron el 2026-09-27
        mirando la lista del 143 contra Rekordbox:

        1. EL REMIXER. La biblioteca tenia "Muse (L.GU. Extended Mix)" y en la
           lista habia quedado el "Roman Extended Mix". Los dos existen, los dos
           dicen "mix", y el puntaje anterior solo pedia que el candidato dijera
           "mix" en alguna parte: no comparaba QUIEN lo remezclo.
        2. LAS VERSIONES "Mixed". Spotify publica los temas de las
           compilaciones mezcladas con el sufijo "- Mixed", y son el corte de
           la mezcla continua, no el tema. Tres habian entrado asi.
        3. EL LARGO. Un extended de ocho minutos contra un edit de cuatro es el
           mismo titulo y otro tema. `dur_seg` viene de Rekordbox, que es la
           duracion del archivo que va a sonar, y es la senal mas barata y mas
           dura de todas: Portal Six entro en 4:00 contra 7:22 del archivo.
        """
        t, a = limpiar(titulo), artista.split(",")[0].strip()
        remix = REMIX.search(titulo)
        # El NUCLEO del titulo, sin ningun parentesis. Spotify publica el remix
        # con guion y otras palabras --"Un Mundo En Paz - Serious Dancers
        # Remix"-- asi que buscar track:"Un Mundo En Paz (Serious Dancers
        # Extended Remix)" da CERO resultados, y buscar solo "Un Mundo En Paz"
        # lo encuentra con 0.93. El parentesis, que para nosotros es
        # informacion, para el buscador es ruido.
        nucleo = PARENTESIS.sub("", titulo).strip(" -")
        corto = FEAT.sub("", nucleo).strip(" -") or nucleo
        # quien remezclo, sin las palabras de version: de "L.GU. Extended Mix"
        # queda "l gu", que es lo que tiene que aparecer en el candidato.
        quien = ""
        if remix:
            quien = norm(VERSIONES.sub("", remix.group(1)))
        intentos = [f'artist:"{a}" track:"{t}"']
        if nucleo != t:
            intentos.append(f'artist:"{a}" track:"{nucleo}"')
        if remix:
            intentos.append(f"{nucleo} {remix.group(1)}")
        intentos += [f"{a} {t}", f"{a} {nucleo}", nucleo]
        for q in intentos:
            try:
                res = self.get("/search", q=q, type="track", limit=10)["tracks"]["items"]
            except requests.HTTPError as e:
                # 429 no significa "no esta": significa que no pude preguntar.
                # Tratarlo como ausencia escribe una conclusion falsa en el
                # informe Y la deja cacheada, que es peor: el tema queda
                # marcado como inexistente para siempre.
                if e.response is not None and e.response.status_code == 429:
                    espera = e.response.headers.get("retry-after", "?")
                    raise CuotaAgotada(
                        f"Spotify corto por cuota; vuelve en {espera} segundos") from e
                continue
            mejor, punt, pa_mejor = None, 0.0, 0.0
            for it in res:
                # se compara el titulo CON y SIN el sufijo: Spotify publica
                # "Juri" y la biblioteca lo tiene como "Juri (Original Mix)",
                # y comparar solo la forma larga lo dejaba en 0.47 y afuera
                pt = max(parecido(titulo, it["name"]), parecido(t, it["name"]),
                         parecido(nucleo, it["name"]), parecido(corto, it["name"]))
                pa = max(parecido(artista, ar["name"]) for ar in it["artists"])
                pa = max(pa, max(parecido(artista.split(",")[0].strip(), ar["name"])
                                 for ar in it["artists"]))
                p = pt * 0.6 + pa * 0.4
                nom = norm(it["name"])
                gente = norm(" ".join(ar["name"] for ar in it["artists"]))
                if remix:
                    if "remix" not in nom and "mix" not in nom:
                        p -= 0.15
                    # el remixer TIENE que estar, en el titulo o acreditado
                    if quien:
                        p += 0.15 if (quien in nom or quien in gente) else -0.40
                elif remixer_ajeno(it["name"]):
                    # El archivo es el original (o el extended) y el candidato es
                    # el remix de OTRO: otro tema con el mismo nombre, igual que un
                    # remixer equivocado. "I Love a Robot (Original Mix)" se llevaba
                    # el "Kasey Taylor & Shoges Remix" (2026-11-28, set 161).
                    p -= 0.40
                # El largo y el "- Mixed" ORDENAN, no descartan. Un radio edit
                # del mismo mix sigue siendo el tema, y la lista existe para que
                # el DJ la escuche en el auto: mejor el edit que un hueco. Lo
                # que SI descarta es el remixer equivocado, que es otro tema con
                # el mismo nombre. Puesto en -0.30 dejaba siete afuera diciendo
                # "no esta en Spotify" con la version buena a la vista.
                if MIXED.search(it["name"]) and not MIXED.search(titulo):
                    p -= 0.10
                if dur_seg and it.get("duration_ms"):
                    rel = abs(it["duration_ms"] / 1000 - dur_seg) / dur_seg
                    if rel > 0.25:
                        p -= 0.12
                    elif rel > 0.12:
                        p -= 0.05
                    elif rel < 0.04:
                        p += 0.08
                if p > punt:
                    mejor, punt, pa_mejor = it, p, pa
            # PISO al parecido de artista. "Confusion" de Dilby & Amine K
            # engancho el "Confusion" de Adam Sellouk & Glowal: titulo 1.00,
            # artista 0.38, y el promedio ponderado daba 0.75. Con un titulo
            # generico el titulo no identifica nada, y el artista es lo unico
            # que queda. El piso es 0.40: los matches buenos verificados van
            # de 0.53 para arriba (Rockka contra Rockka+Fuenka 0.63, Andy Moor
            # & Adam White contra su version con Whiteroom 0.71).
            if pa_mejor < 0.40:
                mejor, punt = None, 0.0
            if mejor and punt >= 0.62:
                return mejor["uri"], f"{mejor['artists'][0]['name']} - {mejor['name']}"
        return None, ""
    def playlist_por_nombre(self, nombre: str) -> str | None:
        """Todas las coincidencias, no la primera, y explota si hay mas de una.

        Antes devolvia en cuanto encontraba una. El 2026-09-30 la paginacion no
        devolvio la lista del set 149 --que existia-- y el script la dio por
        inexistente y creo una SEGUNDA con el mismo nombre. A partir de ahi la
        busqueda por nombre elige cualquiera de las dos y el link que el DJ tiene
        guardado deja de ser el que se actualiza.

        Ahora recorre TODAS las paginas antes de decidir, tolera los items en
        null que a veces manda la API, y si aparece mas de una lista con el mismo
        nombre corta en vez de elegir al azar.
        """
        off, encontradas = 0, []
        while True:
            r = self.get("/me/playlists", limit=50, offset=off)
            for pl in r.get("items") or []:
                if not pl:
                    continue          # la API manda null de a ratos
                if pl.get("name") == nombre and (pl.get("owner") or {}).get("id") == self.yo:
                    encontradas.append(pl["id"])
            if not r.get("next"):
                break
            off += 50
        if len(encontradas) > 1:
            raise RuntimeError(
                f"hay {len(encontradas)} listas llamadas {nombre!r}: "
                f"{', '.join(encontradas)}. Borrar las de mas a mano antes de seguir."
            )
        return encontradas[0] if encontradas else None

    def temas_de(self, pid: str) -> list[tuple[str, str]]:
        """(uri, "Artista - Titulo") de cada fila de una lista, paginado.

        El endpoint nuevo /items devuelve cada fila bajo la clave `item`; el
        viejo /tracks la devolvia bajo `track`. Leer `track` contra /items da
        cero temas, que leido de apuro parece "la lista esta vacia" y lleva a
        pisarla. Se aceptan las dos claves.

        El nombre viaja con el uri para poder decirle al DJ QUE tema agrego o
        movio: un uri suelto no le dice nada.
        """
        off, temas = 0, []
        while True:
            r = self.get(f"/playlists/{pid}/items", limit=TOPE_PEDIDO, offset=off)
            for fila in r.get("items") or []:
                t = (fila or {}).get("item") or (fila or {}).get("track")
                if t and t.get("uri"):
                    temas.append((t["uri"], _nombre_tema(t)))
            if not r.get("next"):
                return temas
            off += TOPE_PEDIDO

    def items_de(self, pid: str) -> list[str]:
        """Los URIs de una lista, en orden (ver temas_de)."""
        return [uri for uri, _ in self.temas_de(pid)]


def _nombre_tema(t: dict) -> str:
    artistas = t.get("artists") or []
    primero = (artistas[0] or {}).get("name", "") if artistas else ""
    return f"{primero} - {t.get('name', '')}" if primero else t.get("name", "")


# ---------------------------------------------------------------------------
# Leer antes de pisar y leer despues de escribir.
#
# Las funciones de abajo no saben de recetas ni de archivos: reciben el cliente,
# el id y lo que hay que mandar. Asi se prueban con un Spotify falso en memoria
# (tests/test_spotify_sync.py) sin gastar cuota ni arriesgar una lista real.
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Diferencia:
    """De una lista a otra: que entro, que salio y que cambio de lugar."""

    agregados: tuple[str, ...]
    sacados: tuple[str, ...]
    movidos: tuple[str, ...]

    @property
    def vacia(self) -> bool:
        return not (self.agregados or self.sacados or self.movidos)


def _primeros(lista: list[str], cuantos: Counter) -> tuple[str, ...]:
    """Los elementos de `lista`, en su orden, hasta agotar lo que pide `cuantos`."""
    resto, out = Counter(cuantos), []
    for x in lista:
        if resto[x] > 0:
            out.append(x)
            resto[x] -= 1
    return tuple(out)


def diferencia(antes: list[str], despues: list[str]) -> Diferencia:
    """Que cambio de `antes` a `despues`, contando repetidos.

    Movidos son los que quedan afuera de la secuencia comun mas larga: mover un
    tema corre de lugar a todos los de en medio, y mostrarlos a todos esconde
    cual fue el que se movio.
    """
    ca, cd = Counter(antes), Counter(despues)
    comunes_a = [x for x in antes if x in cd]
    comunes_d = [x for x in despues if x in ca]
    sm = difflib.SequenceMatcher(None, comunes_a, comunes_d, autojunk=False)
    quietos = {j for b in sm.get_matching_blocks() for j in range(b.b, b.b + b.size)}
    return Diferencia(
        agregados=_primeros(despues, cd - ca),
        sacados=_primeros(antes, ca - cd),
        movidos=tuple(x for j, x in enumerate(comunes_d) if j not in quietos),
    )


def describir(dif: Diferencia, antes: list[str], despues: list[str],
              nombres: dict[str, str], de: str, a: str) -> list[str]:
    """La diferencia en castellano y con nombres de tema, no con URIs."""
    lineas = [f"+ {nombres.get(x) or x}   (en {a}, no en {de})" for x in dif.agregados]
    lineas += [f"- {nombres.get(x) or x}   (en {de}, no en {a})" for x in dif.sacados]
    lineas += [f"~ {nombres.get(x) or x}   (#{antes.index(x) + 1} en {de}, "
               f"#{despues.index(x) + 1} en {a})" for x in dif.movidos]
    return lineas


def conflicto(actuales: list[str], nombre_actual: str, previo: dict | None,
              uris: list[str], nombre: str) -> str | None:
    """Por que NO hay que reemplazar la lista, o None si se puede.

    - Si Spotify ya tiene lo que se va a mandar, no hay nada que perder. Pasa
      cuando spotify_borrador.py publico la misma lista y la receta ya bajo.
    - Con registro: si Spotify no es lo ultimo que publicamos, alguien la toco.
    - Sin registro (publicada antes del registro): solo se acepta vacia; si
      tiene temas y no son la receta no hay forma de saber si fue el DJ.
    - El nombre: si no es el de la receta ni el que le pusimos, lo cambio el DJ.
      Sin registro se renombra como antes, que es el caso del set renombrado
      en su receta.
    """
    motivos = []
    if actuales != list(uris):
        if previo is not None and actuales != list(previo.get("uris") or []):
            motivos.append("la lista cambio en Spotify desde lo ultimo que se publico "
                           f"({previo.get('fecha', '?')})")
        elif previo is None and actuales:
            motivos.append("no hay registro de lo publicado y la lista de Spotify no "
                           "coincide con la receta")
    if (previo is not None and nombre_actual != nombre
            and nombre_actual != previo.get("nombre")):
        motivos.append(f"la renombraron en Spotify: dice {nombre_actual!r} y se publico "
                       f"como {previo.get('nombre')!r}")
    return "; ".join(motivos) or None


@dataclass(frozen=True)
class Resultado:
    ok: bool
    # actualizada | sin cambios | frenada | distinta | dry | sin verificar
    estado: str
    leidos: tuple[str, ...] | None          # lo que quedo en Spotify; None = no se pudo leer
    nombre_leido: str
    mensajes: tuple[str, ...]

    @property
    def registrable(self) -> bool:
        """Se anota como publicado solo lo que escribimos o confirmamos, y leimos.

        Una lista frenada NO: anotar la version del DJ como si fuera nuestra
        haria que la proxima vuelta la pise sin avisar. Una que quedo distinta
        SI, con lo que se leyo: asi la proxima vuelta reintenta en vez de creer
        que el DJ la toco.
        """
        return self.leidos is not None and self.estado not in ("frenada", "dry")


def _leer(sp: Spotify, pid: str) -> tuple[str, list[tuple[str, str]]]:
    return sp.get(f"/playlists/{pid}").get("name") or "", sp.temas_de(pid)


def _escribir(sp: Spotify, pid: str, renombrar_de: str | None, nombre: str,
              uris: list[str] | None) -> list[str]:
    """El PUT reemplaza los primeros 100 y el resto se agrega con POST de a 100."""
    mensajes = []
    try:
        if renombrar_de is not None:
            sp.put(f"/playlists/{pid}", {"name": nombre})
            mensajes.append(f"renombrada: {renombrar_de!r} -> {nombre!r}")
        if uris is not None:
            sp.put(f"/playlists/{pid}/items", {"uris": uris[:TOPE_PEDIDO]})
            for i in range(TOPE_PEDIDO, len(uris), TOPE_PEDIDO):
                sp.post(f"/playlists/{pid}/items", {"uris": uris[i:i + TOPE_PEDIDO]})
    except Exception as e:  # noqa: BLE001
        # No se corta aca: la lista puede haber quedado a medias, y lo que
        # quedo hay que leerlo, no suponerlo. La lectura decide si es error.
        mensajes.append(f"fallo al escribir: {e}")
    return mensajes


def _verificar(sp: Spotify, pid: str, nombre: str, uris: list[str],
               nombres: dict[str, str], mensajes: list[str]) -> Resultado:
    try:
        nombre_leido, temas = _leer(sp, pid)
    except Exception as e:  # noqa: BLE001
        return Resultado(False, "sin verificar", None, "",
                         (*mensajes, f"hecho sin verificar: no se pudo leer de vuelta ({e})"))
    leidos = [x for x, _ in temas]
    if leidos == uris and nombre_leido == nombre:
        return Resultado(True, "actualizada", tuple(leidos), nombre_leido, tuple(mensajes))
    nombres = {**nombres, **{x: n for x, n in temas if n}}
    mensajes = [*mensajes, "DISTINTA al leerla de vuelta: Spotify no quedo como se mando"]
    if nombre_leido != nombre:
        mensajes.append(f"nombre: dice {nombre_leido!r}, se mando {nombre!r}")
    mensajes += describir(diferencia(uris, leidos), uris, leidos, nombres,
                          "lo que se mando", "Spotify")
    return Resultado(False, "distinta", tuple(leidos), nombre_leido, tuple(mensajes))


def publicar(sp: Spotify, pid: str, nombre: str, uris: list[str], previo: dict | None,
             *, pisar: bool = False, dry: bool = False,
             nombres: dict[str, str] | None = None) -> Resultado:
    """Deja la lista `pid` con `uris` y `nombre`, sin pisar lo que haya hecho el DJ.

    Lee antes y frena si alguien la toco desde lo ultimo publicado (`previo`, o
    None si no hay registro), escribe solo si algo cambia, y lee de vuelta.
    `nombres` (uri -> "Artista - Titulo") es para que la diferencia se lea.
    """
    uris = list(uris)
    nombre_actual, temas = _leer(sp, pid)
    nombres = {**(nombres or {}), **{x: n for x, n in temas if n}}
    actuales = [x for x, _ in temas]
    mensajes: list[str] = []
    motivo = conflicto(actuales, nombre_actual, previo, uris, nombre)
    if motivo:
        ref, de = ((list(previo.get("uris") or []), f"lo publicado el {previo.get('fecha', '?')}")
                   if previo is not None else (uris, "la receta"))
        mensajes += [motivo, *describir(diferencia(ref, actuales), ref, actuales,
                                        nombres, de, "Spotify")]
        if not pisar:
            return Resultado(False, "frenada", tuple(actuales), nombre_actual, tuple(mensajes))
        mensajes.append("--pisar: se reemplaza igual")
    # El nombre tambien: al renombrar un set en su receta, Spotify quedaba con
    # el nombre viejo y spotify_validar.py --que busca por nombre-- lo daba por
    # inexistente. Y solo se escribe lo que cambia: un PUT igual no protege
    # nada y gasta un pedido.
    cambia_nombre, cambian_temas = nombre_actual != nombre, actuales != uris
    if not (cambia_nombre or cambian_temas):
        return Resultado(True, "sin cambios", tuple(actuales), nombre_actual,
                         (*mensajes, "ya estaba igual: no se escribio nada"))
    if dry:
        if cambia_nombre:
            mensajes.append(f"renombraria: {nombre_actual!r} -> {nombre!r}")
        mensajes += describir(diferencia(actuales, uris), actuales, uris, nombres,
                              "Spotify", "la receta")
        return Resultado(True, "dry", tuple(actuales), nombre_actual, tuple(mensajes))
    mensajes += _escribir(sp, pid, nombre_actual if cambia_nombre else None, nombre,
                          uris if cambian_temas else None)
    return _verificar(sp, pid, nombre, uris, nombres, mensajes)


def cargar_publicado(f: Path) -> dict:
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def registrar_publicado(registro: dict, pid: str, num: int | str, nombre: str,
                        uris, fecha: str) -> dict:
    """Un registro nuevo con la entrada de `pid` reemplazada; no toca el original."""
    return {**registro, pid: {"set": str(num), "nombre": nombre, "uris": list(uris),
                              "fecha": fecha}}


def guardar_publicado(f: Path, registro: dict) -> None:
    # A un temporal y despues se reemplaza: un corte a mitad de la escritura
    # dejaria un JSON roto, y sin registro la proxima vuelta frena todo.
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(registro, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(f)


def resolver_lista(sp: Spotify, pid_guardado: str | None, nombre: str,
                   crear: bool) -> tuple[str | None, str]:
    """El id de la lista del set y si se creo ahora.

    El id manda sobre el nombre: si ya publicamos esta lista alguna vez, se
    actualiza ESA y no una que se le parezca, asi el link que el DJ tiene
    guardado sigue siendo el que se actualiza. Solo un 404 dice que ya no
    esta; cualquier otro error (cuota, red, un 500) antes caia a buscar por
    nombre y, si el DJ la habia renombrado, creaba OTRA lista con el link nuevo.
    """
    pid = pid_guardado
    if pid:
        try:
            sp.get(f"/playlists/{pid}")
        except requests.HTTPError as e:
            if e.response is None or e.response.status_code != 404:
                raise
            pid = None            # la borro a mano: se vuelve a buscar
    if pid is None:
        pid = sp.playlist_por_nombre(nombre)
    if pid is not None:
        return pid, "actualizada"
    if not crear:
        return None, "se crearia"
    pid = sp.post("/me/playlists",
                  {"name": nombre, "public": False,
                   "description": "Set armado con plomo. Se re-sincroniza en cada iteracion."})["id"]
    return pid, "creada"


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("nums", type=int, nargs="+")
    ap.add_argument("--prefijo", default="", help="texto delante del nombre de la lista")
    ap.add_argument("--archivo", action="store_true",
                    help="no escribe en Spotify: deja los links en data/spotify/ para pegar a mano")
    ap.add_argument("--dry", action="store_true",
                    help="lee Spotify y muestra que cambiaria, sin escribir nada")
    ap.add_argument("--pisar", action="store_true",
                    help="reemplaza aunque la lista haya cambiado en Spotify desde lo ultimo publicado")
    args = ap.parse_args(argv)

    # ESTE COMENTARIO DECIA que Spotify bloquea toda escritura para apps en modo
    # desarrollo y que hacia falta Extended Quota Mode. Era falso: los 403 venian
    # de endpoints deprecados, y con los nuevos las listas se crean y se
    # reemplazan sin ningun permiso especial (ver el encabezado del archivo).
    # Queda escrito porque una conclusion negativa equivocada no se revisa sola:
    # si manana algo vuelve a dar 403, el primer sospechoso es el endpoint.
    #
    # `--archivo` sobrevive por otro motivo: deja los links en orden en un .txt
    # para pegar a mano, que sirve cuando no hay permiso de usuario a mano.
    sp = Spotify(acceso())
    # La duracion del archivo de Rekordbox es la senal que separa el extended
    # del radio edit y de las versiones "- Mixed" de las compilaciones.
    POOL = {t["id"]: t for t in json.loads(
        (RAIZ / "data/pool.json").read_text(encoding="utf-8"))}
    cache_f = RAIZ / "data" / "spotify_matches.json"
    cache = json.loads(cache_f.read_text(encoding="utf-8")) if cache_f.exists() else {}
    ids_f = RAIZ / "data" / "spotify_playlists.json"
    ids_listas = json.loads(ids_f.read_text(encoding="utf-8")) if ids_f.exists() else {}
    pub_f = RAIZ / "data" / PUBLICADO_ARCHIVO
    publicado = cargar_publicado(pub_f)
    hoy = dt.date.today().isoformat()
    fallas: list[str] = []

    for num in args.nums:
        f = RAIZ / "data" / "set_targets" / f"set_{num}.json"
        if not f.exists():
            print(f"set {num}: no hay target JSON")
            continue
        doc = json.loads(f.read_text(encoding="utf-8"))
        nombre = args.prefijo + doc["name"]
        uris, faltan, sin_preguntar = [], [], []
        cortado = ""
        for t in doc["tracks"]:
            cid = t["content_id"]
            if cid in cache:
                uri, nom = cache[cid]["uri"], cache[cid]["nombre"]
            else:
                try:
                    uri, nom = sp.buscar(t["artist"], t["title"],
                                         (POOL.get(cid) or {}).get("dur_seg"))
                except CuotaAgotada as e:
                    # no es ausencia: es que no pude preguntar. Se publica lo que
                    # hay y se avisa, en vez de tirar la corrida entera.
                    sin_preguntar.append(f"{t['artist']} - {t['title']}")
                    cortado = str(e)
                    continue
                cache[cid] = {"uri": uri, "nombre": nom} if uri else None
                if cache[cid] is None:
                    # no se cachea el fracaso: la proxima corrida vuelve a
                    # intentar en vez de heredar un "no existe" que quiza
                    # solo fue un mal dia de la API.
                    del cache[cid]
            if uri:
                uris.append(uri)
            else:
                faltan.append(f"{t['artist']} - {t['title']}")
        if args.archivo:
            dest = RAIZ / "data" / "spotify"
            dest.mkdir(parents=True, exist_ok=True)
            f_out = dest / f"set_{num}.txt"
            links = [u.replace("spotify:track:", "https://open.spotify.com/track/")
                     for u in uris]
            f_out.write_text("\n".join(links), encoding="utf-8")
            print(f"{nombre}")
            print(f"  {len(uris)}/{len(doc['tracks'])} temas -> {f_out.relative_to(RAIZ)}")
            for x in faltan:
                print(f"    no esta en Spotify: {x[:66]}")
        if sin_preguntar:
            print(f"{nombre}")
            print(f"    {len(sin_preguntar)} temas SIN PREGUNTAR: {cortado}")
            for x in sin_preguntar[:5]:
                print(f"      {x[:66]}")
            print("    NO SE PUBLICO NADA: la lista de Spotify queda como estaba. "
                  "Re-correr cuando vuelva la cuota.")
            continue
        if args.archivo:
            # La ayuda de --archivo dice "no escribe en Spotify" y escribia
            # igual: seguia de largo hasta el reemplazo de la lista.
            continue
        nombres = {v["uri"]: v["nombre"] for v in cache.values() if v}
        try:
            pid, estado = resolver_lista(sp, ids_listas.get(str(num)), nombre,
                                         crear=not args.dry)
            if pid is None:
                print(f"{nombre}\n  dry: no esta en Spotify, se crearia con {len(uris)} temas")
                continue
            res = publicar(sp, pid, nombre, uris, publicado.get(pid),
                           pisar=args.pisar, dry=args.dry, nombres=nombres)
        except (requests.RequestException, RuntimeError) as e:
            # Si no se pudo leer la lista, no se escribe: sin saber que hay no
            # hay forma de saber que se pisa.
            print(f"{nombre}\n  NO SE PUBLICO: {e}")
            fallas.append(f"set {num}: {e}")
            continue
        print(f"{nombre}")
        for m in res.mensajes:
            print(f"    {m}")
        if args.dry:
            print(f"  dry ({res.estado}): no se escribio nada")
            continue
        if res.registrable:
            publicado = registrar_publicado(publicado, pid, num, res.nombre_leido,
                                            res.leidos, hoy)
            guardar_publicado(pub_f, publicado)
        ids_listas[str(num)] = pid
        ids_f.write_text(json.dumps(ids_listas, ensure_ascii=False, indent=1),
                         encoding="utf-8")
        if not res.ok:
            fallas.append(f"set {num}: {res.estado}")
            if res.estado == "frenada":
                print(f"  NO SE TOCO. Spotify manda: bajar ese cambio a "
                      f"data/set_targets/set_{num}.json y volver a correr, "
                      f"o --pisar si hay que reemplazarla igual.")
            continue
        etiqueta = "creada" if estado == "creada" else res.estado
        print(f"  {etiqueta}: {len(uris)}/{len(doc['tracks'])} temas   "
              f"https://open.spotify.com/playlist/{pid}")
        for x in faltan:
            print(f"    no esta en Spotify: {x[:66]}")
    cache_f.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    if fallas:
        print("\nCON PROBLEMAS (ver arriba):")
        for x in fallas:
            print(f"  {x}")
        sys.exit(1)


if __name__ == "__main__":
    main()
