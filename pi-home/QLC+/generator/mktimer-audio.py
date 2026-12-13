#!/usr/bin/env python3
"""Render the announcements of the game timer (game-timer.py) once into WAV clips.

Voice: own recordings from ~/QLC+/timer/sounds.mp3 (cut at the times in RECORDED); everything without a recording
falls back to Piper TTS with the German "Thorsten" voice (offline, ~/QLC+/timer/voices), except the numbers 10..4 of
the last ten seconds, which only get a tick so that no second voice is mixed in. Effects (boom, tick, referee
whistle, gong) are synthesised. Output: 48 kHz / 16 bit / stereo WAV files in ~/QLC+/timer/audio, played by the
game timer through the default PipeWire sink (Behringer UCA222 -> cinch out -> DJ mixer).

Run with the Piper venv:  ~/QLC+/timer/tts-venv/bin/python ~/QLC+/generator/mktimer-audio.py
"""
import os
import subprocess
import sys
import wave

import numpy as np
from piper import PiperVoice, SynthesisConfig

BASE = os.path.expanduser("~/QLC+/timer")
VOICE = os.path.join(BASE, "voices", "de_DE-thorsten-high.onnx")
RECORDING = os.path.join(BASE, "sounds.mp3")
# text -> (start, end) in seconds within RECORDING (silence between the snippets measured with an RMS envelope)
RECORDED = {"Drei!": (0.12, 0.51), "Zwei!": (1.01, 1.54), "Eins!": (2.02, 2.51), "Go!": (2.87, 3.14),
            "Noch drei Minuten!": (5.64, 6.68), "Noch eine Minute!": (7.15, 8.25), "Aus!": (8.98, 9.41),
            "Das Spiel ist pausiert.": (9.89, 11.16), "Weiter geht's!": (11.67, 12.59)}
OUT = os.path.join(BASE, "audio")
SR = 48000


def voice_clip(voice, text, length=0.9):
    cfg = SynthesisConfig(length_scale=length, noise_scale=0.6, noise_w_scale=0.7)
    chunks = list(voice.synthesize(text, syn_config=cfg))
    pcm = np.concatenate([c.audio_int16_array for c in chunks]).astype(np.int16)
    # resample 22.05 kHz -> 48 kHz with ffmpeg (better than linear interpolation)
    res = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "s16le", "-ar", str(chunks[0].sample_rate), "-ac", "1",
                          "-i", "-", "-ar", str(SR), "-f", "s16le", "-"], input=pcm.tobytes(), capture_output=True, check=True)
    x = np.frombuffer(res.stdout, np.int16).astype(np.float32) / 32768
    # trim silence so the word starts exactly with the clip (the timer plays it on the second)
    on = np.nonzero(np.abs(x) > 0.02)[0]
    x = x[max(0, on[0] - int(0.01 * SR)):on[-1] + int(0.08 * SR)]
    return 0.95 * x / np.max(np.abs(x))


def load_recording():
    res = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", RECORDING, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True)
    return np.frombuffer(res.stdout, np.float32)


def recorded_clip(rec, start, end):
    x = rec[max(0, int((start - 0.04) * SR)):int((end + 0.12) * SR)].astype(np.float32)
    x = x / np.max(np.abs(x))
    on = np.nonzero(np.abs(x) > 0.03)[0]                    # start exactly with the word
    x = x[max(0, on[0] - int(0.01 * SR)):on[-1] + int(0.08 * SR)]
    x = x * env(len(x), 0.005, 0.03)                         # no clicks at the cut points
    return 0.95 * x


def env(n, attack, release):
    e = np.ones(n, np.float32)
    a, r = int(attack * SR), int(release * SR)
    if a:
        e[:a] = np.linspace(0, 1, a)
    if r:
        e[-r:] *= np.linspace(1, 0, r)
    return e


def t_axis(dur):
    return np.arange(int(dur * SR)) / SR


def boom(dur=0.35):
    t = t_axis(dur)
    f = 45 + 90 * np.exp(-t * 25)                            # kick-like pitch drop
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)).astype(np.float32)


def tick():
    t = t_axis(0.05)
    return (0.6 * np.sin(2 * np.pi * 2200 * t) * np.exp(-t * 120)).astype(np.float32)


def saw(f, t):
    return 2 * ((f * t) % 1.0) - 1


