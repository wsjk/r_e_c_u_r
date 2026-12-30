#!/bin/bash
# Installs the commands. The card stays writable until: sudo recur-card lock
cd "$(dirname "$0")" || exit 1
if mountpoint -q /mnt/card; then
    echo "the card is read only now. first: sudo recur-card unlock, and restart"
    exit 1
fi
sudo install -m 755 recur-card /usr/local/sbin/recur-card &&
    sudo install -m 755 recur-card-init /sbin/recur-card-init &&
    sudo mkdir -p /mnt/card && sudo recur-card status
