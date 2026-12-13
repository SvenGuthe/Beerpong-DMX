#!/usr/bin/env python3
"""Bass-Pump: live audio analysis for QLC+.

Reads the line-in (Behringer UCA222) via PipeWire, follows the kick drum / bass energy with an
automatic gain control (so quiet and loud tracks behave the same) and sends the result to the
"Bass-Pump" submaster slider of the QLC+ virtual console over the QLC+ web socket.

  - every kick makes the lights jump to full brightness, then they decay to a base brightness
  - the base brightness follows the overall loudness relative to the loud parts of the track, so
    quieter passages stay clearly visible (40 %) and loud parts sit higher (65 %)
  - automatic input gain: the capture volume of the line-in is slowly adjusted so that the loud
    parts arrive at about -18 dBFS, whatever the output level of the DJ mixer is
  - when the music stops for a few seconds, a running music mode is replaced by the calm
    "Musikpause" look (slow colour fades, dimmed, no beat) and restored as soon as the music returns
  - colour palettes: every music mode exists in 4 palettes; on every new song (short gap in the
    audio) and once per minute within a song the running mode switches to the next palette
  - Auto-Mix in three genres (buttons 54 DnB, 84 Pop, 85 Schlager, only one at a time): DnB uses the normal
    animations, Pop and Schlager the half-time variants, calmer pumping, longer dwell times and own weights
  - Auto-Mix: a different animation is chosen on every new song, at musical section
    changes (new elements, bass in/out; on the first kick after the change) and otherwise after 18-30 s (shorter when the music is
    energetic) exactly on the next kick; in a breakdown it switches to the calm "Atmen" animation and
    jumps to a new energetic animation when the drop comes
  - animations are picked by weight (WEIGHTS / DROP_WEIGHTS): well fitting ones more often, never the
    current or the previous one
  - buttons "Animation ›" (55) and "Farben ›" (56): next animation (same colours) / next colours
  - fog watchdog: the held "Nebel" button (57) is released after FOG_MAX_S at the latest
  - "Turnierlicht" (button 38): calm bright warm light for the tournament; brightness only pulses gently
    between TURNIER_MIN and 100 % on the kicks and stays at 100 % without music; switches Auto-Mix off
  - "Turnierlicht (ruhig)" (button 39): same light without pulse; also switches Auto-Mix off
  - beer pong events "SAME CUP!" (90) / "SIEG!" (91) and the walk-ins (92-95): while one runs, the "Looks-Master" submaster (37)
    is pulled down so the event is clearly visible; afterwards the running look fades back in
  - the light animations of the game timer (74-77, started by the game-timer service through the QLC+ API, so
    their buttons report 127 instead of 255) are handled the same way
"""
import collections
import math
import random
import subprocess
import sys
import time

import numpy as np
import websocket

SOURCE = "alsa_input.usb-Burr-Brown_from_TI_USB_Audio_CODEC-00.analog-stereo-input"
QLC_URL = "ws://127.0.0.1:9999/qlcplusWS"
WIDGET_ID = 35            # "Bass-Pump" submaster slider in Fest.qxw
# music modes x palettes (see mkshow.py): palette 0 = MODE_BUTTONS, palette p = 100 + 10*mode + p
MODE_NAMES = ["Pulse", "Jagd", "Links/Rechts", "Welle", "Funkeln", "Diagonal", "Atmen", "Gewitter"]
MODE_BUTTONS = [29, 30, 31, 32, 80, 81, 82, 83]
PALETTE_BUTTONS = [[MODE_BUTTONS[m]] + [100 + 10 * m + p for p in (1, 2, 3)] for m in range(len(MODE_BUTTONS))]
HALF_BUTTONS = [[200 + 10 * m + p for p in range(4)] for m in range(len(MODE_BUTTONS))]   # half-time variants
ROWS = [PALETTE_BUTTONS, HALF_BUTTONS]          # kind 0 = normal (DnB), 1 = half time (Pop, Schlager)
PALETTE_NAMES = ["Klassik", "Feuer", "Eis", "Neon"]
ATMEN = MODE_NAMES.index("Atmen")
AUTO_MIX_BUTTON = 54
NEXT_ANIM_BUTTON, NEXT_PAL_BUTTON, FOG_BUTTON = 55, 56, 57
FOG_MAX_S = 10.0
EVENT_BUTTONS = {90, 91, 92, 93, 94, 95, 74, 75, 76, 77}   # SAME CUP!, SIEG!, walk-ins 1-4, game timer lights
TURNIER_BUTTON = 38
TURNIER_STILL_BUTTON = 39 # tournament light without pulse (not in the music frame): only switches Auto-Mix off
TURNIER_MIN = 0.85        # tournament light: lowest brightness between the kicks
TURNIER_RELEASE_S = 0.4   # ... and how slowly it falls back after a kick
LOOKS_MASTER = 37
EVENT_FADE_BACK_S = 1.0
EVENT_MAX_S = 60.0        # safety: stop an event that runs longer (e.g. a walk-in without a beat) and bring the looks back
WALK_IN_BUTTONS = {92, 93, 94, 95}   # walk-ins run in beats: make sure the audio beat tracker is on
AUDIO_TRIGGERS = 70
# How well each animation fits (higher = chosen more often, 0 = never chosen automatically).
# "Atmen" is only used for breakdowns; DROP_WEIGHTS apply when the drop comes after a breakdown.
WEIGHTS = {"Pulse": 3, "Jagd": 4, "Links/Rechts": 3, "Welle": 2, "Funkeln": 2, "Diagonal": 3, "Atmen": 0, "Gewitter": 1}
DROP_WEIGHTS = {"Pulse": 4, "Jagd": 3, "Links/Rechts": 2, "Welle": 1, "Funkeln": 1, "Diagonal": 2, "Atmen": 0,
                "Gewitter": 3}
