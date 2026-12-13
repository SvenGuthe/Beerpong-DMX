# Referenz

## Ports und Protokolle

| Port | Dienst | Inhalt |
|---|---|---|
| 9999 | QLC+ | Web-Oberfläche, WebSocket `ws://<pi>:9999/qlcplusWS` |
| 6454/udp | QLC+ → `dmx-stream` | Art-Net-Ausgabe von Universum 1 an 127.0.0.1 |
| 8000 | Companion | Admin, Emulator `/emulator/streamdeck`, HTTP-API `/api/...` |
| 8080 | `zelt-visualizer` | Zelt-Licht Live (statisch) |
| 8081 | `dmx-stream` | WebSocket: binär = 512 DMX-Werte, Text `LOG\n…` = neue Logzeilen |
| 8082 | `game-timer` | WebSocket: JSON-Zustand (10/s während des Spiels), Befehle `{"cmd": "go" \| "pause" \| "reset" \| "add" \| "set" \| "sound" \| "toggle", "value": …}` |
| 6080 | noVNC | Pi-Desktop im Browser (nur ansehen, wayvnc 127.0.0.1:5901) |

### QLC+-WebSocket (wird von bass-pump, game-timer und Companion genutzt)

- `<widget>|255` drückt einen Button (Toggle-Buttons schalten bei jedem Wert um, Flash-Buttons: 255 = drücken,
  0 = loslassen), `<widget>|<0-255>` setzt einen Slider.
- `QLC+API|getWidgetStatus|<id>` (Button: 255 aktiv, 127 = Funktion läuft, aber nicht über den Button gestartet,
  0 aus), `QLC+API|getFunctionStatus|<id>`, `QLC+API|setFunctionStatus|<id>|0/1` (idempotent).
- QLC+ sendet jede Button-Änderung an alle Clients als `<id>|BUTTON|<state>`, Slider als `<id>|SLIDER|<wert>|…`.
- `70|1` schaltet die Audioaufnahme von QLC+ ein (Beat-Tracker für die Einläufe und Beat-Chaser).

## Funktions-IDs (QLC+)

| IDs | Inhalt |
|---|---|
| 0–9 | Farben (Rot … Warmweiß) |
| 10–48 | Effekte, Streben-Looks, Spider-Bewegungen, Ambiente (48) |
| 60 | „Leer“ (leere Szene, auch als Pause in Chasern) |
| 61–96, 100–117 | Musikmodi Palette 0 (Klassik), 96 = Musikpause |
| 97, 182, 183 | Auto-Mix-Marker DnB, Pop, Schlager (Chaser auf „Leer“ mit unendlicher Dauer) |
| 98, 99 | Nebel, Nebel Auto |
| 180, 181 | Turnierlicht Puls, Turnierlicht ruhig |
| 190, 191 | Marker „Animation ›“, „Farben ›“ |
| 200 + 50·(p−1) | Musikmodi Palette p = 1…3 (Feuer, Eis, Neon) |
| 400 + 100·p | zweiter Block der Musikmodi je Palette |
| 900–940 | SAME CUP! (910), SIEG! (940) und ihre Szenen |
| 950–953 | Timer-Marker Go/Pause, Reset, +1, −1 |
| 960–963 | Timer-Animationen 3-2-1-GO, Hinweis, letzte 10 s, Zeit abgelaufen (Szenen 964–993) |
| 1000–1199 | Einläufe (Basis 1000/1050/1100/1150, Chaser jeweils Basis+49) |
| 1990, 2000 + 50·p | Halbtempo-Varianten aller Musikmodi |

Im Bereich 600–799 liegen Paletten-Blöcke – neue Funktionen dort nicht anlegen.

## Widget-IDs der Virtual Console

Die Paletten- und Halbtempo-Varianten der Musikmodi haben die IDs 100 + 10·Modus + Palette (Paletten 1–3) und
200 + 10·Modus + Palette (0–3); sie werden von `bass-pump` gedrückt und sind unten nicht einzeln aufgeführt.