def whistle(dur=0.5, seed=0):
    """Referee whistle: ~3 kHz tone, trilled by the pea inside (~32 Hz pitch and level wobble) plus some breath."""
    t = t_axis(dur)
    rnd = np.random.default_rng(seed)
    trill = np.sin(2 * np.pi * 32 * t + rnd.uniform(0, 6.28))
    f = 2950 + 140 * trill + 200 * np.exp(-t * 60)              # small pitch rise when the blow starts
    phase = 2 * np.pi * np.cumsum(f) / SR
    tone = np.sin(phase) + 0.12 * np.sin(2 * phase)
    breath = rnd.standard_normal(len(t)) * np.sin(phase * 0.98) * 0.12   # narrow band noise around the tone
    x = (tone + breath) * (0.75 + 0.25 * trill)
    return (0.45 * x * env(len(t), 0.015, 0.04)).astype(np.float32)


def bell(f, dur=1.6):
    t = t_axis(dur)
    x = sum(a * np.sin(2 * np.pi * f * m * t) * np.exp(-t * d) for m, a, d in ((1, 1.0, 2.2), (2.0, 0.45, 3.5),
                                                                                (3.01, 0.25, 5.0), (4.2, 0.12, 7.0)))
    return (0.55 * x * env(len(t), 0.004, 0.05)).astype(np.float32)


def gong():
    return mix([(bell(659.3), 0.0), (bell(523.3), 0.42)])


def mix(parts):
    """parts: [(signal, start seconds, (gain))]"""
    n = max(int(p[1] * SR) + len(p[0]) for p in parts)
    out = np.zeros(n, np.float32)
    for p in parts:
        s, start, gain = p[0], int(p[1] * SR), (p[2] if len(p) > 2 else 1.0)
        out[start:start + len(s)] += gain * s
    return out


def write(name, x):
    peak = np.max(np.abs(x))
    if peak > 0.97:
        x = x * 0.97 / peak
    pcm = (x * 32767).astype(np.int16)
    with wave.open(os.path.join(OUT, f"{name}.wav"), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(np.repeat(pcm, 2).tobytes())
    print(f"{name:8s} {len(x) / SR:5.2f} s")


def main():
    os.makedirs(OUT, exist_ok=True)
    rec = load_recording() if os.path.exists(RECORDING) else None
    tts = []

    def say(text, length=0.9):
        if rec is not None and text in RECORDED:
            return recorded_clip(rec, *RECORDED[text])
        if not tts:
            tts.append(PiperVoice.load(VOICE))
        return voice_clip(tts[0], text, length)
    numbers = {1: "Eins!", 2: "Zwei!", 3: "Drei!", 4: "Vier!", 5: "Fünf!", 6: "Sechs!", 7: "Sieben!", 8: "Acht!",
               9: "Neun!", 10: "Zehn!"}
    # start countdown: 3, 2, 1 on the second with a boom, then the whistle (exactly on the start) and "Go!"
    for n in (3, 2, 1):
        write(f"cd{n}", mix([(boom(), 0.0, 0.9), (say(numbers[n], 0.85), 0.0)]))
    write("go", mix([(whistle(0.55, 1), 0.0), (say("Go!", 0.8), 0.5)]))
    # last ten seconds: a tick on every second, the recorded voice for 3, 2, 1 (with a boom)
    for n in range(10, 0, -1):
        parts = [(tick(), 0.0)]
        if rec is None or numbers[n] in RECORDED:
            parts.append((say(numbers[n], 0.85), 0.0))
        if n <= 3:
            parts.append((boom(), 0.0, 0.8))
        write(f"n{n}", mix(parts))
    # final whistle like in football: short, short, long - then "Aus!"
    write("end", mix([(whistle(0.22, 2), 0.0), (whistle(0.22, 3), 0.35), (whistle(1.1, 4), 0.7),
                      (say("Aus!", 0.9), 2.0)]))
    write("min3", mix([(gong(), 0.0, 0.8), (say("Noch drei Minuten!", 0.95), 1.0)]))
    write("min1", mix([(gong(), 0.0, 0.8), (say("Noch eine Minute!", 0.95), 1.0)]))
    write("pause", mix([(gong(), 0.0, 0.5), (say("Das Spiel ist pausiert.", 0.95), 1.0)]))
    write("weiter", mix([(boom(), 0.0, 0.7), (say("Weiter geht's!", 0.9), 0.0)]))


if __name__ == "__main__":
    sys.exit(main())