RECENT = collections.deque(maxlen=2)   # last animations picked (not repeated right away)
SWITCHES = [0]                         # number of animation changes so far (new dwell time after each)
WATCHED = {str(b) for b in (NEXT_ANIM_BUTTON, NEXT_PAL_BUTTON, FOG_BUTTON, TURNIER_BUTTON, TURNIER_STILL_BUTTON,
                             *EVENT_BUTTONS)}
MUSIC_BUTTONS = tuple(b for rows in ROWS for row in rows for b in row) + (33, 34)
PAUSE_BUTTON = 36         # "Musikpause (automatisch)"
# other looks in the Looks frame: while one of them runs, Auto-Mix does not start an animation by itself
OTHER_LOOKS = tuple(range(10, 29)) + (33, 34, 36, 38, 39)

RATE = 44100
HOP = 512                 # ~11.6 ms per analysis step
WIN = 2048                # FFT window (~46 ms) for a usable bass resolution
BASS_HZ = (40, 140)
SEND_EVERY = 3            # send ~29 updates per second
CHECK_EVERY = 86          # while silent, check the music buttons about once per second

BASE_QUIET = 0.40         # DnB: base brightness (between kicks) in quiet passages (0..1), see GENRES
BASE_LOUD = 0.65          # base brightness in the loud parts of a track
DYN_DB = 15.0             # passages this much below the loud parts get BASE_QUIET
LOUD_S = 0.4              # averaging time of the short-term loudness
REF_FALL_DB_S = 0.3       # how fast the "loud part" reference follows a quieter section
RELEASE_S = 0.16          # decay after a kick
MEAN_S = 1.5              # averaging time of the bass level (level between kicks)
PEAK_FALL_DB_S = 3.0      # how fast the remembered kick peak falls
MIN_SPAN_DB = 6.0
SILENCE_DBFS = -55.0      # below this the input counts as silent
MUSIC_DBFS = -50.0        # above this (hysteresis) the music is back
SILENCE_AFTER_S = 3.0
MUSIC_AFTER_S = 0.25
PAUSE_LEVEL = 0.20        # brightness of the music frame during a pause
GAP_DBFS = -45.0          # a short drop below this (between two songs) counts as a song change
GAP_BELOW_DB = 27.0       # ... or this far below the loudest moment of the last minute, if lower
GAP_MIN_S = 0.2
NEW_SONG_MIN_S = 5.0      # ignore further gaps right after a song change (intros with short pauses)
PALETTE_EVERY_S = 60.0    # also change the palette once per minute within a song
BREAK_DB = 8.0            # Auto-Mix: this far below the loudest moment of the last minute ...
BREAK_S = 6.0             # ... for this long = breakdown -> "Atmen"
DROP_DB = 5.5             # back to within this of the loudest moment = drop -> new animation
DROP_S = 0.4
MIN_DWELL_S = 8.0         # keep an animation at least this long before the breakdown switch
LOUD2_S = 1.5             # averaging time of the loudness used for the breakdown detection
AUTO_MIN_S = 10.0         # Auto-Mix DnB: keep an animation at least this long (about 8 bars at 174 BPM)
AUTO_DWELL_S = (18.0, 30.0)   # ... and change after this long at the latest (energetic .. calm), on the next kick
NOVELTY_DB = 6.0          # section change: band levels of the last second differ this much from the last seconds
NOVELTY_REARM_DB = 4.0    # ... and only again after it was back below this
SECTION_ARM_S = 4.0       # after a section change, switch on the next kick within this time (beat returns)
NOV_FAST_S, NOV_SLOW_S = 1.0, 6.0
AUTO_GAIN = True
TARGET_DBFS = -18.0       # loudest moments (400 ms) after the automatic input gain
GAIN_MIN_DB, GAIN_MAX_DB = -15.0, 10.0
GAIN_EVERY_S = 2.0
GAIN_STEP_DB = 1.0
GAIN_HOLD_S = 10.0        # no gain changes right after the music (re)starts
GAIN_WINDOW_S = 60        # the gain follows the loudest moment of the last minute, so a long
                          # breakdown does not turn the gain up right before the drop
