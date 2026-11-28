"""Filtra samples por forma: pico temprano, -10 y -20 dB en rango, S/M minimo. Imprime core: paths."""
import sys, pathlib, numpy as np, soundfile as sf
from scipy.signal import butter, sosfiltfilt
base=pathlib.Path(r"C:\ProgramData\Ableton\Live 12 Suite\Resources\Core Library\Samples\One Shots\Drums")
cats=sys.argv[1].split(","); lo,hi=float(sys.argv[2]),float(sys.argv[3])
t10a,t10b,t20a,t20b,smmin=map(float,sys.argv[4:9])
for cat in cats:
  for p in sorted((base/cat).iterdir()):
    if p.suffix.lower() not in (".wav",".aif",".aiff"): continue
    try: x,sr=sf.read(str(p),always_2d=True,dtype="float32")
    except Exception: continue
    if x.shape[0]<1024: continue
    if x.shape[1]==1: x=np.hstack([x,x])
    sos=butter(4,[lo,min(hi,sr/2-200)],"bandpass",fs=sr,output="sos")
    L,R=sosfiltfilt(sos,x[:,0]),sosfiltfilt(sos,x[:,1]); m,s=(L+R)/2,(L-R)/2
    k=int(0.003*sr); e=np.convolve(m**2+s**2,np.ones(k)/k,"same"); db=10*np.log10(e/e.max()+1e-12)
    ip=int(np.argmax(db))
    if ip/sr>0.015: continue
    t10=np.argmax(db[ip:]<-10)/sr*1000; t20=(np.argmax(db[ip:]<-20) if (db[ip:]<-20).any() else len(db))/sr*1000
    sm=float(np.sqrt((s**2).mean()/max((m**2).mean(),1e-15)))
    if t10a<=t10<=t10b and t20a<=t20<=t20b and sm>=smmin:
        print(f"core:One Shots/Drums/{cat}/{p.name}\t{t10:.0f}\t{t20:.0f}\t{sm:.2f}")
