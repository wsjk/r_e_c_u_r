import json
import os
import threading

from data_centre import card

# plugins save from their own threads. one save at a time, so two can't share a temporary file
write_lock = threading.Lock()


def write_safely(path, content):
    ######## replaces the file in one step, so losing power leaves the old or the new version, never half of one ########
    path = os.path.realpath(path)
    folder, name = os.path.split(path)
    temporary = os.path.join(folder, '.{}.tmp'.format(name))
    with write_lock:
        with open(temporary, 'wb') as new_file:
            new_file.write(content)
            new_file.flush()
            os.fsync(new_file.fileno())
        os.replace(temporary, path)
        folder_handle = os.open(folder, os.O_RDONLY)
        try:
            os.fsync(folder_handle)  # so the new name is on the card too
        finally:
            os.close(folder_handle)
    card.keep(path)


def write_json_safely(path, data):
    write_safely(path, json.dumps(data, indent=4, sort_keys=True).encode())
