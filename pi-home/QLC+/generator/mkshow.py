#!/usr/bin/env python3
"""Generate the QLC+ 5 workspace Fest.qxw for the 12 x 5 m tent.

Layout: 3 roof struts (at 3/6/9 m) with one LED bar on each roof slope, plus one
MiniSpider at each tent end, both pointing into the tent, and a fog machine in the middle of the tent.
Usage: mkshow.py [widgets.json] > Fest.qxw
"""
import json
import math
import random
import sys
from xml.sax.saxutils import escape

INF = 4294967294      # Function::infiniteSpeed()
NOFUNC = 4294967295   # Function::invalidId()

out = []
def w(line=""):
    out.append(line)

def argb(r, g, b):
    return (0xFF << 24) | (r << 16) | (g << 8) | b

# ---------------------------------------------------------------- fixtures
# Fixture IDs/DMX addresses: strut k (0..2) has left bar 2k and right bar 2k+1.
STRUTS = [(0, 1), (2, 3), (4, 5)]
BARS = [fx for pair in STRUTS for fx in pair]
SPIDERS = [6, 7]           # 6 = front end, 7 = back end
SP_TILT1, SP_TILT2, SP_SPEED, SP_DIM, SP_STROBE = 0, 2, 4, 5, 6
SP_RGBW = [(7, 8, 9, 10), (11, 12, 13, 14)]
SP_AUTO, SP_SENS = 15, 16
FOG = 8                    # Stairville AF-150 (1 channel: pump), DMX 269
# Stairville SonicPulse LED Bar 10, 39-channel mode: master dimmer, strobe, function, colour presets, colour effects,
# sound modes, speed, then 8 segments RGBW (segment 1 = tent wall). The master dimmer is held at full by the QLC+
# channel modifier "Always Full", so scenes and RGB matrices only need to set the segment colours.
BAR_CH = 39
BAR_DIMMER = 0
BAR_SEG0 = 7

fixtures = []
addr = 0
for k, (left, right) in enumerate(STRUTS):
    for side in ("links", "rechts"):
        fixtures.append(("Stairville", "SonicPulse LED Bar 10", "39 Channel", f"Strebe {k + 1} {side}", addr, BAR_CH)); addr += BAR_CH
for name in ("Spider vorne", "Spider hinten"):
    fixtures.append(("Fun-Generation", "MiniSpider FX", "17 Channel", name, addr, 17)); addr += 17
fixtures.append(("Stairville", "AF-150", "1ch", "Nebelmaschine (Mitte)", addr, 1)); addr += 1

# ---------------------------------------------------------------- functions
functions = []

def _path(path):
    return f' Path="{escape(path)}"' if path else ""

def scene(fid, name, values, path=None):
    """values: {fixture_id: [(ch, val), ...]}"""
    s = [f' <Function ID="{fid}" Type="Scene" Name="{escape(name)}"{_path(path)}>',
         '  <Speed FadeIn="0" FadeOut="0" Duration="0"/>']
    for fx, vals in values.items():
        s.append(f'  <FixtureVal ID="{fx}">' + ",".join(f"{c},{v}" for c, v in vals) + "</FixtureVal>")
    s.append(" </Function>")
    functions.append("\n".join(s))

def chaser(fid, name, steps, fade_in, duration, path=None, run_order="Loop", beats=False):
    """beats=True: fade_in/duration are in 1/1000 beat and follow the audio beat tracker."""
    s = [f' <Function ID="{fid}" Type="Chaser" Name="{escape(name)}"{_path(path)}>',
         *(['  <Tempo>Beats</Tempo>'] if beats else []),
         f'  <Speed FadeIn="{fade_in}" FadeOut="0" Duration="{duration}"/>',
         '  <Direction>Forward</Direction>',
         f'  <RunOrder>{run_order}</RunOrder>',
         '  <SpeedModes FadeIn="Common" FadeOut="Common" Duration="Common"/>']
    for i, st in enumerate(steps):
        s.append(f'  <Step Number="{i}" FadeIn="{fade_in}" Hold="0" FadeOut="0">{st}</Step>')
    s.append(" </Function>")
    functions.append("\n".join(s))

def matrix(fid, name, script, group, duration, colors=(), props=(), path=None, beats=False):
    s = [f' <Function ID="{fid}" Type="RGBMatrix" Name="{escape(name)}"{_path(path)}>',
         *(['  <Tempo>Beats</Tempo>'] if beats else []),
         f'  <Speed FadeIn="0" FadeOut="0" Duration="{duration}"/>',
         '  <Direction>Forward</Direction>',
         '  <RunOrder>Loop</RunOrder>',
         f'  <Algorithm Type="Script">{escape(script)}</Algorithm>']
    for i, c in enumerate(colors):
        s.append(f'  <Color Index="{i}">{argb(*c)}</Color>')
    s.append('  <ControlMode>RGB</ControlMode>')
    s.append(f'  <FixtureGroup>{group}</FixtureGroup>')
    for k, v in props:
        s.append(f'  <Property Name="{k}" Value="{v}"/>')
    s.append(" </Function>")
    functions.append("\n".join(s))

def bar_segs(seg_rgb):
    """Channel values of one bar: seg_rgb(segment) -> RGB; white LEDs = the common part of R, G and B."""
    vals = []
    for seg in range(8):
        r, g, b = seg_rgb(seg)
        vals += [(BAR_SEG0 + 4 * seg, r), (BAR_SEG0 + 4 * seg + 1, g), (BAR_SEG0 + 4 * seg + 2, b),
                 (BAR_SEG0 + 4 * seg + 3, min(r, g, b))]
    return vals

def bar_rgb(rgb):
    return bar_segs(lambda seg: rgb)

def spider_rgbw(rgbw):
    v = [(SP_DIM, 255), (SP_STROBE, 0)]
    for head in SP_RGBW:
        v += [(head[k], rgbw[k]) for k in range(4)]
    return v + [(SP_AUTO, 0)]

def colour_values(bar, sp):
    vals = {fx: bar_rgb(bar) for fx in BARS}
    for fx in SPIDERS:
        vals[fx] = spider_rgbw(sp)
    return vals

def struts_values(strut_colours, spider=None):
    """strut_colours: list of 3 RGB tuples (None = off). Spiders get `spider` RGBW or stay dark."""
    vals = {}
    for (left, right), rgb in zip(STRUTS, strut_colours):
        for fx in (left, right):
            vals[fx] = bar_rgb(rgb or (0, 0, 0))
    for fx in SPIDERS:
        vals[fx] = spider_rgbw(spider or (0, 0, 0, 0))
    return vals

# Colour scenes: name, bar RGB, spider RGBW
COLOURS = [
    ("Rot",      (255, 0, 0),     (255, 0, 0, 0)),
    ("Orange",   (255, 90, 0),    (255, 60, 0, 0)),
    ("Gelb",     (255, 200, 0),   (255, 160, 0, 0)),
    ("Grün",     (0, 255, 0),     (0, 255, 0, 0)),
    ("Türkis",   (0, 255, 200),   (0, 255, 180, 0)),
    ("Blau",     (0, 0, 255),     (0, 0, 255, 0)),
    ("Lila",     (150, 0, 255),   (150, 0, 255, 0)),
    ("Pink",     (255, 0, 130),   (255, 0, 110, 0)),
    ("Weiß",     (255, 255, 255), (0, 0, 0, 255)),
    ("Warmweiß", (255, 130, 40),  (180, 60, 0, 255)),
]
C = {name: bar for name, bar, _ in COLOURS}
for fid, (name, bar, sp) in enumerate(COLOURS):
    scene(fid, f"Farbe {name}", colour_values(bar, sp), "Farben")

F_FARBWECHSEL, F_MUSIK, F_REGENBOGEN, F_PLASMA, F_WELLE_LAENGS, F_STROBE = 10, 11, 12, 13, 14, 15
F_SP_KREUZ, F_SP_AUTO = 20, 21

# Chasers need their own copies of the colour scenes: a VC button announces every start of
# its function to the solo frame, which would otherwise stop the chaser right away.
CHASE_STEPS = [0, 1, 3, 4, 5, 6, 7]  # Rot, Orange, Grün, Türkis, Blau, Lila, Pink
CHASE_COPY_BASE = 30
for fid in CHASE_STEPS:
    name, bar, sp = COLOURS[fid]
    scene(CHASE_COPY_BASE + fid, f"Schritt {name}", colour_values(bar, sp), "Chaser-Schritte")
CHASE_STEP_IDS = [CHASE_COPY_BASE + s for s in CHASE_STEPS]
chaser(F_FARBWECHSEL, "Farbwechsel", CHASE_STEP_IDS, 1000, 2000, "Effekte")
# Music chasers follow the beat detected from the audio input (BeatGenerator "Audio")
chaser(F_MUSIK, "Musik-Farben", CHASE_STEP_IDS, 250, 2000, "Musik", beats=True)

# Strut scenes and chasers
F_S1, F_S2, F_S3 = 40, 41, 42
for k, fid in enumerate((F_S1, F_S2, F_S3)):
    cols = [None, None, None]
    cols[k] = C["Türkis"]
    scene(fid, f"Nur Strebe {k + 1}", struts_values(cols), "Streben")
