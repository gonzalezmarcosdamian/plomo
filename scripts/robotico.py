"""Que tan robotico suena un tema, medido sobre la mezcla.

Por que existe. El DJ sobre vu4 (2026-11-29): "no tan robotico, EMPEORO". Hacia falta un numero para "robotico"
que se pudiera mirar en cada vuelta y contra el real. Sobre Keep My Letters, a8b y vu4 lo que separaba al real
no era el micro-tiempo (los tres ~9 ms) sino los CLONES (33% de compases identicos al de 16 despues, el real
13%: el loop teselado) y la DINAMICA de los golpes (2.1-2.3 dB contra 3.3). vu4 salio un poco peor que a8b en
las dos, como lo escucho el DJ.

    python scripts/robotico.py <wav|mp3>=<bpm>[:<offset_s>] ...
- repeticion16: correlacion media entre el compas i y el i+16 (patron mel 40x16 por compas); un loop teselado ~1
- clones: % de pares (i, i+16) con correlacion > 0.98
- microtiempo_ms: desvio tipico de los golpes de 6-11 kHz respecto de la grilla de semicorcheas
- dinamica_db: desvio tipico del nivel de esos golpes (velocity)
- novedad_x_min: compases por minuto cuyo cambio respecto del anterior supera 2 desvios (fills, efectos, entradas)"""
import sys, numpy as np, librosa
SR = 22050; HOP = 256
def medir(ruta, bpm, off=None):
    y, _ = librosa.load(ruta, sr=SR, mono=True)
    S = np.abs(librosa.stft(y, n_fft=2048, hop_length=HOP)) ** 2
    mel = librosa.power_to_db(librosa.feature.melspectrogram(S=S, sr=SR, n_mels=40))
    fr = librosa.fft_frequencies(sr=SR, n_fft=2048)
    hi = S[(fr >= 6000) & (fr < 11000)].sum(0); hi_db = 10 * np.log10(hi + 1e-12)
    flujo = np.maximum(0, np.diff(hi_db, prepend=hi_db[0]))
    paso = 60 / bpm / 4                                   # semicorchea en s
    t = librosa.frames_to_time(np.arange(len(hi)), sr=SR, hop_length=HOP)
    on = librosa.onset.onset_detect(onset_envelope=flujo, sr=SR, hop_length=HOP, units='frames', backtrack=False)
    ton = t[on]
    if off is None:                                       # fase de la grilla que minimiza el desvio
        fases = np.linspace(0, paso, 64, endpoint=False)
        off = fases[np.argmin([np.median(np.abs(((ton - f + paso / 2) % paso) - paso / 2)) for f in fases])]
    dev = ((ton - off + paso / 2) % paso) - paso / 2
    dev = dev[np.abs(dev) < paso / 4] * 1000
    niv = hi_db[on]; fuertes = niv > np.percentile(niv, 50)
    compas = 4 * 60 / bpm; nb = int((len(y) / SR - off) // compas)
    pat = []
    for i in range(nb):
        a = int((off + i * compas) * SR / HOP); b = int((off + (i + 1) * compas) * SR / HOP)
        m = mel[:, a:b]; k = m.shape[1] // 16
        pat.append(m[:, :16 * k].reshape(40, 16, k).mean(2).ravel())
    P = np.array(pat); P = P - P.mean(1, keepdims=True)
    corr = lambda u, v: float(u @ v / (np.linalg.norm(u) * np.linalg.norm(v) + 1e-9))  # noqa: E731
    activos = P.std(1) > np.percentile(P.std(1), 20)      # sin los compases casi mudos
    r16 = [corr(P[i], P[i + 16]) for i in range(nb - 16) if activos[i] and activos[i + 16]]
    cambio = np.array([1 - corr(P[i], P[i - 1]) for i in range(1, nb)])
    umbral = np.median(cambio) + 2 * np.std(cambio)
    return {'compases': nb, 'repeticion16': round(float(np.mean(r16)), 3), 'clones_%': round(100 * float(np.mean(np.array(r16) > 0.98)), 1),
            'microtiempo_ms': round(float(np.std(dev)), 1), 'dinamica_db': round(float(np.std(niv[fuertes])), 2),
            'novedad_x_min': round(float((cambio > umbral).sum() / (len(y) / SR / 60)), 2)}
if __name__ == '__main__':
    for arg in sys.argv[1:]:
        ruta, resto = arg.rsplit('=', 1); bpm, _, off = resto.partition(':')
        print(f'{ruta.replace(chr(92), "/").split("/")[-1][:45]:<45}', medir(ruta, float(bpm), float(off) if off else None), flush=True)
