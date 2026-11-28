import json, sys
C=r"C:\Users\gonza\Documents\plomo\postproduction\render\estudio\calco_interlocutor\\"
MIAS=["bombo x compas","clap x compas","percusion x compas","hat x compas","ancho bat agudos","cresta bateria",
      "cresta espectral bateria","centroide bateria","ancho mezcla agudos"]
MELOD=["melodia ataques","melodia suena","cola melodico","sidechain melodico","cresta espectral melodico","centroide melodico","nivel melod vs bat"]
for e in sys.argv[1:]:
    m=json.load(open(C+e+"_medida.json",encoding="utf-8")); F={f["dimension"]:f["desvio"] for f in m["filas"]}
    sub=sum(min(abs(F[d]),3) for d in MIAS)/len(MIAS)
    resto=[d for d in F if d not in MIAS and d not in MELOD]
    print(f"{e:<22} distancia {m['distancia']:.3f}   bateria (9 dims) {sub:.3f}   sin melodico {sum(min(abs(F[d]),3) for d in MIAS+resto)/len(MIAS+resto):.3f}   melodico {sum(min(abs(F[d]),3) for d in MELOD)/len(MELOD):.2f}")