F_WECHSEL_A, F_WECHSEL_B = 43, 44
scene(F_WECHSEL_A, "Wechsel A (1+3 Pink, 2 Blau)", struts_values([C["Pink"], C["Blau"], C["Pink"]]), "Streben")
scene(F_WECHSEL_B, "Wechsel B (1+3 Blau, 2 Pink)", struts_values([C["Blau"], C["Pink"], C["Blau"]]), "Streben")
TRIO = [C["Pink"], C["Türkis"], C["Orange"]]
F_TRIO = [45, 46, 47]
for n, fid in enumerate(F_TRIO):
    cols = TRIO[n:] + TRIO[:n]
    scene(fid, f"Streben-Farben {n + 1}", struts_values(cols), "Streben")
F_AMBIENTE = 48
scene(F_AMBIENTE, "Ambiente (Warmweiß gedimmt)", struts_values([(110, 50, 12)] * 3, spider=(40, 10, 0, 60)), "Farben")

F_STREBEN_LAUF, F_STREBEN_WECHSEL, F_STREBEN_FARBEN, F_BEAT_STREBEN, F_WELLE_FIRST = 50, 51, 52, 53, 54
chaser(F_STREBEN_LAUF, "Streben-Lauf", [F_S1, F_S2, F_S3], 250, 500, "Streben", run_order="PingPong")
chaser(F_STREBEN_WECHSEL, "Streben-Wechsel", [F_WECHSEL_A, F_WECHSEL_B], 150, 500, "Streben")
chaser(F_STREBEN_FARBEN, "Streben-Farben", F_TRIO, 1500, 2000, "Streben")
# Calm look the bass-pump service switches to when the music stops (time based, no beat)
F_MUSIKPAUSE = 96
chaser(F_MUSIKPAUSE, "Musikpause", F_TRIO, 4000, 6000, "Musik")
chaser(F_BEAT_STREBEN, "Beat-Streben", [F_S1, F_S2, F_S3], 100, 1000, "Musik", beats=True)

# Pixel group 0 "Zelt": 5 columns along the tent x 16 rows across (left eave -> ridge -> right eave)
matrix(F_REGENBOGEN, "Regenbogen", "Gradient", 0, 125,
       props=[("presetIndex", "Rainbow"), ("presetSize", "16"), ("orientation", "Vertical")], path="Effekte")
matrix(F_PLASMA, "Plasma", "Plasma", 0, 125, path="Effekte")
matrix(F_WELLE_LAENGS, "Welle längs", "Waves", 0, 500, colors=[(0, 160, 255)],
       props=[("taillength", "60"), ("tailfade", "Yes"), ("direction", "Right"), ("orientation", "Horizontal")], path="Effekte")
matrix(F_WELLE_FIRST, "Welle zum First", "Waves", 0, 62, colors=[(255, 0, 160)],
       props=[("taillength", "50"), ("tailfade", "Yes"), ("direction", "In"), ("orientation", "Vertical")], path="Effekte")
matrix(F_STROBE, "Strobe Weiß", "Strobe", 2, 50, colors=[(255, 255, 255)], path="Effekte")

# MiniSpider positions (tilt 0..255 = 0..270 degrees; check real values once the fixtures are mounted)
def tilt(t1, t2):
    return {fx: [(SP_TILT1, t1), (SP_TILT2, t2), (SP_SPEED, 0)] for fx in SPIDERS}
for n, (t1, t2) in enumerate([(0, 255), (128, 128), (255, 0), (64, 192)]):
    scene(16 + n, f"Kreuzfeuer Pos {n + 1}", tilt(t1, t2), "MiniSpider")
chaser(F_SP_KREUZ, "Spider Kreuzfeuer", [16, 17, 18, 19], 800, 1000, "MiniSpider")
scene(F_SP_AUTO, "Spider Auto (Mikro)", {fx: [(SP_DIM, 255), (SP_AUTO, 252), (SP_SENS, 200)] for fx in SPIDERS}, "MiniSpider")
F_SP_MITTE, F_SP_FAECHER = 55, 58
scene(F_SP_MITTE, "Spider Mitte", tilt(128, 128), "MiniSpider")
scene(56, "Fächer unten", tilt(90, 90), "MiniSpider")
scene(57, "Fächer oben", tilt(170, 170), "MiniSpider")
chaser(F_SP_FAECHER, "Spider Fächer", [56, 57], 1800, 2000, "MiniSpider")


# ---------------------------------------------------------------- Drum & Bass pack (beat-synced)
# All chasers below run in beats (1000 = 1 beat, ~350 ms at 172 BPM) and follow the audio beat tracker.
def step_chaser(fid, name, steps, path, beats=True, run_order="Loop"):
    """steps: [(function_id, fade_in, hold, fade_out)] with per-step speeds."""
    s = [f' <Function ID="{fid}" Type="Chaser" Name="{escape(name)}"{_path(path)}>',
         *(['  <Tempo>Beats</Tempo>'] if beats else []),
         '  <Speed FadeIn="0" FadeOut="0" Duration="0"/>',
         '  <Direction>Forward</Direction>',
         f'  <RunOrder>{run_order}</RunOrder>',
         '  <SpeedModes FadeIn="PerStep" FadeOut="PerStep" Duration="PerStep"/>']
    for i, (sid, fi, hold, fo) in enumerate(steps):
        s.append(f'  <Step Number="{i}" FadeIn="{fi}" Hold="{hold}" FadeOut="{fo}">{sid}</Step>')
    s.append(" </Function>")
    functions.append("\n".join(s))

def collection(fid, name, members, path):
    s = [f' <Function ID="{fid}" Type="Collection" Name="{escape(name)}"{_path(path)}>']
    s += [f'  <Step Number="{i}">{m}</Step>' for i, m in enumerate(members)]
    s.append(" </Function>")
    functions.append("\n".join(s))

def bars_values(fixtures, rgb):
    return {fx: bar_rgb(rgb) for fx in fixtures}

def bars_segments(fixtures, seg_rgb):
    """seg_rgb(segment) -> RGB; segment 0 = tent wall, 7 = ridge."""
    return {fx: bar_segs(seg_rgb) for fx in fixtures}

def blend(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))

DNB = "Drum & Bass"
F_LEER = 60
scene(F_LEER, "Leer (Pause)", {}, DNB)

# MiniSpider: each head has 4 fixed-colour beams (red, green, blue, white).
def spider_beams(front, back):
    """front/back: (head, [lens indices 0=R 1=G 2=B 3=W])"""
    vals = {}
    for fx, (head, lenses) in ((SPIDERS[0], front), (SPIDERS[1], back)):
        # no strobe value here: the strobe channel is LTP and must stay free for the Drop button
        v = [(SP_DIM, 255), (SP_AUTO, 0)]
        v += [(SP_RGBW[head][l], 255) for l in lenses]
        vals[fx] = v
    return vals

def lenses_for(rgb):
    """Closest MiniSpider beam combination for a colour."""
    on = [i for i, c in enumerate(rgb) if c >= 120]
    if len(on) == 3:
        return [3]
    return on or [3]

for n, (t1, t2) in enumerate([(60, 200), (200, 60), (128, 128), (30, 230)]):
    scene(85 + n, f"Spider DnB Tilt {n + 1}", tilt(t1, t2), DNB)
F_SP_DNB_TILT = 89
step_chaser(F_SP_DNB_TILT, "Spider DnB Tilt", [(85 + n, 0, 2000, 0) for n in range(4)], DNB)
LEFT, RIGHT = [l for l, _ in STRUTS], [r for _, r in STRUTS]

# Colour palettes for the music modes. Every mode exists once per palette; the bass-pump service
# switches to the next palette when a new song starts and every minute within a song.
PALETTES = [
    ("Klassik", [C["Türkis"], C["Pink"], C["Blau"], C["Rot"]]),
    ("Feuer",   [C["Rot"], C["Orange"], C["Gelb"], C["Pink"]]),
    ("Eis",     [C["Blau"], C["Türkis"], C["Weiß"], C["Lila"]]),
    ("Neon",    [C["Grün"], C["Pink"], C["Lila"], C["Gelb"]]),
]
MODES = ["Pulse", "Jagd", "Links/Rechts", "Welle", "Funkeln", "Diagonal", "Atmen", "Gewitter"]

