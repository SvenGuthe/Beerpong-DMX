# Hardware

## Geräte

| Anzahl | Gerät | Modus in QLC+ | Bemerkung |
|---|---|---|---|
| 6 | Stairville SonicPulse LED Bar 10 | `39 Channel` (Master-Dimmer + 8 RGBW-Segmente) | je 2 pro Dachstrebe, unter der Plane |
| 2 | Fun Generation MiniSpider FX 8x3W RGBW | `17 Channel` | vorne am Eingang (hinter dem Betrachter) und hinten am Zeltende |
| 1 | Stairville AF-150 Nebelmaschine | `1ch` (Pumpe) | auf dem Boden in der Zeltmitte |
| 1 | Raspberry Pi 4 Model B (4 GB) | – | Raspberry Pi OS Bookworm 64 bit, Desktop (labwc/Wayland) |
| 1 | Behringer UCA222 (USB-Soundkarte) | – | Line-In vom Mischpult, Line-Out für die Timer-Ansagen |
| 1 | USB-DMX-Interface (FTDI FT232R) | am Pi per USB | läuft in QLC+ als „Open TX“, siehe unten |
| 1 | Tablet | – | Companion-Emulator und Zelt-Licht Live im Browser |

Alle Fixture-Definitionen sind in QLC+ 5.3.1 enthalten (keine eigenen `.qxf`-Dateien nötig).

## DMX-Adressen (Universum 1)

| Fixture-ID | Name | Startadresse | Kanäle |
|---|---|---|---|
| 0 | Strebe 1 links | 1 | 39 |
| 1 | Strebe 1 rechts | 40 | 39 |
| 2 | Strebe 2 links | 79 | 39 |
| 3 | Strebe 2 rechts | 118 | 39 |
| 4 | Strebe 3 links | 157 | 39 |
| 5 | Strebe 3 rechts | 196 | 39 |
| 6 | Spider vorne | 235 | 17 |
| 7 | Spider hinten | 252 | 17 |
| 8 | Nebelmaschine (Mitte) | 269 | 1 |

- SonicPulse LED Bar 10 (39 Kanäle): +0 Master-Dimmer, +1 Strobe, +2 Funktion, +3 Farbpresets, +4 Farbeffekte,
  +5 Sound-Modi, +6 Geschwindigkeit, ab +7 je Segment R/G/B/W (Segment 1 an der Zeltwand, Segment 8 zum First).
  Den Master-Dimmer hält der QLC+-Kanal-Modifier „Always Full“ dauerhaft auf 255; die Szenen setzen nur die
  Segmentfarben (Weiß-LEDs = gemeinsamer Anteil von R, G, B).
- MiniSpider (Offset ab Startadresse): Tilt Kopf 1 +0, Tilt Kopf 2 +2, Geschwindigkeit +4, Dimmer +5,
  Strobe +6, Kopf 1 R/G/B/W +7…+10, Kopf 2 R/G/B/W +11…+14, Automatik +15.

Die Adressen und Modi werden **an den Geräten** eingestellt (nicht über DMX):

- **SonicPulse LED Bar 10:** im Menü den DMX-Modus `39` wählen und die Startadresse aus der Tabelle setzen
  (nicht Slave, Auto oder Sound). Ein falscher Modus zeigt sich als fehlende oder falsche Segmente.
- **MiniSpider:** DMX-Betrieb mit 17 Kanälen, Adressen 235 / 252.
- **AF-150:** DMX-Adresse 269.

Kontrolle: auf dem Tablet „Arbeitslicht“ – alle Bars leuchten auf ganzer Länge weiß, die Spider weiß.

## Zeltaufbau

```
Eingang (Kamera von Zelt-Licht Live, Spider vorne dahinter)
   |   Strebe 1 (3 m)      Strebe 2 (6 m)      Strebe 3 (9 m)     Spider hinten (12 m)
   |   Bar links/rechts    Bar links/rechts    Bar links/rechts
   |                       Nebel (Boden)
links außen: Beerpong-Tische, Dixi        rechts außen: Turnierleitung, DJ, Bar
```

