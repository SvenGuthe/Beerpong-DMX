#!/usr/bin/env python3
"""Game timer for the beer pong tournament (QLC+ / Companion / Zelt-Licht Live).

  - game time (default 10 min) set with -1 / +1 min (or exact in the Zelt-Licht Live page)
  - "Go": countdown "3, 2, 1, Go!" (voice + light animation), then the game time runs
  - announcements with gong at 3 minutes and 1 minute left (+ short light hint)
  - the last 10 seconds are counted down (voice + light animation), then "Die Zeit ist abgelaufen!" with a
    buzzer and a light animation
  - pause / continue and reset at any time

Control: web socket :8082 (Zelt-Licht Live page, JSON commands), the QLC+ virtual console buttons of the
"Spiel-Timer" frame (96 Go/Pause, 97 Reset, 98 +1 min, 99 -1 min; Companion presses the same buttons).
Display: state broadcast on the web socket and the Companion custom variables timer / timer_state / timer_hint.
Light: QLC+ functions of mkshow.py started/stopped via the QLC+ web socket API (the bass-pump service pulls the
"Looks-Master" down while they run). Sound: WAV clips (mktimer-audio.py) played on the default PipeWire sink
(Behringer UCA222 -> cinch -> DJ mixer).
"""
import asyncio
import json
import math
import os
import time
import urllib.parse
import urllib.request

import websockets

WS_PORT = 8082
QLC_URL = "ws://127.0.0.1:9999/qlcplusWS"
COMPANION = "http://127.0.0.1:8000/api/custom-variable/{}/value?value={}"
BASE = os.path.expanduser("~/QLC+/timer")
AUDIO = os.path.join(BASE, "audio")
SETTINGS = os.path.join(BASE, "settings.json")
LOG_FILE = os.path.expanduser("~/QLC+/bass-pump.log")      # shown in the Zelt-Licht Live log panel

# QLC+ virtual console buttons (Flash) of the "Spiel-Timer" frame and the light functions (see mkshow.py)
BTN_GO, BTN_RESET, BTN_PLUS, BTN_MINUS = 96, 97, 98, 99
F_COUNTDOWN, F_HINT, F_LAST10, F_END = 960, 961, 962, 963
LIGHTS = (F_COUNTDOWN, F_HINT, F_LAST10, F_END)

DEFAULT_S = 600
MIN_S, MAX_S = 30, 60 * 60
ANNOUNCE = {180: "min3", 60: "min1"}                          # seconds left -> clip
ANNOUNCE_TEXT = {180: "Noch 3 Minuten", 60: "Noch 1 Minute"}


def log(*args):
    line = time.strftime("%H:%M:%S ") + "Timer: " + " ".join(str(a) for a in args)
    print(line, flush=True)
    try:
        with open(LOG_FILE, "a") as fh:
            fh.write(line + "\n")
    except OSError:
        pass


def fmt(seconds):
    s = max(0, math.ceil(seconds - 1e-6))
    return f"{s // 60:02d}:{s % 60:02d}"


