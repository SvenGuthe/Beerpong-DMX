#!/usr/bin/env python3
"""Build a Companion 5 import file with the show buttons on one page (5 x 7 grid: light, game timer column, Spotify block)."""
import copy
import json
import os
import secrets
import string
import sys

src, dst = sys.argv[1], sys.argv[2]
cfg = json.load(open(src))
conn_id = next(k for k, v in cfg["instances"].items() if v["moduleId"] == "massimo-callegari-qlcplus")
var_prefix = cfg["instances"][conn_id]["label"]
# Spotify connection (module spotify-remote): volume and skip for the music; the device is taken over by the
# trigger "Spotify-Gerät übernehmen" (writes the currently playing device into the connection every 20 s)
sp_id = next((k for k, v in cfg["instances"].items() if v["moduleId"] == "spotify-remote"), None)
sp_label = cfg["instances"][sp_id]["label"] if sp_id else None

def nid():
    alphabet = string.ascii_letters + string.digits + "_-"
    return "".join(secrets.choice(alphabet) for _ in range(21))

def prop(value, expr=False):
    return {"value": value, "isExpression": expr}

def rgbint(r, g, b):
    return (r << 16) | (g << 8) | b

def action(widget, value):
    return {"id": nid(), "definitionId": "basicWidgetValueSet", "connectionId": conn_id,
            "options": {"widgetID": prop(str(widget)), "value": prop(value)},
            "upgradeIndex": -1, "type": "action"}

def sp_action(definition, **options):
    return {"id": nid(), "definitionId": definition, "connectionId": sp_id,
            "options": {k: prop(v) for k, v in options.items()}, "upgradeIndex": -1, "type": "action"}

def button(text, bg, down, up=(), func=None, text_expr=None):
    """bg: (r,g,b). If func is set, the background is full colour while the QLC+ function runs, dimmed otherwise."""
    on = rgbint(*bg)
    off = rgbint(*(c // 4 for c in bg))
    funcs = func if isinstance(func, (list, tuple)) else [func]
    running = " || ".join(f"$({var_prefix}:Function{f}) == 'Running'" for f in funcs)
    color = prop(f"({running}) ? {on} : {off}", True) if func is not None else prop(on)
    light = (0.299 * bg[0] + 0.587 * bg[1] + 0.114 * bg[2]) > 150
    text_color = prop(f"({running}) ? {0 if light else 0xFFFFFF} : {0xFFFFFF}", True) \
        if func is not None else prop(0 if light else 0xFFFFFF)
    box = {"id": "box0", "name": "Background", "usage": "auto", "type": "box", "pinnedProperties": ["color"],
           "enabled": prop(True), "opacity": prop(100), "x": prop(0), "y": prop(0), "width": prop(100),
           "height": prop(100), "rotation": prop(0), "color": color, "cornerRadius": prop(0),
           "borderWidth": prop(0), "borderColor": prop(0), "borderPosition": prop("inside")}
    txt = {"id": "text0", "name": "Text", "usage": "auto", "type": "text",
           "pinnedProperties": ["text", "fontsize", "fontsizeAllowShrink", "color", "halign", "valign"],
           "enabled": prop(True), "opacity": prop(100), "x": prop(0), "y": prop(0), "width": prop(100),
           "height": prop(100), "rotation": prop(0),
           "text": prop(text_expr, True) if text_expr else prop(text), "color": text_color,
           "halign": prop("center"), "valign": prop("center"), "fontsize": prop(100),
           "fontsizeAllowShrink": prop(True), "font": prop("companion-sans"), "weight": prop("bold"),
           "styles": prop([]), "outlineColor": prop(4278190080)}
    canvas = {"id": "canvas", "name": "Canvas", "usage": "auto", "type": "canvas",
              "decoration": prop("default"), "showStatusIcons": prop("default")}
    return {"type": "button-layered", "style": {"layers": [canvas, box, txt]},
            "options": {"stepProgression": "auto", "stepExpression": "", "rotaryActions": False,
                        "canModifyStyleInApis": False, "notes": ""},
            "feedbacks": [],
            "steps": {"0": {"action_sets": {"down": list(down), "up": list(up)}, "options": {"runWhileHeld": []}}},
            "localVariables": []}

# QLC+ virtual console widget IDs / function IDs (see mkshow.py)
AUDIO = 70
def look(name, wid, fid, bg):
    return button(name, bg, [action(wid, 255)], func=fid)

# music mode collections of all palettes, from the widgets.json written by mkshow.py
WIDGETS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "widgets.json")))
MODES = ["Pulse", "Jagd", "Links/Rechts", "Welle", "Funkeln", "Diagonal", "Atmen", "Gewitter"]
PALETTE_NAMES = ["Feuer", "Eis", "Neon"]
ALL_PALETTES = ["Klassik"] + PALETTE_NAMES
# every animation exists normal (DnB, all palettes) and in half time (Pop/Schlager, "Musik <mode> ½ <palette>")
HALF_FUNCS = {m: [WIDGETS[f"Musik {m} ½ {p}"][1] for p in ALL_PALETTES] for m in MODES}
PALETTE_FUNCS = {WIDGETS[f"Musik {m}"][1]: [WIDGETS[f"Musik {m}"][1]] + [WIDGETS[f"Musik {m} {p}"][1] for p in PALETTE_NAMES]
                 + HALF_FUNCS[m] for m in MODES}
