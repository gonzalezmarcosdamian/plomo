"""Perfil por paso y bandas de un wav de bateria contra el stem real (diferencias)."""
import sys, numpy as np, librosa
from scipy.signal import butter, sosfiltfilt
SR=44100; SEMI=60/122/4
REF=(r"C:\Users\gonza\Documents\plomo\postproduction\stems\htdemucs\Tali_Muss_-_Interlocutor__Kebin_Van_Reek_268_35_1782784049\drums.wav",10.426)
BANDAS=[(30,120),(120,250),(250,600),(600,1400),(1400,3000),(3000,6000),(6000,10000),(10000,16000)]
def perfil(path,off):
    y,_=librosa.load(path,sr=SR,mono=False,offset=off,duration=31.6); y=np.atleast_2d(y)
    if y.shape[0]==1: y=np.vstack([y,y])
    out={}
    for lo,hi in BANDAS:
        sos=butter(4,[lo,min(hi,SR/2-200)],"bandpass",fs=SR,output="sos"); b=sosfiltfilt(sos,y,axis=-1)
        m,s=(b[0]+b[1])/2,(b[0]-b[1])/2
        st=np.zeros(16)
        for c in range(16):
            for p in range(16):
                i=int((c*16+p)*SEMI*SR); st[p]+=(m[i:i+int(0.05*SR)]**2).mean()
        n=int(31.48*SR)
        out[(lo,hi)]=(10*np.log10(st/st.max()+1e-12), 10*np.log10((m[:n]**2).mean()+1e-15), np.sqrt((s[:n]**2).mean()/(m[:n]**2).mean()))
    return out
r=perfil(*REF); p=perfil(sys.argv[1], float(sys.argv[2]) if len(sys.argv)>2 else 0)
r0=r[(30,120)][1]; p0=p[(30,120)][1]
print("banda        nivel(ref/prop rel sub)  S/M ref/prop   perfil propio-ref por paso (dB)")
err=0
for k in BANDAS:
    d=p[k][0]-r[k][0]
    print(f"{k[0]:>5}-{k[1]:<6} {r[k][1]-r0:6.1f} {p[k][1]-p0:6.1f}        {r[k][2]:.2f} {p[k][2]:.2f}    "+" ".join(f"{x:+4.0f}" for x in d))
    if k[0]>=3000: err+=np.abs(np.clip(d,-15,15)).mean()
print(f"error perfil agudos {err/3:.1f} dB")
