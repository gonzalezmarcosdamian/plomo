"""La compuerta antes de hacerle escuchar un tema al DJ: lo que suena horrible aunque el timbre mida bien.

Por que existe. kml23L (2026-11-30) era la mejor de la serie para comparar_ref.py (timbre 12.4 -> 6.7) y el DJ
dijo "es horrible" y despues "todo suena muy robotico, mejora qa". Lo que estaba roto no lo veia ninguna vara de
timbre ni de espectro: la grilla del real estaba 110 ms corrida y el bajo golpeaba una semicorchea antes de cada
bombo. Esta compuerta mide lo que se oye primero, siempre contra el real y en la misma corrida:

- GRILLA: el bombo del tema cae en los tiempos (semicorcheas 0, 4, 8, 12).
- RITMO por banda: el perfil de acentos por semicorchea del drop (bombo, bajo, percusion, hats) correlaciona con
  el del real. Un bajo corrido una semicorchea da 0.2; el real contra si mismo, 1.
- ROBOTICO (`robotico.py`): compases clonados, dinamica de los golpes y novedad por minuto, relativos al real.
- DISTORSION: muestras en 0 dBFS en la mezcla y en las tomas de Live.
Con --stems (los secos del estudio), ademas (el DJ: "las voces primeras estan mal", "mejora el qa"):
- ARMONIA compas por compas en TODO el tema: croma de bajo + melodico contra bass + other del real, y cuantos
  compases donde canta la voz del real caen sobre otro acorde.
- VOZ EN TIEMPO: el desfase de nuestra voz contra la del real en cada tramo de 16 compases con voz.
- RITMO POR SECCION (groove, breakdown, drop) stem contra stem: el bajo no ensucia la banda del bombo.
- ESPECTRO por seccion (comparar_ref.py): octavas a mas de 2 dB del real.
- TIEMPO POR CAPA en el drop: kick, hats, percusion y bajo contra la misma capa del real (el DJ sobre kml27: "la
  siento a destiempo en la parte de mayor energia"; hats +27 ms, bajo +29).

    python scripts/qa_tema.py postproduction/render/estudio/arreglo_kml24_live/kml24L.wav
    python scripts/qa_tema.py <wav> --tomas postproduction/render/estudio/kml24_tomas \\
        --stems postproduction/render/estudio/arreglo_kml24_seco/seco_stems
Sale con codigo 1 si queda BLOQUEADO, y deja <wav>.qa.json.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import ritmo_real as RR  # noqa: E402
import robotico  # noqa: E402
from comparar_ref import REF_KML  # noqa: E402

SR = 44100
BANDAS = {"bombo": (0, 150), "bajo": (40, 300), "perc": (1000, 5000), "hats": (6000, 0)}
RITMO_MIN = 0.80            # correlacion minima del perfil de acentos con el real
CLONES_MAS = 10.0           # puntos de % de compases clonados por encima del real
DINAMICA_MIN = 0.80         # fraccion de la dinamica de golpes del real
NOVEDAD_MIN = 0.60          # fraccion de la novedad por minuto del real
COMPASES_DROP = 32


def _cargar(ruta: Path) -> np.ndarray:
    import librosa
    return librosa.load(ruta, sr=SR, mono=True)[0]


def fase_pulso(y: np.ndarray, bpm: float) -> float:
    """Segundo (modulo un pulso) donde el bombo del tema tiene mas ataque."""
    env, fr = RR.envolvente_ataque(RR.filtrar(y, SR, 0, 150), SR)
    p = 60 / bpm
    t = np.arange(len(env)) / fr
    fases = np.linspace(0, p, 120, endpoint=False)
    medio = slice(len(t) // 4, 3 * len(t) // 4)
    golpes = lambda f: env[np.clip(np.round((np.arange(t[medio][0] + f, t[medio][-1], p)) * fr).astype(int), 0, len(env) - 1)]  # noqa: E731
    return float(fases[int(np.argmax([golpes(f).mean() for f in fases]))])


def perfiles(y: np.ndarray, grilla: float, bpm: float, desde: int) -> dict[str, np.ndarray]:
    fuera = {}
    for nombre, (lo, hi) in BANDAS.items():
        env, fr = RR.envolvente_ataque(RR.filtrar(y, SR, lo, hi), SR)
        m = RR.matriz(env, fr, grilla, bpm, desde, COMPASES_DROP)
        fuera[nombre] = m.mean(0) / (m.mean(0).max() + 1e-12)
    return fuera


def bombo_en_tiempos(y: np.ndarray, grilla: float, bpm: float, desde: int) -> bool:
    env, fr = RR.envolvente_ataque(RR.filtrar(y, SR, 0, 150), SR)
    return RR.grilla_valida(RR.matriz(env, fr, grilla, bpm, desde, COMPASES_DROP))


def clipeadas(ruta: Path) -> int:
    x, _ = sf.read(ruta, always_2d=True)
    return int((np.abs(x) >= 0.999).sum())


def veredicto(nuestro: dict, ref: dict) -> list[dict]:
    """Cada chequeo con su valor, su umbral y si pasa. Los umbrales son relativos al real medido en la misma corrida."""
    filas = [{"chequeo": "grilla: bombo en los tiempos", "valor": nuestro["grilla_ok"], "umbral": True,
              "ok": bool(nuestro["grilla_ok"])}]
    for banda, r in nuestro["ritmo"].items():
        filas.append({"chequeo": f"ritmo {banda} vs real", "valor": round(r, 2), "umbral": RITMO_MIN, "ok": r >= RITMO_MIN})
    rn, rr = nuestro["robotico"], ref["robotico"]
    filas += [
        {"chequeo": "compases clonados %", "valor": rn["clones_%"], "umbral": round(rr["clones_%"] + CLONES_MAS, 1),
         "ok": rn["clones_%"] <= rr["clones_%"] + CLONES_MAS},
        {"chequeo": "dinamica de golpes dB", "valor": rn["dinamica_db"], "umbral": round(DINAMICA_MIN * rr["dinamica_db"], 2),
         "ok": rn["dinamica_db"] >= DINAMICA_MIN * rr["dinamica_db"]},
        {"chequeo": "novedad por minuto", "valor": rn["novedad_x_min"], "umbral": round(NOVEDAD_MIN * rr["novedad_x_min"], 2),
         "ok": rn["novedad_x_min"] >= NOVEDAD_MIN * rr["novedad_x_min"]},
        {"chequeo": "mezcla: muestras en 0 dBFS", "valor": nuestro["clip_mezcla"], "umbral": 0, "ok": nuestro["clip_mezcla"] == 0},
    ]
    for toma, n in nuestro.get("clip_tomas", {}).items():
        filas.append({"chequeo": f"toma {toma}: muestras en 0 dBFS", "valor": n, "umbral": 0, "ok": n == 0})
    return filas


# ------------------------------------------------------------------ con stems: armonia, voz y ritmo por seccion
SR_S = 22050
ARMONIA_MIN = 0.60          # correlacion de croma por compas para decir que el acorde es el mismo
ARMONIA_FRAC = 0.80         # fraccion de compases con armonia que tienen que coincidir
VOZ_AJENA_MAX = 0.05        # fraccion de compases con voz que pueden caer sobre otro acorde
VOZ_DESFASE_MS = 15.0       # cuanto puede estar corrida la voz contra la del real
ESPECTRO_FUERA_MAX = 3      # bandas de octava a mas de 2 dB del real por seccion (comparar_ref.py)


def _stem(carpeta: Path, *nombres: str) -> np.ndarray:
    import librosa
    return sum(librosa.load(carpeta / f"{n}.wav", sr=SR_S, mono=True)[0] for n in nombres)


def croma_por_compas(y: np.ndarray, grilla: float, bpm: float, compases: int) -> np.ndarray:
    import librosa
    hop = 512
    c = librosa.feature.chroma_cqt(y=y, sr=SR_S, hop_length=hop)
    fr, bar = SR_S / hop, 240 / bpm
    fuera = np.zeros((compases, 12))
    for b in range(compases):
        i0, i1 = int((grilla + b * bar) * fr), int((grilla + (b + 1) * bar) * fr)
        if i1 <= c.shape[1]:
            fuera[b] = c[:, i0:i1].mean(1)
    return fuera


def nivel_por_compas(y: np.ndarray, grilla: float, bpm: float, compases: int) -> np.ndarray:
    bar = int(240 / bpm * SR_S)
    g = int(grilla * SR_S)
    rms = [np.sqrt(np.mean(y[g + b * bar: g + (b + 1) * bar] ** 2) + 1e-12) for b in range(compases)]
    return 20 * np.log10(np.array(rms) / (max(rms) + 1e-12))


def armonia(nuestro: Path, ref: Path, g_ref: float, bpm: float, compases: int) -> dict:
    """Croma por compas de bajo + melodico contra bass + other del real, y donde canta la voz del real."""
    cy = croma_por_compas(_stem(nuestro, "bajo", "melodico"), 0.0, bpm, compases)
    cr_ = croma_por_compas(_stem(ref, "bass", "other"), g_ref, bpm, compases)
    voz = nivel_por_compas(_stem(ref, "vocals"), g_ref, bpm, compases) > -30
    activos = (cy.sum(1) > 0) & (cr_.sum(1) > 0) & (cy.std(1) > 0.05) & (cr_.std(1) > 0.05)
    corr = np.array([np.corrcoef(cy[b], cr_[b])[0, 1] if activos[b] else np.nan for b in range(compases)])
    malos = [b for b in range(compases) if activos[b] and corr[b] < ARMONIA_MIN]
    con_voz = [b for b in range(compases) if voz[b] and activos[b]]
    ajenos = [b for b in con_voz if corr[b] < ARMONIA_MIN]
    return {"frac_ok": 1 - len(malos) / max(1, int(activos.sum())), "compases_mal": malos,
            "voz_ajena_frac": len(ajenos) / max(1, len(con_voz)), "voz_compases_ajenos": ajenos,
            "corr_por_compas": [None if np.isnan(x) else round(float(x), 2) for x in corr]}


def desfase_voz_ms(nuestro: Path, ref: Path, g_ref: float, bpm: float, compases: int) -> dict:
    """Por tramo de 16 compases con voz: cuanto esta corrida nuestra voz contra la del real (correlacion de ataques)."""
    import librosa
    yv, rv = _stem(nuestro, "voces"), _stem(ref, "vocals")
    ey = librosa.onset.onset_strength(y=yv, sr=SR_S, hop_length=64)
    er = librosa.onset.onset_strength(y=rv, sr=SR_S, hop_length=64)
    fr, bar, lag = SR_S / 64, 240 / bpm, int(0.15 * SR_S / 64)
    nivel = nivel_por_compas(rv, g_ref, bpm, compases)
    fuera = {}
    for c0 in range(0, compases - 16, 16):
        if (nivel[c0:c0 + 16] > -30).sum() < 4:
            continue
        a, b = int(c0 * bar * fr), int((c0 + 16) * bar * fr)
        r0 = int((g_ref + c0 * bar) * fr)
        x, z = ey[a:b], er[r0 - lag: r0 + (b - a) + lag]
        if len(z) < len(x) + 2 * lag:
            continue
        cc = [np.dot(x, z[k:k + len(x)]) for k in range(2 * lag + 1)]
        fuera[str(c0)] = round((lag - int(np.argmax(cc))) / fr * 1000, 1)   # + = la nuestra tarde
    return fuera


def ritmo_por_seccion(nuestro: Path, ref: Path, g_ref: float, bpm: float) -> dict:
    """Perfil de acentos por semicorchea, stem contra stem, en cada ventana de REF_KML."""
    pares = {"bombo": ("bateria", "drums", (0, 150)), "hats": ("bateria", "drums", (6000, 0)),
             "bajo": ("bajo", "bass", (0, 400))}
    fuera = {}
    for sec, (c0, c1) in REF_KML["ventanas"].items():
        for nombre, (sy, sr_, banda) in pares.items():
            my = RR.matriz(*RR.envolvente_ataque(RR.filtrar(_stem(nuestro, sy), SR_S, *banda), SR_S), 0.0, bpm, c0, c1 - c0)
            mr = RR.matriz(*RR.envolvente_ataque(RR.filtrar(_stem(ref, sr_), SR_S, *banda), SR_S), g_ref, bpm, c0, c1 - c0)
            py, pr = my.mean(0), mr.mean(0)
            if nombre == "hats":    # el acento de los hats es NIVEL, no fuerza de ataque (con la fuerza, kml25-28 sacaban el
                ny = RR.niveles_db(RR.filtrar(_stem(nuestro, sy), SR_S, *banda), SR_S, 0.0, bpm, c0, c1 - c0)   # patron al reves)
                nr = RR.niveles_db(RR.filtrar(_stem(ref, sr_), SR_S, *banda), SR_S, g_ref, bpm, c0, c1 - c0)
                py, pr = np.median(ny, 0), np.median(nr, 0)
            fuera[f"{sec} {nombre}"] = float(np.corrcoef(py, pr)[0, 1]) if py.std() > 0 and pr.std() > 0 else float("nan")
    return fuera


TIEMPO_CAPA_MS = 6.0        # cuanto puede llegar tarde o temprano una capa contra la misma capa del real
CAPAS_TIEMPO = {"kick": ("bateria", "drums", (0, 150)), "hats": ("bateria", "drums", (6000, 0)),
                "perc": ("bateria", "drums", (1000, 5000)), "bajo": ("bajo", "bass", (0, 400))}


def tiempo_por_capa(nuestro: Path, ref: Path, g_ref: float, bpm: float, c0: int = 164, c1: int = 220) -> dict:
    """Mediana, en tramos de 4 compases del drop, del corrimiento de cada capa contra la del real (correlacion de
    ataques, + = la nuestra tarde). El DJ sobre kml27: "la siento a destiempo en la parte de mayor energia": hats
    +27 ms, bajo +29, kick +15 contra el real, y la voz en 0."""
    import librosa
    hop, bar = 64, 240 / bpm
    fr, lag = SR_S / hop, int(0.08 * SR_S / hop)
    fuera = {}
    for capa, (sy, sr_, banda) in CAPAS_TIEMPO.items():
        ey = librosa.onset.onset_strength(y=RR.filtrar(_stem(nuestro, sy), SR_S, *banda).astype(np.float32), sr=SR_S, hop_length=hop)
        er = librosa.onset.onset_strength(y=RR.filtrar(_stem(ref, sr_), SR_S, *banda).astype(np.float32), sr=SR_S, hop_length=hop)
        lags = []
        for c in range(c0, c1, 4):
            i0, i1, r0 = int(c * bar * fr), int((c + 4) * bar * fr), int((g_ref + c * bar) * fr)
            x, z = ey[i0:i1], er[r0 - lag: r0 + (i1 - i0) + lag]
            if len(z) < len(x) + 2 * lag or x.std() == 0 or z.std() == 0:
                continue
            cc = [np.corrcoef(x, z[k:k + len(x)])[0, 1] for k in range(2 * lag + 1)]
            lags.append((lag - int(np.argmax(cc))) / fr * 1000)
        fuera[capa] = round(float(np.median(lags)), 1) if lags else float("nan")
    return fuera


def espectro_por_seccion(wav: Path) -> dict:
    import comparar_ref as CR
    r = REF_KML["referencia"]
    ref = CR.Referencia(nombre="KML", archivo=Path(r["archivo"]), corrimiento=float(r["corrimiento"]), bpm=float(REF_KML["bpm"]),
                        ventanas={k: tuple(v) for k, v in REF_KML["ventanas"].items()}, seccion=REF_KML["seccion_stems"])
    return {sec: {"fuera": v["fuera"], "lufs_dif": round(float(v["lufs_dif"]), 1)} for sec, v in CR.medir_mezcla(wav, 0.0, ref).items()}


def veredicto_stems(m: dict) -> list[dict]:
    a = m["armonia"]
    filas = [
        {"chequeo": "armonia: compases con el acorde del real", "valor": round(a["frac_ok"], 2), "umbral": ARMONIA_FRAC,
         "ok": a["frac_ok"] >= ARMONIA_FRAC},
        {"chequeo": "voz sobre otro acorde (fraccion)", "valor": round(a["voz_ajena_frac"], 2), "umbral": VOZ_AJENA_MAX,
         "ok": a["voz_ajena_frac"] <= VOZ_AJENA_MAX},
    ]
    for c0, ms in m["voz_desfase_ms"].items():
        filas.append({"chequeo": f"voz desde el compas {c0}: desfase ms", "valor": ms, "umbral": VOZ_DESFASE_MS,
                      "ok": abs(ms) <= VOZ_DESFASE_MS})
    for capa, ms in m.get("tiempo_capas", {}).items():
        filas.append({"chequeo": f"tiempo {capa} vs real (drop) ms", "valor": ms, "umbral": TIEMPO_CAPA_MS,
                      "ok": bool(abs(ms) <= TIEMPO_CAPA_MS)})
    for k, r in m["ritmo_secciones"].items():
        filas.append({"chequeo": f"ritmo {k} (stems)", "valor": round(r, 2), "umbral": RITMO_MIN, "ok": bool(r >= RITMO_MIN)})
    for sec, e in m["espectro"].items():
        filas.append({"chequeo": f"espectro {sec}: octavas a >2 dB", "valor": e["fuera"], "umbral": ESPECTRO_FUERA_MAX,
                      "ok": e["fuera"] <= ESPECTRO_FUERA_MAX})
    return filas


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("wav", type=Path)
    ap.add_argument("--tomas", type=Path, help="carpeta con las tomas de Live del tema")
    ap.add_argument("--stems", type=Path, help="stems secos del estudio (bateria, bajo, melodico, voces) desde el compas 0")
    a = ap.parse_args()
    ref_cfg = REF_KML["referencia"]
    bpm, desde = float(REF_KML["bpm"]), int(REF_KML["ventanas"]["drop"][0])
    y_ref, y = _cargar(Path(ref_cfg["archivo"])), _cargar(a.wav)
    g_ref, g = float(ref_cfg["corrimiento"]), fase_pulso(y, bpm)
    p_ref, p = perfiles(y_ref, g_ref, bpm, desde), perfiles(y, g, bpm, desde)
    nuestro = {
        "grilla_s": round(g, 3), "grilla_ok": bombo_en_tiempos(y, g, bpm, desde),
        "ritmo": {b: float(np.corrcoef(p_ref[b], p[b])[0, 1]) for b in BANDAS},
        "robotico": robotico.medir(str(a.wav), bpm, g),
        "clip_mezcla": clipeadas(a.wav),
        "clip_tomas": {t.stem: clipeadas(t) for t in sorted(a.tomas.glob("*.wav")) if t.stem != "Marca"} if a.tomas else {},
    }
    ref = {"robotico": robotico.medir(ref_cfg["archivo"], bpm, g_ref)}
    filas = veredicto(nuestro, ref)
    if a.stems:                 # stem contra stem reemplaza a la grilla y el ritmo sobre la mezcla: en la mezcla el bajo
        filas = [f for f in filas  # ensucia la banda del bombo y en una mezcla seca la fase del pulso sale mal
                 if not f["chequeo"].startswith(("grilla", "ritmo "))]
        stems_ref, compases = RAIZ / ref_cfg["stems"], 224
        nuestro["stems"] = {"armonia": armonia(a.stems, stems_ref, g_ref, bpm, compases),
                            "voz_desfase_ms": desfase_voz_ms(a.stems, stems_ref, g_ref, bpm, compases),
                            "ritmo_secciones": ritmo_por_seccion(a.stems, stems_ref, g_ref, bpm),
                            "tiempo_capas": tiempo_por_capa(a.stems, stems_ref, g_ref, bpm),
                            "espectro": espectro_por_seccion(a.wav)}
        filas += veredicto_stems(nuestro["stems"])
        mal = nuestro["stems"]["armonia"]["compases_mal"]
        print(f"  compases con otro acorde: {mal[:40]}{' ...' if len(mal) > 40 else ''}")
        print(f"  con voz sobre otro acorde: {nuestro['stems']['armonia']['voz_compases_ajenos']}")
    for f in filas:
        print(f"  {'ok ' if f['ok'] else 'MAL'}  {f['chequeo']:<34} {str(f['valor']):>8}   (umbral {f['umbral']})")
    print(f"  real: {ref['robotico']}")
    malos = [f["chequeo"] for f in filas if not f["ok"]]
    estado = "BLOQUEADO" if malos else "APROBADO"
    print(f"\n  {estado}" + (f": {', '.join(malos)}" if malos else ""))
    a.wav.with_suffix(".qa.json").write_text(json.dumps({"estado": estado, "filas": filas, "nuestro": nuestro, "ref": ref,
                                                         "perfiles": {k: v.round(2).tolist() for k, v in p.items()},
                                                         "perfiles_ref": {k: v.round(2).tolist() for k, v in p_ref.items()}},
                                                        ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    sys.exit(1 if malos else 0)


if __name__ == "__main__":
    main()