| Widget | Name | Funktion |
|---|---|---|
| 10 | Rot | 0 |
| 11 | Orange | 1 |
| 12 | Gelb | 2 |
| 13 | Grün | 3 |
| 14 | Türkis | 4 |
| 15 | Blau | 5 |
| 16 | Lila | 6 |
| 17 | Pink | 7 |
| 18 | Weiß | 8 |
| 19 | Warmweiß | 9 |
| 20 | Ambiente | 48 |
| 21 | Farbwechsel | 10 |
| 22 | Regenbogen | 12 |
| 23 | Plasma | 13 |
| 24 | Welle längs | 14 |
| 25 | Welle zum First | 54 |
| 26 | Streben-Lauf | 50 |
| 27 | Streben-Wechsel | 51 |
| 28 | Streben-Farben | 52 |
| 29 | Musik Pulse | 91 |
| 30 | Musik Jagd | 92 |
| 31 | Musik Links/Rechts | 93 |
| 32 | Musik Welle | 94 |
| 33 | Musik-Farben (ruhig) | 11 |
| 34 | Beat-Streben (ruhig) | 53 |
| 35 | Bass-Pump |  |
| 36 | Musikpause (automatisch) | 96 |
| 37 | Looks-Master |  |
| 38 | Turnierlicht (Puls) | 180 |
| 39 | Turnierlicht (ruhig) | 181 |
| 40 | Spider Mitte | 55 |
| 41 | Spider Kreuzfeuer | 20 |
| 42 | Spider Fächer | 58 |
| 43 | Spider Auto (Mikro) | 21 |
| 50 | Strobe | 15 |
| 51 | Blackout | 4294967295 |
| 52 | Alles aus | 4294967295 |
| 53 | Drop | 95 |
| 54 | Auto-Mix | 97 |
| 55 | Animation › | 190 |
| 56 | Farben › | 191 |
| 57 | Nebel (halten) | 98 |
| 58 | Nebel Auto | 99 |
| 60 | Grand Master |  |
| 61 | Spider Dimmer |  |
| 70 | Audio Triggers |  |
| 71 | Musik-Farben Cue List | 11 |
| 72 | Beat-Streben Cue List | 53 |
| 73 | Tempo |  |
| 74 | 3-2-1-GO (nur Licht) | 960 |
| 75 | Hinweis (nur Licht) | 961 |
| 76 | Letzte 10 s (nur Licht) | 962 |
| 77 | Zeit abgelaufen (nur Licht) | 963 |
| 80 | Musik Funkeln | 450 |
| 81 | Musik Diagonal | 451 |
| 82 | Musik Atmen | 452 |
| 83 | Musik Gewitter | 453 |
| 84 | Auto-Mix Pop | 182 |
| 85 | Auto-Mix Schlager | 183 |
| 90 | SAME CUP! | 910 |
| 91 | SIEG! | 940 |
| 92 | Einlauf 1 Gladiator | 1049 |
| 93 | Einlauf 2 Eiskalt | 1099 |
| 94 | Einlauf 3 Feuer | 1149 |
| 95 | Einlauf 4 Champion | 1199 |
| 96 | Timer Go / Pause | 950 |
| 97 | Timer Reset | 951 |
| 98 | Timer +1 Min | 952 |
| 99 | Timer -1 Min | 953 |

## bass-pump

| Parameter | Wert | Bedeutung |
|---|---|---|
| Kick | Bass-Pegel ≥ 0,4 bei abgeklungener Hüllkurve < 0,3 | löst das Pumpen auf 100 % aus |
| Grundhelligkeit | folgt der Lautheit (DnB 40–65 %) | zwischen den Kicks |
| Eingangspegel | laute Stellen → −18 dBFS | automatische Verstärkung der UCA222 (−15 … +10 dB) |
| Musikpause | < −55 dBFS für 3 s | ruhiger Look, kommt bei Musik zurück |
| Abschnittswechsel | Bänder 6 dB anders als die letzten Sekunden | Auto-Mix wechselt auf den nächsten Kick |
| Turnierlicht Puls | 85–100 %, 0,4 s Abklingen | |
| Events | Looks-Master (37) auf 0, danach 1 s Einblenden; Abbruch nach 60 s | |
| Nebel | „Nebel (halten)“ wird nach 10 s losgelassen | |

Genres (`GENRES` in `bass-pump.py`):

| Genre | Animationen | Verweildauer | mindestens | Grundhelligkeit | Paletten |
|---|---|---|---|---|---|
| DnB | normal | 18–30 s | 10 s | 40–65 % | alle |
| Pop | Halbtempo | 25–40 s | 14 s | 55–75 % | alle |
| Schlager | Halbtempo | 30–50 s | 16 s | 65–82 % | Klassik, Feuer, Neon |

## Companion

- Seite „Fest“, Emulator 5 × 7; globales Raster in den Einstellungen 5 × 8.
- Verbindungen: `qlcplus` (Modul `massimo-callegari-qlcplus` 1.1.0, 127.0.0.1:9999) und `Spotify`
  (`spotify-remote` 3.0.0).
- Custom Variables: `timer`, `timer_state`, `timer_hint` (vom `game-timer` per
  `POST /api/custom-variable/<name>/value?value=…` gesetzt), `music_vol`, `music_duck_vol`, `music_duck`.
- Trigger „Spotify-Gerät übernehmen“: alle 20 s *Write the ID of the current Active Device to config*.
- In Ausdrücken ist `+` numerisch – Texte mit `concat()` verbinden.
- **Patch für das qlcplus-Modul** (`patch-companion-qlcplus.py`): Das Modul beantwortet jede Anfrage mit der
  nächsten beliebigen WebSocket-Nachricht. Weil QLC+ durch bass-pump ständig Slider-Nachrichten sendet, fehlten
  die Funktionsvariablen und damit die Tastenrückmeldung. Der Patch lässt Anfragen auf ihre eigene Antwort warten
  und liest nach dem Verbinden alle Funktionsstatus neu ein.

## QLC+-Eigenheiten

- Eine leere Szene stoppt sofort – Marker für Toggle-Buttons sind deshalb Chaser auf „Leer“ mit unendlicher Dauer.
- Buttons, die dieselbe Funktion haben, melden sich gegenseitig – jeder Button braucht eine eigene Funktion.
- Beat-Chaser (`<Tempo>Beats</Tempo>`, 1000 = ein Beat) folgen dem Audio-Beat-Tracker; der verliert ab und zu
  einen Beat.
- Über die Web-API lässt sich das BPM nicht setzen.