class Timer:
    def __init__(self):
        self.duration, self.sound = DEFAULT_S, True
        try:
            with open(SETTINGS) as fh:
                st = json.load(fh)
            self.duration = int(min(max(st.get("duration", DEFAULT_S), MIN_S), MAX_S))
            self.sound = bool(st.get("sound", True))
        except (OSError, ValueError):
            pass
        self.state = "ready"          # ready, countdown, running, paused, finished
        self.remaining = float(self.duration)
        self.end_at = None            # monotonic end time while running
        self.cd_start = None          # monotonic start of the countdown
        self.cd_step = 0
        self.last_rem = self.remaining
        self.finished_at = None
        self.toast = None             # (id, text, monotonic time) of the last announcement for the page
        self.toast_id = 0
        self.clients = set()
        self.qlc = None
        self.procs = set()
        self.companion_last = {}

    # ------------------------------------------------------------ helpers
    def save(self):
        try:
            with open(SETTINGS, "w") as fh:
                json.dump({"duration": self.duration, "sound": self.sound}, fh)
        except OSError as exc:
            log("cannot save settings:", exc)

    def now_remaining(self):
        if self.state == "running":
            return max(0.0, self.end_at - time.monotonic())
        return self.remaining

    def play(self, clip):
        if not self.sound:
            return
        path = os.path.join(AUDIO, f"{clip}.wav")
        asyncio.get_running_loop().create_task(self._play(path))

    async def _play(self, path):
        try:
            proc = await asyncio.create_subprocess_exec("pw-play", path, stdout=asyncio.subprocess.DEVNULL,
                                                        stderr=asyncio.subprocess.DEVNULL)
        except OSError as exc:
            log("sound failed:", exc)
            return
        self.procs.add(proc)
        try:
            await proc.wait()
        finally:
            self.procs.discard(proc)

    def stop_sound(self):
        for proc in list(self.procs):
            try:
                proc.kill()
            except ProcessLookupError:
                pass

    async def light(self, fid, on):
        if self.qlc is not None:
            try:
                await self.qlc.send(f"QLC+API|setFunctionStatus|{fid}|{1 if on else 0}")
            except Exception:
                pass

    async def lights_off(self, keep=()):
        for fid in LIGHTS:
            if fid not in keep:
                await self.light(fid, False)

    def show_toast(self, text):
        self.toast_id += 1
        self.toast = (self.toast_id, text, time.monotonic())

    # ------------------------------------------------------------ commands
    async def command(self, cmd, value=None, source="?"):
        st = self.state
        if cmd == "toggle":           # Go / Pause / Weiter on one button (QLC+, Companion)
            cmd = {"ready": "go", "finished": "go", "running": "pause", "paused": "go"}.get(st)
            if cmd is None:
                return
        if cmd == "go":
            if st in ("ready", "finished"):
                if st == "finished":
                    self.remaining = float(self.duration)
                await self.lights_off()
                self.state, self.cd_start, self.cd_step = "countdown", time.monotonic(), 0
                self.toast = None
                log(f"Go ({fmt(self.remaining)}) via {source} -> countdown 3, 2, 1")
            elif st == "paused":
                self.state = "running"
                self.end_at = time.monotonic() + self.remaining
                self.last_rem = self.remaining
                self.play("weiter")
                log(f"weiter bei {fmt(self.remaining)} via {source}")
        elif cmd == "pause":
            if st == "running":
                self.remaining = self.now_remaining()
                self.state = "paused"
                await self.lights_off()
                self.stop_sound()
                self.play("pause")
                log(f"Pause bei {fmt(self.remaining)} via {source}")
            elif st == "countdown":           # abort the countdown
                self.state = "ready"
                await self.lights_off()
                self.stop_sound()
                log(f"countdown abgebrochen via {source}")
        elif cmd == "reset":
            self.stop_sound()
            await self.lights_off()
            self.state, self.remaining, self.toast = "ready", float(self.duration), None
            log(f"Reset auf {fmt(self.duration)} via {source}")
        elif cmd in ("add", "set"):
            delta = float(value or 0)
            if st in ("ready", "finished", "countdown"):
                new = delta if cmd == "set" else self.duration + delta
                self.duration = int(min(max(round(new), MIN_S), MAX_S))
                self.save()
                if st != "countdown":
                    self.state, self.remaining, self.toast = "ready", float(self.duration), None
                else:
                    self.remaining = float(self.duration)
                log(f"Spielzeit {fmt(self.duration)} via {source}")
            else:                             # running / paused: only change the time left of this game
                rem = self.now_remaining()
                new = min(max(delta if cmd == "set" else rem + delta, 5.0), MAX_S)
                if st == "running":
                    self.end_at = time.monotonic() + new
                    self.last_rem = new        # no announcements for the skipped time
                else:
                    self.remaining = new
                if new > 10.5:
                    await self.light(F_LAST10, False)
                log(f"Restzeit {fmt(rem)} -> {fmt(new)} via {source}")
        elif cmd == "sound":
            self.sound = bool(value)
            self.save()
            if not self.sound:
                self.stop_sound()
            log("Ton", "an" if self.sound else "aus", "via", source)
        await self.broadcast()

    # ------------------------------------------------------------ clock
    async def tick(self):
        st = self.state
        if st == "countdown":
            el = time.monotonic() - self.cd_start
            while self.cd_step < 4 and el >= self.cd_step:
                step = self.cd_step
                self.cd_step += 1
                if el - step > 0.5:           # late (e.g. paused loop): skip silently
                    continue
                if step == 0:
                    await self.light(F_COUNTDOWN, True)
                self.play(("cd3", "cd2", "cd1", "go")[step])
            if el >= 3.0:
                self.state = "running"
                self.end_at = self.cd_start + 3.0 + self.remaining
                self.last_rem = self.remaining
                log(f"los! {fmt(self.remaining)}")
                await self.broadcast()
        elif st == "running":
            rem = self.now_remaining()
            prev, self.last_rem = self.last_rem, rem
            for mark, clip in ANNOUNCE.items():
                if prev > mark >= rem:
                    self.play(clip)
                    self.show_toast(ANNOUNCE_TEXT[mark])
                    await self.light(F_HINT, True)
                    log(ANNOUNCE_TEXT[mark])
            crossed = [n for n in range(10, 0, -1) if prev > n >= rem]
            if crossed:
                n = crossed[-1]
                if n == 10:
                    await self.lights_off()
                    await self.light(F_LAST10, True)
                self.play(f"n{n}")
            if rem <= 0.0:
                self.state, self.remaining, self.finished_at = "finished", 0.0, time.monotonic()
                await self.light(F_LAST10, False)
                await self.light(F_HINT, False)
                await self.light(F_END, True)
                self.play("end")
                self.show_toast("Zeit abgelaufen!")
                log("Zeit abgelaufen!")
                await self.broadcast()

    def snapshot(self):
        rem = self.now_remaining()
        cd = None
        if self.state == "countdown":
            el = time.monotonic() - self.cd_start
            cd = ("3", "2", "1", "GO")[min(3, int(el))]
        return {"state": self.state, "remaining": round(rem, 2), "display": fmt(rem), "duration": self.duration,
                "duration_display": fmt(self.duration), "countdown": cd, "sound": self.sound,
                "toast": {"id": self.toast[0], "text": self.toast[1], "age": round(time.monotonic() - self.toast[2], 1)}
                if self.toast else None}

    async def broadcast(self):
        snap = self.snapshot()
        if self.clients:
            websockets.broadcast(self.clients, json.dumps(snap))
        self.update_companion(snap)

    # ------------------------------------------------------------ Companion custom variables
    def update_companion(self, snap):
        hint = {"ready": "GO", "countdown": "...", "running": "Pause", "paused": "Weiter",
                "finished": "ZEIT!"}[snap["state"]]
        values = {"timer": snap["display"] if snap["state"] != "countdown" else snap["countdown"],
                  "timer_state": snap["state"], "timer_hint": hint}
        for name, val in values.items():
            if self.companion_last.get(name) != val:
                self.companion_last[name] = val
                asyncio.get_running_loop().run_in_executor(None, self._post_companion, name, val)

    def _post_companion(self, name, val):
        url = COMPANION.format(name, urllib.parse.quote(str(val)))
        try:
            urllib.request.urlopen(urllib.request.Request(url, method="POST"), timeout=2).read()
        except Exception:
            self.companion_last.pop(name, None)      # try again with the next update


