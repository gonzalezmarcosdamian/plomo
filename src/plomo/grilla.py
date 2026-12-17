"""Grilla de tempo constante para archivos que no estan en Rekordbox: tempo y fase por golpe de bombo, el 1 por donde
cambian los bloques. Para renderizar pases con temas que todavia no se importaron (scripts/mezclar_lista.py).
Vivia en una carpeta temporal (2026-12-16)."""
import numpy as np, librosa
from scipy.signal import butter, sosfilt
SR=22050; H=64
def grilla(archivo,bpm0):
    y=librosa.load(str(archivo),sr=SR,mono=True)[0]; g=np.abs(sosfilt(butter(4,[35,130],"bandpass",fs=SR,output="sos"),y))
    e=np.array([g[i:i+H].mean() for i in range(0,len(g)-H,H)]); on=np.maximum(0,np.diff(np.convolve(e,np.ones(4)/4,"same"),prepend=0)); fps=SR/H; n=len(on); dur=len(y)/SR
    def fase(b):
        p=60/b*fps; k=np.arange(int(n/p)-1); best=(-1,0)
        for f in np.arange(0,p,1.0):
            s=on[(f+k*p).astype(int)].mean()
            if s>best[0]: best=(s,f)
        return best
    b=max(np.arange(bpm0-.6,bpm0+.601,.05),key=lambda b:fase(b)[0]); b=max(np.arange(b-.05,b+.051,.01),key=lambda b:fase(b)[0])
    if abs(b-round(b))<=.04 and fase(round(b))[0]>=.97*fase(b)[0]: b=float(round(b))
    f=fase(b)[1]/fps; p=60/b
    # el grave llega tarde segun el sinte: la fase fina sale del ataque (banda ancha) plegado sobre el tiempo
    f=afinar(y,f,p,dur); beats=np.arange(f%p,dur,p)
    # tiempo 1: los cambios de bloque (todo el espectro) caen en el 1
    M=np.abs(librosa.stft(y,n_fft=2048,hop_length=512)); M=np.log1p(librosa.feature.melspectrogram(S=M**2,sr=SR,n_mels=24)); fr=beats*SR/512
    B=np.array([M[:,int(a):max(int(a)+1,int(c))].mean(1) for a,c in zip(fr[:-1],fr[1:])]); nov=np.array([np.linalg.norm(B[i:i+8].mean(0)-B[i-8:i].mean(0)) if 8<=i<len(B)-8 else 0 for i in range(len(B))])
    pk=np.argsort(nov)[::-1]; usados=[]
    for i in pk:
        if all(abs(i-j)>=16 for j in usados): usados.append(i)
        if len(usados)==14: break
    voto=np.bincount([u%4 for u in usados],weights=[nov[u] for u in usados],minlength=4); uno=int(np.argmax(voto))
    return beats,((np.arange(len(beats))-uno)%4)+1,b,float(voto.max()/voto.sum())
def afinar(y,f,p,dur):
    h=22; x=np.abs(sosfilt(butter(2,[1000,8000],"bandpass",fs=SR,output="sos"),y)); E=x[:len(x)//h*h].reshape(-1,h).mean(1); fl=np.maximum(0,np.diff(E,prepend=0)); r=SR/h
    G=np.abs(sosfilt(butter(4,[35,130],"bandpass",fs=SR,output="sos"),y)); T=np.arange(f,dur-.6,p); go=np.array([G[int(a*SR):int((a+.09)*SR)].max(initial=0) for a in T]); T=T[go>.55*np.percentile(go,90)]
    d=np.arange(-.11,.05,1/r); c=np.array([np.mean(np.minimum(fl[np.clip(((T+q)*r).astype(int),0,len(fl)-1)],np.percentile(fl,99.5))) for q in d]); c=np.convolve(c,np.ones(3)/3,"same"); return f+d[int(np.argmax(c))]+CORR
CORR=0.0243
