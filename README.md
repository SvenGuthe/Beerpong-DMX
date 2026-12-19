# Beerpong-DMX

Licht, Musik und Spiel-Timer für ein Beerpong-Turnier im Partyzelt (12 × 5 m), gesteuert von einem
Raspberry Pi 4 mit **QLC+ 5**, **Bitfocus Companion 5** und ein paar kleinen Python-Diensten.

- Szenen auf Knopfdruck über ein Tablet (Companion-Stream-Deck-Emulator, eine Seite mit 5 × 7 Tasten)
- Licht, das automatisch zur Musik vom DJ-Pult läuft (Kick-Erkennung, Auto-Mix für DnB, Pop und Schlager)
- Turnier-Effekte: SAME CUP!, SIEG!, vier Einläufe für das Halbfinale, Turnierlicht mit und ohne Puls
- Spiel-Timer mit „3, 2, 1, Go!“, Ansagen bei 3 und 1 Minute, Countdown der letzten 10 s und Abpfiff –
  über die Soundkarte am Mischpult und mit passenden Lichtanimationen
- Spotify-Steuerung (Lautstärke, Überspringen, Ansage-Ducking, Ein-/Ausblenden)
- **Zelt-Licht Live**: 3D-artige Live-Ansicht des Zeltes im Browser, inklusive Timer-Bedienung

![Companion-Layout](docs/media/companion-layout.png)

| Turnierlicht | Countdown | Letzte 10 Sekunden | Zeit abgelaufen |
|---|---|---|---|
| ![](docs/media/viz-turnierlicht.jpg) | ![](docs/media/viz-countdown.jpg) | ![](docs/media/viz-letzte-10s.jpg) | ![](docs/media/viz-zeit.jpg) |

Demo-Video mit Ton: [docs/media/zelt-timer-demo.mp4](docs/media/zelt-timer-demo.mp4)

## Architektur

```mermaid
flowchart LR
  Tablet["Tablet / Browser"] -->|":8000 Emulator"| Companion
  Tablet -->|":8080 Seite, :8081 DMX, :8082 Timer"| Viz["Zelt-Licht Live"]
  Companion -->|"WebSocket :9999"| QLC["QLC+ 5.3.1"]
  Companion -->|"Web API"| Spotify["Spotify (Premium)"]
  Mixer["DJ-Mischpult REC OUT"] -->|"Line-In UCA222"| Pump["bass-pump"]
  Pump -->|"Submaster, Auto-Mix, Events"| QLC
  Timer["game-timer"] -->|"Lichtanimationen"| QLC
  Timer -->|"Ansagen, Cinch OUT"| Mixer
  Timer -->|"Restzeit"| Companion
  QLC -->|"Art-Net 127.0.0.1"| Stream["dmx-stream"]
  Stream --> Viz
  Timer --> Viz
  QLC -->|"USB-DMX (Eurolite PRO MK2)"| Fixtures["6 LED-Bars, 2 MiniSpider, Nebel"]
```

| Komponente | Läuft als | Port | Aufgabe |
|---|---|---|---|
| QLC+ 5.3.1 | systemd `--user` `qlcplus` (wartet auf den Desktop, startet nach Absturz neu) | 9999 (Web/WebSocket) | Fixtures, Szenen, Chaser, Virtual Console; gibt das Universum per USB-DMX an die Lampen und per Art-Net an 127.0.0.1 aus |
| Companion 5.1.4 | systemd (CompanionPi) | 8000 | Tablet-Bedienung, Spotify-Modul |
| `bass-pump` | systemd `--user` | – | Audioanalyse des Line-Ins: Kick-Pumpen, Auto-Mix, Musikpause, Events, Nebel-Watchdog |
| `dmx-stream` | systemd `--user` | 8081 | Art-Net → WebSocket für Zelt-Licht Live, plus Log-Anzeige |
| `game-timer` | systemd `--user` | 8082 | Spiel-Timer, Sprachansagen, Timer-Lichtanimationen, Companion-Variablen |
| `zelt-visualizer` | systemd | 8080 | statische Webseite Zelt-Licht Live |
| noVNC + wayvnc | systemd (`novnc`, `--user wayvnc-view`) | 6080 (5900/5901) | Pi-Desktop im Browser (5901 = nur ansehen) |