MODE = {m: WIDGETS[f"Musik {m}"] for m in MODES}   # name -> (widget id, function id)
AUTO_MIX = WIDGETS["Auto-Mix"]

def music(name, wid, fid, bg):
    # enable audio capture, then toggle the music chaser
    return button(name, bg, [action(AUDIO, 1), action(wid, 255)], func=PALETTE_FUNCS.get(fid, fid))

STRUT = (0, 150, 180)
SPIDER = (40, 100, 200)
PURPLE = (200, 0, 200)
DNB = (255, 0, 120)

def hold(name, wid, fid, bg):
    # toggle on press and again on release = active only while held
    return button(name, bg, [action(wid, 255)], [action(wid, 0)], func=fid)

def mode(name, caption):
    wid, fid = MODE[name]
    return music(caption, wid, fid, DNB)

def auto_mix(genre="DnB"):
    wid, fid = AUTO_MIX if genre == "DnB" else WIDGETS[f"Auto-Mix {genre}"]
    bg = {"DnB": (255, 0, 120), "Pop": (0, 170, 255), "Schlager": (255, 200, 0)}[genre]
    return button(f"AUTO MIX\n{genre}", bg, [action(AUDIO, 1), action(wid, 255)], func=fid)

def running(fids):
    return " || ".join(f"$({var_prefix}:Function{f}) == 'Running'" for f in fids)

def momentary(text, wid, bg, text_expr=None):
    # Flash buttons in QLC+: pressed while held; the bass-pump service reacts to the press
    return button(text, bg, [action(AUDIO, 1), action(wid, 255)], [action(wid, 0)], text_expr=text_expr)

def name_expr(title, names_funcs):
    """Expression: title + newline + the name whose functions are running (or a dash)."""
    expr = "'–'"
    for name, fids in reversed(names_funcs):
        expr = f"(({running(fids)}) ? '{name}' : {expr})"
    return f"concat('{title}\\n', {expr})"

def stop_all():
    return button("Alles\naus", (170, 0, 0), [action(52, 255)])

def blackout():
    return button("Black-\nout", (90, 90, 90), [action(51, 255)])

NEXT_PAGE = {"type": "pageup"}

ANIM = WIDGETS["Animation ›"][0]
COLS = WIDGETS["Farben ›"][0]
FOG_HOLD = WIDGETS["Nebel (halten)"][0]
FOG_AUTO = WIDGETS["Nebel Auto"]
anim_names = [(m, PALETTE_FUNCS[MODE[m][1]]) for m in MODES]
pal_names = [("Klassik", [MODE[m][1] for m in MODES] + [WIDGETS[f"Musik {m} ½ Klassik"][1] for m in MODES])] + \
    [(p, [WIDGETS[f"Musik {m} {p}"][1] for m in MODES] + [WIDGETS[f"Musik {m} ½ {p}"][1] for m in MODES]) for p in PALETTE_NAMES]
FOG_BG = (150, 150, 175)

WARM = (255, 175, 90)
def same_cup(): return look("SAME\nCUP!", *WIDGETS["SAME CUP!"], (230, 0, 0))
def sieg(): return look("SIEG!", *WIDGETS["SIEG!"], (255, 170, 0))
def fog_hold(): return button("Nebel\n(halten)", FOG_BG, [action(FOG_HOLD, 255)], [action(FOG_HOLD, 0)])
def fog_auto(): return look("Nebel\nAuto", FOG_AUTO[0], FOG_AUTO[1], FOG_BG)
def einlauf(n, name, bg): return music(f"Einlauf\n{name}", *WIDGETS[f"Einlauf {n} {name}"], bg)

# Game timer: the buttons press the momentary QLC+ buttons of the "Spiel-Timer" frame, the game-timer service on the
# Pi reacts and writes the time left into the custom variables timer / timer_state / timer_hint.
TIMER_VARS = {"timer": ("Spiel-Timer: Restzeit (mm:ss) bzw. 3/2/1/GO", "10:00"),
              "timer_state": ("Spiel-Timer: ready, countdown, running, paused, finished", "ready"),
              "timer_hint": ("Spiel-Timer: was der Timer-Knopf als Nächstes tut", "GO")}
