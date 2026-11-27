import os
import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from instagraph.config import browser_environment


@unittest.skipUnless(hasattr(socket, 'AF_UNIX') and hasattr(os, 'getuid'), 'Unix desktop test')
class BrowserEnvironmentTests(unittest.TestCase):
    def test_discovers_display_without_overriding_existing_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            with socket.socket(socket.AF_UNIX) as display, socket.socket(socket.AF_UNIX) as bus:
                display.bind(str(Path(directory) / 'wayland-1'))
                bus.bind(str(Path(directory) / 'bus'))
                with patch.dict(os.environ, {'XDG_RUNTIME_DIR': directory}, clear=True):
                    result = browser_environment()
                    self.assertEqual(result['WAYLAND_DISPLAY'], 'wayland-1')
                    self.assertEqual(result['DBUS_SESSION_BUS_ADDRESS'], f'unix:path={directory}/bus')
                    self.assertNotIn('WAYLAND_DISPLAY', os.environ)
                with patch.dict(os.environ, {'XDG_RUNTIME_DIR': directory, 'WAYLAND_DISPLAY': 'custom', 'DBUS_SESSION_BUS_ADDRESS': 'custom-bus'}, clear=True):
                    result = browser_environment()
                    self.assertEqual(result['WAYLAND_DISPLAY'], 'custom')
                    self.assertEqual(result['DBUS_SESSION_BUS_ADDRESS'], 'custom-bus')

    def test_missing_runtime_leaves_environment_unchanged(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(Path, 'is_dir', lambda path: False):
            self.assertEqual(browser_environment(), {})


if __name__ == '__main__':
    unittest.main()
