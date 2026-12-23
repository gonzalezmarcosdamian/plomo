"""Textos de una receta que quedaron viejos: temas que ya no estan, lugares corridos, versiones y duraciones.

POR QUE
-------
El revisor bloqueo 6 de las ultimas 8 compuertas, y en las 6 habia texto que no coincidia con la
receta: el nombre, el `_nota`, `_pool.como_se_lee`, la hoja del arbol, un texto en presente que decia
que el #8 era Earthrise cuando ya habia salido (docs/BITACORA.md, 2026-12-16 y 2026-12-17). Eso se
puede leer con un programa: lo que el texto afirma (#N Titulo, vNN, 2h11, 24 temas) contra la receta.

LO QUE NO ES VIEJO
------------------
Un texto que habla del pasado no esta viejo: "en la v21 el #8 era Earthrise" es cierto hoy. Por eso
el texto se parte en clausulas (por punto, punto y coma, ' || ' y renglon, fuera de parentesis) y una
clausula con un verbo en pasado ("era", "salio", "se renderizaron"...) no se mira. Un parentesis es
su propia clausula: "(con Earthrise eran 0.95)" no tapa el resto de la oracion. Lo que va entre
comillas son palabras del DJ y no se mira nunca. "la v21" y "los cinco del 168 v13" nombran una
version como cosa, no dicen que sea la de hoy. Un tema que ya no esta puede nombrarse para decir que
salio ("sale Earthrise", "sin Earthrise") o como medida ("la zona de Sirio"): eso tampoco es viejo.

Todas las funciones son puras: reciben el texto y un `Catalogo`, devuelven los hallazgos.
"""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field

# --- marcas ------------------------------------------------------------------------------------

# Verbos y giros que ponen una clausula en el pasado (sobre el texto sin acentos y en minuscula).
_PASADO = re.compile(
    r"\b(?:era|eran|estaba|estaban|estuvo|estuvieron|fue|fueron|habia|habian|hubo|salio|salieron|saque|"
    r"saco|sacaste|sacamos|entro|entraron|quedo|quedaron|dio|dieron|daba|daban|dijo|dijiste|pidio|"
    r"pediste|toco|tocaste|tocamos|sono|salteo|renderiz\w*|rendere\w*|armo|armado|armada|corregid\w*|"
    r"decia|decian|tenia|tenian|reemplazaba|ofrecid\w*|cambiaste|elegiste|eligio|probad\w*|probaron|"
    r"volvieron|antes|ya no|anterior|anteriores|viej[oa]s?|freno|bloqueo|midio|midieron|marco|marcaron|"
    r"llego|llegaron|subio|seguia|seguian|podia|parecia|\w+aban?)\b")
# Lo que va justo antes de un tema que ya no esta y dice que no esta, o lo usa de medida.
_EXCUSA_ANTES = re.compile(
    r"\b(?:sale|salen|salio|sacar|saca|saco|sin|no|ni|por|en lugar de|en vez de|reemplaz\w*|cambia|"
    r"cambiar|como|contra|que|zona de|lejos de|cerca de|parecido a|igual que|registro de|onda de|"
    r"era|a diferencia de)\s+(?:el\s+|la\s+|a\s+)?$")
_EXCUSA_DESPUES = re.compile(r"^[\s,]*(?:\([^)]*\)\s*)?(?:sale|salio|salen|ya no|no|ni|"
                             r"queda en|quedan en|, que salio|que salio)\b")
_COMILLAS = re.compile(r'"[^"\n]{0,600}"|\u201c[^\u201d]{0,600}\u201d|(?<![\w])[\'\u2018][^\'\u2019\n]{1,600}?'
                       r'[\'\u2019](?![\w])')
_CODIGO = re.compile(r"`[^`\n]*`")
_SET = re.compile(r"(?<![\d#.:])(\d{3})(?![\d:h]|\.\d)")


def sin_acentos(s: str) -> str:
    """Mismo largo que `s`: cada letra sin su acento (asi las posiciones siguen valiendo)."""
    return "".join(unicodedata.normalize("NFD", c)[0] for c in s)


def base_titulo(titulo: str) -> str:
    """'Shimo Kitazawa (Original Mix)' -> 'Shimo Kitazawa': como se nombra un tema en un texto."""
    t = titulo or ""
    while True:
        nuevo = re.sub(r"\s*[\(\[][^\(\)\[\]]*[\)\]]", "", t)
        if nuevo == t:
            break
        t = nuevo
    return re.sub(r"\s+", " ", t).strip()


