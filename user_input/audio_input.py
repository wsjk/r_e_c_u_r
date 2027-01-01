import threading
import time
from collections import deque

import numpy as np
import pyaudio


class AudioInput(object):
    """Keeps the newest moment of sound from the first microphone or line input found.

    Finding and opening a device can take a second, so that happens in a thread. The sound then arrives
    in a callback, so read() never waits for it.
    """
    CHUNK = 512  # samples in each delivery
    WINDOW = 2048  # samples kept: 43 ms at 48 kHz, long enough to tell bass notes from mids
    TIMEOUT = 1.0  # s without sound before the input counts as unplugged

    def __init__(self):
        self.rate = None
        self._chunks = deque(maxlen=self.WINDOW // self.CHUNK)
        self._last_time = 0
        self._channels = 1
        self._audio = self._stream = None
        self._is_wanted = False
        self._lock = threading.Lock()
        self._pending = 0

    @property
    def is_listening(self):
        return self._stream is not None and time.time() - self._last_time < self.TIMEOUT

    @property
    def is_opening(self):
        return self._pending > 0

    def open(self):
        if not self.is_opening:
            self._change(True)

    def close(self):
        # wait for it, as sound must not arrive while python is shutting down
        self._change(False).join(1)

    def read(self):
        ######## the last WINDOW samples from -1 to 1, or None without a working input ########
        if not self.is_listening or len(self._chunks) < self._chunks.maxlen:
            return None
        samples = np.frombuffer(b''.join(list(self._chunks)), dtype=np.int16) / 32768.0
        return samples.reshape(-1, self._channels).mean(axis=1)

    def _change(self, is_wanted):
        self._is_wanted = is_wanted
        self._pending += 1
        thread = threading.Thread(target=self._apply, daemon=True)
        thread.start()
        return thread

    def _apply(self):
        with self._lock:
            try:
                if self._audio and not (self._is_wanted and self.is_listening):
                    self._stop()
                if self._is_wanted and not self._audio:
                    self._start()
            except Exception as error:  # portaudio raises several kinds, and the app must go on without sound
                print('audio input failed: {}'.format(error))
            finally:
                self._pending -= 1

    def _start(self):
        self._audio = pyaudio.PyAudio()  # a new one each time: it only looks for devices when it is made
        devices = [self._audio.get_device_info_by_index(i) for i in range(self._audio.get_device_count())]
        for device in devices:
            # some inputs refuse mono, others refuse stereo
            for channels in range(1, min(2, int(device['maxInputChannels'])) + 1):
                try:
                    self._open_stream(device, channels)
                    print('audio input is {}'.format(device['name']))
                    return
                except (IOError, ValueError) as error:
                    print('could not open {}: {}'.format(device['name'], error))
        self._stop()

    def _open_stream(self, device, channels):
        self._chunks.clear()
        self._channels = channels
        self.rate = int(device['defaultSampleRate'])
        self._last_time = time.time()
        self._stream = self._audio.open(
            format=pyaudio.paInt16, channels=channels, rate=self.rate, input=True,
            input_device_index=device['index'], frames_per_buffer=self.CHUNK, stream_callback=self._receive)

    def _receive(self, data, frame_count, time_info, status):
        self._chunks.append(data)
        self._last_time = time.time()
        return None, pyaudio.paContinue

    def _stop(self):
        stream, audio = self._stream, self._audio
        self._stream = self._audio = None
        try:
            if stream:
                stream.close()
        finally:
            audio.terminate()
