# Fehlersuche

Zuerst den Zustand prüfen (per SSH auf dem Pi):

```bash
systemctl --user is-active qlcplus wayvnc-view bass-pump dmx-stream game-timer
systemctl is-active companion zelt-visualizer novnc
pgrep -a qlcplus5
tail -30 ~/QLC+/bass-pump.log          # auch in Zelt-Live mit Taste L
```

| Problem | Ursache / Lösung |
|---|---|
| Tablet zeigt keine Tasten | Tablet im selben WLAN? `http://192.168.2.208:8000/emulator/streamdeck` neu laden; `systemctl status companion`. |
| Tasten ohne Rückmeldung (bleiben dunkel) | Patch des qlcplus-Moduls fehlt (nach einem Modul-Update): `sudo python3 ~/QLC+/generator/patch-companion-qlcplus.py && sudo systemctl restart companion`. |
| Nichts reagiert auf Tasten | QLC+ läuft nicht (`pgrep -a qlcplus5`, `systemctl --user status qlcplus`). Neu starten: `systemctl --user restart qlcplus` bzw. `scripts/deploy.sh --qlc`. Der Dienst startet erst, wenn der Desktop (Autologin) läuft. |
| Zelt-Licht Live zeigt „keine Verbindung“ | `dmx-stream` läuft nicht, oder QLC+ gibt kein Art-Net aus (Workspace nicht geladen). |
| Timer-Panel „nicht erreichbar“ | `systemctl --user restart game-timer`; Log `journalctl --user -u game-timer`. |
| Keine Timer-Ansagen | „Ton an“ im Timer-Panel? Kabel UCA222 OUT → Pult, Kanal am Pult offen? Lautstärke: `pactl get-sink-volume @DEFAULT_SINK@` (soll 100 %). |
| Licht reagiert nicht auf Musik | Signal am UCA222-Eingang? Log zeigt „music stopped“ bzw. „input very low even at max gain: turn up the mixer output“ → am Pult REC OUT lauter. |
| Auto-Mix wechselt nicht | Nur ein Genre kann aktiv sein; ohne Musik läuft die Musikpause. Im Log stehen Wechsel und Gründe. |
| Einlauf zu langsam / ungleichmäßig | Einläufe laufen im Takt des QLC+-Beat-Trackers; der braucht Musik am Eingang und verliert gelegentlich einen Beat. Nach 60 s wird abgebrochen. |
| Spotify-Tasten mit Warndreieck | Spotify nicht angemeldet oder kein Gerät aktiv: Musik starten und „Song-Info“ drücken; ggf. Anmeldung neu machen ([entwicklung.md](entwicklung.md#spotify-verbinden)). |
| Lauter/Leiser ohne Wirkung | Das Spotify-Gerät erlaubt keine Lautstärke-Fernsteuerung (Handy-Apps) – Laptop/Desktop-App nutzen. |
| Pi-Desktop im Browser (noVNC) schwarz / keine Verbindung | `systemctl --user restart wayvnc-view`. |
| Lampen reagieren nicht, Zelt-Licht Live aber schon | USB-Interface eingesteckt (`lsusb` zeigt `0403:6001`)? QLC+ nach dem Einstecken neu starten (`systemctl --user restart qlcplus`). Adresse und Kanalmodus am Gerät prüfen ([hardware.md](hardware.md#dmx-adressen-universum-1)), Abschlusswiderstand am Kettenende. Flackern oder gar keine Reaktion: Interface-Typ prüfen ([hardware.md](hardware.md#dmx-interface-in-qlc)). |
| Uhrzeiten im Log falsch | Der Pi hat keine Echtzeituhr; bis zur Zeitsynchronisation nach dem Start und generell in UTC. |
| QLC+-Oberfläche startet nicht / Grafikfehler | `QLC_3D=0` in `~/bin/qlcplus-start.sh` setzen (startet ohne 3D-Ansicht). |

Nach einem Neustart des Pi startet alles automatisch: die User-Dienste (QLC+ sobald der Desktop per Autologin
läuft) dank `loginctl enable-linger`, Companion, Zelt-Licht Live und noVNC als Systemdienste. QLC+ braucht nach dem Booten
etwa 30 s.
