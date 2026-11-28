"""Version 2: el stab es UN acorde (misma voz en los 4 golpes); el 2& mas suave."""
import json, sys
sys.path.insert(0, r"C:/Users/gonza/AppData/Local/Temp/claude/c932354beadad7ac/179a116a-387e-44bf-bf9c-4d000f920ae9/scratchpad")
import pistas as P
V = [P.D3, P.Fs3, P.A3, P.D4, P.Fs4]
C = P.CORTE
GOLPES2 = [(0, 1.0, 100), (6, 0.5 - C, 76), (8, 1.0, 96), (14, 0.5 - C, 92)]
def stab2(gan=-8.0, prof=16, rel=230, curva=2.5):
    s = P.stab(gan)
    s["notas"] = [[c * 4 + p / 4.0, d, v, vel] for c in range(16) for p, d, vel in GOLPES2 for v in V]
    s["sidechain"].update({"profundidad_db": prof, "release_ms": rel, "curva": curva})
    return s
if __name__ == "__main__":
    salida = sys.argv[1]; a = dict(x.split("=") for x in sys.argv[2:])
    d = {"stab": stab2(float(a.get("sg", -8)), float(a.get("prof", 16)), float(a.get("rel", 230)))}
    if "rg" in a:
        d["rodado"] = P.rodado(float(a["rg"]), float(a.get("sube", 12)))
    if "gg" in a:
        d = {"gancho": P.gancho(float(a["gg"])), **({"rodado": d["rodado"]} if "rodado" in d else {})}
    json.dump(d, open(salida, "w", encoding="utf-8"), indent=1)
    print(salida, {k: len(v["notas"]) for k, v in d.items()})
