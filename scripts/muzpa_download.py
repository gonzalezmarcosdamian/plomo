"""
Downloader de Muzpa via API directa.

Uso:
  python scripts/muzpa_download.py "Guy J" "Sirens"
  python scripts/muzpa_download.py --search "Guy J"
  python scripts/muzpa_download.py --batch tracks.txt

tracks.txt formato (una por linea):
  Guy J — Sirens
  Massano — Ten Minutes
  Cid Inc. — Remnants

Session cookie:
  El SESS cookie dura ~30 días. Si el login automático falla, renovalo:
    1. Abrí muzpa.com en Chrome → DevTools (F12) → Network
    2. Hacé cualquier request → copiá el valor de la cookie "SESS"
    3. Pegalo en .env: MUZPA_SESSION=<valor>
"""
import sys
import os
import re
import urllib.parse
import requests
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent / ".env")
from plomo import config

MUZPA_API = "https://srv.muzpa.com"
DOWNLOADS = config.DOWNLOADS_FOLDER


class CuentaSinPlan(Exception):
    """Muzpa devolvio 402: la sesion anda (busca) pero la cuenta no tiene plan pago."""


def _session_from_env() -> requests.Session | None:
    """Build a session using the MUZPA_SESSION cookie from .env."""
    sess_cookie = os.getenv("MUZPA_SESSION")
    if not sess_cookie:
        return None
    s = requests.Session()
    s.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Referer": f"{MUZPA_API}/",
        "Accept": "application/json",
        "Cookie": f"SESS={sess_cookie}",
    })
    return s


def _session_from_login() -> requests.Session | None:
    """Login via API credentials from .env."""
    user = os.getenv("MUZPA_USER")
    pwd = os.getenv("MUZPA_PASS")
    if not user or not pwd:
        return None

    s = requests.Session()
    s.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Referer": f"{MUZPA_API}/",
        "Accept": "application/json",
    })

    try:
        # /api/account/login ya no existe (404, medido 2026-12-12). La ruta
        # actual sale del app.js de muzpa.com: POST /api/session.
        r = s.post("https://muzpa.com/api/session",
                   json={"login": user, "password": pwd}, timeout=10)
    except requests.RequestException as e:
        print(f"  Login request error: {e}")
        return None

    if r.status_code != 200:
        try:
            motivo = (r.json() or {}).get("code", "")
        except ValueError:
            motivo = ""
        print(f"  Login rechazado con MUZPA_USER/MUZPA_PASS (HTTP {r.status_code} {motivo})")
        return None

    sess = s.cookies.get("SESS")
    if sess:
        s.headers["Cookie"] = f"SESS={sess}"
        print("  Login OK")
    return s


def get_session() -> requests.Session | None:
    """
    Return an authenticated session.

    Priority:
      1. Login with MUZPA_USER + MUZPA_PASS
      2. Fallback to MUZPA_SESSION cookie (in case login endpoint is down or
         credentials are not set but a valid cookie was manually saved)

    If the session cookie is expired (HTTP 401/403 on first real request), the
    caller should remove MUZPA_SESSION from .env, re-obtain it from DevTools,
    and paste it back.
    """
    s = _session_from_login()
    if s:
        return s

    s = _session_from_env()
    if s:
        print("  Usando MUZPA_SESSION del .env (login no disponible)")
        return s

    print("ERROR: No hay sesión disponible.")
    print("  Opciones:")
    print("    a) Agrega MUZPA_USER + MUZPA_PASS al .env")
    print("    b) Obtené la cookie de DevTools y agrega MUZPA_SESSION=<valor> al .env")
    return None


def _is_session_valid(s: requests.Session) -> bool:
    """Quick check: ping the search endpoint with a trivial query."""
    try:
        r = s.get(f"{MUZPA_API}/a/ms/media/search?format=mp3&page=0&text=test", timeout=10)
        return r.status_code == 200
    except requests.RequestException:
        return False


