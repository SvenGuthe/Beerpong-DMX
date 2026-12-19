# Installation auf einem neuen Raspberry Pi

So ist der aktuelle Pi (`192.168.2.208`, Benutzer `svenguthe`) aufgebaut. Pfade mit `/home/svenguthe` stehen in
`pi-system/etc/systemd/system/zelt-visualizer.service` – bei einem anderen Benutzernamen dort anpassen.

## 1. Betriebssystem

- Raspberry Pi OS (Bookworm, 64 bit) **mit Desktop** – QLC+ 5 braucht eine grafische Sitzung (labwc/Wayland).
- Automatische Anmeldung des Benutzers aktivieren (`raspi-config` → System → Boot/Auto Login → Desktop Autologin).
- VNC aktivieren (`raspi-config` → Interface → VNC; das ist `wayvnc` auf Port 5900).
- SSH aktivieren, eigenen Schlüssel hinterlegen (hier `~/.ssh/id_ed25519_qlcpi` auf dem Laptop).

```bash
sudo apt update && sudo apt full-upgrade -y
sudo apt install -y python3-numpy python3-websocket python3-websockets ffmpeg rsync websockify \
  qt6-wayland gstreamer1.0-libav
# User-Dienste auch ohne offene Sitzung laufen lassen
sudo loginctl enable-linger "$USER"
```

## 2. QLC+ 5.3.1

QLC+ 5 gibt es nicht im Debian-Archiv. Es wurde auf dem Pi aus dem Quellpaket des openSUSE Build Service
(Projekt `home:mcallegari79`, Repository `Debian_12`) gebaut; die fertigen Pakete liegen auf dem Pi unter
`~/build/qlcplus/debs/`.

```bash
mkdir -p ~/build/qlcplus && cd ~/build/qlcplus
# qlcplus5_5.3.1-1.dsc, .orig.tar.gz und .diff.gz von OBS (home:mcallegari79 / Debian_12) herunterladen
dpkg-source -x qlcplus5_5.3.1-1.dsc
cd qlcplus5-5.3.1 && sudo apt build-dep -y . && dpkg-buildpackage -b -uc -us 2>&1 | tee ../build.log
cd .. && sudo apt install -y ./qlcplus5_5.3.1-1_arm64.deb ./qlcplus-data_5.3.1-1_all.deb
# QML-Module für die Oberfläche (inkl. 3D-Ansicht)
sudo apt install -y 'qml6-module-qtquick*' 'qml6-module-qt3d-*' qml6-module-qtmultimedia qml6-module-qtcore \
  qml6-module-qtqml-models qml6-module-qtqml-workerscript qml6-module-qt-labs-folderlistmodel \
  qml6-module-qt-labs-platform
```

Der Bau dauert auf einem Pi 4 lange (über eine Stunde). Gestartet wird QLC+ vom User-Dienst `qlcplus` über
`~/bin/qlcplus-start.sh` (der Dienst wartet auf den Desktop und startet QLC+ nach einem Absturz neu): Web-Oberfläche auf Port 9999, Mesa-Override für OpenGL 3.3, öffnet
`~/QLC+/Fest.qxw`. Bei Grafikproblemen `QLC_3D=0` setzen (startet mit `--no3d`).

## 3. Bitfocus Companion 5

Installation mit dem offiziellen CompanionPi-Skript (läuft als Systemdienst `companion`, Port 8000):

```bash
curl https://raw.githubusercontent.com/bitfocus/companion-pi/main/install.sh | bash
```

Danach im Browser (`http://<pi>:8000`):

1. **Settings → Buttons → Grid Size** auf 5 Zeilen × 8 Spalten stellen.
2. **Import / Export**: `companion/fest.companionconfig` importieren („Import Preserving Unselected“). Das legt
   die Verbindungen `qlcplus` und `Spotify`, die Seite „Fest“, den Emulator (5 × 7), die Custom Variables und
   den Trigger „Spotify-Gerät übernehmen“ an.
3. Das Modul `qlcplus` reparieren (Details in [referenz.md](referenz.md#companion)):
   ```bash
   sudo python3 ~/QLC+/generator/patch-companion-qlcplus.py && sudo systemctl restart companion
   ```
   Nach jedem Update des Moduls wiederholen.
4. Spotify verbinden – siehe [entwicklung.md](entwicklung.md#spotify-verbinden).

## 4. noVNC (Pi-Desktop im Browser, nur ansehen)

```bash
sudo mkdir -p /opt/novnc && curl -L https://github.com/novnc/noVNC/archive/refs/tags/v1.7.0.tar.gz \
  | sudo tar xz --strip-components=1 -C /opt/novnc
```

Die zweite, schreibgeschützte wayvnc-Instanz (127.0.0.1:5901) startet der User-Dienst `wayvnc-view`,
`novnc.service` stellt sie auf Port 6080 bereit.

## 5. Repository ausrollen

Auf dem Laptop im Repository:

```bash
scripts/deploy.sh --dry-run
scripts/deploy.sh
```

Einmalig die Systemdienste kopieren (vom Laptop aus) und alle Dienste aktivieren:

```bash
scp -i ~/.ssh/id_ed25519_qlcpi pi-system/etc/systemd/system/*.service svenguthe@192.168.2.208:/tmp/
ssh -i ~/.ssh/id_ed25519_qlcpi svenguthe@192.168.2.208
# auf dem Pi:
sudo mv /tmp/novnc.service /tmp/zelt-visualizer.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now zelt-visualizer novnc
systemctl --user daemon-reload && systemctl --user enable --now qlcplus wayvnc-view bass-pump dmx-stream game-timer
```

Danach neu starten – QLC+ startet nach dem Desktop-Login, alle Dienste laufen automatisch. Keine zusätzlichen
Desktop-Autostart-Einträge (`~/.config/autostart`) für QLC+ anlegen, sonst läuft es doppelt.

## 6. DMX-Interface

Eurolite USB-DMX512 PRO MK2 einstecken und den Interface-Typ „Pro RX/TX“ setzen (siehe
[hardware.md](hardware.md#dmx-interface-in-qlc)). Die udev-Regel von QLC+ (`z65-dmxusb.rules`) gibt dem Benutzer
Zugriff auf das Gerät.

## 7. Audio

Die UCA222 einstecken; PipeWire nimmt sie automatisch als Standardgerät. Ausgang auf Line-Pegel stellen:

```bash
pactl set-sink-volume alsa_output.usb-Burr-Brown_from_TI_USB_Audio_CODEC-00.analog-stereo-output 100%
```

## 8. Nur zum Neu-Erzeugen der Timer-Ansagen

Die fertigen Clips liegen im Repo (`pi-home/QLC+/timer/audio/`). Zum Neu-Erzeugen (z. B. neue Aufnahme)
werden Piper und die deutsche Stimme gebraucht (ca. 190 MB, nicht im Repo):

```bash
cd ~/QLC+/timer && python3 -m venv tts-venv && tts-venv/bin/pip install piper-tts
mkdir -p voices && cd voices
for f in de_DE-thorsten-high.onnx de_DE-thorsten-high.onnx.json; do
  curl -sSLO "https://huggingface.co/rhasspy/piper-voices/resolve/main/de/de_DE/thorsten/high/$f"
done
```

## Kontrolle

```bash
systemctl --user is-active qlcplus wayvnc-view bass-pump dmx-stream game-timer
systemctl is-active companion zelt-visualizer novnc
pgrep -a qlcplus5
tail -f ~/QLC+/bass-pump.log
```
