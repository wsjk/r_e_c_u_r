# Read only sd card

Losing power while the Pi writes to its sd card can damage the card. With a read only card, the card is locked and all changes go to a layer in RAM. r_e_c_u_r copies the files that matter to the card, which unlocks it for a moment.

## What is kept after a restart

| | |
| --- | --- |
| banks, settings, shader banks, plugin presets | yes, saved to the card about a second after each change |
| composite output and display settings | yes |
| recordings | yes, in `recordings` on the usb drive. Recording needs a usb drive |
| 720p copies of clips on a usb drive | yes. Clips stored on the card can't be converted |
| code updates, files copied to the Pi, installed packages, new Wi-Fi networks | **no**. Unlock the card first |
| logs | no |

## Commands

Run these on the Pi. `lock` and `unlock` need a restart.

```
sudo recur-card status
sudo recur-card unlock      # then: sudo reboot
sudo recur-card lock        # then: sudo reboot
sudo recur-card save FILE   # keep one changed file without unlocking
```

## Install

```
~/r_e_c_u_r/dotfiles/read_only_card/install.sh
sudo touch /etc/recur-card-try-once   # optional: only the next start is read only
sudo recur-card lock
sudo reboot
```

After a successful try, make it permanent:

```
sudo rm /etc/recur-card-tried
sudo recur-card save /etc/recur-card-tried
```

## If the Pi does not start

Put the card in a computer and open `cmdline.txt` on the small partition. Remove `init=/sbin/recur-card-init`, and keep everything on one line. The Pi then starts with a writable card.

The Pi also starts with a writable card by itself if the RAM layer can't be made.

## How it works

`recur-card-init` runs before systemd. It mounts the card at `/mnt/card` and puts an overlay on top, with up to 160 MB of changes in RAM. `/boot` is read only too. `data_centre/card.py` calls `recur-card save` after each save.