## DMX-Verkabelung

- Eine Kette (Daisy Chain): Interface → Strebe 1 links → … → Strebe 3 rechts → Spider vorne → Spider hinten →
  Nebelmaschine. Die Reihenfolge ist egal, nur die Adressen müssen stimmen.
- Echte DMX-Kabel (110 Ω, XLR 3-pol.) verwenden, keine Mikrofonkabel; am letzten Gerät einen
  DMX-Abschlusswiderstand (Terminator) stecken.
- Die Spider und die Nebelmaschine haben ggf. 3-polige Buchsen; bei 5-poligen Geräten Adapter einplanen.

### DMX-Interface in QLC+

QLC+ gibt Universum 1 auf **zwei Ausgänge** gleichzeitig aus (`InputOutputMap` in
[`mkshow.py`](../pi-home/QLC+/generator/mkshow.py)):

1. **Art-Net an 127.0.0.1** – für Zelt-Licht Live (`dmx-stream`)
2. **DMX USB, Leitung 0** – USB-DMX-Interface → echte Lampen

Das Interface meldet sich als generischer FTDI-Chip (`0403:6001`, „FT232R USB UART“, Seriennummer
`BK020WRC`) und funktioniert im Modus **„Open TX“** (getestet am 19.12.2026). Mit „Pro RX/TX“ kam an den Lampen
kein gültiges DMX an: Das Display der Bars blinkt dann, und sie spielen ihr eigenes Programm. Der Typ ist pro
Seriennummer in den QLC+-Einstellungen festgelegt (`qlcftdi/typemap`, Datei
`~/.config/qlcplus/Q Light Controller Plus.conf`) – das ist dasselbe wie im QLC+-Dialog *Inputs/Outputs →
DMX USB → Typ*. Per SSH geht das mit dem kleinen Qt-Programm [`tools/dmxusb-type.cpp`](../tools/dmxusb-type.cpp)
(auf dem Pi als `~/bin/dmxusb-type`):

```bash
systemctl --user stop qlcplus
~/bin/dmxusb-type BK020WRC 1      # 1 = Open TX (aktuell), 0 = Pro RX/TX
systemctl --user start qlcplus
```

Bauen: `g++ -std=c++17 -fPIC tools/dmxusb-type.cpp -o ~/bin/dmxusb-type $(pkg-config --cflags --libs Qt6Core)`.
Ein anderes Interface (andere Seriennummer) muss genauso eingetragen werden. Blinkt das Display der Lampen
(kein DMX-Signal), den jeweils anderen Typ testen.

Noch mit echter Hardware zu prüfen: Tilt-Werte der Spider, Nebelmaschine.

## Audio (Behringer UCA222)

| Anschluss | Verbindung | Zweck |
|---|---|---|
| UCA222 **Input** (Cinch) | ← Mischpult **REC/TAPE OUT** | Musik für die Lichtautomatik (`bass-pump`) und den Beat-Tracker von QLC+ |
| UCA222 **Output** (Cinch) | → eigener Line-Kanal am Mischpult | Timer-Ansagen (Lautstärke am Pult regeln) |

- Den **Monitor-Schalter der UCA222 auf OFF** stellen, sonst wird das Pult-Signal direkt wieder ausgegeben
  (Schleife).
- Ausgang in PipeWire auf 100 % (0 dB) – Line-Pegel; der Eingangspegel wird von `bass-pump` automatisch
  geregelt (laute Stellen auf ca. −18 dBFS).
- Die UCA222 ist Standard-Ein- und -Ausgang von PipeWire (Quelle
  `alsa_input.usb-Burr-Brown_from_TI_USB_Audio_CODEC-00.analog-stereo-input`).