# Auto-Mix genres: which animations (kind), how they are weighted, how long they stay, how strong the
# lights pump (base brightness between the kicks: quiet .. loud passages) and which colour palettes are used
GENRES = {
    "DnB": dict(button=AUTO_MIX_BUTTON, kind=0, weights=WEIGHTS, drop=DROP_WEIGHTS, dwell=AUTO_DWELL_S,
                min=AUTO_MIN_S, base=(BASE_QUIET, BASE_LOUD), palettes=(0, 1, 2, 3)),
    "Pop": dict(button=84, kind=1, dwell=(25.0, 40.0), min=14.0, base=(0.55, 0.75), palettes=(0, 1, 2, 3),
                weights={"Pulse": 4, "Jagd": 2, "Links/Rechts": 4, "Welle": 3, "Funkeln": 2, "Diagonal": 3,
                         "Atmen": 0, "Gewitter": 0},
                drop={"Pulse": 4, "Jagd": 3, "Links/Rechts": 3, "Welle": 2, "Funkeln": 2, "Diagonal": 3,
                      "Atmen": 0, "Gewitter": 0}),
    "Schlager": dict(button=85, kind=1, dwell=(30.0, 50.0), min=16.0, base=(0.65, 0.82), palettes=(0, 1, 3),
                     weights={"Pulse": 4, "Jagd": 1, "Links/Rechts": 4, "Welle": 3, "Funkeln": 1, "Diagonal": 3,
                              "Atmen": 0, "Gewitter": 0},
                     drop={"Pulse": 5, "Jagd": 1, "Links/Rechts": 3, "Welle": 2, "Funkeln": 1, "Diagonal": 3,
                           "Atmen": 0, "Gewitter": 0}),
}
GENRE = {"name": "DnB", **GENRES["DnB"]}      # last selected genre (also styles the pumping without Auto-Mix)


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def mode_of(bid):
    for kind, rows in enumerate(ROWS):
        for m, row in enumerate(rows):
            if bid in row:
                return m, row.index(bid), kind
    return None


def active_music(qlc):
    """(mode, palette, kind) of the running beat animation, or None."""
    for kind, rows in enumerate(ROWS):
        for m, row in enumerate(rows):
            for p, bid in enumerate(row):
                if qlc.widget_status(bid) == 255:
                    return m, p, kind
    return None


def next_pal_index(p):
    """Next palette allowed in the current genre."""
    allowed = GENRE["palettes"]
    return allowed[(allowed.index(p) + 1) % len(allowed)] if p in allowed else allowed[0]


def label(m, p, kind):
    return f"{MODE_NAMES[m]}{' ½' if kind else ''} {PALETTE_NAMES[p]}"


def next_palette(qlc, reason, cur=None):
    """Switch the running music mode to its next colour palette."""
    cur = cur or active_music(qlc)
    if cur is None:
        return None
    m, p, kind = cur
    nxt = ROWS[kind][m][next_pal_index(p)]
    qlc.send(f"{nxt}|255")
    log(f"{reason}: {label(m, p, kind)} -> {PALETTE_NAMES[next_pal_index(p)]} (button {nxt})")
    return nxt


def pick_mode(weights, avoid=()):
    """Weighted random animation, not in `avoid` and preferably none of the last ones."""
    ok = [m for m in range(len(MODE_BUTTONS)) if weights[MODE_NAMES[m]] > 0 and m not in avoid]
    fresh = [m for m in ok if m not in RECENT] or ok
    return random.choices(fresh, [weights[MODE_NAMES[m]] for m in fresh])[0]