timer = Timer()


async def ws_handler(ws, *_):
    timer.clients.add(ws)
    try:
        await ws.send(json.dumps(timer.snapshot()))
        async for msg in ws:
            try:
                data = json.loads(msg)
                await timer.command(str(data.get("cmd")), data.get("value"), source="Zelt-Licht Live")
            except (ValueError, AttributeError):
                pass
    except websockets.ConnectionClosed:
        pass
    finally:
        timer.clients.discard(ws)


async def qlc_client():
    """QLC+ broadcasts '<id>|BUTTON|<state>' for every VC button change (also when pressed in Companion)."""
    buttons = {BTN_GO: ("toggle", None), BTN_RESET: ("reset", None), BTN_PLUS: ("add", 60), BTN_MINUS: ("add", -60)}
    while True:
        try:
            async with websockets.connect(QLC_URL, ping_interval=None, compression=None) as ws:
                timer.qlc = ws
                log("mit QLC+ verbunden")
                if timer.state not in ("countdown", "running", "finished"):
                    await timer.lights_off()
                async for msg in ws:
                    parts = msg.split("|") if isinstance(msg, str) else []
                    if len(parts) >= 3 and parts[1] == "BUTTON" and parts[2] == "255" and parts[0].isdigit():
                        b = int(parts[0])
                        if b in buttons:
                            cmd, val = buttons[b]
                            await timer.command(cmd, val, source="QLC+/Companion")
            if timer.qlc is not None:
                log("QLC+ Verbindung beendet")
        except Exception as exc:
            if timer.qlc is not None:        # only when a working connection broke (not while QLC+ starts)
                log("QLC+ Verbindung verloren:", exc)
        timer.qlc = None
        await asyncio.sleep(2)


async def clock():
    n = 0
    while True:
        await asyncio.sleep(0.05)
        await timer.tick()
        n += 1
        busy = timer.state in ("countdown", "running")
        if (busy and n % 2 == 0) or n % 20 == 0:
            await timer.broadcast()


async def main():
    os.makedirs(BASE, exist_ok=True)
    async with websockets.serve(ws_handler, "0.0.0.0", WS_PORT, compression=None):
        log(f"bereit (Spielzeit {fmt(timer.duration)}, Ton {'an' if timer.sound else 'aus'}, web socket :{WS_PORT})")
        await asyncio.gather(qlc_client(), clock())


if __name__ == "__main__":
    asyncio.run(main())
