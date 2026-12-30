#!/bin/bash
mountpoint -q /mnt/card && sudo mount -o remount,rw /boot  # with a read only card
sudo sed -i "s/dev\/fb1/dev\/fb0/g"  /usr/share/X11/xorg.conf.d/99-fbturbo.conf
sudo sed -i "s/dtoverlay=waveshare35a:rotate=270/##no_waveshare_overlay/g" /boot/config.txt
sync
if mountpoint -q /mnt/card; then
    sudo mount -o remount,ro /boot
    sudo /usr/local/sbin/recur-card save /usr/share/X11/xorg.conf.d/99-fbturbo.conf
fi
sudo reboot



