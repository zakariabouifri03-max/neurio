#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BLOCK WORLD — the soundtrack, synthesised from scratch with numpy.

24 s, 44.1 kHz stereo, no samples: everything is oscillators, filtered noise
and a tiny convolution reverb, glued to the same timeline as the animation.

    python3 tools/blender/blockworld_audio.py --out /tmp/blockworld.wav

Timeline (matches minecraft_anim.py)
    0.0 – 3.2   sunrise pad + title motif
    3.2 – 9.6   walking: soft kick, shaker, arpeggio
    9.6 – 14.0  climbing: rising arpeggio, diamond chime at 13.35
   14.0 – 19.2  night: drone, low pulse, creeper footsteps, BOOM at 17.65
   19.2 – 24.0  dawn theme resolves on C, fade out
"""

import argparse
import math
import wave

import numpy as np

SR = 44100
DUR = 24.0
N = int(SR * DUR)

# note frequencies -----------------------------------------------------------
def hz(midi):
    return 440.0 * 2.0 ** ((midi - 69) / 12.0)


C4, D4, E4, F4, G4, A4, B4 = 60, 62, 64, 65, 67, 69, 71
C5, D5, E5, F5, G5, A5 = 72, 74, 76, 77, 79, 81


def env(n, attack=0.01, decay=1.6, power=2.0):
    """pluck / bell envelope"""
    t = np.arange(n) / SR
    a = np.minimum(1.0, t / max(attack, 1e-4))
    return a * np.exp(-t * decay) ** power


def piano(freq, dur, amp=0.5, decay=2.2, bright=0.5):
    n = int(SR * dur)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for k, (mult, gain) in enumerate([(1, 1.0), (2, 0.42), (3, 0.20),
                                      (4, 0.10), (5, 0.05)]):
        out += gain * np.sin(2 * math.pi * freq * mult * t +
                             k * 0.3 * np.exp(-t * 3.0))
    out *= env(n, 0.006, decay)
    # a hint of "wood" click at the attack
    click = np.random.default_rng(int(freq)).normal(0, 1, n) * np.exp(-t * 90)
    out += bright * 0.25 * click
    return amp * out / 1.6


def bell(freq, dur, amp=0.4, decay=3.0):
    n = int(SR * dur)
    t = np.arange(n) / SR
    mod = 2.0 * np.sin(2 * math.pi * freq * 2.01 * t) * np.exp(-t * 4)
    out = np.sin(2 * math.pi * freq * t + mod)
    return amp * out * env(n, 0.002, decay)


def pad(freqs, dur, amp=0.25, attack=1.2, release=1.4):
    n = int(SR * dur)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for i, f in enumerate(freqs):
        det = 1.0 + 0.0025 * (i - len(freqs) / 2)
        out += np.sin(2 * math.pi * f * det * t) * 0.6
        out += np.sin(2 * math.pi * f * 0.5 * t) * 0.25
    out /= max(1, len(freqs)) ** 0.6
    a = np.minimum(1.0, t / attack)
    r = np.clip((dur - t) / release, 0, 1)
    return amp * out * a * r


def kick(dur=0.28, amp=0.55):
    n = int(SR * dur)
    t = np.arange(n) / SR
    f = 95 * np.exp(-t * 26) + 42
    ph = 2 * math.pi * np.cumsum(f) / SR
    return amp * np.sin(ph) * np.exp(-t * 11)


def shaker(dur=0.09, amp=0.10, seed=0):
    n = int(SR * dur)
    t = np.arange(n) / SR
    noise = np.random.default_rng(seed).normal(0, 1, n)
    # cheap one-pole high-pass
    hp = np.zeros(n)
    prev_x = prev_y = 0.0
    for i, x in enumerate(noise):
        y = 0.86 * (prev_y + x - prev_x)
        hp[i] = y
        prev_x, prev_y = x, y
    return amp * hp * np.exp(-t * 55)


def boom(dur=1.8, amp=0.85):
    n = int(SR * dur)
    t = np.arange(n) / SR
    noise = np.random.default_rng(3).normal(0, 1, n)
    lp = np.zeros(n)
    acc = 0.0
    for i, x in enumerate(noise):                 # one-pole low-pass
        acc += 0.06 * (x - acc)
        lp[i] = acc
    lp *= np.exp(-t * 3.2) * 6.0
    f = 70 * np.exp(-t * 5) + 32
    sub = np.sin(2 * math.pi * np.cumsum(f) / SR) * np.exp(-t * 4.5)
    return amp * (lp * 0.8 + sub * 0.9)


def reverb(x, length=1.1, wet=0.28, seed=1):
    n = int(SR * length)
    t = np.arange(n) / SR
    ir = np.random.default_rng(seed).normal(0, 1, n) * np.exp(-t * 3.6)
    ir[0] = 0.0
    ir /= np.abs(ir).sum() ** 0.5
    y = np.convolve(x, ir)[:len(x) + n]
    out = np.zeros(len(y))
    out[:len(x)] += x * (1 - wet)
    out[:len(y)] += y * wet
    return out


def add(track, sig, t0, pan=0.0):
    i0 = int(t0 * SR)
    if i0 >= track.shape[0]:
        return
    i1 = min(i0 + len(sig), track.shape[0])
    seg = sig[:i1 - i0]
    l = math.sqrt(0.5 * (1.0 - pan))
    r = math.sqrt(0.5 * (1.0 + pan))
    track[i0:i1, 0] += seg * l
    track[i0:i1, 1] += seg * r


# ---------------------------------------------------------------------------
def build():
    track = np.zeros((N, 2))

    # ---- section A: sunrise + title (0 – 3.2) ----
    add(track, pad([hz(C4 - 12), hz(G4 - 12), hz(E4)], 4.2, 0.30, attack=1.6), 0.0)
    for i, m in enumerate([C5, E5, G5, E5]):
        add(track, piano(hz(m), 1.1, 0.32, decay=2.4), 0.45 + i * 0.62, pan=-0.1 + 0.1 * i)
    add(track, bell(hz(C5 + 12), 1.6, 0.16, decay=2.2), 0.9)

    # ---- section B: the walk (3.2 – 9.6) ----
    chords = [[C4, E4, G4], [G4 - 12, B4, D5], [A4 - 12, C5, E5], [F4 - 12, A4, C5]]
    melody = [[G5, E5, D5, E5], [D5, B4, G4, B4], [C5, E5, A5, E5], [A4, C5, F5, C5]]
    beat = 0.75                                    # 80 bpm
    for bar in range(4):
        t_bar = 3.2 + bar * 3.0 * 0.5 * 2          # 3.0 s per bar
        t_bar = 3.2 + bar * 1.6
        add(track, pad([hz(m) for m in chords[bar]], 1.9, 0.16, 0.4, 0.5), t_bar)
        for k in range(4):
            tt = t_bar + k * 0.4
            add(track, piano(hz(melody[bar][k]), 0.5, 0.26, decay=3.2), tt,
                pan=-0.25 + 0.17 * k)
        for k in range(2):
            add(track, kick(0.24, 0.34), t_bar + k * 0.8)
        for k in range(4):
            add(track, shaker(0.08, 0.07 + 0.03 * (k % 2), seed=bar * 7 + k),
                t_bar + 0.2 + k * 0.4, pan=0.3)

    # ---- section C: the climb (9.6 – 14.0) ----
    add(track, pad([hz(A4 - 12), hz(C5), hz(E5)], 4.6, 0.20, 0.6, 1.2), 9.6)
    climb = [A4, C5, E5, A5, C5, E5, A5, C5 + 12]
    for i, m in enumerate(climb):
        add(track, piano(hz(m), 0.45, 0.24, decay=3.5), 9.7 + i * 0.38, pan=-0.3 + 0.08 * i)
    for k in range(6):
        add(track, shaker(0.07, 0.05, seed=40 + k), 10.4 + k * 0.42, pan=-0.2)
    # diamond chime
    for i, m in enumerate([E5, G5, C5 + 12, E5 + 12]):
        add(track, bell(hz(m), 1.4, 0.22, 2.0), 13.30 + i * 0.07, pan=-0.2 + 0.13 * i)

    # ---- section D: night + creeper (14.0 – 19.2) ----
    add(track, pad([hz(C4 - 12), hz(G4 - 24), hz(D4 - 12)], 5.4, 0.26, 0.8, 1.6), 14.0)
    # creeping footsteps
    for k in range(8):
        tt = 14.3 + k * 0.42
        add(track, piano(hz(28 + (k % 2)), 0.18, 0.16, decay=14.0), tt, pan=0.35)
    # heartbeat
    for k in range(6):
        tt = 15.0 + k * 0.78
        add(track, kick(0.3, 0.28), tt)
    # the boom
    add(track, boom(2.2, 0.95), 17.65)
    add(track, shaker(0.5, 0.16, seed=99), 17.66, pan=-0.1)
    add(track, boom(1.2, 0.45), 17.72)

    # ---- section E: dawn + logo (19.2 – 24.0) ----
    add(track, pad([hz(C4 - 12), hz(E4), hz(G4), hz(C5)], 5.2, 0.34, 0.5, 2.4), 19.1)
    for i, m in enumerate([C5, D5, E5, G5]):
        add(track, piano(hz(m), 1.2, 0.28, decay=2.0), 19.35 + i * 0.34, pan=-0.2 + 0.13 * i)
    add(track, bell(hz(C5 + 12), 2.2, 0.16, 1.6), 20.1)
    add(track, bell(hz(G5), 2.4, 0.12, 1.4), 20.45)

    # ---- glue ----
    mix = reverb(track[:, 0], wet=0.26, seed=5), reverb(track[:, 1], wet=0.26, seed=6)
    out = np.stack(mix, axis=1)

    # fades
    t = np.arange(len(out)) / SR
    fade_in = np.clip(t / 0.7, 0, 1)
    fade_out = np.clip((DUR - t) / 1.8, 0, 1)
    out *= (fade_in * fade_out)[:, None] ** 1.2

    # gentle compressor + normalise
    env_follow = np.abs(out).max(axis=1)
    smooth = np.convolve(env_follow, np.ones(int(0.15 * SR)) / (0.15 * SR), 'same')
    gain = 1.0 / (1.0 + 2.4 * smooth)
    out *= gain[:, None]
    out *= 0.89 / max(1e-6, np.abs(out).max())
    return out[:N]


def write_wav(path, stereo):
    data = np.clip(stereo, -1, 1)
    pcm = (data * 32767).astype('<i2')
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="blockworld.wav")
    a = ap.parse_args()
    mix = build()
    write_wav(a.out, mix)
    print("wrote %s  (%.1f s, peak %.2f)" % (a.out, len(mix) / SR, np.abs(mix).max()))