def switch_mode(qlc, reason, cur, mode=None, avoid=(), weights=None, keep_palette=False, kind=None):
    """Start another animation (weighted by the genre, "Atmen" only if asked); next palette unless keep_palette.
    kind: 0 normal / 1 half time; default: the kind of the running animation, or of the current genre."""
    m0, p0, k0 = cur if cur else (None, -1, None)
    kind = kind if kind is not None else (k0 if k0 is not None else GENRE["kind"])
    if mode is None:
        mode = pick_mode(weights or GENRE["weights"], avoid=(m0, *avoid))
    if p0 < 0:
        p = GENRE["palettes"][0]
    elif keep_palette or mode == ATMEN:
        p = p0 if p0 in GENRE["palettes"] else next_pal_index(p0)
    else:
        p = next_pal_index(p0)
    bid = ROWS[kind][mode][p]
    qlc.send(f"{bid}|255")
    RECENT.append(mode)
    SWITCHES[0] += 1
    log(f"{reason}: -> {label(mode, p, kind)} (button {bid})")
    return mode, p, kind


def get_gain_db():
    """Current capture volume of the line-in in dB (PipeWire uses a cubic volume curve)."""
    try:
        out = subprocess.run(["pactl", "get-source-volume", SOURCE], capture_output=True,
                             text=True, timeout=2).stdout
        pct = float(out.split("/")[1].strip().rstrip("%"))
        return 60 * math.log10(max(pct, 1.0) / 100)
    except Exception:
        return None


def set_gain_db(db):
    pct = 100 * 10 ** (db / 60)
    subprocess.run(["pactl", "set-source-volume", SOURCE, f"{pct:.1f}%"], timeout=2)


class Novelty:
    """Section changes: levels of bass, mids and highs over ~1 s compared with the last ~6 s (dB)."""
    BANDS = ((40, 150), (150, 2000), (2000, 8000))

    def __init__(self, freqs, hop_s):
        self.masks = [(freqs >= a) & (freqs < b) for a, b in self.BANDS]
        self.fa = 1 - math.exp(-hop_s / NOV_FAST_S)
        self.sa = 1 - math.exp(-hop_s / NOV_SLOW_S)
        self.fast = self.slow = None
        self.value = 0.0

    def shift(self, db):
        if self.fast is not None:
            self.fast += db
            self.slow += db

    def step(self, spec):
        db = np.array([10 * math.log10(max(float(spec[m].sum()), 1e-12)) for m in self.masks])
        if self.fast is None:
            self.fast, self.slow = db.copy(), db.copy()
        self.fast += self.fa * (db - self.fast)
        self.slow += self.sa * (db - self.slow)
        self.value = float(np.mean(np.abs(self.fast - self.slow)))
        return self.value


class Pump:
    """Turns audio blocks into a brightness 0..1: base (overall loudness) + kick envelope."""

    def __init__(self, hop_s):
        self.release = math.exp(-hop_s / RELEASE_S)
        self.mean_alpha = 1 - math.exp(-hop_s / MEAN_S)
        self.loud_alpha = 1 - math.exp(-hop_s / LOUD_S)
        self.peak_fall = PEAK_FALL_DB_S * hop_s
        self.ref_fall = REF_FALL_DB_S * hop_s
        self.reset()

    def reset(self):
        self.kick = False
        self.env = 0.0
        self.peak = None      # bass peak follower (dB): jumps up instantly, falls
        self.mean = None      # average bass level (dB) = level between kicks
        self.power = None     # short-term power (linear)
        self.ref = None       # loudness of the loud parts (dB): rises fast, falls slowly
        self.loud_db = None   # short-term loudness (dB)

    def shift(self, db):
        """The input gain changed by db: move the followers with it."""
        if self.peak is not None:
            self.peak += db
            self.mean += db
            self.ref += db
            self.power *= 10 ** (db / 10)
            self.loud_db += db

    def step(self, power, bass_db):
        if self.peak is None:
            self.peak = self.mean = bass_db
            self.power = power
            self.ref = 10 * math.log10(max(power, 1e-12))
        self.power += self.loud_alpha * (power - self.power)
        loud_db = self.loud_db = 10 * math.log10(max(self.power, 1e-12))
        if loud_db > self.ref:
            self.ref += 0.1 * (loud_db - self.ref)
        else:
            self.ref -= self.ref_fall
        energy = min(max((loud_db - self.ref + DYN_DB) / DYN_DB, 0.0), 1.0)
        quiet, loud = GENRE["base"]
        base = quiet + (loud - quiet) * energy

        self.peak = bass_db if bass_db > self.peak else self.peak - self.peak_fall
        self.mean += self.mean_alpha * (bass_db - self.mean)
        # automatic gain: position of the current bass level between "average" and "recent peak"
        level = (bass_db - self.mean) / max(self.peak - self.mean, MIN_SPAN_DB)
        level = min(max(level, 0.0), 1.0) ** 1.5
        self.kick = level >= 0.4 and self.env < 0.3          # a fresh hit after the last one has faded
        self.env = level if level > self.env else self.env * self.release
        return base + (1 - base) * self.env


