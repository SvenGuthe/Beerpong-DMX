# Hardware

## Geräte

| Anzahl | Gerät | Modus in QLC+ | Bemerkung |
|---|---|---|---|
| 6 | Stairville LED Bar 240/8 RGB DMX 30° | `24-channel` (8 RGB-Segmente) | je 2 pro Dachstrebe, unter der Plane |
| 2 | Fun Generation MiniSpider FX 8x3W RGBW | `17 Channel` | vorne am Eingang (hinter dem Betrachter) und hinten am Zeltende |
| 1 | Stairville AF-150 Nebelmaschine | `1ch` (Pumpe) | auf dem Boden in der Zeltmitte |
| 1 | Raspberry Pi 4 Model B (4 GB) | – | Raspberry Pi OS Bookworm 64 bit, Desktop (labwc/Wayland) |
| 1 | Behringer UCA222 (USB-Soundkarte) | – | Line-In vom Mischpult, Line-Out für die Timer-Ansagen |
| 1 | Eurolite USB-DMX512 PRO Cable Interface MK2 | am Pi per USB | in QLC+ als „Pro RX/TX“ erzwungen, siehe unten |
| 1 | Tablet | – | Companion-Emulator und Zelt-Licht Live im Browser |

Alle Fixture-Definitionen sind in QLC+ 5.3.1 enthalten (keine eigenen `.qxf`-Dateien nötig).

## DMX-Adressen (Universum 1)

| Fixture-ID | Name | Startadresse | Kanäle |
|---|---|---|---|
| 0 | Strebe 1 links | 1 | 24 |
| 1 | Strebe 1 rechts | 25 | 24 |
| 2 | Strebe 2 links | 49 | 24 |
| 3 | Strebe 2 rechts | 73 | 24 |
| 4 | Strebe 3 links | 97 | 24 |
| 5 | Strebe 3 rechts | 121 | 24 |
| 6 | Spider vorne | 145 | 17 |
| 7 | Spider hinten | 162 | 17 |
| 8 | Nebelmaschine (Mitte) | 179 | 1 |

- LED-Bar: Segment 1 (Kanäle 1–3 = R, G, B) sitzt an der Zeltwand, Segment 8 (Kanäle 22–24) zum First.
- MiniSpider (Offset ab Startadresse): Tilt Kopf 1 +0, Tilt Kopf 2 +2, Geschwindigkeit +4, Dimmer +5,
  Strobe +6, Kopf 1 R/G/B/W +7…+10, Kopf 2 R/G/B/W +11…+14, Automatik +15.

Die Adressen müssen an den Geräten genauso eingestellt werden (Bars: Modus 24 Kanäle; Spider: 17 Kanäle).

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
2. **DMX USB, Leitung 0** – Eurolite USB-DMX512 PRO Cable Interface MK2 → echte Lampen

Das Interface meldet sich nur als generischer FTDI-Chip (`0403:6001`, „FT232R USB UART“, Seriennummer
`BK020WRC`). QLC+ würde es deshalb als „Open TX“ ansteuern; das Eurolite PRO MK2 braucht aber das Enttec-Pro-
Protokoll. Der Typ wird pro Seriennummer in den QLC+-Einstellungen erzwungen (`qlcftdi/typemap`, Datei
`~/.config/qlcplus/Q Light Controller Plus.conf`) – das ist dasselbe wie im QLC+-Dialog *Inputs/Outputs →
DMX USB → Typ „Pro RX/TX“*. Per SSH geht das mit dem kleinen Qt-Programm [`tools/dmxusb-type.cpp`](../tools/dmxusb-type.cpp)
(auf dem Pi als `~/bin/dmxusb-type`):

```bash
systemctl --user stop qlcplus
~/bin/dmxusb-type BK020WRC 0      # 0 = Pro RX/TX, 1 = Open TX
systemctl --user start qlcplus
```

Bauen: `g++ -std=c++17 -fPIC tools/dmxusb-type.cpp -o ~/bin/dmxusb-type $(pkg-config --cflags --libs Qt6Core)`.
Ein anderes Interface (andere Seriennummer) muss genauso eingetragen werden. Reagieren die Lampen gar nicht oder
flackern sie, testweise Typ 1 (Open TX) setzen.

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
