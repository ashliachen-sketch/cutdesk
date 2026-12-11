"""Compact mono STFT analysis, isolated from the desktop server's interpreter."""
import json
import subprocess
import sys

import numpy as np


def analyze(path):
    rate, hop, window = 11025, 128, 2048
    cmd = ['ffmpeg', '-v', 'error', '-i', path, '-vn', '-ac', '1', '-ar', str(rate), '-f', 'f32le', '-']
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    energies, flux = [], []
    previous = np.zeros(window // 2 + 1)
    chroma = np.zeros(12)
    freq = np.fft.rfftfreq(window, 1 / rate)
    band = (freq > 65) & (freq < 2200)
    pitch = np.rint(69 + 12 * np.log2(freq[band] / 440)).astype(int) % 12
    tail = np.empty(0, dtype=np.float32)
    count = 0
    while raw := proc.stdout.read(4 * hop * 256):
        x = np.frombuffer(raw, dtype='<f4')
        count += len(x)
        x = np.concatenate((tail, x))
        if len(x) < window:
            tail = x
            continue
        frames = np.lib.stride_tricks.sliding_window_view(x, window)[::hop]
        tail = x[len(frames) * hop:].copy()
        spec = np.abs(np.fft.rfft(frames * np.hanning(window)))
        chroma += np.bincount(pitch, weights=spec[:, band].sum(axis=0), minlength=12)
        log = np.log1p(spec)
        flux.extend(np.maximum(0, np.diff(log, axis=0, prepend=previous[None, :])).sum(axis=1))
        energies.extend(np.sqrt((frames ** 2).mean(axis=1)))
        previous = log[-1]
    if proc.wait() or count < rate / 4:
        raise ValueError('音频无法解码或不足 0.25 秒')
    onset = np.asarray(flux)
    onset -= np.mean(onset)
    fps = rate / hop
    lags = np.arange(int(fps * 60 / 185), min(len(onset)-1, int(fps * 60 / 65))+1)
    scores = [np.dot(onset[:-lag], onset[lag:]) / max(1, len(onset)-lag) for lag in lags]
    lag = int(lags[np.argmax(scores)]) if scores else int(fps / 2)
    phase = max(range(min(lag,len(onset))), key=lambda i: np.mean(onset[i::lag]))
    duration = count / rate
    beats = np.arange(phase/fps, duration, lag/fps).round(3).tolist()
    keys = []
    for mode,profile in [('maj',[6.35,2.23,3.48,2.33,4.38,4.09,2.52,5.19,2.39,3.66,2.29,2.88]),('min',[6.33,2.68,3.52,5.38,2.60,3.53,2.54,4.75,3.98,2.69,3.34,3.17])]:
        for tonic in range(12):
            keys.append((np.dot(chroma,np.roll(np.asarray(profile)-np.mean(profile),tonic)),tonic,mode))
    _,tonic,mode=max(keys)
    stride=max(1,round(fps))
    envelope=[round(float(np.mean(energies[i:i+stride])),4) for i in range(0,len(energies),stride)]
    return dict(duration=round(duration,3),bpm=round(60*fps/lag,2),tonic=tonic,key='C C♯ D E♭ E F F♯ G A♭ A B♭ B'.split()[tonic]+' '+mode,beats=beats,phrases=beats[::16],energy=envelope,rms=float(np.mean(energies)),rhythmic=bool(scores and max(scores)>0.10*np.mean(onset**2)))

if __name__=='__main__':
    print(json.dumps(analyze(sys.argv[1])))