class Qlc:
    def __init__(self):
        self.ws = None
        self.events = collections.deque()   # (button id, 255/0) of the watched buttons

    def _on_msg(self, msg):
        # QLC+ broadcasts "<id>|BUTTON|<state>" whenever a VC button changes (also when pressed in Companion)
        parts = msg.split("|") if isinstance(msg, str) else []
        if len(parts) >= 3 and parts[1] == "BUTTON" and parts[0] in WATCHED:
            self.events.append((int(parts[0]), int(parts[2])))

    def _connect(self):
        if self.ws is None:
            self.ws = websocket.create_connection(QLC_URL, timeout=2)
            # keep the audio beat tracker of QLC+ running all the time, so beat based animations and the
            # walk-ins are already in time when they start
            self.ws.send(f"{AUDIO_TRIGGERS}|1")
            log("connected to QLC+ (audio beat tracker on)")

    def _drain(self):
        # QLC+ broadcasts status messages to every client; read them so they don't pile up
        self.ws.settimeout(0.0005)
        try:
            while True:
                self._on_msg(self.ws.recv())
        except Exception:
            pass
        finally:
            self.ws.settimeout(2)

    def send(self, msg):
        try:
            self._connect()
            self.ws.send(msg)
            self._drain()
            return True
        except Exception as exc:  # QLC+ restarting: retry on the next update
            if self.ws is not None:
                log("QLC+ connection lost:", exc)
            self.ws = None
            return False

    def poll(self):
        try:
            self._connect()
            self._drain()
        except Exception:
            self.ws = None

    def widget_status(self, wid):
        """Returns the value of a VC widget (buttons: 255 active, 127 monitoring, 0 off) or None."""
        try:
            self._connect()
            self._drain()
            self.ws.send(f"QLC+API|getWidgetStatus|{wid}")
            deadline = time.time() + 1.0
            while time.time() < deadline:
                msg = self.ws.recv()
                self._on_msg(msg)
                parts = msg.split("|")
                if parts[:3] == ["QLC+API", "getWidgetStatus", str(wid)]:
                    return int(parts[3])
        except Exception as exc:
            if self.ws is not None:          # only when a working connection broke (not while QLC+ starts)
                log("status query failed:", exc)
            self.ws = None
        return None