def norma(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", sin_acentos(s).lower()).strip()


# --- el catalogo -------------------------------------------------------------------------------

@dataclass(frozen=True)
class Catalogo:
    """Lo que hay hoy, contra lo que se lee un texto.

    posiciones: set -> {titulo normalizado: lugar (desde 1)}, de los sets que se revisan y sus fuentes.
    actuales: titulos normalizados vigentes: los de las recetas (revisadas y fuentes) y sus pools. Las
        ramas del arbol no cuentan: salen de las recetas, y una rama vieja tapaba nombres viejos.
    viejos: titulo normalizado -> como se escribe, de los temas que estuvieron y ya no estan.
    versiones: set -> numero de version de hoy. cantidades: set -> temas.
    duracion: set -> segundos de la mezcla (o None si no se pudo medir); solo de los sets revisados.
    """
    posiciones: Mapping[str, Mapping[str, int]]
    actuales: frozenset[str]
    viejos: Mapping[str, str]
    versiones: Mapping[str, int]
    cantidades: Mapping[str, int]
    duracion: Callable[[str], float | None] = field(default=lambda _s: None)

    def titulos(self) -> dict[str, str]:
        """titulo normalizado -> como se busca: los vigentes y los viejos."""
        out = {n: n for n in self.actuales}
        out.update({n: n for n in self.viejos if n not in self.actuales})
        return out


@dataclass(frozen=True)
class Mencion:
    inicio: int
    fin: int
    titulo: str          # normalizado


_PATRONES: dict[str, re.Pattern] = {}


def _patron(titulo_norma: str) -> re.Pattern | None:
    """Regex de un titulo normalizado sobre el texto sin acentos. Un titulo de una sola palabra
    tiene que ir con mayuscula ('Control', no 'control'); los de menos de 3 letras no se buscan."""
    if titulo_norma in _PATRONES:
        return _PATRONES[titulo_norma]
    palabras = titulo_norma.split()
    if not palabras or len(titulo_norma) < 3 or titulo_norma.isdigit():
        _PATRONES[titulo_norma] = None
        return None
    sep = r"[\s\-_,.&'\u2019]+"
    if len(palabras) == 1:
        w = palabras[0]
        cuerpo = re.escape(w[0].upper()) + "(?i:" + re.escape(w[1:]) + ")"
    else:
        cuerpo = "(?i:" + sep.join(re.escape(w) for w in palabras) + ")"
    p = re.compile(r"(?<![0-9A-Za-z])" + cuerpo + r"(?![0-9A-Za-z])")
    _PATRONES[titulo_norma] = p
    return p


def menciones(plano: str, titulos: Iterable[str]) -> list[Mencion]:
    """Los titulos nombrados en el texto, sin pisarse: si dos se superponen gana el mas largo."""
    todas = [Mencion(m.start(), m.end(), t) for t in titulos if (p := _patron(t)) for m in p.finditer(plano)]
    todas.sort(key=lambda m: (-(m.fin - m.inicio), m.inicio))
    elegidas: list[Mencion] = []
    for m in todas:
        if all(m.fin <= e.inicio or m.inicio >= e.fin for e in elegidas):
            elegidas.append(m)
    return sorted(elegidas, key=lambda m: m.inicio)


# --- clausulas ---------------------------------------------------------------------------------

@dataclass(frozen=True)
class Clausula:
    texto: str                       # sin acentos, con los parentesis
    historica: bool                  # lo de afuera de los parentesis esta en pasado
    grupos: tuple[tuple[int, int, bool], ...]   # (inicio, fin, historico) de cada parentesis

    def historica_en(self, pos: int) -> bool:
        for a, b, h in self.grupos:
            if a <= pos < b:
                return h
        return self.historica


_BLOQUE = re.compile(r"^\s*(?:[-*|#]|\d+\.\s|```)")


def unir_renglones(texto: str) -> str:
    """Un parrafo de markdown cortado en renglones vuelve a ser uno: en la bitacora 'porque Earthrise
    (9A) entre Empathy (9A) y Future' / 'Heights (8A) cortaba la seguidilla' es una sola oracion, y el
    'cortaba' del segundo renglon la pone en pasado. Los bloques de codigo, listas, tablas y titulos
    siguen en su renglon; un renglon con sangria sigue al item de lista de arriba."""
    out: list[str] = []
    en_codigo = False
    for renglon in texto.split("\n"):
        if renglon.lstrip().startswith("```"):
            en_codigo = not en_codigo
            out.append(renglon)
            continue
        cita = renglon.startswith(">") and bool(out) and out[-1].startswith(">")
        sigue = (not en_codigo and out and out[-1].strip() and renglon.strip()
                 and not _BLOQUE.match(renglon) and not out[-1].lstrip().startswith(("|", "#", "```"))
                 and (cita or not renglon.startswith(">")))
        if sigue:
            out[-1] = out[-1].rstrip() + " " + renglon.lstrip("> ").strip()
        else:
            out.append(renglon)
    return "\n".join(out)


def limpiar(texto: str) -> str:
    """Saca lo que no se lee: palabras del DJ entre comillas, codigo entre backticks, negritas."""
    t = _CODIGO.sub(" \u00ab\u00bb ", unir_renglones(texto or ""))
    t = _COMILLAS.sub("\u00ab\u00bb", t)
    return t.replace("**", "")


def _partes(texto: str) -> list[str]:
    """Corta en punto, punto y coma, ' || ' y renglon, solo fuera de parentesis."""
    out, actual, prof, i = [], [], 0, 0
    while i < len(texto):
        c = texto[i]
        prof += (c == "(") - (c == ")" and prof > 0)
        corta = c == "\n" or (prof == 0 and (texto.startswith(" || ", i) or
                                              (c in ".;!?" and (i + 1 == len(texto) or texto[i + 1].isspace()))))
        if corta:
            out.append("".join(actual))
            actual = []
            i += 4 if texto.startswith(" || ", i) else 1
            continue
        actual.append(c)
        i += 1
    out.append("".join(actual))
    return [p for p in out if p.strip()]


def _grupos(plano: str) -> list[tuple[int, int]]:
    """(inicio, fin) de cada parentesis de primer nivel, partido en sus punto y coma: en
    '(armado sobre la v16; en la v17 ... Worlds Apart)' el 'armado' no tapa lo que sigue."""
    out, prof, inicio = [], 0, 0
    for i, c in enumerate(plano):
        if c == "(":
            if prof == 0:
                inicio = i
            prof += 1
        elif c == ";" and prof == 1:
            out.append((inicio, i + 1))
            inicio = i + 1
        elif c == ")" and prof:
            prof -= 1
            if prof == 0:
                out.append((inicio, i + 1))
    return out


def clausulas(texto: str) -> list[Clausula]:
    out = []
    for parte in _partes(sin_acentos(limpiar(texto))):
        rangos = _grupos(parte)
        afuera = list(parte)
        for a, b in rangos:
            afuera[a:b] = " " * (b - a)
        hist = bool(_PASADO.search("".join(afuera).lower()))
        grupos = tuple((a, b, hist or bool(_PASADO.search(parte[a:b].lower()))) for a, b in rangos)
        out.append(Clausula(parte, hist, grupos))
    return out


# --- a que set se refiere ----------------------------------------------------------------------

def _set_dicho(cl: Clausula, pos: int, despues: str, cat: Catalogo) -> str | None:
    """El set nombrado al lado de lo que esta en `pos`: '168 v24', '168 #9-#14 (v22)', 'v24 del 168'."""
    m = re.search(r"(?<!\d)(\d{3})\s+(?:#\d+(?:\s*-\s*#?\d+)?\s+)?\(?$", cl.texto[:pos])
    if m and m.group(1) in cat.versiones:
        return m.group(1)
    m = re.match(r"\s+del\s+(\d{3})\b", despues)
    return m.group(1) if m and m.group(1) in cat.versiones else None


def _set_cerca(cl: Clausula, pos: int, despues: str, cat: Catalogo, por_defecto: str | None) -> str | None:
    """El set del que habla lo que esta en `pos`: el dicho al lado, el de la receta, o el ultimo set
    nombrado antes en la clausula."""
    dicho = _set_dicho(cl, pos, despues, cat)
    if dicho or por_defecto:
        return dicho or por_defecto
    previos = [s for s in _SET.findall(cl.texto[:pos]) if s in cat.versiones]
    return previos[-1] if previos else None


# --- los chequeos ------------------------------------------------------------------------------

def _fragmento(cl: Clausula, a: int, b: int, ancho: int = 50) -> str:
    i, j = max(0, a - ancho), min(len(cl.texto), b + ancho)
    return ("..." if i else "") + cl.texto[i:j].strip() + ("..." if j < len(cl.texto) else "")


def _lugar_dicho(cl: Clausula, m: Mencion) -> tuple[int, int, int] | None:
    """Si el texto pone al tema en un lugar: '#N Titulo', 'Titulo (#N)', 'Titulo es el #N',
    'el #N es Titulo', 'el #N (Titulo'. Devuelve (N, donde esta el #, donde termina) o None."""
    antes, despues = cl.texto[:m.inicio], cl.texto[m.fin:]
    for patron in (r"\s*\(#(\d+)\)", r"\)?(?:\s+es|,)?\s+el\s+#(\d+)\b"):
        x = re.match(patron, despues)
        if x:
            return int(x.group(1)), m.fin + x.start(1) - 1, m.fin + x.end()
    for patron in (r"#(\d+)\s+$", r"#(\d+)\s*\($", r"#(\d+)\s+(?:es|sigue siendo)\s+$"):
        x = re.search(patron, antes)
        if x:
            return int(x.group(1)), x.start(), x.start() + 1 + len(x.group(1))
    return None


def _set_explicito(cl: Clausula, numeral: int, fin: int, cat: Catalogo) -> str | None:
    """'168 #4' o '#4 del 165': el set dicho al lado del lugar, si lo hay."""
    m = re.search(r"(?<!\d)(\d{3})\s+$", cl.texto[:numeral])
    if not m:
        m = re.match(r"\s+del\s+(\d{3})\b", cl.texto[fin:])
    return m.group(1) if m and m.group(1) in cat.posiciones else None


def _chequear_lugar(cl: Clausula, m: Mencion, cat: Catalogo, por_defecto: str | None,
                    excusada: bool = False) -> str | None:
    dicho = _lugar_dicho(cl, m)
    if not dicho or cl.historica_en(m.inicio):
        return None
    n, pos, fin = dicho
    frag = _fragmento(cl, min(pos, m.inicio), max(fin, m.fin))
    if m.titulo in cat.viejos and m.titulo not in cat.actuales:
        return None if excusada else f"dice #{n} {cat.viejos[m.titulo]}, y ya no esta: \"{frag}\""
    pista = _set_explicito(cl, pos, fin, cat)
    sets = [pista] if pista else [s for s, p in cat.posiciones.items() if m.titulo in p]
    if not sets and por_defecto in cat.posiciones:
        return f"dice #{n} para {m.titulo.title()}, que no esta en el {por_defecto}: \"{frag}\""
    lugares = {s: cat.posiciones.get(s, {}).get(m.titulo) for s in sets}
    if not lugares or any(v == n for v in lugares.values()):
        return None
    donde = ", ".join(f"el #{v} del {s}" if v else f"no esta en el {s}" for s, v in lugares.items())
    return f"dice #{n} para {m.titulo.title()}, que hoy {donde}: \"{frag}\""


_MEDIDA_DESPUES = re.compile(r"^[\s,:]+\d+[.,]\d")          # 'Infusion 0.94 y 1.32': una medida contra el
_MEDIDA_ANTES = re.compile(r"\d[.,]\d+\s+de\s+$")       # '5.9 de Worlds Apart': lo mismo, al reves
_ENUMERACION = re.compile(r"\s*(?:\([^)]*\)\s*)?(?:,|y|o|e|ni)\s*")


def _excusado(cl: Clausula, m: Mencion) -> bool:
    """El tema que ya no esta se nombra para decir que salio, que no va, o como medida."""
    antes = cl.texto[max(0, m.inicio - 40):m.inicio].lower()
    despues = cl.texto[m.fin:m.fin + 40].lower()
    return bool(_EXCUSA_ANTES.search(antes) or _EXCUSA_DESPUES.match(despues)
                or _MEDIDA_DESPUES.match(despues) or _MEDIDA_ANTES.search(antes))


def _excusadas(cl: Clausula, ms: list[Mencion], cat: Catalogo) -> set[Mencion]:
    """Las menciones de temas viejos que estan excusadas, contando las enumeraciones: en 'Salen
    Worlds Apart (#8), Infusion (#12) y Wanderlust (#15)' el 'Salen' alcanza a los tres."""
    out: set[Mencion] = set()
    previa: Mencion | None = None
    for m in ms:
        if m.titulo not in cat.viejos or m.titulo in cat.actuales:
            previa = None
            continue
        en_lista = previa is not None and _ENUMERACION.fullmatch(cl.texto[previa.fin:m.inicio])
        if en_lista or _excusado(cl, m):
            out.add(m)
            previa = m
        else:
            previa = None
    return out


def _chequear_viejo(cl: Clausula, m: Mencion, cat: Catalogo, excusada: bool = False) -> str | None:
    if m.titulo not in cat.viejos or m.titulo in cat.actuales:
        return None
    if cl.historica_en(m.inicio) or excusada:
        return None
    return f"nombra a {cat.viejos[m.titulo]}, que ya no esta: \"{_fragmento(cl, m.inicio, m.fin)}\""


def _version_es_cosa(antes: str) -> bool:
    """'la v21', 'desde la v22', 'los cinco del 168 v13': la version como cosa, no como la de hoy.
    'es la del 168 v24' si la afirma."""
    if re.search(r"\bla\s+$", antes):
        return True
    if re.search(r"\bdel\s+\d{3}\s+$", antes):
        return not re.search(r"\b(?:es|son)\s+(?:la|el|lo)\s+del\s+\d{3}\s+$", antes)
    return False


def _chequear_versiones(cl: Clausula, cat: Catalogo, por_defecto: str | None) -> list[str]:
    out = []
    for x in re.finditer(r"\bv(\d+)\b", cl.texto):
        # una version se atribuye al set dicho al lado, o al de la receta: 'los tres de la v17' en una
        # clausula que nombra al 169 habla del 168, y adivinarlo por cercania daba falsos positivos
        s = _set_dicho(cl, x.start(), cl.texto[x.end():], cat) or por_defecto
        actual = cat.versiones.get(s) if s else None
        n = int(x.group(1))
        if actual is None or n == actual:
            continue
        frag = _fragmento(cl, x.start(), x.end())
        if n > actual:
            out.append(f"dice v{n} del {s}, que esta en la v{actual}: \"{frag}\"")
        elif not (cl.historica_en(x.start()) or _version_es_cosa(cl.texto[:x.start()])):
            out.append(f"dice v{n} del {s} como si fuera la de hoy, y es la v{actual}: \"{frag}\"")
    return out


_DURACIONES = (
    (re.compile(r"(?<![\d:])(\d):(\d{2}):(\d{2})\b"), lambda g: (int(g[0]) * 3600 + int(g[1]) * 60 + int(g[2]), False)),
    (re.compile(r"(?<![\d:])(\d{2,3}):(\d{2})(?![\d:])"), lambda g: (int(g[0]) * 60 + int(g[1]), False)),
    (re.compile(r"(?<![\d~])(\d{1,2})h(\d{2})\b"), lambda g: ((int(g[0]) * 60 + int(g[1])) * 60, True)),
)


CUARTO_DE_HORA = 15   # minutos: el redondeo de la duracion en el nombre de un set (2026-12-18)


def minutos_del_nombre(segundos: float) -> int:
    """Los minutos que dice el nombre de un set: al cuarto de hora mas cercano (a mitad de camino
    sube). 2h11 -> 135 (2h15), 1h43 -> 105 (1h45), 2h05 -> 120 (2h)."""
    return int(segundos / (CUARTO_DE_HORA * 60) + 0.5) * CUARTO_DE_HORA


def ids_para_el_nombre(receta: Mapping) -> list[str]:
    """Los temas que cuentan para la duracion del nombre: todos menos el de entrada.

    `_entrada_mezclando` marca un tema opcional antes del arranque, para entrar mezclando desde el DJ
    anterior ("dame un tema antes de astronaut, por si tengo que mixear en vez de arrancar de 0", el
    DJ, 2026-12-23). Desde cero el set arranca en el siguiente, y el nombre dice lo que dura asi: el
    170 es la version de 1h30 con o sin ese tema. Si la marca quedo vieja (el tema ya no es el
    primero) se cuentan todos, para no sacar a otro."""
    ids = [str(t["content_id"]) for t in receta["tracks"]]
    entrada = str((receta.get("_entrada_mezclando") or {}).get("content_id", ""))
    return ids[1:] if entrada and ids and ids[0] == entrada else ids


def _difiere(dicho_s: int, truncado: bool, medido_s: float) -> bool:
    """Con tolerancia de 1 minuto. '2h11' trunca los segundos, como duracion_set; '2h15' tambien
    vale si es la duracion redondeada que lleva el nombre."""
    if truncado:
        dicho_m = dicho_s // 60
        return abs(dicho_m - int(medido_s // 60)) > 1 and dicho_m != minutos_del_nombre(medido_s)
    return abs(dicho_s - medido_s) > 60


def texto_duracion(segundos: float) -> str:
    m = int(segundos // 60)
    return f"{m // 60}h{m % 60:02d}"


def _chequear_duraciones(cl: Clausula, cat: Catalogo, por_defecto: str | None) -> list[str]:
    out = []
    for patron, valor in _DURACIONES:
        for x in patron.finditer(cl.texto):
            dicho, trunc = valor(x.groups())
            if not trunc and dicho < 3600 and "mezcla" not in cl.texto[x.end():x.end() + 12]:
                continue                     # 21:20 puede ser una hora; 131:25 o '... de mezcla' no
            s = _set_cerca(cl, x.start(), cl.texto[x.end():], cat, por_defecto)
            if not s or cl.historica_en(x.start()):
                continue
            medido = cat.duracion(s)
            if medido is not None and _difiere(dicho, trunc, medido):
                out.append(f"dice {x.group(0)} para el {s}, y la mezcla mide {texto_duracion(medido)} "
                           f"({int(medido // 60)}:{int(medido % 60):02d}): \"{_fragmento(cl, x.start(), x.end())}\"")
    return out


def _chequear_cantidades(cl: Clausula, cat: Catalogo, por_defecto: str | None) -> list[str]:
    out = []
    for x in re.finditer(r"(?<![\d.])(\d{1,3})\s+temas\b", cl.texto):
        s = _set_cerca(cl, x.start(), cl.texto[x.end():], cat, por_defecto)
        if not s or s not in cat.cantidades or cl.historica_en(x.start()):
            continue
        if int(x.group(1)) != cat.cantidades[s]:
            out.append(f"dice {x.group(0)} para el {s}, y tiene {cat.cantidades[s]}: "
                       f"\"{_fragmento(cl, x.start(), x.end())}\"")
    return out


def revisar_texto(texto: str, cat: Catalogo, por_defecto: str | None = None,
                  cantidades: bool = True, duraciones: bool = True) -> list[str]:
    """Lo que un texto afirma y la receta de hoy contradice. `por_defecto` es el set del que habla
    el texto cuando no nombra otro (el de la receta para su `_nota`; ninguno para el arbol o la hoja)."""
    out: list[str] = []
    titulos = cat.titulos()
    for cl in clausulas(texto):
        ms = menciones(cl.texto, titulos)
        excusadas = _excusadas(cl, ms, cat)
        for m in ms:
            hallazgos = (_chequear_lugar(cl, m, cat, por_defecto, m in excusadas),
                         _chequear_viejo(cl, m, cat, m in excusadas))
            out += [h for h in hallazgos if h]
        out += _chequear_versiones(cl, cat, por_defecto)
        if duraciones:
            out += _chequear_duraciones(cl, cat, por_defecto)
        if cantidades:
            out += _chequear_cantidades(cl, cat, por_defecto)
    return list(dict.fromkeys(out))


def entrada_mas_nueva(texto: str | None) -> str:
    """De un registro 'v24 (...): ... || v23 (...): ...', solo lo primero: lo de antes es historia."""
    return (texto or "").split(" || ")[0]


def rango_de_rol(rol: str, posiciones_rama: Mapping[str, list[int]]) -> list[str]:
    """'168 #9-#14 (v22): ...' contra donde estan hoy los temas de la rama en ese set.

    `posiciones_rama` es set -> lugares (desde 1) de los temas de la rama en ese set."""
    out = []
    for x in re.finditer(r"(?<!\d)(\d{3})\s+#(\d+)\s*-\s*#?(\d+)\b", sin_acentos(rol or "")):
        s, a, b = x.group(1), int(x.group(2)), int(x.group(3))
        lugares = posiciones_rama.get(s)
        if not lugares:
            continue
        if (min(lugares), max(lugares)) != (a, b):
            out.append(f"dice {s} #{a}-#{b}, y sus temas hoy son el #{min(lugares)}-#{max(lugares)} del {s}")
    return out
