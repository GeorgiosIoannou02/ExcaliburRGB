import os
import unittest
from unittest.mock import patch
os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
import lighting as led
from excalibur import Window


class Lighting(unittest.TestCase):
    def test_exact(self):
        expected = bytes.fromhex("0908000001007a01") + bytes([255, 17, 64])*126 + bytes(134)
        packet = led.frame("Solid", (255, 17, 64), 100, 0)
        self.assertEqual(packet, expected)
        with patch("lighting.fcntl.ioctl", return_value=520) as call:
            led.send(23, packet)
            call.assert_called_once_with(23, 0xc2084806, expected)
            packet[1] = 4
            with self.assertRaises(ValueError):
                led.send(23, packet)
            self.assertEqual(call.call_count, 1)

    def test_modes(self):
        for mode in led.MODES:
            def render(phase, level=100):
                return led.frame(mode, (255, 100, 0), level, phase)
            self.assertEqual(render(.5, 0)[8:], bytes(512))
            self.assertEqual(len(render(.5)), 520)
            self.assertEqual(render(.5)[386:], bytes(134))
            if mode not in ("Solid", "Off"):
                self.assertNotEqual(render(0), render(.4))
        self.assertEqual(led.frame("Off", (255, 255, 255), 100, 0)[8:], bytes(512))

    def test_background(self):
        from tempfile import TemporaryDirectory
        from PySide6.QtCore import QSettings
        app = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as tmp, patch("lighting.connect", side_effect=lambda: os.open(os.devnull, os.O_RDWR)), patch("lighting.send") as send:
            config = QSettings(tmp + "/test.ini", QSettings.IniFormat)
            window = Window()
            window.desktop(config, False)
            window.mode.setCurrentText("Solid")
            window.brightness.setValue(37)
            window.close()
            QTest.qWait(240)
            self.assertFalse(window.isVisible())
            self.assertTrue(window.stream.isRunning())
            self.assertTrue(send.called)
            window.shutdown()
            other = Window()
            other.desktop(config, True)
            self.assertFalse(other.isVisible())
            self.assertEqual(other.brightness.value(), 37)
            self.assertEqual(other.mode.currentText(), "Solid")
            other.reveal()
            self.assertTrue(other.isVisible())
            other.shutdown()
            app.processEvents()

    def test_window(self):
        app = QApplication.instance() or QApplication([])
        window = Window()
        window.show()
        with patch("lighting.connect", side_effect=PermissionError()):
            window.toggle.click()
            self.assertTrue(window.stream.wait(1000))
            app.processEvents()
            self.assertIn("Access denied", window.status.text())
        with patch("lighting.connect", side_effect=lambda: os.open(os.devnull, os.O_RDWR)), \
             patch("lighting.send") as send:
            window.mode.setCurrentText("Solid")
            self.assertFalse(window.speed.isEnabled())
            window.brightness.setValue(50)
            window.toggle.click()
            QTest.qWait(240)
            window.toggle.click()
            self.assertTrue(window.stream.wait(1000))
            app.processEvents()
            self.assertEqual(send.call_count, 1)
            self.assertEqual(send.call_args.args[1][8:11], bytes([17,111,99]))
        window.close()


if __name__ == "__main__":
    unittest.main()