TIMER_COLOURS = {"running": (0, 150, 40), "paused": (210, 130, 0), "finished": (210, 0, 0), "countdown": (255, 100, 0)}

def timer_button(text, wid, bg, text_expr=None, state_colours=False):
    b = button(text, bg, [action(wid, 255)], [action(wid, 0)], text_expr=text_expr)
    if state_colours:
        expr = str(rgbint(*bg))
        for state, col in TIMER_COLOURS.items():
            expr = f"($(custom:timer_state) == '{state}' ? {rgbint(*col)} : {expr})"
        b["style"]["layers"][1]["color"] = prop(expr, True)
        b["style"]["layers"][2]["color"] = prop(0xFFFFFF)
    return b

SPOTIFY = (30, 185, 84)
SP_DARK = (20, 70, 35)
MUSIC_VARS = {"music_vol": ("Spotify: Lautstärke vor dem Ausblenden", "70"),
              "music_duck_vol": ("Spotify: Lautstärke vor der Ansage", "70"),
              "music_duck": ("Spotify: Ansage aktiv (1) / aus (0)", "0")}

def sp(var):
    return f"$({sp_label}:{var})"

def set_var(name, expr):
    return {"id": nid(), "definitionId": "custom_variable_set_value", "connectionId": "internal",
            "options": {"name": prop(name), "value": prop(expr, True)}, "upgradeIndex": -1, "type": "action"}

def coloured(b, colour_expr, text_colour=0xFFFFFF):
    b["style"]["layers"][1]["color"] = prop(colour_expr, True)
    b["style"]["layers"][2]["color"] = prop(text_colour)
    return b

PLAYING = f"({sp('isPlaying')} == true || {sp('isPlaying')} == 'true')"
PLAY_OPTS = dict(fadeOut=False, fadeIn=False, startVolume="0", targetVolume="85", fadeDurationMs=3000)

def music_volume(direction):
    word, definition, key = ("Leiser", "volumeDown", "volumeDownAmount") if direction < 0 else \
        ("Lauter", "volumeUp", "volumeUpAmount")
    return button(word, SPOTIFY, [sp_action(definition, **{key: "10"})],
                  text_expr=f"concat('{word}\\n', {sp('volume')}, ' %')")

def music_skip():
    return button("Nächster\nSong ›", SPOTIFY, [sp_action("skip")])

def music_previous():
    return button("‹ Song\nzurück", SPOTIFY, [sp_action("previous")])

def music_info():
    # title, artist and time left; pressing takes over the device that is playing right now
    return button("Song", SP_DARK, [sp_action("activeDeviceToConfig")],
                  text_expr=f"concat({sp('songName')}, '\\n', {sp('artistName')}, '\\n-', substr({sp('songTimeRemaining')}, 3))")

def music_play_pause():
    b = button("Play/Pause", SPOTIFY, [sp_action("play/pause", **PLAY_OPTS)],
               text_expr=f"({PLAYING} ? 'Pause' : 'Play')")
    return coloured(b, f"({PLAYING} ? {rgbint(*SPOTIFY)} : {rgbint(*SP_DARK)})")

def music_fade():
    # fade out over 3 s and pause / play and fade back in to the volume from before
    opts = dict(PLAY_OPTS, fadeOut=True, fadeIn=True, targetVolume="$(custom:music_vol)")
    b = button("Ausblenden", SPOTIFY, [set_var("music_vol", f"{PLAYING} ? {sp('volume')} : $(custom:music_vol)"),
                                      sp_action("play/pause", **opts)],
               text_expr=f"({PLAYING} ? 'Musik\\nausblenden' : 'Musik\\neinblenden')")
    return coloured(b, f"({PLAYING} ? {rgbint(*SPOTIFY)} : {rgbint(150, 110, 0)})")

def music_duck():
    # announcement: music down to 20 % (1 s), second press back to the volume from before (1.5 s)
    b = button("Ansage", SPOTIFY, [set_var("music_duck_vol", sp("volume")), set_var("music_duck", "1"),
                                  sp_action("fadeVolume", targetVolume="20", fadeDurationMs=1000)],
               text_expr="($(custom:music_duck) == 1 ? 'Ansage\\nläuft' : 'Ansage\\n(Musik leise)')")
    b["steps"]["1"] = {"action_sets": {"down": [set_var("music_duck", "0"),
                                                sp_action("fadeVolume", targetVolume="$(custom:music_duck_vol)",
                                                          fadeDurationMs=1500)], "up": []},
                       "options": {"runWhileHeld": []}}
    return coloured(b, f"($(custom:music_duck) == 1 ? {rgbint(230, 140, 0)} : {rgbint(*SPOTIFY)})")

