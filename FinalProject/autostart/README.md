# final-q autostart

By default `final-q` does **not** come up after a power-cycle — only `board-status`
autostarts — so after booting the UNO Q you'd otherwise have to redeploy/start it by
hand (and a "scan" would just hang with nothing listening). These files make `final-q`
start on boot instead.

The board runs **one STM32-owning app at a time**, so `final-q` has to take the boot
slot from `board-status`. `install.sh` disables `board-status-autostart` and enables
`final-q-autostart`. The only thing you lose is the board's IP scrolling on the LED
matrix at boot — you reach the board over USB (`tools/deploy.py`) regardless, and the
Q reports its state over MQTT. Reversible any time with `uninstall.sh`.

## Install (needs the board's sudo password, which you enter)

```bash
# from the laptop, push the files to the board:
ADB=~/Library/Arduino15/packages/arduino/tools/adb/32.0.0/adb
"$ADB" push FinalProject/autostart/final-q-autostart.service /home/arduino/
"$ADB" push FinalProject/autostart/install.sh   /home/arduino/
"$ADB" push FinalProject/autostart/uninstall.sh /home/arduino/

# then on the board (adb shell, or the App Lab terminal):
sudo bash /home/arduino/install.sh
# test it immediately, no reboot needed:
sudo systemctl start final-q-autostart.service
```

## Revert

```bash
sudo bash /home/arduino/uninstall.sh
```

`final-q-autostart.service` mirrors the stock `board-status-autostart.service`: a
`oneshot` unit that runs `arduino-app-cli app restart user:final-q` after
`docker.service` + `arduino-app-cli.service` are up.
