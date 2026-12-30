"""The sd card can be read only, with a layer in RAM on top of it (docs/read_only_card.md). Files that have to
survive a restart are then copied to the card in the background, which unlocks it for a moment."""
import os
import subprocess
import threading
import time

CARD = '/mnt/card'
SAVE_COMMAND = ['sudo', '-n', '/usr/local/sbin/recur-card', 'save']
EXTERNAL_DEVICES = '/media/'

changes = threading.Condition()
waiting = set()
is_saving = False


def is_locked():
    return os.path.ismount(CARD)


def keep(path):
    ######## call this after changing or removing a file that has to be there after a restart ########
    global is_saving
    if path.startswith(EXTERNAL_DEVICES) or not is_locked():
        return
    with changes:
        waiting.add(path)
        if not is_saving:
            is_saving = True
            threading.Thread(target=_save).start()


def wait_until_kept(timeout=10):
    with changes:
        return changes.wait_for(lambda: not is_saving, timeout)


def _save():
    global is_saving
    while True:
        time.sleep(0.3)  # several changes often come together
        with changes:
            paths = sorted(waiting)
            waiting.clear()
            if not paths:
                is_saving = False
                changes.notify_all()
                return
        try:
            if subprocess.call(SAVE_COMMAND + paths) != 0:
                print('could not save to the card: {}'.format(paths))
        except OSError as error:
            print('could not save to the card: {!r}'.format(error))