## Ordnerstruktur

```
pi-home/                 1:1 das Home-Verzeichnis des Pi-Benutzers (wird mit scripts/deploy.sh ausgerollt)
  QLC+/
    Fest.qxw             QLC+-Workspace (erzeugt von mkshow.py, nicht von Hand bearbeiten)
    generator/           alle Quellen: Generatoren und Dienste
      mkshow.py          erzeugt Fest.qxw + widgets.json (Fixtures, Funktionen, Virtual Console)
      mkcompanion.py     erzeugt den Companion-Import aus einem Companion-Export
      mktimer-audio.py   erzeugt die Timer-Ansagen (eigene Aufnahme + Effekte, Fallback Piper-TTS)
      bass-pump.py       Audioanalyse / Automatik (Dienst)
      dmx-stream.py      Art-Net → WebSocket (Dienst)
      game-timer.py      Spiel-Timer (Dienst)
      patch-companion-qlcplus.py   Fix für das Companion-Modul „qlcplus“
      widgets.json       Widget-/Funktions-IDs (erzeugt, von mkcompanion.py gelesen)
    visualizer/index.html          Zelt-Licht Live
    timer/sounds.mp3, timer/audio/ eigene Sprachaufnahmen und daraus erzeugte Clips
  bin/                   Startskripte (QLC+, wayvnc nur ansehen)
  .config/               systemd-User-Dienste (inkl. QLC+), wayvnc-Konfiguration
pi-system/etc/systemd/system/      Systemdienste (noVNC, Zelt-Licht Live)
companion/fest.companionconfig     Companion-Konfiguration OHNE Zugangsdaten
scripts/                 deploy.sh, pull-from-pi.sh, export-companion.sh, sanitize-companion.py
tools/record-demo.js     Playwright-Skript für das Demo-Video
tools/dmxusb-type.cpp    setzt den DMX-USB-Interface-Typ in den QLC+-Einstellungen
docs/                    Dokumentation und Bilder
```

## Dokumentation

| Dokument | Inhalt |
|---|---|
| [docs/bedienung.md](docs/bedienung.md) | Bedienung am Abend: Tablet-Tasten, Zelt-Licht Live, Timer, Spotify |
| [docs/hardware.md](docs/hardware.md) | Geräte, DMX-Adressen, Zeltaufbau, Verkabelung, Audio |
| [docs/installation.md](docs/installation.md) | Pi von Grund auf einrichten und das Repo ausrollen |
| [docs/entwicklung.md](docs/entwicklung.md) | Änderungen machen: Generatoren, Deploy, Companion-Import, Timer-Audio |
| [docs/referenz.md](docs/referenz.md) | Funktions- und Widget-IDs, Parameter, QLC+- und Companion-Eigenheiten |
| [docs/fehlersuche.md](docs/fehlersuche.md) | Wenn etwas nicht läuft |

## Schnellstart (Pi läuft schon)

```bash
scripts/deploy.sh --dry-run     # was würde sich ändern?
scripts/deploy.sh --qlc         # ausrollen, Dienste und QLC+ neu starten
scripts/pull-from-pi.sh         # Stand vom Pi zurückholen
scripts/export-companion.sh     # Companion-Konfiguration sichern (Zugangsdaten werden entfernt)
```

Adressen im WLAN: Companion-Tablet `http://192.168.2.208:8000/emulator/streamdeck`,
Zelt-Licht Live `http://192.168.2.208:8080/`, QLC+ `http://192.168.2.208:9999/`,
Pi-Desktop `http://192.168.2.208:6080/vnc.html`.

> **Keine Zugangsdaten committen.** Ein Companion-Export enthält die Spotify-Zugangsdaten – immer
> `scripts/export-companion.sh` verwenden. `.gitignore` blockiert andere `*.companionconfig`-Dateien.
