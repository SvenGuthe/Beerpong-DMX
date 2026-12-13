# Entwicklung und Änderungen

Grundregel: **Quellen ändern, Generator laufen lassen, ausrollen.** `Fest.qxw`, `widgets.json` und der
Companion-Import werden erzeugt – Änderungen direkt in QLC+ oder Companion gehen beim nächsten Erzeugen verloren
(außer Companion-Einstellungen wie Verbindungen, die aus dem Export übernommen werden).

## Licht (QLC+)

Alles steht in [`mkshow.py`](../pi-home/QLC+/generator/mkshow.py): Fixtures und Adressen, Farben, Szenen,
Chaser und RGB-Matrizen, Musikmodi in vier Paletten (plus Halbtempo-Varianten), Turnier-Events, Einläufe,
Timer-Animationen, die Virtual Console und die 2D-Bühne. Der Generator braucht nur Python 3 (ohne Pakete) und
läuft auch auf dem Laptop:

```bash
cd pi-home/QLC+/generator
python3 mkshow.py widgets.json > ../Fest.qxw
cd - && scripts/deploy.sh --qlc     # ausrollen und QLC+ neu starten
```

`widgets.json` (Name → Widget-ID, Funktions-ID) wird dabei mit erzeugt und von `mkcompanion.py` gelesen.
Neue IDs vorher in [referenz.md](referenz.md) nachsehen, damit nichts kollidiert.

## Dienste und Zelt-Licht Live

`bass-pump.py`, `dmx-stream.py`, `game-timer.py` und `visualizer/index.html` ändern, dann
`scripts/deploy.sh` (startet die drei Dienste neu; Zelt-Licht Live im Browser neu laden). Logs:

```bash
ssh -i ~/.ssh/id_ed25519_qlcpi svenguthe@192.168.2.208 'tail -f ~/QLC+/bass-pump.log'   # bass-pump + Timer
ssh -i ~/.ssh/id_ed25519_qlcpi svenguthe@192.168.2.208 'journalctl --user -u game-timer -f'
```

Die Parameter der Automatik (Genres, Verweildauern, Grundhelligkeit, Schwellen) stehen oben in `bass-pump.py`
und sind in [referenz.md](referenz.md#bass-pump) erklärt.

## Companion

[`mkcompanion.py`](../pi-home/QLC+/generator/mkcompanion.py) baut aus einem **aktuellen Export** die Seite
„Fest“ (5 × 7), den Emulator und die Custom Variables neu auf; Verbindungen (inkl. Spotify-Anmeldung) und
Trigger werden aus dem Export übernommen. Der Export enthält Zugangsdaten – deshalb nur in temporären Dateien
arbeiten:

```bash
tmp=$(mktemp -d)
curl -fsS "http://192.168.2.208:8000/int/export/full?format=json" -o "$tmp/current.json"
python3 pi-home/QLC+/generator/mkcompanion.py "$tmp/current.json" "$tmp/fest.json"
# Companion → Import / Export → Datei $tmp/fest.json → „Import Preserving Unselected“
rm -rf "$tmp"
scripts/export-companion.sh          # bereinigte Sicherung nach companion/fest.companionconfig
```

Nicht gleichzeitig erzeugen und importieren – erst wenn die Datei fertig geschrieben ist.

### Spotify verbinden

1. <https://developer.spotify.com/dashboard> → **Create app**: Name beliebig, Redirect URI
   `https://bitfocus.github.io/companion-module-spotify-remote/`, API „Web API“.
2. In der App unter *Settings* Client ID und Client Secret kopieren.
3. Companion → Connections → **Spotify**: Client ID, Client Secret eintragen, Save. Seite neu laden, den Link
   im Feld **Auth URL** öffnen, Zugriff erlauben, den **Approval Code** eintragen, Save.
4. Musik in Spotify starten – der Trigger „Spotify-Gerät übernehmen“ setzt das Gerät alle 20 s.

Spielt die Musik über ein anderes Spotify-Konto als das Entwicklerkonto, dieses Konto in der App unter
*User Management* hinzufügen.

## Timer-Ansagen

Die Clips in `pi-home/QLC+/timer/audio/` werden von
[`mktimer-audio.py`](../pi-home/QLC+/generator/mktimer-audio.py) erzeugt: Stimme aus der eigenen Aufnahme
`timer/sounds.mp3` (Zeitbereiche in `RECORDED`), Effekte synthetisch (Bass-Schlag, Tick, Schiedsrichterpfiff,
Gong). Für Sätze ohne Aufnahme springt Piper-TTS (Stimme „Thorsten“) ein; die Zahlen 10–4 der letzten zehn
Sekunden bekommen ohne Aufnahme nur einen Tick.

Neue Aufnahme einbauen:

1. MP3 mit einzelnen Sätzen und je ca. 0,5 s Pause aufnehmen, als `pi-home/QLC+/timer/sounds.mp3` ablegen.
2. Start-/Endzeiten der Sätze bestimmen (z. B. in Audacity) und in `RECORDED` eintragen.
3. Ausrollen und auf dem Pi erzeugen (Piper-venv siehe [installation.md](installation.md#7-nur-zum-neu-erzeugen-der-timer-ansagen)):
   ```bash
   scripts/deploy.sh
   ssh -i ~/.ssh/id_ed25519_qlcpi svenguthe@192.168.2.208 '~/QLC+/timer/tts-venv/bin/python ~/QLC+/generator/mktimer-audio.py'
   scripts/pull-from-pi.sh
   ```

Der Timer liest die Clips bei jedem Abspielen neu – kein Neustart nötig.

## Demo-Video

[`tools/record-demo.js`](../tools/record-demo.js) nimmt Zelt-Licht Live mit Playwright in 1280 × 720 auf
(GO, Restzeit auf 0:13, Ende). Den Ton gleichzeitig auf dem Pi vom Monitor der UCA222 aufnehmen
(`parecord --device=<sink>.monitor`) und mit ffmpeg zusammenlegen; ausgerichtet wird am ersten „Drei“.

## Git

Nach Änderungen auf dem Pi: `scripts/pull-from-pi.sh` und `scripts/export-companion.sh`, prüfen, committen.
Nie einen ungefilterten Companion-Export, Logs, Backups oder das Piper-venv committen (siehe `.gitignore`).