def build_music_modes(pal_name, cols, ids, v=None):
    """ids: dict with function IDs for this palette. Returns the collection IDs (one per mode).
    v: Variant -> do not create scenes again, but copies of all chasers/matrices/collections with every
    time (in beats) multiplied by v.factor (e.g. half time for pop and schlager)."""
    def _scene(*a, **k):
        if v is None:
            scene(*a, **k)
    def _step_chaser(fid, name, steps, path, beats=True, run_order="Loop"):
        if v is None:
            return step_chaser(fid, name, steps, path, beats, run_order)
        step_chaser(v.new(fid), name + v.tag, [(sid, int(fi * v.factor), int(h * v.factor), int(fo * v.factor))
                                                for sid, fi, h, fo in steps], v.path, beats, run_order)
    def _matrix(fid, name, script, group, duration, **kw):
        if v is None:
            return matrix(fid, name, script, group, duration, **kw)
        matrix(v.new(fid), name + v.tag, script, group, int(duration * v.factor), **{**kw, "path": v.path})
    def _collection(fid, name, members, path):
        if v is None:
            return collection(fid, name, members, path)
        collection(v.new(fid), name + v.tag, [v.map.get(m, m) for m in members], path)
    tag = "" if pal_name == "Klassik" else f" {pal_name}"
    path = DNB if not tag else f"{DNB}/{pal_name}"
    # Pulse: every beat all bars flash and decay; colour changes every 4 beats
    steps = []
    for n, rgb in enumerate(cols):
        _scene(ids["pulse"] + n, f"DnB Flash {n + 1}{tag}", bars_values(BARS, rgb), path)
        steps += [(ids["pulse"] + n, 0, 120, 450), (F_LEER, 0, 880, 0)] * 4
    _step_chaser(ids["pulse_ch"], f"DnB Pulse{tag}", steps, path)
    # Jagd: 8 bars, one step per half beat with a fading tail. Four patterns of 2 bars each:
    #   A ping-pong 1-2-3-2, every strut a gradient from the wall (colour 1) to the ridge (colour 2)
    #   B back to front 3-2-1 + pause, left roof slope and right roof slope in different colours
    #   C outer struts 1+3 against the middle strut, colours swap after one bar
    #   D light climbs up all struts from the walls to the ridge, colour changes every climb
    nid = iter(range(ids["jagd"], ids["jagd"] + 18))
    def sc(name, values):
        sid = next(nid)
        _scene(sid, f"DnB Jagd {name}{tag}", values, path)
        return sid
    grad = [sc(f"Verlauf Strebe {k + 1}", bars_segments(pair, lambda s: blend(cols[0], cols[1], s / 7)))
            for k, pair in enumerate(STRUTS)]
    split = [sc(f"Geteilt Strebe {k + 1}", {**bars_values(pair[:1], cols[2]), **bars_values(pair[1:], cols[1])})
             for k, pair in enumerate(STRUTS)]
    outer, middle = STRUTS[0] + STRUTS[2], STRUTS[1]
    out_a, mid_a = sc("Außen 1", bars_values(outer, cols[0])), sc("Mitte 1", bars_values(middle, cols[3]))
    out_b, mid_b = sc("Außen 2", bars_values(outer, cols[3])), sc("Mitte 2", bars_values(middle, cols[0]))
    climb = [[sc(f"Hoch {c + 1}.{q + 1}", bars_segments(BARS, lambda s, q=q, rgb=rgb: rgb if s // 2 == q else (0, 0, 0)))
              for q in range(4)] for c, rgb in enumerate((cols[1], cols[0]))]
    half, tail = 500, 400
    order = [grad[i] for i in (0, 1, 2, 1)] * 4
    order += [split[2], split[1], split[0], F_LEER] * 4
    order += [out_a, mid_a] * 4 + [out_b, mid_b] * 4
    order += (climb[0] + climb[1]) * 2
    _step_chaser(ids["jagd_ch"], f"DnB Jagd{tag}", [(sid, 0, half, 0 if sid == F_LEER else tail) for sid in order], path)
    # Links/Rechts: left roof slopes vs right roof slopes, alternating every beat
    lr = [(LEFT, cols[1]), (RIGHT, cols[0]), (LEFT, cols[2]), (RIGHT, cols[3])]
    for n, (side, rgb) in enumerate(lr):
        _scene(ids["lr"] + n, f"DnB {'Links' if side is LEFT else 'Rechts'} {n + 1}{tag}", bars_values(side, rgb), path)
    order = [0, 1, 0, 1, 2, 3, 2, 3]
    _step_chaser(ids["lr_ch"], f"DnB Links/Rechts{tag}", [(ids["lr"] + n, 0, 1000, 300) for n in order], path)
    # Welle: wave from the front to the back of the tent, one column per quarter beat
    _matrix(ids["welle"], f"DnB Welle{tag}", "Waves", 0, 250, colors=[cols[0]],
           props=[("taillength", "70"), ("tailfade", "Yes"), ("direction", "Right"), ("orientation", "Horizontal")],
           path=path, beats=True)
    # MiniSpider beams: palette colours, heads cross between front and back every half beat
    for n, rgb in enumerate(cols):
        lens = lenses_for(rgb)
        front, back = ((n % 2, lens), (1 - n % 2, lens))
        _scene(ids["sp"] + n, f"Spider DnB Farbe {n + 1}{tag}", spider_beams(front, back), path)
    _step_chaser(ids["sp_ch"], f"Spider DnB Farben{tag}", [(ids["sp"] + n, 0, 500, 200) for n in range(4)], path)
    spider = [ids["sp_ch"], F_SP_DNB_TILT]
    colls = []
    for n, (mode, main) in enumerate(zip(MODES, (ids["pulse_ch"], ids["jagd_ch"], ids["lr_ch"], ids["welle"]))):
        _collection(ids["coll"] + n, f"Musik {mode}{tag}", [main] + spider, "Musik")
        colls.append(ids["coll"] + n)

    x = ids["x"]          # second block: 100 IDs per palette
    segs = [(fx, s) for fx in BARS for s in range(8)]
    rnd = random.Random(f"funkeln-{pal_name}")
    # Funkeln: random segments sparkle in the two main colours (some white), one picture per half beat
    for n in range(8):
        on = {}
        for fx, s in rnd.sample(segs, 12):
            on[(fx, s)] = (255, 255, 255) if rnd.random() < 0.15 else cols[rnd.randrange(2)]
        _scene(x + n, f"DnB Funkeln {n + 1}{tag}",
              {fx: bar_segs(lambda s, fx=fx: on.get((fx, s), (0, 0, 0))) for fx in BARS}, path)
    _step_chaser(x + 8, f"DnB Funkeln{tag}", [(x + n, 0, 500, 350) for n in range(8)], path, run_order="Random")
    # Diagonal: cross the tent diagonally (strut 1 left + strut 3 right, then the other diagonal),
    # the middle strut answers on the 4th beat; colour pair changes every bar
    (l1, r1), (l2, r2), (l3, r3) = STRUTS
    diag = []
    for c, (ca, cb) in enumerate(((cols[0], cols[1]), (cols[2], cols[3]))):
        a, b, m = x + 10 + 3 * c, x + 11 + 3 * c, x + 12 + 3 * c
        _scene(a, f"DnB Diagonal A{c + 1}{tag}", bars_values((l1, r3), ca), path)
        _scene(b, f"DnB Diagonal B{c + 1}{tag}", bars_values((r1, l3), cb), path)
        _scene(m, f"DnB Diagonal Mitte{c + 1}{tag}", bars_values((l2, r2), blend(ca, cb, 0.5)), path)
        diag += [a, b, a, m]
    _step_chaser(x + 16, f"DnB Diagonal{tag}", [(sid, 0, 1000, 600) for sid in diag], path)
    # Atmen (half time, for breakdowns / liquid): every strut a gradient wall -> ridge, the colours
    # slowly rotate (fade over 2 beats, hold 2 beats); spiders fade slowly and swing gently
    for n in range(4):
        ca, cb = cols[n], cols[(n + 1) % 4]
        _scene(x + 20 + n, f"DnB Atmen {n + 1}{tag}", bars_segments(BARS, lambda s, ca=ca, cb=cb: blend(ca, cb, s / 7)), path)
    _step_chaser(x + 24, f"DnB Atmen{tag}", [(x + 20 + n, 2000, 2000, 0) for n in range(4)], path)
    _step_chaser(x + 25, f"Spider Atmen{tag}", [(ids["sp"] + n, 2000, 2000, 0) for n in range(4)], path)
    # Gewitter: dark base in the first colour, single bars or whole struts flash white at random
    _scene(x + 30, f"DnB Gewitter Grund{tag}", bars_values(BARS, blend((0, 0, 0), cols[0], 0.2)), path)
    flashes = []
    for n, fx in enumerate(BARS):
        _scene(x + 31 + n, f"DnB Blitz Bar {n + 1}{tag}", bars_values((fx,), (255, 255, 255)), path)
        flashes.append((x + 31 + n, 0, 500, 600))
    for k, pair in enumerate(STRUTS):
        _scene(x + 37 + k, f"DnB Blitz Strebe {k + 1}{tag}", bars_values(pair, blend(cols[1], (255, 255, 255), 0.5)), path)
        flashes.append((x + 37 + k, 0, 500, 800))
    flashes += [(F_LEER, 0, 500, 0)] * 5
    _step_chaser(x + 40, f"DnB Gewitter Blitze{tag}", flashes, path, run_order="Random")
    for n, members in enumerate(([x + 8] + spider, [x + 16] + spider, [x + 24, x + 25, F_SP_FAECHER],
                                 [x + 30, x + 40] + spider)):
        _collection(x + 50 + n, f"Musik {MODES[4 + n]}{tag}", members, "Musik")
        colls.append(x + 50 + n)
    return [v.map[c] for c in colls] if v else colls

# palette 0 keeps the original function IDs (buttons 29-32 and Companion use them)
# Jagd scenes: 18 IDs (palette 0: 100-117, palette p: base+27 .. base+44)
# Modes 5-8 of palette p: 400 + 100*p .. +53 (collections at +50..+53)
PALETTE_IDS = [dict(pulse=61, pulse_ch=65, jagd=100, jagd_ch=72, lr=73, lr_ch=77, welle=78, sp=80, sp_ch=84, coll=91, x=400)]
for p in range(1, len(PALETTES)):
    b = 200 + 50 * (p - 1)
    PALETTE_IDS.append(dict(pulse=b, pulse_ch=b + 4, jagd=b + 27, jagd_ch=b + 11, lr=b + 12, lr_ch=b + 16,
                            welle=b + 17, sp=b + 18, sp_ch=b + 22, coll=b + 23, x=400 + 100 * p))
MUSIC_COLLECTIONS = [build_music_modes(name, cols, PALETTE_IDS[p]) for p, (name, cols) in enumerate(PALETTES)]

# Half-time variants for pop and schlager (lower BPM, calmer): same scenes, every step/fade twice as long.
# IDs 2000 + 50 * palette; the spider swing gets its own half-time chaser.
class Variant:
    def __init__(self, base, factor, tag, path):
        self.next, self.factor, self.tag, self.path = base, factor, tag, path
        self.map = {F_SP_DNB_TILT: F_SP_HALF_TILT}
    def new(self, old):
        self.map[old] = self.next
        self.next += 1
        return self.map[old]

F_SP_HALF_TILT = 1990
step_chaser(F_SP_HALF_TILT, "Spider Tilt ½", [(85 + n, 0, 4000, 0) for n in range(4)], f"{DNB}/Halbtempo")
HALF = " ½"
MUSIC_COLLECTIONS_HALF = [build_music_modes(name, cols, PALETTE_IDS[p], Variant(2000 + 50 * p, 2, HALF, f"{DNB}/Halbtempo"))
                          for p, (name, cols) in enumerate(PALETTES)]

# Drop: fast white strobe on every pixel (bars and spider beams). The MiniSpider hardware strobe channel is
# LTP and QLC+ keeps its last value after a scene stops, so it is deliberately not used here.
F_DROP_STROBE = 90
matrix(F_DROP_STROBE, "Drop Strobe", "Strobe", 2, 30, colors=[(255, 255, 255)], path=DNB)

F_MUSIK_PULSE, F_MUSIK_JAGD, F_MUSIK_LR, F_MUSIK_WELLE = MUSIC_COLLECTIONS[0][:4]
F_DROP = 95
# Tournament light: calm, bright warm white everywhere (all fixtures always on). It lives in the music frame, so
# the bass-pump service controls its brightness: only a gentle 85..100 % pulse on the kicks, full when silent.
F_TURNIER = 180
WARM_BRIGHT = (255, 175, 90)
scene(F_TURNIER, "Turnierlicht (warm, hell)",
      {**bars_values(BARS, WARM_BRIGHT),
       **{fx: [(SP_TILT1, 128), (SP_TILT2, 128), (SP_SPEED, 0), (SP_DIM, 255), (SP_STROBE, 0), (SP_AUTO, 0)]
              + [(SP_RGBW[h][3], 255) for h in range(2)] for fx in SPIDERS}},
      "Musik")
F_TURNIER_STILL = 181
scene(F_TURNIER_STILL, "Turnierlicht ruhig (warm, hell)",
      {**bars_values(BARS, WARM_BRIGHT),
       **{fx: [(SP_TILT1, 128), (SP_TILT2, 128), (SP_SPEED, 0), (SP_DIM, 255), (SP_STROBE, 0), (SP_AUTO, 0)]
              + [(SP_RGBW[h][3], 255) for h in range(2)] for fx in SPIDERS}},
      "Farben")

# Marker for "Auto-Mix": while this chaser runs, the bass-pump service picks the animations itself.
# (An empty scene would stop right away; a chaser holding the empty scene forever keeps running.)
F_AUTO_MIX = 97
chaser(F_AUTO_MIX, "Auto-Mix (Marker)", [F_LEER], 0, INF, "Musik")
# Auto-Mix genres: DnB uses the normal animations, Pop and Schlager the half-time variants (bass-pump.py)
F_AUTO_POP, F_AUTO_SCHLAGER = 182, 183
chaser(F_AUTO_POP, "Auto-Mix Pop (Marker)", [F_LEER], 0, INF, "Musik")
chaser(F_AUTO_SCHLAGER, "Auto-Mix Schlager (Marker)", [F_LEER], 0, INF, "Musik")

# Fog: "Nebel" is flashed while the button is held (the bass-pump service releases it after 10 s at the
# latest); "Nebel Auto" gives a short burst every minute.
F_NEBEL, F_NEBEL_AUTO = 98, 99
# Own (empty) functions for the momentary buttons "Animation ›" / "Farben ›": buttons sharing a function
# would report each other's presses, and "Leer" also runs inside chasers.
F_NEXT_ANIM, F_NEXT_PAL = 190, 191
scene(F_NEXT_ANIM, "Animation weiter (Marker)", {}, "Musik")
scene(F_NEXT_PAL, "Farben weiter (Marker)", {}, "Musik")
scene(F_NEBEL, "Nebel", {FOG: [(0, 255)]}, "Nebel")
step_chaser(F_NEBEL_AUTO, "Nebel Auto (4 s / min)", [(F_NEBEL, 0, 4000, 0), (F_LEER, 0, 56000, 0)], "Nebel", beats=False)
collection(F_DROP, "Drop (Strobe alles)", [F_DROP_STROBE, F_SP_DNB_TILT], "Musik")

# ---------------------------------------------------------------- beer pong tournament events
# One-shot animations (time based, always the same, so everybody recognises them). While one runs, the
# bass-pump service pulls the "Looks-Master" submaster (widget 37) down, so the event is clearly visible,
# and fades the running look back in when the event is over.
TURNIER = "Beerpong-Turnier"
RED, WHITE, GOLD = (255, 0, 0), (255, 255, 255), (255, 160, 0)

def spiders_all(lenses):
    """Both MiniSpiders, all heads with the given beams (0 R, 1 G, 2 B, 3 W)."""
    vals = {}
    for fx in SPIDERS:
        v = [(SP_DIM, 255), (SP_AUTO, 0)]
        v += [(SP_RGBW[h][l], 255) for h in range(2) for l in lenses]
        vals[fx] = v
    return vals

def ev_scene(fid, name, bars, lenses, fog=False):
    vals = {**bars, **spiders_all(lenses)}
    if fog:
        vals[FOG] = [(0, 255)]
    scene(fid, name, vals, TURNIER)

F_SC_RED, F_SC_WHITE, F_SC_STRUT = 900, 901, 902                      # 902-904 (600-799: palette blocks)
ev_scene(F_SC_RED, "Same Cup Rot", bars_values(BARS, RED), [0])
ev_scene(F_SC_WHITE, "Same Cup Weiß", bars_values(BARS, WHITE), [3])
for k, pair in enumerate(STRUTS):
    # a "cup" on every strut: red with a white rim towards the ridge
    ev_scene(F_SC_STRUT + k, f"Same Cup Becher {k + 1}", bars_segments(pair, lambda s: WHITE if s >= 6 else RED), [0])
F_SAME_CUP = 910
L = F_LEER
steps = [(F_SC_RED, 0, 100, 0), (L, 0, 80, 0), (F_SC_WHITE, 0, 100, 0), (L, 0, 80, 0)] * 3
steps += [(F_SC_STRUT + k, 0, 180, 150) for k in (0, 1, 2, 1)] * 3 + [(F_SC_STRUT, 0, 180, 150)]
steps += [(F_SC_RED, 150, 100, 350), (L, 0, 150, 0)] * 3
step_chaser(F_SAME_CUP, "SAME CUP!", steps, TURNIER, beats=False, run_order="SingleShot")

F_SIEG_GOLD, F_SIEG_WHITE, F_SIEG_RAINBOW, F_SIEG_SPARK, F_SIEG_FINAL = 920, 921, 922, 928, 932
ev_scene(F_SIEG_GOLD, "Sieg Gold + Nebel", bars_values(BARS, GOLD), [0, 3], fog=True)
ev_scene(F_SIEG_WHITE, "Sieg Weiß + Nebel", bars_values(BARS, WHITE), [3], fog=True)
RAINBOW = [C["Rot"], C["Orange"], C["Gelb"], C["Grün"], C["Blau"], C["Lila"]]
for n in range(6):
    cols = [RAINBOW[(n + k) % 6] for k in range(3)]
    ev_scene(F_SIEG_RAINBOW + n, f"Sieg Regenbogen {n + 1}", struts_values(cols), [n % 4])
srnd = random.Random("sieg")
segs = [(fx, s) for fx in BARS for s in range(8)]
for n in range(4):
    on = {seg: (WHITE if srnd.random() < 0.3 else GOLD) for seg in srnd.sample(segs, 16)}
    ev_scene(F_SIEG_SPARK + n, f"Sieg Funkeln {n + 1}",
             {fx: bar_segs(lambda s, fx=fx: on.get((fx, s), (0, 0, 0))) for fx in BARS}, [3])
ev_scene(F_SIEG_FINAL, "Sieg Gold", bars_values(BARS, GOLD), [0, 3])
F_SIEG = 940
steps = [(F_SIEG_GOLD, 0, 125, 0), (F_SIEG_WHITE, 0, 125, 0)] * 8           # 2 s flashes with fog
steps += [(F_SIEG_RAINBOW + n, 100, 230, 0) for n in range(6)] * 2           # 4 s rainbow rotation
steps += [(F_SIEG_SPARK + n, 0, 200, 150) for n in range(4)] * 3             # sparkle
steps += [(F_SIEG_FINAL, 300, 1500, 1500)]                                   # gold, slowly fading out
step_chaser(F_SIEG, "SIEG!", steps, TURNIER, beats=False, run_order="SingleShot")

# Walk-in for the semi finals, in time with the music: every step lasts a number of beats (1000 = one beat
# of the audio beat tracker), 64 beats in total (16 bars: ~30 s at 128 BPM, ~22 s at 174 BPM). The players come
# in through the entrance (strut 1, front spider) and run to the back of the tent (strut 3).
#   8 beats tension (fog, heartbeat on every beat, flickers on the 8ths)
#   8 beats "the gate" (entrance strut: half beats, quarter beats, 8ths, then three white hits)
#   32 beats the walk (light races to the back; random chaos flashes on the grid)
#   16 beats finale (strobe storm on the 8ths with fog, chaos burst, white blast, colour)
# The spiders swing to a random position and change their beams on every scene.
def struts_bars(cols3):
    return {fx: bar_rgb(c or (0, 0, 0)) for pair, c in zip(STRUTS, cols3) for fx in pair}

def scaled(rgb, k):
    return tuple(int(c * k) for c in rgb)

def walk_in(base, name, c1, c2, walk):
    """walk(sc) -> one cycle of (scene, fade in, hold, fade out) in beat units (1000 = 1 beat)."""
    ids = iter(range(base, base + 49))
    rnd = random.Random(f"einlauf-{name}")
    def sc(label, bars, lenses, fog=False):
        fid = next(ids)
        vals = {**bars, **spiders_all(lenses)}
        for fx in SPIDERS:                                   # random swing of both heads
            vals[fx] += [(SP_TILT1, rnd.randint(30, 225)), (SP_TILT2, rnd.randint(30, 225)), (SP_SPEED, 0)]
        if fog:
            vals[FOG] = [(0, 255)]
        scene(fid, f"Einlauf {name} {label}", vals, TURNIER)
        return fid
    def chaos(label, n, fog=False):
        out = []
        for i in range(n):
            density = rnd.choice((0.25, 0.45, 0.7))
            bars = {}
            for fx in BARS:
                cols = [(rnd.choice((c1, c2, WHITE)) if rnd.random() < density else (0, 0, 0)) for s in range(8)]
                bars[fx] = bar_segs(lambda s, cols=cols: cols[s])
            out.append(sc(f"{label} {i + 1}", bars, rnd.sample(range(4), rnd.randint(1, 3)), fog))
        return out
    beat = sc("Herzschlag", bars_values(BARS, scaled(c1, 0.5)), lenses_for(c1), fog=True)
    dark = sc("Nebel dunkel", {}, [], fog=True)
    fogchaos = chaos("Chaos Nebel", 4, fog=True)
    gate_w = sc("Tor weiss", struts_bars([WHITE, None, None]), [3])
    gate_c = sc("Tor Farbe", struts_bars([c2, None, None]), lenses_for(c2))
    black = sc("Dunkel", {}, [])
    blast = sc("Weiss", bars_values(BARS, WHITE), [0, 1, 2, 3])
    flash = chaos("Chaos", 10)
    walk_steps = walk(sc)
    f1 = sc("Finale 1", bars_values(BARS, c1), lenses_for(c1), fog=True)
    f2 = sc("Finale 2", bars_values(BARS, c2), lenses_for(c2), fog=True)
    end = sc("Ausklang", bars_values(BARS, c1), lenses_for(c1))

    # 8 beats tension: double heartbeat on every beat, then flickers on the 8ths (fog on all the time)
    steps = [(beat, 0, 125, 250), (dark, 0, 125, 0), (beat, 0, 125, 250), (dark, 0, 625, 0)] * 4
    for f in fogchaos * 2:
        steps += [(f, 0, 125, 0), (dark, 0, 375, 0)]
    # 8 beats the gate: half beats, quarter beats, 8ths, then three white hits
    i = 0
    for length, count in ((500, 4), (250, 8), (125, 16)):
        for _ in range(count):
            hit = 125 if length >= 250 else 62
            steps += [(gate_w if i % 2 == 0 else gate_c, 0, hit, 0), (black, 0, length - hit, 0)]
            i += 1
    steps += [(blast, 0, 125, 0), (black, 0, 375, 0)] * 3 + [(black, 0, 500, 0)]
    # 32 beats the walk: every third step ends with a chaos flash (still on the beat grid)
    total, i = 0, 0
    while total < 32000:
        sid, fi, hold, fo = walk_steps[i % len(walk_steps)]
        i += 1
        if i % 3 == 0:
            steps += [(sid, fi, hold - 125, fo), (rnd.choice(flash), 0, 125, 0)]
        else:
            steps.append((sid, fi, hold, fo))
        total += fi + hold
    # 16 beats finale: strobe storm on the 8ths (fog stays on), chaos burst, white blast, colour
    steps += [(f1, 0, 125, 0), (dark, 0, 125, 0), (f2, 0, 125, 0), (dark, 0, 125, 0)] * 8
    steps += [(rnd.choice(flash), 0, 125, 0) for _ in range(32)]
    steps += [(blast, 0, 2000, 0), (end, 250, 3750, 2000)]
    step_chaser(base + 49, f"EINLAUF {name}", steps, TURNIER, beats=True, run_order="SingleShot")
    return base + 49

def walk_struts(c2, c1):
    def walk(sc):
        s = [sc(f"Strebe {k + 1}", struts_bars([c2 if i == k else scaled(c1, 0.3) for i in range(3)]), lenses_for(c2)) for k in range(3)]
        return [(s[k], 0, 500, 250) for k in (0, 1, 2)]             # half a beat per strut
    return walk

def walk_climb(c2, c1):
    def walk(sc):
        steps = []
        for k, pair in enumerate(STRUTS):
            for q in range(4):
                bars = {**struts_bars([scaled(c1, 0.3)] * 3),
                        **bars_segments(pair, lambda s, q=q: c2 if s // 2 <= q else c1)}
                steps.append(sc(f"Klettern {k + 1}.{q + 1}", bars, lenses_for(c2)))
        return [(sid, 0, 250, 125) for sid in steps]                # a quarter beat per step
    return walk

def walk_fire(c1, c2):
    def walk(sc):
        r = random.Random("einlauf-feuer")
        fire = [(255, 0, 0), (255, 60, 0), (255, 120, 0), (255, 190, 20)]
        steps = []
        for n in range(9):
            front = n // 3                                   # the fire travels strut by strut to the back
            vals = {}
            for k, pair in enumerate(STRUTS):
                k_amp = 1.0 if k == front else (0.35 if k < front else 0.12)
                for fx in pair:
                    cols = [tuple(int(r.choice(fire)[i] * k_amp * r.uniform(0.6, 1.0)) for i in range(3)) for s in range(8)]
                    vals[fx] = bar_segs(lambda s, cols=cols: cols[s])
            steps.append(sc(f"Feuer {n + 1}", vals, [0]))
        return [(sid, 0, 250, 0) for sid in steps]                  # a quarter beat per flicker
    return walk

def walk_rainbow():
    def walk(sc):
        steps = []
        for n in range(6):
            k = n % 3
            cols = [RAINBOW[(n + 2) % 6] if i < k else (RAINBOW[n] if i == k else None) for i in range(3)]
            steps.append(sc(f"Regenbogen {n + 1}", struts_bars(cols), [n % 4]))
        return [(sid, 0, 500, 250) for sid in steps]                # half a beat per step
    return walk

F_EINLAUF = [
    walk_in(1000, "Gladiator", RED, GOLD, walk_struts(GOLD, RED)),
    walk_in(1050, "Eiskalt", C["Blau"], WHITE, walk_climb(WHITE, C["Blau"])),
    walk_in(1100, "Feuer", RED, (255, 140, 0), walk_fire(RED, (255, 140, 0))),
    walk_in(1150, "Champion", C["Lila"], GOLD, walk_rainbow()),
]

# ---------------------------------------------------------------- game timer (QLC+/generator/game-timer.py)
# The game-timer service counts the game time and starts these one-shot animations itself (QLC+ web socket API),
# exactly with its announcements; the bass-pump service pulls the "Looks-Master" down while one runs.
# The momentary buttons Go/Pause, Reset, +1/-1 min only report their press to the service (own marker scenes).
TIMER = "Spiel-Timer"
AMBER, YELLOW, GREEN = (255, 140, 0), (255, 200, 0), (0, 255, 0)
F_T_GO, F_T_RESET, F_T_PLUS, F_T_MINUS = 950, 951, 952, 953
for fid, name in ((F_T_GO, "Go/Pause"), (F_T_RESET, "Reset"), (F_T_PLUS, "+1 Min"), (F_T_MINUS, "-1 Min")):
    scene(fid, f"Timer {name} (Marker)", {}, TIMER)

def t_scene(fid, name, bars, lenses):
    scene(fid, name, {**bars, **spiders_all(lenses)}, TIMER)

# 3, 2, 1 like a start light: one more strut turns red on every second (entrance -> back), GO = green/white
F_CD = 964                                                    # 964-969 scenes
for n in range(3):
    t_scene(F_CD + n, f"Countdown {3 - n}", struts_bars([RED if k <= n else None for k in range(3)]), [0] if n == 2 else [])
t_scene(F_CD + 3, "Countdown GO weiss", bars_values(BARS, WHITE), [0, 1, 2, 3])
t_scene(F_CD + 4, "Countdown GO gruen", bars_values(BARS, GREEN), [1])
F_COUNTDOWN = 960
steps = [(F_CD + n, 0, 1000, 0) for n in range(3)]
steps += [(F_CD + 3, 0, 150, 0)] + [(F_CD + 4, 0, 125, 0), (F_CD + 3, 0, 125, 0)] * 6 + [(F_CD + 4, 0, 500, 1000)]
step_chaser(F_COUNTDOWN, "Timer 3-2-1-GO", steps, TIMER, beats=False, run_order="SingleShot")

# announcement (3 min / 1 min left): amber and white alternate, always bright (the players still need light)
F_HINT_SC = 970
t_scene(F_HINT_SC, "Hinweis Amber", bars_values(BARS, AMBER), [0, 3])
t_scene(F_HINT_SC + 1, "Hinweis Weiss", bars_values(BARS, WHITE), [3])
F_HINT = 961
steps = [(F_HINT_SC, 0, 250, 0), (F_HINT_SC + 1, 0, 250, 0)] * 4 + [(F_HINT_SC, 0, 600, 800)]
step_chaser(F_HINT, "Timer Hinweis (3 / 1 Min)", steps, TIMER, beats=False, run_order="SingleShot")

# last 10 seconds: the light "drains" from the ridge to the wall (one step per second), yellow -> red,
# a white tick on every second, double ticks for 3, 2, 1. Unlit segments stay dimly lit.
F_LAST_SC = 972                                               # 972-991: fill + tick per second
steps = []
for i, k in enumerate(range(10, 0, -1)):
    c = blend(YELLOW, RED, (10 - k) / 9)
    lit = math.ceil(8 * k / 10)
    fill = bars_segments(BARS, lambda s, c=c, lit=lit: c if s < lit else scaled(c, 0.15))
    tick = bars_segments(BARS, lambda s, c=c, lit=lit: WHITE if s < lit else scaled(c, 0.15))
    t_scene(F_LAST_SC + 2 * i, f"Letzte 10 s: {k}", fill, lenses_for(c))
    t_scene(F_LAST_SC + 2 * i + 1, f"Letzte 10 s: {k} Tick", tick, [3])
    if k > 3:
        steps += [(F_LAST_SC + 2 * i + 1, 0, 120, 0), (F_LAST_SC + 2 * i, 0, 880, 0)]
    else:
        steps += [(F_LAST_SC + 2 * i + 1, 0, 100, 0), (F_LAST_SC + 2 * i, 0, 150, 0),
                  (F_LAST_SC + 2 * i + 1, 0, 100, 0), (F_LAST_SC + 2 * i, 0, 650, 0)]
steps[-1] = (steps[-1][0], 0, 900, 0)                         # still running when "Zeit!" takes over
F_LAST10 = 962
step_chaser(F_LAST10, "Timer letzte 10 Sekunden", steps, TIMER, beats=False, run_order="SingleShot")

# time is up: red/white strobe (with the buzzer), three slow red pulses, fade out
F_END_SC = 992
t_scene(F_END_SC, "Zeit Rot", bars_values(BARS, RED), [0])
t_scene(F_END_SC + 1, "Zeit Weiss", bars_values(BARS, WHITE), [3])
F_END = 963
steps = [(F_END_SC, 0, 100, 0), (F_END_SC + 1, 0, 100, 0)] * 8
steps += [(F_END_SC, 400, 400, 400), (F_LEER, 0, 400, 0)] * 3 + [(F_END_SC, 400, 800, 1200)]
step_chaser(F_END, "Timer Zeit abgelaufen", steps, TIMER, beats=False, run_order="SingleShot")

# ---------------------------------------------------------------- virtual console
vc = []
def v(line):
    vc.append(line)

def window(x, y, wd, ht):
    return f'<WindowState Visible="True" X="{x}" Y="{y}" Width="{wd}" Height="{ht}"/>'

def appearance(bg=None, fg=None):
    if bg is None and fg is None:
        return ""
    s = "<Appearance>"
    if fg is not None:
        s += f"<ForegroundColor>{argb(*fg)}</ForegroundColor>"
    if bg is not None:
        s += f"<BackgroundColor>{argb(*bg)}</BackgroundColor>"
    return s + "</Appearance>"

def light(rgb):
    r, g, b = rgb
    return (0.299 * r + 0.587 * g + 0.114 * b) > 150

BW, BH, GAP, HDR = 110, 80, 8, 40
def cell(col, row):
    return GAP + col * (BW + GAP), HDR + row * (BH + GAP)

def button(wid, caption, x, y, fid=NOFUNC, action="Toggle", bg=None, extra_action_attr=""):
    fg = None if bg is None else ((0, 0, 0) if light(bg) else (255, 255, 255))
    v(f'   <Button Caption="{escape(caption)}" ID="{wid}">')
    v(f'    {window(x, y, BW, BH)}')
    a = appearance(bg, fg)
    if a:
        v(f'    {a}')
    v(f'    <Function ID="{fid}"/>')
    v(f'    <Action{extra_action_attr}>{action}</Action>')
    v('   </Button>')

def frame_open(tag, wid, caption, x, y, wd, ht, solo=False):
    v(f'  <{tag} Caption="{escape(caption)}" ID="{wid}">')
    v(f'   {window(x, y, wd, ht)}')
    v('   <ShowHeader>True</ShowHeader>')
    v('   <ShowEnableButton>False</ShowEnableButton>')
    if solo:
        # don't stop chaser steps that a running chaser started itself
        v('   <ExcludeMonitored>True</ExcludeMonitored>')
    v('   <Collapsed>False</Collapsed>')

def grid_frame(tag, wid, caption, x, y, cols, items, solo=False, extra_height=0, inner=None):
    """items: (caption, widget_id, function_id, action, bg, extra_attr); inner(y) renders nested widgets below the grid"""
    rows = (len(items) + cols - 1) // cols
    wd, ht = GAP + cols * (BW + GAP), HDR + rows * (BH + GAP) + GAP + extra_height
    frame_open(tag, wid, caption, x, y, wd, ht, solo)
    for i, (cap, bid, fid, action, bg, attr) in enumerate(items):
        bx, by = cell(i % cols, i // cols)
        button(bid, cap, bx, by, fid=fid, action=action, bg=bg, extra_action_attr=attr)
        WIDGETS[cap] = (bid, fid)
    if inner:
        inner(HDR + rows * (BH + GAP))
    v(f'  </{tag}>')
    return wd, ht

WIDGETS = {}
EFFECT_BG = (60, 60, 60)
STRUT_BG = (0, 90, 110)
MUSIC_BG = (110, 0, 110)

looks = [(name, 10 + i, i, "Toggle", bar, "") for i, (name, bar, _) in enumerate(COLOURS)]
looks += [
    ("Ambiente", 20, F_AMBIENTE, "Toggle", (150, 80, 30), ""),
    ("Turnierlicht (ruhig)", 39, F_TURNIER_STILL, "Toggle", WARM_BRIGHT, ""),
    ("Farbwechsel", 21, F_FARBWECHSEL, "Toggle", EFFECT_BG, ""),
    ("Regenbogen", 22, F_REGENBOGEN, "Toggle", EFFECT_BG, ""),
    ("Plasma", 23, F_PLASMA, "Toggle", EFFECT_BG, ""),
    ("Welle längs", 24, F_WELLE_LAENGS, "Toggle", EFFECT_BG, ""),
    ("Welle zum First", 25, F_WELLE_FIRST, "Toggle", EFFECT_BG, ""),
    ("Streben-Lauf", 26, F_STREBEN_LAUF, "Toggle", STRUT_BG, ""),
    ("Streben-Wechsel", 27, F_STREBEN_WECHSEL, "Toggle", STRUT_BG, ""),
    ("Streben-Farben", 28, F_STREBEN_FARBEN, "Toggle", STRUT_BG, ""),
]
spider = [
    ("Spider Mitte", 40, F_SP_MITTE, "Toggle", (40, 80, 120), ""),
    ("Spider Kreuzfeuer", 41, F_SP_KREUZ, "Toggle", (40, 80, 120), ""),
    ("Spider Fächer", 42, F_SP_FAECHER, "Toggle", (40, 80, 120), ""),
    ("Spider Auto (Mikro)", 43, F_SP_AUTO, "Toggle", (40, 80, 120), ""),
]
extras = [
    ("Strobe", 50, F_STROBE, "Toggle", (200, 200, 200), ""),
    ("Drop", 53, F_DROP, "Toggle", (255, 255, 255), ""),
    ("Blackout", 51, NOFUNC, "Blackout", (0, 0, 0), ""),
    ("Alles aus", 52, NOFUNC, "StopAll", (120, 0, 0), ' FadeOut="1000"'),
    ("Auto-Mix", 54, F_AUTO_MIX, "Toggle", (255, 0, 120), ""),
    ("Auto-Mix Pop", 84, F_AUTO_POP, "Toggle", (0, 170, 255), ""),
    ("Auto-Mix Schlager", 85, F_AUTO_SCHLAGER, "Toggle", (255, 200, 0), ""),
    # momentary buttons handled by the bass-pump service: next animation / next colour palette
    ("Animation ›", 55, F_NEXT_ANIM, "Flash", (255, 140, 0), ""),
    ("Farben ›", 56, F_NEXT_PAL, "Flash", (0, 160, 255), ""),
]
tournament = [
    ("SAME CUP!", 90, F_SAME_CUP, "Toggle", (230, 0, 0), ""),
    ("SIEG!", 91, F_SIEG, "Toggle", (255, 170, 0), ""),
    ("Einlauf 1 Gladiator", 92, F_EINLAUF[0], "Toggle", (200, 40, 0), ""),
    ("Einlauf 2 Eiskalt", 93, F_EINLAUF[1], "Toggle", (40, 90, 255), ""),
    ("Einlauf 3 Feuer", 94, F_EINLAUF[2], "Toggle", (255, 90, 0), ""),
    ("Einlauf 4 Champion", 95, F_EINLAUF[3], "Toggle", (150, 0, 255), ""),
]
fog = [
    ("Nebel (halten)", 57, F_NEBEL, "Flash", (170, 170, 190), ""),
    ("Nebel Auto", 58, F_NEBEL_AUTO, "Toggle", (90, 90, 120), ""),
]
# game timer: the momentary buttons are handled by the game-timer service (time, voice, light); the light
# buttons below only play the animation (for testing, without voice)
game_timer = [
    ("Timer Go / Pause", 96, F_T_GO, "Flash", (0, 170, 0), ""),
    ("Timer Reset", 97, F_T_RESET, "Flash", (120, 120, 120), ""),
    ("Timer -1 Min", 99, F_T_MINUS, "Flash", (60, 60, 110), ""),
    ("Timer +1 Min", 98, F_T_PLUS, "Flash", (60, 60, 110), ""),
    ("3-2-1-GO (nur Licht)", 74, F_COUNTDOWN, "Toggle", (0, 120, 0), ""),
    ("Hinweis (nur Licht)", 75, F_HINT, "Toggle", AMBER, ""),
    ("Letzte 10 s (nur Licht)", 76, F_LAST10, "Toggle", YELLOW, ""),
    ("Zeit abgelaufen (nur Licht)", 77, F_END, "Toggle", (200, 0, 0), ""),
]

v(' <VirtualConsole>')
v('  <Frame Caption="Show">')
v(f'   {window(0, 0, 1920, 1080)}')
v('   <ShowHeader>False</ShowHeader>')
v('   <ShowEnableButton>False</ShowEnableButton>')
v('   <Collapsed>False</Collapsed>')
# Music modes live in a nested frame inside the Looks solo frame (so they stay exclusive with the looks).
# Its Submaster slider "Bass-Pump" (widget 35) is driven by the bass-pump service on the Pi
# (QLC+/generator/bass-pump.py, live kick detection with automatic gain) and scales the intensity of
# whichever music mode runs: full brightness on every kick, dimmer between kicks and in breakdowns.
# main button of each beat mode (palette Klassik); the palette variants are 100 + 10*mode + palette
MODE_BUTTONS = [29, 30, 31, 32, 80, 81, 82, 83]
music_modes = [(f"Musik {mode}", bid, MUSIC_COLLECTIONS[0][m]) for m, (mode, bid) in enumerate(zip(MODES, MODE_BUTTONS))]
calm_modes = [("Musik-Farben (ruhig)", 33, F_MUSIK), ("Beat-Streben (ruhig)", 34, F_BEAT_STREBEN),
              ("Musikpause (automatisch)", 36, F_MUSIKPAUSE), ("Turnierlicht (Puls)", 38, F_TURNIER)]
PUMP_W = 90
VAR_W, VAR_H = BW, 44
MUSIC_FRAME_H = HDR + 2 * (BH + GAP) + (2 * len(PALETTES) - 1) * (VAR_H + GAP) + GAP

def looks_master():
    # submaster of the whole Looks frame (incl. the music modes); lowered by the bass-pump service
    # while a tournament event runs
    x, y = cell(7, 2)
    v('   <Slider Caption="Looks-Master" ID="37" WidgetStyle="Slider" InvertedAppearance="false">')
    v(f'    {window(x, y, BW, BH)}')
    v('    <SliderMode ValueDisplayStyle="Percentage">Submaster</SliderMode>')
    v('    <Level LowLimit="0" HighLimit="255" Value="255"/>')
    v('   </Slider>')
    WIDGETS["Looks-Master"] = (37, None)

def music_frame(y):
    wd = GAP + len(music_modes) * (BW + GAP)
    v(f'   <Frame Caption="Musik (Helligkeit folgt dem Bass)" ID="6">')
    v(f'    {window(GAP, y, wd, MUSIC_FRAME_H)}')
    v('    <ShowHeader>True</ShowHeader>')
    v('    <ShowEnableButton>False</ShowEnableButton>')
    v('    <Collapsed>False</Collapsed>')
    for i, (cap, bid, fid) in enumerate(music_modes):
        button(bid, cap, GAP + i * (BW + GAP), HDR, fid=fid, bg=MUSIC_BG)
        WIDGETS[cap] = (bid, fid)
    for i, (cap, bid, fid) in enumerate(calm_modes):
        button(bid, cap, GAP + i * (BW + GAP), HDR + BH + GAP, fid=fid, bg=MUSIC_BG)
        WIDGETS[cap] = (bid, fid)
    # palette variants (pressed automatically by the bass-pump service), ID 100 + 10*mode + palette
    for m, mode in enumerate(MODES):
        for p in range(1, len(PALETTES)):
            x = GAP + m * (VAR_W + GAP)
            bid = 100 + 10 * m + p
            v(f'    <Button Caption="{escape(mode)} · {PALETTES[p][0]}" ID="{bid}">')
            v(f'     {window(x, HDR + 2 * (BH + GAP) + (p - 1) * (VAR_H + GAP), VAR_W, VAR_H)}')
            v(f'     <Appearance><ForegroundColor>{argb(255, 255, 255)}</ForegroundColor>'
              f'<BackgroundColor>{argb(*[c // 2 for c in PALETTES[p][1][0]])}</BackgroundColor></Appearance>')
            v(f'     <Function ID="{MUSIC_COLLECTIONS[p][m]}"/>')
            v('     <Action>Toggle</Action>')
            v('    </Button>')
            WIDGETS[f"Musik {mode} {PALETTES[p][0]}"] = (bid, MUSIC_COLLECTIONS[p][m])
    # half-time variants for Auto-Mix Pop / Schlager
    for m, mode in enumerate(MODES):
        for p in range(len(PALETTES)):
            bid = 200 + 10 * m + p
            y0 = HDR + 2 * (BH + GAP) + (len(PALETTES) - 1 + p) * (VAR_H + GAP)
            v(f'    <Button Caption="{escape(mode)} ½ · {PALETTES[p][0]}" ID="{bid}">')
            v(f'     {window(GAP + m * (VAR_W + GAP), y0, VAR_W, VAR_H)}')
            v(f'     <Appearance><ForegroundColor>{argb(255, 255, 255)}</ForegroundColor>'
              f'<BackgroundColor>{argb(*[c // 3 for c in PALETTES[p][1][1]])}</BackgroundColor></Appearance>')
            v(f'     <Function ID="{MUSIC_COLLECTIONS_HALF[p][m]}"/>')
            v('     <Action>Toggle</Action>')
            v('    </Button>')
            WIDGETS[f"Musik {mode}{HALF} {PALETTES[p][0]}"] = (bid, MUSIC_COLLECTIONS_HALF[p][m])
    v('    <Slider Caption="Bass-Pump" ID="35" WidgetStyle="Slider" InvertedAppearance="false">')
    v(f'     {window(GAP + len(calm_modes) * (BW + GAP), HDR + BH + GAP, PUMP_W, BH)}')
    v('     <SliderMode ValueDisplayStyle="Percentage">Submaster</SliderMode>')
    v('     <Level LowLimit="0" HighLimit="255" Value="255"/>')
    v('    </Slider>')
    v('   </Frame>')
    WIDGETS["Bass-Pump"] = (35, None)

lw, lh = grid_frame("SoloFrame", 1, "Looks (immer nur einer aktiv)", 10, 10, 8, looks, solo=True,
                    extra_height=MUSIC_FRAME_H + GAP, inner=lambda y: (looks_master(), music_frame(y)))
sw, sh = grid_frame("SoloFrame", 2, "MiniSpider Bewegung", 10 + lw + 10, 10, 2, spider, solo=True)
ew, eh = grid_frame("Frame", 3, "Extras", 10 + lw + 10, 10 + sh + 10, 3, extras)
fw, fh = grid_frame("Frame", 7, "Nebel", 10 + lw + 10, 10 + sh + 10 + eh + 10, 2, fog)
tw, th = grid_frame("Frame", 8, "Beerpong-Turnier", 10 + lw + 10 + fw + 10, 10 + sh + 10 + eh + 10, 2, tournament)
gw, gh = grid_frame("Frame", 9, "Spiel-Timer", 10 + lw + 10 + fw + 10 + tw + 10, 10 + sh + 10 + eh + 10, 2, game_timer)

# Master sliders
ms_x = 10 + lw + 10 + max(sw, ew) + 10
ms_h = sh + 10 + eh
frame_open("Frame", 4, "Master", ms_x, 10, 2 * 100 + 3 * GAP, ms_h)
for i, (wid_, cap, mode, chans) in enumerate([(60, "Grand Master", "GrandMaster", []),
                                              (61, "Spider Dimmer", "Level", [(fx, SP_DIM) for fx in SPIDERS])]):
    v(f'   <Slider Caption="{cap}" ID="{wid_}" WidgetStyle="Slider" InvertedAppearance="false">')
    v(f'    {window(GAP + i * (100 + GAP), HDR, 100, ms_h - HDR - GAP)}')
    v(f'    <SliderMode ValueDisplayStyle="Percentage">{mode}</SliderMode>')
    v('    <Level LowLimit="0" HighLimit="255" Value="255">')
    for fx, ch in chans:
        v(f'     <Channel Fixture="{fx}">{ch}</Channel>')
    v('    </Level>')
    v('   </Slider>')
    WIDGETS[cap] = (wid_, None)
v('  </Frame>')

# Music: the audio beat tracker (BeatGenerator "Audio") steps the music chasers; Audio Triggers only shows levels
mu_y = 10 + max(lh, ms_h, sh + 10 + eh + 10 + max(fh, th, gh)) + 10
AT_W, CL_W, SD_W, MU_H = 380, 280, 220, 280
frame_open("Frame", 5, "Musik", 10, mu_y, GAP + AT_W + 2 * (GAP + CL_W) + GAP + SD_W + GAP, HDR + MU_H + GAP)
v('   <AudioTriggers BarsNumber="5" Caption="Audio Triggers" ID="70">')
v(f'    {window(GAP, HDR, AT_W, MU_H)}')
v('   </AudioTriggers>')
for n, (wid_, cap, fid) in enumerate([(71, "Musik-Farben (Beat)", F_MUSIK), (72, "Beat-Streben (Beat)", F_BEAT_STREBEN)]):
    v(f'   <CueList Caption="{cap}" ID="{wid_}">')
    v(f'    {window(GAP + AT_W + GAP + n * (CL_W + GAP), HDR, CL_W, MU_H)}')
    v(f'    <Chaser>{fid}</Chaser>')
    v('    <NextPrevBehavior>3</NextPrevBehavior>')
    v('   </CueList>')
v('   <SpeedDial Caption="Tempo (Tap)" ID="73">')
v(f'    {window(GAP + AT_W + 2 * (GAP + CL_W) + GAP, HDR, SD_W, MU_H)}')
v(f'    <Visibility>{2 | 4 | 128 | 512}</Visibility>')
v('    <Time>500</Time>')
v('    <AbsoluteValue Minimum="0" Maximum="10000"/>')
# SpeedMultiplier: None=0, 1/16=2, 1/8=3, 1/4=4, 1/2=5, 1=6, 2=7, 4=8
for fid, dur in [(F_FARBWECHSEL, 8), (F_REGENBOGEN, 4), (F_PLASMA, 4), (F_WELLE_LAENGS, 6), (F_WELLE_FIRST, 3),
                 (F_STREBEN_LAUF, 6), (F_STREBEN_WECHSEL, 6), (F_STREBEN_FARBEN, 8), (F_SP_KREUZ, 7), (F_SP_FAECHER, 8)]:
    v(f'    <Function FadeIn="0" FadeOut="0" Duration="{dur}">{fid}</Function>')
v('   </SpeedDial>')
v('  </Frame>')
WIDGETS["Audio Triggers"] = (70, None)
WIDGETS["Musik-Farben Cue List"] = (71, F_MUSIK)
WIDGETS["Beat-Streben Cue List"] = (72, F_BEAT_STREBEN)
WIDGETS["Tempo"] = (73, None)
v('  </Frame>')
v(' </VirtualConsole>')

# ---------------------------------------------------------------- assemble
w('<?xml version="1.0" encoding="UTF-8"?>')
w('<!DOCTYPE Workspace>')
w('<Workspace xmlns="http://www.qlcplus.org/Workspace" CurrentWindow="FixtureManager">')
w(' <Creator>')
w('  <Name>Q Light Controller Plus</Name>')
w('  <Version>5.3.1</Version>')
w('  <Author>svenguthe</Author>')
w(' </Creator>')
w(' <Engine>')
w('  <InputOutputMap>')
w('   <BeatGenerator BeatType="Audio" BPM="0"/>')
w('   <Universe Name="Universe 1" ID="0">')
w('    <Input Plugin="OSC" Name="127.0.0.1" UID="127.0.0.1" Line="0"/>')
# Art-Net copy of the universe to the Pi itself, read by dmx-stream.py for the live page (:8080)
w('    <Output Plugin="ArtNet" Name="127.0.0.1" UID="127.0.0.1" Line="0">')
w('     <PluginParameters outputIP="127.0.0.1" transmitMode="Full"/>')
w('    </Output>')
# second output: the real fixtures through the USB-DMX interface (FTDI FT232R, the only DMX USB line). It works in
# the "Open TX" mode (tested 2026-12-19: with "Pro RX/TX" the fixtures received no DMX); the type is pinned per serial
# number in the QLC+ settings (qlcftdi/typemap, see docs/hardware.md).
w('    <Output Plugin="DMX USB" Line="0"/>')
w('   </Universe>')
w('  </InputOutputMap>')
for fid, (man, model, mode, name, a, ch) in enumerate(fixtures):
    w('  <Fixture>')
    w(f'   <Manufacturer>{man}</Manufacturer>')
    w(f'   <Model>{model}</Model>')
    w(f'   <Mode>{mode}</Mode>')
    w(f'   <ID>{fid}</ID>')
    w(f'   <Name>{escape(name)}</Name>')
    w('   <Universe>0</Universe>')
    w(f'   <Address>{a}</Address>')
    w(f'   <Channels>{ch}</Channels>')
    if fid in BARS:
        w(f'   <Modifier Channel="{BAR_DIMMER}" Name="Always Full"/>')
    w('  </Fixture>')

def group(gid, name, heads, size):
    """heads: [(x, y, fixture, head)]"""
    w(f'  <FixtureGroup ID="{gid}">')
    w(f'   <Name>{escape(name)}</Name>')
    w(f'   <Size X="{size[0]}" Y="{size[1]}"/>')
    for x, y, fx, h in heads:
        w(f'   <Head X="{x}" Y="{y}" Fixture="{fx}">{h}</Head>')
    w('  </FixtureGroup>')

# Group 0 "Zelt": column 0 = front spider, 1..3 = struts, 4 = back spider.
# Rows: left bar segment 1..8 = eave -> ridge (rows 0..7), right bar segment 1..8 = eave -> ridge (rows 15..8).
zelt = []
for k, (left, right) in enumerate(STRUTS):
    zelt += [(k + 1, h, left, h) for h in range(8)]
    zelt += [(k + 1, 15 - h, right, h) for h in range(8)]
for col, fx in ((0, SPIDERS[0]), (4, SPIDERS[1])):
    zelt += [(col, 7, fx, 0), (col, 8, fx, 1)]
group(0, "Zelt (längs x quer)", zelt, (5, 16))
group(1, "MiniSpider", [(x, 0, fx, h) for x, (fx, h) in enumerate((fx, h) for fx in SPIDERS for h in range(2))], (4, 1))
all_px = [(fx, h) for fx in BARS for h in range(8)] + [(fx, h) for fx in SPIDERS for h in range(2)]
group(2, "Alle Pixel", [(x, 0, fx, h) for x, (fx, h) in enumerate(all_px)], (len(all_px), 1))

for f in functions:
    w(f.replace("\n", "\n "))

# Stage layout (millimetres, top view): X = tent length (12 m), Z = tent width (5 m), Y = height.
# Stored positions are the top-left corner of the unrotated item, so subtract half the footprint.
BAR_W, BAR_D, SP_W, SP_D = 1000, 70, 280, 160
STRUT_X = [3000, 6000, 9000]
w('  <Monitor DisplayMode="0" ShowLabels="1">')
w('   <Grid Width="12" Height="4" Depth="5" Units="0" POV="1"/>')
w('   <StageItem>0</StageItem>')
for (left, right), sx in zip(STRUTS, STRUT_X):
    for fx, cz in ((left, 1250), (right, 3750)):
        w(f'   <FxItem ID="{fx}" XPos="{sx - BAR_W // 2}" YPos="2500" ZPos="{cz - BAR_D // 2}" YRot="90"/>')
for fx, cx, rot in ((SPIDERS[0], 300, 90), (SPIDERS[1], 11700, 270)):
    w(f'   <FxItem ID="{fx}" XPos="{cx - SP_W // 2}" YPos="1500" ZPos="{2500 - SP_D // 2}" YRot="{rot}"/>')
FOG_W, FOG_D = 290, 450   # fog machine on the floor in the middle of the tent
w(f'   <FxItem ID="{FOG}" XPos="{6000 - FOG_W // 2}" YPos="0" ZPos="{2500 - FOG_D // 2}"/>')
w('  </Monitor>')
w(' </Engine>')
out.extend(vc)
w('</Workspace>')

sys.stdout.write("\n".join(out) + "\n")

if len(sys.argv) > 1:
    with open(sys.argv[1], "w") as fh:
        json.dump(WIDGETS, fh, ensure_ascii=False, indent=1)
