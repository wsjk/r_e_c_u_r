import queue
import subprocess
import threading


class ClipResolutions(object):
    """Looks up how big clips are, in the background as each lookup takes a moment on a pi."""

    def __init__(self):
        self.labels = {}
        self.waiting = queue.Queue()
        threading.Thread(target=self._look_up_waiting, daemon=True).start()

    def get_label(self, path):
        ######## the shorter side of the picture, eg '720' or '1080', so upright clips compare too ########
        if not path:
            return ''
        if path not in self.labels:
            self.labels[path] = '..'
            self.waiting.put(path)
        return self.labels[path]

    def _look_up_waiting(self):
        while True:
            path = self.waiting.get()
            self.labels[path] = self._look_up(path)

    @staticmethod
    def _look_up(path):
        try:
            output = subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                                              'stream=width,height', '-of', 'csv=p=0', path], stdin=subprocess.DEVNULL, timeout=20)
            return str(min(int(side) for side in output.decode().split('\n')[0].strip(',').split(',')))
        except (OSError, ValueError, subprocess.SubprocessError):
            return '?'
