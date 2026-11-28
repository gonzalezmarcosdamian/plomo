"""b: desde r1_bateria_a, bombo Rerubbed Punch con shelf y HPF en hats/shaker.
c: desde b, una percusion afinada en los pasos 6 y 14 (y 3, 11 suaves), como el real.
uso: python rama_bc.py b|c <salida> '<kwargs json>'"""
import json, math, sys
A = r"C:\Users\gonza\Documents\plomo\data\estudio\ramas\r1_bateria_a.json"
D = "core:One Shots/Drums/"

def rama_b(r, kick="Kick/Kick Rerubbed Punch.wav", shelf=-7.0, hpf=300):
    p = r["pistas"]
    p["kick"]["fuente"]["archivo"] = D + kick
    p["kick"]["cadena"] = [{"tipo": "HighpassFilter", "cutoff_frequency_hz": 28},
                           {"tipo": "HighShelfFilter", "cutoff_frequency_hz": 1200, "gain_db": shelf}]
    for k in ("hat", "shaker"):
        p[k]["cadena"] = [{"tipo": "HighpassFilter", "cutoff_frequency_hz": hpf}]
    return r

def notas_perc(acento_par=120, acento_impar=95, v14=100, v3=70, v11=85, alto=73, alto2=77, con_a=True):
    n = []
    for c in range(16):
        n.append([c * 4 + 6 / 4, 0.25, alto, acento_par if c % 2 == 1 else acento_impar])
        n.append([c * 4 + 14 / 4, 0.25, alto, v14])
        if con_a:
            n.append([c * 4 + 3 / 4, 0.25, alto2, v3])
            n.append([c * 4 + 11 / 4, 0.25, alto2, v11])
    return n

def rama_c(r, sample="Misc Percussion/Perc African MPC 1.wav", hz=486.0, db=-8.0, pan=-0.1, envio=0.05,
           feel=-2.0, con_a=True, ancho=1.0):
    r = rama_b(r)
    raiz = 69 + 12 * math.log2(hz / 440.0)
    r["pistas"]["perc"] = {"bus": "bateria",
                           "fuente": {"tipo": "sample", "archivo": D + sample, "raiz": round(raiz, 2)},
                           "notas": notas_perc(con_a=con_a),
                           "humano": {"ms": 1.5, "vel": 6, "feel_ms": feel, "semilla": 7},
                           "cadena": [{"tipo": "HighpassFilter", "cutoff_frequency_hz": 150}],
                           "ganancia_db": db, "pan": pan, "ancho": ancho, "envios": {"reverb": envio}}
    return r

if __name__ == "__main__":
    r = json.load(open(A, encoding="utf-8"))
    kw = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
    r = rama_b(r, **kw) if sys.argv[1] == "b" else rama_c(r, **kw)
    json.dump(r, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
