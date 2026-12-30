"""Checks that saving never leaves half a file. Needs no Pi. Run with: python3 -m unittest discover tests"""
import os
import tempfile
import unittest
import xml.etree.ElementTree as ET
from unittest import mock

import test_slots  # stubs the modules that only exist on the Pi
from data_centre import safe_write
from data_centre.data import AsyncWrite, Data


class SafeWriteTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name + '/'
        self.data = Data.__new__(Data)
        self.data.PATH_TO_DATA_OBJECTS = self.folder
        self.data._update_json('banks.json', {'clip': 'old'})

    def read(self):
        return self.data._read_json('banks.json')

    def test_a_save_replaces_the_file_and_leaves_nothing_else(self):
        self.data._update_json('banks.json', {'clip': 'new'})
        self.assertEqual(self.read(), {'clip': 'new'})
        self.assertEqual(os.listdir(self.folder), ['banks.json'])

    def test_power_loss_before_the_swap_keeps_the_old_file(self):
        for step in ('fsync', 'replace'):
            with mock.patch.object(safe_write.os, step, side_effect=OSError):
                with self.assertRaises(OSError):
                    self.data._update_json('banks.json', {'clip': 'new'})
            self.assertEqual(self.read(), {'clip': 'old'})
        self.data._update_json('banks.json', {'clip': 'new'})  # what was left behind is not in the way
        self.assertEqual(self.read(), {'clip': 'new'})

    def test_data_that_can_not_be_saved_keeps_the_old_file(self):
        with self.assertRaises((TypeError, AttributeError)):  # a plugin changes how json fails
            self.data._update_json('banks.json', {'clip': object()})
        self.assertEqual(self.read(), {'clip': 'old'})

    def test_plugins_saving_at_the_same_time(self):
        writers = [AsyncWrite(self.folder + 'banks.json', {'clip': [number] * 2000}) for number in range(8)]
        for writer in writers:
            writer.start()
        for writer in writers:
            writer.join()
        self.assertEqual(len(self.read()['clip']), 2000)
        self.assertEqual(os.listdir(self.folder), ['banks.json'])

    def test_a_linked_file_stays_a_link(self):
        os.symlink(self.folder + 'banks.json', self.folder + 'link.json')
        self.data._update_json('link.json', {'clip': 'new'})
        self.assertTrue(os.path.islink(self.folder + 'link.json'))
        self.assertEqual(self.read(), {'clip': 'new'})

    def test_player_settings(self):
        self.data.PATH_TO_CONJUR_DATA = self.folder + 'settings.xml'
        with open(self.data.PATH_TO_CONJUR_DATA, 'w') as f:
            f.write('<isDevMode>0</isDevMode>'.join(('<settings>', '<playerType>a</playerType></settings>')))
        self.data.update_conjur_player_type('ofxomxplayer')
        root = ET.parse(self.data.PATH_TO_CONJUR_DATA).getroot()
        self.assertEqual((root.find('playerType').text, root.find('isDevMode').text), ('ofxomxplayer', '0'))