def main():
    parec = subprocess.Popen(
        ["parec", f"--device={SOURCE}", "--format=s16le", "--channels=1", f"--rate={RATE}",
         "--latency-msec=20", "--raw"],
        stdout=subprocess.PIPE)
    qlc = Qlc()

    window = np.hanning(WIN)
    freqs = np.fft.rfftfreq(WIN, 1 / RATE)
    bass_bins = (freqs >= BASS_HZ[0]) & (freqs <= BASS_HZ[1])
    novelty = Novelty(freqs, HOP / RATE)
    buf = np.zeros(WIN)

    hop_s = HOP / RATE
    pump = Pump(hop_s)
    gain_t = 0.0          # time since the last gain decision
    sec_max = collections.deque(maxlen=GAIN_WINDOW_S)   # loudest 400 ms per second (dBFS)
    sec_t, sec_peak = 0.0, -120.0
    music_s = 0.0         # time since the music (re)started
    n = 0
    last_sent = None
    silent = False        # debounced music state
    quiet_s = loud_s = 0.0
    paused_mode = None    # music button that was replaced by the pause look
    gap_s = 0.0
    since_palette = 0.0
    automix = False
    genres_on = set()
    idle_checks = 0       # Auto-Mix on, but nothing running (e.g. the animation was switched off by hand)
    since_switch = 0.0    # time since the last animation change (Auto-Mix)
    loud2 = None          # loudness (power) averaged over LOUD2_S for the breakdown detection
    loud2_alpha = 1 - math.exp(-(HOP / RATE) / LOUD2_S)
    low_s = high_s = 0.0
    breakdown = None      # animation that was replaced by "Atmen" during a breakdown
    dwell_target, seen_switches = AUTO_DWELL_S[1], -1
    nov_armed, section_until = True, 0.0      # section change detected: switch on the next kick until then
    fog_since = None      # when the "Nebel" button was pressed
    events = set()        # running tournament events
    event_since = None
    fade_from = None      # time the Looks-Master fade-in started
    qlc.send(f"{LOOKS_MASTER}|255")       # in case the service stopped during an event
    turnier = qlc.widget_status(TURNIER_BUTTON) == 255
    turnier_env = 0.0
    turnier_release = math.exp(-(HOP / RATE) / TURNIER_RELEASE_S)
    log("Bass-Pump running, source", SOURCE)

    while True:
        raw = parec.stdout.read(HOP * 2)
        if not raw or len(raw) < HOP * 2:
            log("audio stream ended"); sys.exit(1)
        x = np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32768.0
        buf = np.roll(buf, -HOP)
        buf[-HOP:] = x

        power = float(np.mean(x * x))
        rms_db = 20 * math.log10(max(math.sqrt(float(np.mean(buf * buf))), 1e-9))
        spec = np.abs(np.fft.rfft(buf * window)) ** 2
        bass_db = 10 * math.log10(max(float(spec[bass_bins].sum()), 1e-12))
        nov = novelty.step(spec)
        if nov_armed and nov >= NOVELTY_DB:
            nov_armed, section_until = False, time.time() + SECTION_ARM_S
        elif nov < NOVELTY_REARM_DB:
            nov_armed = True

        quiet_s = quiet_s + hop_s if rms_db < SILENCE_DBFS else 0.0
        loud_s = loud_s + hop_s if rms_db > MUSIC_DBFS else 0.0
        if not silent and quiet_s >= SILENCE_AFTER_S:
            silent = True
            last_sent = 255 if turnier else int(255 * PAUSE_LEVEL)
            qlc.send(f"{WIDGET_ID}|{last_sent}")
            log("music stopped")
        if silent and n % CHECK_EVERY == 0:
            # replace a running music mode by the pause look (also if one is started during silence)
            active = [b for b in MUSIC_BUTTONS if qlc.widget_status(b) == 255]
            if active:
                paused_mode = active[0]
                qlc.send(f"{PAUSE_BUTTON}|255")
                log("no music -> Musikpause (replaces button", paused_mode, ")")
        if silent and loud_s >= MUSIC_AFTER_S:
            silent = False
            gap_s = 0.0           # the pause itself is handled here, not as a song change
            pump.reset()
            music_s = 0.0         # keep sec_max: the mixer level does not change during a pause
            # restore the music mode only if the pause look is still the active one
            if paused_mode is not None and qlc.widget_status(PAUSE_BUTTON) == 255:
                qlc.send(f"{paused_mode}|255")
                log("music back -> button", paused_mode)
                if automix and mode_of(paused_mode):
                    switch_mode(qlc, "music back", mode_of(paused_mode))
                    since_switch = 0.0
                else:
                    next_palette(qlc, "music back", mode_of(paused_mode))
                since_palette = 0.0
                breakdown, loud2 = None, None
            else:
                log("music back")
            paused_mode = None

        # palette changes: short gap between two songs, or once per minute
        if not silent:
            since_palette += hop_s
            gap_db = min(GAP_DBFS, max(sec_max) - GAP_BELOW_DB) if sec_max else GAP_DBFS
            if rms_db < gap_db:
                gap_s += hop_s
            else:
                if (gap_s >= GAP_MIN_S and since_palette >= NEW_SONG_MIN_S) or since_palette >= PALETTE_EVERY_S:
                    reason = "new song" if gap_s >= GAP_MIN_S else "timer"
                    cur = active_music(qlc)
                    if automix and cur and reason == "new song":
                        switch_mode(qlc, reason, cur)
                        since_switch, breakdown = 0.0, None
                        pump.reset()
                    elif not automix and next_palette(qlc, reason, cur):
                        pump.reset()
                    since_palette = 0.0
                gap_s = 0.0

            # Auto-Mix on/off (checked about once per second); when switched on, start an animation
            if n % CHECK_EVERY == 0:
                on = {g for g, cfg in GENRES.items() if qlc.widget_status(cfg["button"]) == 255}
                if len(on) > 1:                          # only one genre at a time: the newly pressed one wins
                    keep = next(iter(on - genres_on), None) or next(iter(on))
                    for g in on - {keep}:
                        qlc.send(f"{GENRES[g]['button']}|255")
                    on = {keep}
                was, was_genre = automix, GENRE["name"]
                automix = bool(on)
                if on:
                    g = next(iter(on))
                    GENRE.clear(); GENRE.update(name=g, **GENRES[g])
                genres_on = on
                if automix != was or (automix and GENRE["name"] != was_genre):
                    log("Auto-Mix", GENRE["name"] if automix else "off")
                    breakdown = None
                    cur = active_music(qlc) if automix else None
                    if automix and (cur is None or cur[2] != GENRE["kind"]):
                        switch_mode(qlc, f"Auto-Mix {GENRE['name']}", cur, kind=GENRE["kind"], keep_palette=True)
                        since_switch = since_palette = 0.0

            # Auto-Mix watchdog: if nothing runs at all (no animation, no other look, no event), start one
            if automix and n % (CHECK_EVERY * 2) == 0 and not events:
                if active_music(qlc) is None and not any(qlc.widget_status(b) == 255 for b in OTHER_LOOKS):
                    idle_checks += 1
                    if idle_checks >= 2:
                        switch_mode(qlc, f"Auto-Mix {GENRE['name']}: nothing running", None, kind=GENRE["kind"])
                        since_switch = since_palette = 0.0
                        breakdown, idle_checks = None, 0
                else:
                    idle_checks = 0

            # Auto-Mix: breakdown -> "Atmen", drop -> new energetic animation
            since_switch += hop_s
            loud2 = power if loud2 is None else loud2 + loud2_alpha * (power - loud2)
            if automix and sec_max:
                below = max(sec_max) - 10 * math.log10(max(loud2, 1e-12))
                low_s = low_s + hop_s if below > BREAK_DB else 0.0
                high_s = high_s + hop_s if below < DROP_DB else 0.0
                if breakdown is None and low_s >= BREAK_S and since_switch >= MIN_DWELL_S:
                    cur = active_music(qlc)
                    if cur and cur[0] != ATMEN:
                        breakdown = cur
                        switch_mode(qlc, "breakdown", cur, mode=ATMEN)
                        since_switch = 0.0
                    low_s = 0.0
                elif breakdown is not None and high_s >= DROP_S:
                    cur = active_music(qlc)
                    if cur and cur[0] == ATMEN:
                        switch_mode(qlc, "drop", cur, avoid=(breakdown[0],), weights=GENRE["drop"])
                        since_switch = since_palette = 0.0
                        pump.reset()
                    breakdown = None

                # new dwell time after every change: shorter when the music is energetic (close to the
                # loudest moment of the last minute), longer in calmer parts, a little random
                if SWITCHES[0] != seen_switches:
                    seen_switches = SWITCHES[0]
                    calm = min(max((below - 3.0) / 5.0, 0.0), 1.0)
                    lo, hi = GENRE["dwell"]
                    dwell_target = (lo + (hi - lo) * calm) * random.uniform(0.85, 1.15)
                    log(f"   next change at a section change or after {dwell_target:.0f} s ({below:.1f} dB below the loudest)")
                reason = None
                if breakdown is None and since_switch >= GENRE["min"]:
                    if time.time() < section_until and pump.kick:
                        reason = "section change, on the kick"
                        section_until = 0.0
                    elif since_switch >= dwell_target and (pump.kick or since_switch >= dwell_target + 2.0):
                        reason = f"after {since_switch:.0f} s on the kick"
                if reason:
                    cur = active_music(qlc)
                    if cur and cur[0] != ATMEN:
                        switch_mode(qlc, reason, cur, keep_palette=random.random() < 0.5)
                        since_switch = since_palette = 0.0

        if silent or rms_db < SILENCE_DBFS:
            value = int(255 * PAUSE_LEVEL) if silent else (last_sent or 255)
            if turnier:
                value = 255                                  # tournament light: always fully on
        else:
            value = int(round(255 * pump.step(power, bass_db)))
            if turnier:
                turnier_env = max(pump.env, turnier_env * turnier_release)
                value = int(round(255 * (TURNIER_MIN + (1 - TURNIER_MIN) * turnier_env)))

        # automatic input gain: bring the loud parts to TARGET_DBFS (slowly, only while music runs)
        if AUTO_GAIN and not silent and pump.ref is not None:
            music_s += hop_s
            gain_t += hop_s
            sec_t += hop_s
            sec_peak = max(sec_peak, pump.loud_db)
            if sec_t >= 1.0:
                sec_max.append(sec_peak)
                sec_t, sec_peak = 0.0, -120.0
            if gain_t >= GAIN_EVERY_S:
                gain_t = 0.0
                loudest = max(sec_max) if sec_max else TARGET_DBFS
                err = TARGET_DBFS - loudest
                cur = get_gain_db() if music_s >= GAIN_HOLD_S and rms_db > GAP_DBFS else None
                if cur is not None and abs(err) > 1.5:
                    new = min(max(cur + max(min(err, GAIN_STEP_DB), -2 * GAIN_STEP_DB),
                                  GAIN_MIN_DB), GAIN_MAX_DB)
                    if abs(new - cur) >= 0.25:
                        set_gain_db(new)
                        pump.shift(new - cur)
                        novelty.shift(new - cur)
                        for i in range(len(sec_max)):
                            sec_max[i] += new - cur
                        log(f"input gain {cur:+.1f} dB -> {new:+.1f} dB (loudest {loudest:.1f} dBFS)")
                    elif new >= GAIN_MAX_DB and err > 6 and n % (86 * 60) < 200:
                        log("input very low even at max gain: turn up the mixer output")

        # buttons "Animation ›" / "Farben ›" and the fog watchdog
        if n % 4 == 0:
            qlc.poll()
        while qlc.events:
            bid, state = qlc.events.popleft()
            if bid == FOG_BUTTON:
                fog_since = time.time() if state == 255 else None
            elif bid in (TURNIER_BUTTON, TURNIER_STILL_BUTTON):
                if bid == TURNIER_BUTTON:
                    turnier = state == 255
                log("Turnierlicht", "(Puls)" if bid == TURNIER_BUTTON else "(ruhig)", "on" if state == 255 else "off")
                if state == 255:
                    for g, cfg in GENRES.items():
                        if qlc.widget_status(cfg["button"]) == 255:
                            qlc.send(f"{cfg['button']}|255")   # toggle Auto-Mix off for the tournament
                            log(f"Turnierlicht: Auto-Mix {g} off")
            elif bid in EVENT_BUTTONS:
                if state != 0:                                  # 255 pressed, 127 started by the game timer
                    if not events:
                        event_since = time.time()
                    events.add(bid)
                    if bid in WALK_IN_BUTTONS:
                        qlc.send(f"{AUDIO_TRIGGERS}|1")          # audio capture on (beat tracker)
                    fade_from = None
                    qlc.send(f"{LOOKS_MASTER}|0")
                    log("event", bid, "-> looks down")
                else:
                    events.discard(bid)
                    if not events:
                        fade_from = time.time()
                        log("event", bid, "over -> looks back")
            elif state == 255 and silent:
                log("button", bid, "ignored: no music")
            elif state == 255 and bid == NEXT_ANIM_BUTTON:
                cur = active_music(qlc)
                switch_mode(qlc, "button Animation", cur, keep_palette=True)
                since_switch = since_palette = 0.0
                breakdown = None
            elif state == 255 and bid == NEXT_PAL_BUTTON:
                if next_palette(qlc, "button Farben"):
                    since_palette = 0.0
        if events and time.time() - event_since > EVENT_MAX_S:
            log("event still running after", EVENT_MAX_S, "s -> stopped, looks back")
            for bid in list(events):
                if qlc.widget_status(bid) == 255:
                    qlc.send(f"{bid}|255")                       # toggle the event off (also ends its fog)
            events.clear()
            fade_from = time.time()
        if fade_from is not None and n % SEND_EVERY == 0:
            k = min(1.0, (time.time() - fade_from) / EVENT_FADE_BACK_S)
            qlc.send(f"{LOOKS_MASTER}|{int(255 * k)}")
            if k >= 1.0:
                fade_from = None
        if fog_since is not None and time.time() - fog_since > FOG_MAX_S:
            qlc.send(f"{FOG_BUTTON}|0")
            log(f"fog held longer than {FOG_MAX_S:.0f} s -> released")
            fog_since = None

        n += 1
        if n % SEND_EVERY == 0 and value != last_sent:
            qlc.send(f"{WIDGET_ID}|{value}")
            last_sent = value


if __name__ == "__main__":
    main()
