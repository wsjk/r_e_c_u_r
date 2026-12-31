import json
import os
import queue
import signal
import subprocess
import threading
import time

from data_centre import card

VIDEO_TYPES = ('.mp4', '.mov', '.m4v', '.mkv', '.avi')
OUTPUT_FOLDER = '720p'  # the same folder and names as utils/recur720
BITS_PER_SECOND = 10000000
SPARE_BYTES = 100 * 1024 * 1024
# fits the picture in 1280x720, or 720x1280 if it is upright. ffmpeg turns rotated clips before this
RATIO = 'min(1,min(1280/max(iw,ih),720/min(iw,ih)))'
FIT = "scale=w='trunc(iw*{0}/2)*2':h='trunc(ih*{0}/2)*2':flags=fast_bilinear,setsar=1".format(RATIO)


class CannotConvert(Exception):
    pass


class Conversion(object):
    def __init__(self, source, is_part_of_all=False):
        self.source = source
        self.is_part_of_all = is_part_of_all
        self.is_cancelled = False
        self.use_in_slots = False
        self.progress = 0
        self.copy = None  # path of the 720p copy, once there is one
        self.length = None
        self.message = ''


class ClipConverter(object):
    """Makes 720p copies of clips with the pi's own video hardware, one at a time, in the background.

    Playing clips needs the same hardware, so it only works while set_paused(False), which the tk thread keeps up to date.
    """

    def __init__(self, folders):
        self.folders = folders  # copies go in a 720p folder in one of these, or on the drive that is mounted there
        self.waiting = queue.Queue()
        self.finished = queue.Queue()
        self.conversions = []
        self.current = None
        self.process = None
        self.is_paused = True
        threading.Thread(target=self._convert_waiting, daemon=True).start()

    def add(self, source, is_part_of_all=False):
        conversion = Conversion(source, is_part_of_all)
        self.conversions.append(conversion)
        self.waiting.put(conversion)
        return conversion

    def find(self, source):
        ######## the unfinished conversion of this clip, if there is one ########
        return next((c for c in list(self.conversions) if c.source == source and not c.is_cancelled), None)

    def is_working(self):
        return self.waiting.unfinished_tasks > 0

    def cancel(self, conversion):
        conversion.is_cancelled = True
        process = self.process
        if conversion is self.current and process:
            self._send_signal(process, signal.SIGKILL)
            process.wait()

    def cancel_all(self):
        for conversion in list(self.conversions):
            self.cancel(conversion)

    def set_paused(self, is_paused):
        self.is_paused = is_paused
        process = self.process
        if process and process.poll() is None:
            self._send_signal(process, signal.SIGSTOP if is_paused else signal.SIGCONT)

    @staticmethod
    def _send_signal(process, number):
        try:
            process.send_signal(number)
        except ProcessLookupError:
            pass  # it has just ended, and the thread that waits for it has not noted that yet

    def get_status(self):
        current = self.current
        if not current:
            return ''
        if self.is_paused:
            return 'convert waits: pause the clip to go on'
        others = len([c for c in list(self.conversions) if not c.is_cancelled]) - 1
        return 'convert {:2d}% {}{}'.format(current.progress, os.path.basename(current.source)[:24], ' +{}'.format(others) if others > 0 else '')

    def get_copy_path(self, source):
        for folder in self.folders:
            if source.startswith(folder + '/'):
                relative = source[len(folder) + 1:]
                if folder == self.folders[0]:  # usb drives are mounted in this one
                    drive, relative = relative.split('/', 1)
                    folder = os.path.join(folder, drive)
                if relative.startswith(OUTPUT_FOLDER + '/'):
                    raise CannotConvert('this is already a 720p copy')
                return os.path.join(folder, OUTPUT_FOLDER, os.path.splitext(relative)[0] + '_720p.mp4')
        raise CannotConvert('can not convert clips here')

    def _convert_waiting(self):
        while True:
            conversion = self.waiting.get()
            self.current = conversion
            try:
                if conversion.is_cancelled:
                    pass
                elif os.path.isdir(conversion.source):
                    self._add_folder(conversion)
                else:
                    self._convert(conversion)
            except CannotConvert as error:
                conversion.message = str(error)
            except Exception as error:  # the next clip should still get its turn
                print('convert failed for {}: {!r}'.format(conversion.source, error))
                conversion.message = 'convert failed'
            self.current = None
            self.conversions.remove(conversion)
            if not conversion.is_cancelled and not os.path.isdir(conversion.source):
                self.finished.put(conversion)
            self.waiting.task_done()

    def _add_folder(self, conversion):
        for folder, names, files in os.walk(conversion.source):
            if conversion.is_cancelled:
                return
            names[:] = sorted(n for n in names if n != OUTPUT_FOLDER and not n.startswith('.'))
            for name in sorted(files):
                if name.lower().endswith(VIDEO_TYPES) and not name.startswith('.'):
                    self.add(os.path.join(folder, name), is_part_of_all=True)

    def _convert(self, conversion):
        target = self.get_copy_path(conversion.source)
        if os.path.exists(target):
            conversion.length = self._read(target)[1]
            conversion.copy = target
            conversion.message = 'already converted'
            return

        video, length, audio = self._read(conversion.source)
        long_side, short_side = max(video['width'], video['height']), min(video['width'], video['height'])
        if long_side <= 1280 and short_side <= 720:
            raise CannotConvert('already 720p or smaller')
        if video['codec_name'] != 'h264' or video.get('pix_fmt') not in ('yuv420p', 'yuvj420p') or long_side > 1920 or short_side > 1088:
            raise CannotConvert('needs a computer: not 1080p h264')

        if card.is_locked() and not target.startswith(self.folders[0] + '/'):
            raise CannotConvert('card is read only: use a usb drive')
        os.makedirs(os.path.dirname(target), exist_ok=True)
        disk = os.statvfs(os.path.dirname(target))
        if disk.f_bavail * disk.f_frsize < length * BITS_PER_SECOND / 8 * 1.1 + SPARE_BYTES:
            raise CannotConvert('not enough space on the drive')

        # hidden from the browser until it is complete
        partial = os.path.join(os.path.dirname(target), '.' + os.path.basename(target) + '.partial.mp4')
        try:
            self._run_ffmpeg(conversion, partial, video, length, audio)
            if conversion.is_cancelled:
                return
            made, conversion.length, _ = self._read(partial)
            if abs(conversion.length - length) > 1 or max(made['width'], made['height']) > 1280:
                raise CannotConvert('convert failed: copy is not right')
            with open(partial, 'rb') as f:
                os.fsync(f.fileno())  # so pulling the power can't leave half a clip with the final name
            os.rename(partial, target)
            conversion.copy = target
            conversion.message = 'converted'
        finally:
            if os.path.exists(partial):
                os.remove(partial)

    def _run_ffmpeg(self, conversion, partial, video, length, audio):
        top, bottom = video['r_frame_rate'].split('/')
        fps = float(top) / float(bottom)
        command = ['nice', 'ffmpeg', '-nostdin', '-v', 'error', '-nostats', '-progress', 'pipe:1', '-y', '-c:v', 'h264_mmal', '-i', conversion.source,
                   '-map', '0:v:0', '-map', '0:a:0?', '-vf', FIT + (',fps=30' if fps > 31 else ''),
                   '-c:v', 'h264_omx', '-b:v', str(BITS_PER_SECOND), '-g', str(max(1, int(round(min(fps, 30) / 2)))),  # half a second
                   '-movflags', '+faststart']
        command += ['-c:a', 'copy'] if audio == 'aac' else ['-c:a', 'aac', '-b:a', '192k']

        while self.is_paused and not conversion.is_cancelled:
            time.sleep(0.2)
        if conversion.is_cancelled:
            return
        self.process = subprocess.Popen(command + [partial], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        if conversion.is_cancelled:  # it was cancelled just before there was a process to stop
            self._send_signal(self.process, signal.SIGKILL)
        try:
            for line in self.process.stdout:
                name, equals, value = line.strip().partition('=')
                if name == 'out_time_ms' and value.isdigit():  # these are microseconds
                    conversion.progress = min(99, int(int(value) / 10000 / length))
                elif not equals:
                    print('ffmpeg: {}'.format(line.strip()))
            if self.process.wait() != 0 and not conversion.is_cancelled:
                raise CannotConvert('convert failed')
        finally:
            self.process.stdout.close()
            self.process = None

    @staticmethod
    def _read(path):
        ######## the video stream, the length in seconds and the audio codec ########
        output = subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', path],
                                         stdin=subprocess.DEVNULL, timeout=30)
        details = json.loads(output.decode())
        video = next(s for s in details['streams'] if s['codec_type'] == 'video')
        audio = next((s['codec_name'] for s in details['streams'] if s['codec_type'] == 'audio'), None)
        return video, float(details['format']['duration']), audio