def search(s: requests.Session, query: str) -> list[dict]:
    """
    Search Muzpa by free-text query.

    Returns list of result dicts with keys: id, filename, fullname, bpm, key.
    """
    # quote_plus, no replace(" ","+"): un "&" en el nombre del artista
    # (ej "Kamilo Sanclemente & Jossem") cortaba el parametro text.
    encoded = urllib.parse.quote_plus(query)
    url = f"{MUZPA_API}/a/ms/media/search?format=mp3&matchonly=true&page=0&popularorder=true&text={encoded}"
    try:
        r = s.get(url, timeout=15)
    except requests.RequestException as e:
        print(f"  Search error: {e}")
        return []

    if r.status_code == 401 or r.status_code == 403:
        print(f"  Sesión expirada (HTTP {r.status_code}).")
        print("  Renovar: obtené el cookie SESS de DevTools y actualizá MUZPA_SESSION en .env")
        return []

    if r.status_code != 200:
        return []

    try:
        data = r.json()
    except Exception:
        return []

    if not data:
        return []

    results = []
    for album in (data.get("albums") or []):
        for track in album.get("tracks", []):
            if not track.get("satisfies"):
                continue
            results.append({
                "id": track["id"],
                "filename": track.get("filename", ""),
                "fullname": track.get("fullnm_html", ""),
                "bpm": track.get("bpm"),
                "key": track.get("initial_key"),
            })
    return results


def search_artist_title(s: requests.Session, artist: str, title: str) -> list[dict]:
    """Search and filter results to match artist + title."""
    results = search(s, f"{artist} {title}")
    filtered = []
    for t in results:
        fname = t.get("fullname", "").lower()
        if artist.lower() in fname and title.lower() in fname:
            filtered.append(t)
    # Fall back to unfiltered if nothing matched exactly
    return filtered if filtered else results


def download_track(s: requests.Session, track_id: int, filename: str) -> tuple[Path, float] | None:
    """Download a track by ID. Returns (dest_path, size_mb) or None on failure."""
    # La ruta vieja /dwnld/track/{id}.mp3 empezo a dar "404 page not found" para
    # todo, hasta temas ya bajados (medido 2026-10-19). La actual sale del
    # app.js de srv.muzpa.com: /a/ms/track/{id}/download/{formato}.
    url = f"{MUZPA_API}/a/ms/track/{track_id}/download/mp3"
    try:
        r = s.get(url, timeout=60, stream=True)
    except requests.RequestException as e:
        print(f"  Download error: {e}")
        return None

    if r.status_code == 401 or r.status_code == 403:
        print(f"  Sesión expirada al descargar (HTTP {r.status_code}). Renovar MUZPA_SESSION.")
        return None

    if r.status_code == 402:
        raise CuentaSinPlan(
            "La cuenta de esta sesión no tiene plan pago (HTTP 402). Busca, pero no baja. "
            "Revisar que MUZPA_SESSION sea de la cuenta con la suscripción."
        )

    if r.status_code != 200:
        print(f"  Error {r.status_code}: {r.text[:100]}")
        return None

    # Nombre desde Content-Disposition o filename del track
    # La ruta nueva manda dos nombres: filename="josh-wink-...-bedrock-records.mp3"
    # (slug) y filename*=UTF-8''Josh Wink, ... [Bedrock Records].mp3. Va primero
    # el UTF-8, que es el "Artista - Titulo [Sello]" con el que esta nombrada toda
    # la biblioteca: con el slug, el mismo tema bajado dos veces no se reconoce.
    cd = r.headers.get("content-disposition", "")
    fname_match = (re.search(r"filename\*=UTF-8''([^;]+)", cd)
                   or re.search(r"filename=([^;]+)", cd))
    if fname_match:
        fname = urllib.parse.unquote(fname_match.group(1).strip().strip('"'))
        fname = re.sub(r"^UTF-8''", "", fname)  # seguridad extra
    else:
        fname = re.sub(r'[<>:"/\\|?*]', '', filename.replace(".aiff", ".mp3").replace(".aif", ".mp3"))
        if not fname.endswith(".mp3"):
            fname += ".mp3"
    # Limpiar caracteres invalidos en el nombre final
    fname = fname.replace("\n", " ").replace("\r", " ").replace("\\", "-")
    fname = re.sub(r'[<>:"/|?*]', '', fname).strip()

    # Se baja a .part y recien al terminar se renombra. Si el server corta
    # la conexion a la mitad -pasa- el archivo incompleto no queda con
    # nombre de mp3 valido, listo para que Rekordbox lo importe truncado.
    dest = DOWNLOADS / fname
    parcial = dest.with_suffix(dest.suffix + ".part")
    try:
        with open(parcial, "wb") as f:
            for chunk in r.iter_content(8192):
                f.write(chunk)
    except requests.RequestException as e:
        parcial.unlink(missing_ok=True)
        print(f"  Descarga cortada: {e}")
        return None
    parcial.replace(dest)

    size_mb = dest.stat().st_size / 1024 / 1024
    return dest, size_mb


