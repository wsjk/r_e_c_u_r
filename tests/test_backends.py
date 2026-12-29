import json
import os
import unittest
from unittest import mock

import test_slots  # also fakes the libraries that only exist on a pi

from data_centre.data import Data

DEFAULTS = os.path.join(os.path.dirname(__file__), '..', 'json_objects', 'settings_default.json')


class BackendTest(unittest.TestCase):
    def load(self, saved_value):
        data = mock.MagicMock()
        with open(DEFAULTS) as f:
            data.default_settings = json.load(f)
        data.settings = {'video': {'VIDEOPLAYER_BACKEND': {
            'value': saved_value, 'options': ['omxplayer', 'ofvideoplayer', 'ofxomxplayer']}}}
        Data._drop_removed_backends(data)
        return data.settings['video']['VIDEOPLAYER_BACKEND']

    def test_omxplayer_is_no_longer_offered(self):
        self.assertEqual(self.load('ofvideoplayer'), {'value': 'ofvideoplayer', 'options': ['ofvideoplayer', 'ofxomxplayer']})

    def test_a_saved_omxplayer_becomes_the_default(self):
        self.assertEqual(self.load('omxplayer')['value'], 'ofxomxplayer')


if __name__ == '__main__':
    unittest.main()