def music_mute():
    b = button("Stumm", SPOTIFY, [sp_action("muteToggle")],
               text_expr=f"({sp('volume')} == 0 ? 'Ton\\nwieder an' : 'Stumm')")
    return coloured(b, f"({sp('volume')} == 0 ? {rgbint(200, 0, 0)} : {rgbint(*SPOTIFY)})")

def music_shuffle():
    on = f"({sp('isShuffle')} == true || {sp('isShuffle')} == 'true')"
    b = button("Shuffle", SPOTIFY, [sp_action("shuffleToggle")], text_expr=f"({on} ? 'Shuffle\\nAN' : 'Shuffle\\naus')")
    return coloured(b, f"({on} ? {rgbint(*SPOTIFY)} : {rgbint(*SP_DARK)})")

def timer_main():
    return timer_button("TIMER", WIDGETS["Timer Go / Pause"][0], (0, 80, 170),
                        text_expr="concat($(custom:timer), '\\n', $(custom:timer_hint))", state_colours=True)

# One page for a tablet (emulator with 5 rows x 7 columns), grouped by topic:
#   row 1 party / Auto-Mix, row 2 tournament + effects, row 3 walk-ins + atmosphere, row 4 song info, fade,
#   announcement + basics, row 5 Spotify; last column game timer (time / Go / Pause, +1, -1, Reset)
ROWS_N, COLS_N = 5, 7
pages_layout = {
    "Fest": [
        [auto_mix("DnB"), auto_mix("Pop"), auto_mix("Schlager"),
         momentary("Animation ›", ANIM, (255, 140, 0), name_expr("Animation ›", anim_names)),
         momentary("Farben ›", COLS, (0, 150, 255), name_expr("Farben ›", pal_names)),
         hold("DROP\n(halten)", 53, 95, (255, 255, 255)), timer_main()],
        [look("Turnier\nPuls", *WIDGETS["Turnierlicht (Puls)"], WARM), look("Turnier\nruhig", *WIDGETS["Turnierlicht (ruhig)"], WARM),
         same_cup(), sieg(), hold("Strobe\n(halten)", 50, 15, (200, 200, 200)), fog_hold(),
         timer_button("Timer\n+1 Min", WIDGETS["Timer +1 Min"][0], (60, 60, 120))],
        [einlauf(1, "Gladiator", (200, 40, 0)), einlauf(2, "Eiskalt", (40, 90, 255)),
         einlauf(3, "Feuer", (255, 90, 0)), einlauf(4, "Champion", (150, 0, 255)),
         look("Ambi-\nente", 20, 48, (190, 110, 40)), fog_auto(),
         timer_button("Timer\n-1 Min", WIDGETS["Timer -1 Min"][0], (60, 60, 120))],
        [music_info(), music_fade(), music_duck(), look("Arbeits-\nlicht", 18, 8, (255, 255, 255)), blackout(), stop_all(),
         timer_button("Timer\nReset", WIDGETS["Timer Reset"][0], (90, 90, 90))],
        [music_previous(), music_play_pause(), music_skip(), music_volume(-1), music_volume(+1), music_mute(),
         music_shuffle()],
    ],
}

# emulator surface: 4 x 6 buttons, always on the single page
emu = cfg.get("surfaces", {}).get("emulator:streamdeck")
if emu:
    emu["config"].update(emulator_rows=ROWS_N, emulator_columns=COLS_N)
    emu["gridSize"] = {"columns": COLS_N, "rows": ROWS_N}
    emu.setdefault("layout", {})["controls"] = {f"{r}/{c}": {"row": r, "column": c}
                                               for r in range(ROWS_N) for c in range(COLS_N)}
    emu["groupConfig"].update(page=1, last_page=1, startup_page=1, use_last_page=False)

cfg["custom_variables"] = {name: {"description": desc, "defaultValue": default, "persistCurrentValue": False,
                                  "sortOrder": i} for i, (name, (desc, default)) in enumerate({**TIMER_VARS, **MUSIC_VARS}.items())}

first = cfg["pages"]["1"]
pages = {}
for n, (name, grid) in enumerate(pages_layout.items(), start=1):
    page = copy.deepcopy(first) if n == 1 else {"id": nid(), "pageVariables": []}
    page["name"] = name
    page["controls"] = {str(r): {str(c): copy.deepcopy(grid[r][c]) for c in range(len(grid[r])) if grid[r][c] is not None}
                        for r in range(len(grid))}
    page["gridSize"] = {"minColumn": 0, "maxColumn": 7, "minRow": 0, "maxRow": 4}
    pages[str(n)] = page
cfg["pages"] = pages

out = {k: copy.deepcopy(v) for k, v in cfg.items()}
json.dump(out, open(dst, "w"), ensure_ascii=False, indent="\t")
print("connection", conn_id, "->", dst)
