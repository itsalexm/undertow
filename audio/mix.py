"""Mix the Undertow soundtrack: ElevenLabs score + bridge + sound effects, placed on the film's beats.
usage: python3 mix.py [score1|score2]  ->  mix.wav, then loudness-normalised to ../public/undertow.m4a"""
import os, subprocess, sys, numpy as np
from scipy.signal import butter, sosfiltfilt
HERE = os.path.dirname(os.path.abspath(__file__))
SR, LEN = 48000, 110.0
N = int(SR * LEN)

def load(name):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', os.path.join(HERE, name), '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()

def env(points):
    """Piecewise-linear gain in dB over the film, [(t, dB), ...] -> per-sample linear gain."""
    t = np.arange(N) / SR
    xs, ys = zip(*points)
    return (10 ** (np.interp(t, xs, ys) / 20))[:, None]

def lowpass(x, hz):
    return sosfiltfilt(butter(4, hz, fs=SR, output='sos'), x, axis=0).astype(np.float32)

def onset(x):
    """First moment the clip reaches half its peak: what we line up with the picture."""
    e = np.abs(x).max(axis=1)
    return int(np.argmax(e >= 0.5 * e.max()))

out = np.zeros((N, 2), np.float32)

# Score, with an envelope: soft under the opening chat, out under "That was just Google.", back for the finale.
score = load(f'music/{sys.argv[1] if len(sys.argv) > 1 else "score1"}.mp3')[:N]
score = np.pad(score, ((0, N - len(score)), (0, 0)))
score *= env([(0, -9), (4.6, -9), (6.5, 0), (76.0, 0), (79.5, -40), (93.85, -40), (94.0, 0), (110, 0)])
out += score

bridge = load('music/bridge.mp3')
b0 = int(77.5 * SR); seg = bridge[:N - b0]
fade = np.ones(len(seg)); fi, fo = int(2.0 * SR), int(0.6 * SR)
fade[:fi] = np.linspace(0, 1, fi); end = int((94.0 - 77.5) * SR); fade[end - fo:end] = np.linspace(1, 0, fo); fade[end:] = 0
out[b0:b0 + len(seg)] += seg * fade[:, None] * 10 ** (4 / 20)

# Sound effects: (file, time, dB, fade in s, fade out s, keep for s or None, align the transient to time?)
CUES = [
    ('send',       0.05, -14, 0,   .1,  None, False),
    ('bloom',      3.3,  -10, .05, .4,  None, False),
    ('calm_sea',   4.8,  -16, 2.5, 4,   22,   False),
    ('gulls',      5.5,  -21, .3,  1,   None, False),
    ('crash',      9.72, -8,  0,   1,   None, True),
    ('storm_sea',  20.4, -15, 4,   .35, 20.05, False),
    ('rumble',     21.93,-8,  0,   1.5, None, True),
    ('surf_hits',  22.4, -11, 0,   1.5, None, False),
    ('rush',       33.2, -13, .5,  1,   None, False),
    ('crash',      37.3, -12, 0,   1,   None, True),
    ('plunge',     40.45,-8,  0,   .5,  None, True),
    ('deep',       40.5, -12, .3,  .6,  13.2, False),
    ('whale',      43.2, -10, .5,  1.5, None, False),
    ('whale',      48.4, -15, .5,  1.5, None, False),
    ('surface',    53.75,-10, 0,   .8,  None, True),
    ('night_sea',  54.0, -17, .8,  3,   15,   False),
    ('ascent',     67.2, -12, 1.5, 2.5, None, False),
    ('send',       88.75,-14, 0,   .1,  None, False),
    ('boom',       94.0, -6,  0,   2,   None, True),
    ('calm_sea',   94.3, -19, 1.5, 3,   9,    False),
    ('orbs',       102.15,-10, .05, 1.5, None, False),
]
UNDER = (40.45, 53.75)  # camera below the surface
for name, t, db, fin, fout, keep, align in CUES:
    x = load(f'sfx/{name}.mp3')
    if keep: x = x[:int(keep * SR)]
    if fin: n = int(fin * SR); x[:n] *= np.linspace(0, 1, n)[:, None]
    if fout: n = min(int(fout * SR), len(x)); x[-n:] *= np.linspace(1, 0, n)[:, None]
    start = int(t * SR) - (onset(x) if align else 0)
    if start < 0: x, start = x[-start:], 0
    x = x[:N - start]
    out[start:start + len(x)] += x * 10 ** (db / 20)

# Underwater: everything already playing goes muffled, the underwater sounds stay clear.
wet = lowpass(out, 650) * 1.4
mask = np.interp(np.arange(N) / SR, [0, UNDER[0] - .05, UNDER[0] + .15, UNDER[1] - .1, UNDER[1] + .25, LEN], [0, 0, 1, 1, 0, 0])[:, None]
out = out * (1 - mask) + wet * mask
# The underwater sounds themselves keep some clarity on top of the muffle.
dry = np.zeros_like(out)
for name, t, db in (('deep', 40.5, -18), ('whale', 43.2, -14), ('whale', 48.4, -19)):
    x = load(f'sfx/{name}.mp3')[:int(13.2 * SR)]; s = int(t * SR); x = x[:N - s]
    n = int(.6 * SR); x[-n:] *= np.linspace(1, 0, n)[:, None]
    dry[s:s + len(x)] += x * 10 ** (db / 20)
out += dry

# Final black frame at 108.65: let the tail ring out, then silence by the end.
out *= env([(0, 0), (107.5, 0), (109.6, -60), (110, -90)])

peak = np.abs(out).max(); out /= max(peak, 1e-9) / 0.9
wav = os.path.join(HERE, 'mix.wav')
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-', '-c:a', 'pcm_f32le', wav],
               input=out.astype(np.float32).tobytes(), check=True)
# Two-pass loudness to -14 LUFS, -1 dBTP, then AAC with the index up front so it streams.
import json, re
m = subprocess.run(['ffmpeg', '-hide_banner', '-i', wav, '-af', 'loudnorm=I=-14:TP=-1:LRA=14:print_format=json', '-f', 'null', '-'],
                   capture_output=True, text=True).stderr
j = json.loads(re.findall(r'\{[^{}]*\}', m)[-1])
ln = (f"loudnorm=I=-14:TP=-1:LRA=14:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}"
      f":measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true")
dst = os.path.join(HERE, '..', 'public', 'undertow.m4a')
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', wav, '-af', ln, '-ar', '48000', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', dst], check=True)
print('wrote', os.path.normpath(dst))