def process(artist: str, title: str, s: requests.Session | None = None) -> bool:
    """Search and download a single track. Returns True on success."""
    if s is None:
        s = get_session()
    if s is None:
        return False

    print(f"Buscando: {artist} — {title}")
    results = search_artist_title(s, artist, title)

    if not results:
        print("  No encontrado en Muzpa")
        return False

    track = results[0]

    # search_artist_title cae a resultados sin filtrar si no hay match exacto.
    # Sin este chequeo se descarga un track equivocado en silencio.
    bare_title = title.split(" (")[0].strip().lower()
    if bare_title and bare_title not in track["fullname"].lower():
        print(f"  No encontrado (el mejor match fue: {track['fullname']})")
        return False

    print(f"  Encontrado: {track['fullname']} (BPM={track['bpm']}, Key={track['key']})")

    result = download_track(s, track["id"], track["filename"])
    if result:
        dest, size_mb = result
        print(f"  OK {dest.name} ({size_mb:.1f} MB)")
        return True
    return False


def cmd_search(query: str) -> None:
    """Print search results without downloading."""
    s = get_session()
    if s is None:
        return

    print(f"Buscando: {query}")
    results = search(s, query)

    if not results:
        print("  Sin resultados.")
        return

    print(f"  {len(results)} resultado(s):")
    for t in results:
        bpm = t.get("bpm") or "?"
        key = t.get("key") or "?"
        print(f"  [{t['id']}] {t['fullname']}  BPM={bpm}  Key={key}")


def cmd_batch(path: str) -> None:
    """Download all tracks listed in a file (one per line: Artist — Title)."""
    s = get_session()
    if s is None:
        return

    # encoding explicito: sin esto Windows abre en cp1252 y los nombres con
    # acento llegan mangleados ("Sebastien Leger" -> "SÃ©bastien LÃ©ger"),
    # asi que la busqueda en Muzpa no encuentra nada.
    # El comentario al final de la linea ("Artista - Titulo   # 122 BPM Dm") se
    # corta antes de buscar: si no, el BPM viaja adentro del titulo y Muzpa no
    # encuentra nada. Se exigen dos espacios antes del # para no partir un
    # titulo que lo lleve adentro ("Track #1").
    with open(path, encoding="utf-8") as f:
        lines = [re.split(r"\s{2,}#", l.strip())[0].strip() for l in f
                 if (" — " in l or " - " in l) and not l.strip().startswith("#")]

    print(f"Procesando {len(lines)} tracks...")
    ok = 0
    fallados = []
    for line in lines:
        sep = " — " if " — " in line else " - "
        parts = line.split(sep, 1)
        if len(parts) != 2:
            continue
        # Un timeout en un track no puede matar el batch: se anota y sigue.
        try:
            if process(parts[0].strip(), parts[1].strip(), s):
                ok += 1
            else:
                fallados.append(line)
        except CuentaSinPlan as e:
            print(f"\n{e}\nCorto acá: los demás iban a fallar igual.")
            break
        except Exception as e:
            print(f"  ERROR en '{line}': {type(e).__name__}: {e}")
            fallados.append(line)
    print(f"\nDescargados: {ok}/{len(lines)}")
    if fallados:
        print(f"No se bajaron {len(fallados)}:")
        for l in fallados:
            print(f"  {l}")


def main() -> None:
    # Un flag desconocido no es un artista: el 2026-11-22 `--help` se busco como
    # artista y bajo a Descargas el primer tema que devolvio Muzpa.
    if len(sys.argv) < 2 or (sys.argv[1].startswith("-") and sys.argv[1] not in ("--search", "--batch")):
        print(__doc__)
        return

    if sys.argv[1] == "--search":
        if len(sys.argv) < 3:
            print("Uso: muzpa_download.py --search 'query'")
            return
        cmd_search(sys.argv[2])

    elif sys.argv[1] == "--batch":
        if len(sys.argv) < 3:
            print("Uso: muzpa_download.py --batch tracks.txt")
            return
        cmd_batch(sys.argv[2])

    else:
        artist = sys.argv[1]
        title = sys.argv[2] if len(sys.argv) > 2 else ""
        try:
            process(artist, title)
        except CuentaSinPlan as e:
            sys.exit(f"\n{e}")


if __name__ == "__main__":
    main()
