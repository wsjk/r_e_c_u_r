#!/bin/bash
mountpoint -q /mnt/card && sudo mount -o remount,rw /boot  # with a read only card
sudo sed -i "s/dev\/fb0/dev\/fb1/g"  /usr/share/X11/xorg.conf.d/99-fbturbo.conf
sudo sed -i "s/##no_waveshare_overlay/dtoverlay=waveshare35a:rotate=270/g" /boot/config.txt
sync
if mountpoint -q /mnt/card; then
    sudo mount -o remount,ro /boot
    sudo /usr/local/sbin/recur-card save /usr/share/X11/xorg.conf.d/99-fbturbo.conf
fi
sudo reboot


