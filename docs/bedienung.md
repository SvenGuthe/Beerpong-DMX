# Bedienung

Alles Wichtige liegt auf **einer** Companion-Seite (5 × 7 Tasten) für das Tablet:
`http://192.168.2.208:8000/emulator/streamdeck` – am besten als Verknüpfung auf den Startbildschirm legen
(Chrome: ⋮ → „Zum Startbildschirm hinzufügen“, iPad: Teilen → „Zum Home-Bildschirm“). Tablet und Pi müssen
im selben WLAN sein.

![Companion-Layout](media/companion-layout.png)

## Tasten

| Zeile | Tasten |
|---|---|
| 1 | AUTO MIX DnB · AUTO MIX Pop · AUTO MIX Schlager · Animation › · Farben › · DROP (halten) · **TIMER** |
| 2 | Turnier Puls · Turnier ruhig · SAME CUP! · SIEG! · Strobe (halten) · Nebel (halten) · Timer +1 Min |
| 3 | Einlauf Gladiator · Einlauf Eiskalt · Einlauf Feuer · Einlauf Champion · Ambiente · Nebel Auto · Timer −1 Min |
| 4 | Song-Info · Musik aus-/einblenden · Ansage · Arbeitslicht · Blackout · Alles aus · Timer Reset |
| 5 | ‹ Song zurück · Play/Pause · Nächster Song › · Leiser · Lauter · Stumm · Shuffle |

Eine Taste leuchtet voll, wenn ihre Funktion läuft, sonst ist sie abgedunkelt.

### Party (Zeile 1)

- **AUTO MIX DnB / Pop / Schlager** – das Licht läuft komplett automatisch zur Musik vom Mischpult. Immer nur
  ein Genre ist aktiv (ein anderes schaltet das vorherige aus). DnB nutzt die schnellen Animationen, Pop und
  Schlager die Halbtempo-Varianten, längere Verweildauern und hellere Grundhelligkeit (Schlager ohne
  „Eis“-Farben). Der Auto-Mix wechselt die Animation bei neuen Songs und Abschnitten (immer auf einen Kick),
  wechselt die Farbpalette, geht bei einem Breakdown auf „Atmen“ und kommt mit dem Drop zurück. Ohne Musik
  läuft automatisch ein ruhiger Pause-Look.
- **Animation ›** / **Farben ›** – nächste Animation bzw. Farbpalette von Hand; die Taste zeigt die aktuelle.
- **DROP (halten)** – Strobe auf allem, solange gedrückt.

### Turnier (Zeilen 2 und 3)

- **Turnier Puls** – warmes, helles Licht, pulsiert nur ganz leicht mit der Musik (85–100 %).
  **Turnier ruhig** – dasselbe Licht ohne Puls. Beide schalten den Auto-Mix aus; alle Lampen bleiben an.
- **SAME CUP!** und **SIEG!** – kurze Animationen (SIEG! mit Nebel). Das laufende Licht wird dafür kurz
  ausgeblendet und danach wieder weich eingeblendet.
- **Einlauf 1–4** (Gladiator, Eiskalt, Feuer, Champion) – je ca. 30 s für den Einlauf im Halbfinale, im Takt der
  laufenden Musik (64 Beats), mit Nebel, vom Eingang nach hinten. Nach spätestens 60 s wird abgebrochen.
- **Strobe (halten)**, **Nebel (halten)** (maximal 10 s am Stück), **Nebel Auto** (4 s Nebel pro Minute),
  **Ambiente** (ruhiger warmer Look).

### Grundfunktionen (Zeile 4)

- **Arbeitslicht** – alles weiß, z. B. zum Aufbauen. **Blackout** – alles dunkel, solange aktiv.
  **Alles aus** – stoppt alle Funktionen mit 1 s Ausblenden.

### Spiel-Timer (rechte Spalte)

| Taste | Funktion |
|---|---|
| **TIMER** (zeigt die Restzeit) | Bereit → **GO**: Countdown „3, 2, 1, Go!“, dann läuft die Zeit. Läuft → **Pause**. Pausiert → **Weiter**. Abgelaufen → nächstes Spiel |
| Timer +1 Min / −1 Min | vor dem Spiel: Spielzeit ändern (Standard 10:00, wird gespeichert). Während des Spiels: nur die Restzeit dieses Spiels ändern |
| Timer Reset | zurück auf die eingestellte Spielzeit |

Farbe der TIMER-Taste: blau = bereit, orange = Countdown, grün = läuft, gelb = Pause, rot = Zeit abgelaufen.

Ablauf mit Ton (über die Soundkarte am Mischpult) und Licht:

| Moment | Ton | Licht |
|---|---|---|
| GO | „Drei – Zwei – Eins“ mit Bass-Schlag, Pfiff + „Go!“ | Streben werden nacheinander rot (Startampel), bei GO grün/weißes Blitzen |
| noch 3 Min / noch 1 Min | Gong + Ansage | kurzes Amber/Weiß-Blinken (bleibt hell) |
| letzte 10 s | Tick pro Sekunde, „Drei – Zwei – Eins“ | Licht „läuft leer“ von Gelb nach Rot |
| Ende | Abpfiff kurz–kurz–lang, „Aus!“ | Rot/Weiß-Strobe, rote Pulse |
| Pause / Weiter | „Das Spiel ist pausiert“ / „Weiter geht's!“ | – |

Wer mit −1 Min über die 3- oder 1-Minuten-Marke springt, bekommt dafür keine Ansage. Der Timer läuft auf dem
Pi weiter, auch wenn das Tablet gesperrt oder der Browser geschlossen wird.

### Musik / Spotify (Zeilen 4 und 5)

- **Song-Info** – Titel, Interpret, Restzeit. Drücken übernimmt sofort das Gerät, auf dem Spotify gerade
  spielt (das passiert sonst automatisch alle 20 s).
- **Musik ausblenden / einblenden** – blendet in 3 s aus und pausiert; nochmal: spielt und blendet auf die
  vorherige Lautstärke ein.
- **Ansage** – Musik in 1 s auf 20 % (Taste wird orange); nochmal drücken: zurück auf die vorherige Lautstärke.
- **‹ Song zurück**, **Play/Pause**, **Nächster Song ›**, **Leiser / Lauter** (10 %), **Stumm**
  (rot = stumm, nochmal = alte Lautstärke), **Shuffle**.

Lauter/Leiser funktioniert nur, wenn das Spotify-Gerät Fernsteuerung der Lautstärke erlaubt (Laptop/Desktop
ja, Handy-Apps meistens nicht).

## Zelt-Licht Live

`http://192.168.2.208:8080/` – zeigt das Zelt vom Eingang aus mit den echten DMX-Werten aus QLC+ (auch ohne
angeschlossene Lampen). Links Beerpong und Dixi, rechts Bar, DJ und Turnierleitung.

- **Spiel-Timer-Panel** oben rechts: −1 Min · Zeit genau einstellen (z. B. „8“ oder „7:30“) · +1 Min ·
  GO/Weiter · Pause · Reset (fragt während eines Spiels nach). **Ton an/aus** schaltet die Ansagen stumm,
  **groß** zeigt die Uhr dauerhaft groß in der Mitte, **–** klappt das Panel ein. Leertaste = GO/Pause.
- Große Einblendungen in der Mitte: 3 · 2 · 1 · GO!, die letzten 10 Sekunden, ZEIT!, Ansagen.
- **Log** (Taste L): die letzten Meldungen von bass-pump und Timer.

## Weitere Oberflächen

- QLC+ Virtual Console im Browser: `http://192.168.2.208:9999/` (alle Frames, auch die Timer-Lichtanimationen
  „nur Licht“ zum Testen).
- Pi-Desktop (nur ansehen): `http://192.168.2.208:6080/vnc.html`.
