import os
import sys
import signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtCore import QSettings, QLockFile, QStandardPaths
from PySide6.QtWidgets import QSystemTrayIcon, QMenu
from PySide6.QtGui import QIcon
import time
from threading import Event

from PySide6.QtCore import Qt, QTimer, QThread, Signal, QRectF
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (QApplication, QWidget, QLabel, QPushButton, QComboBox,
                               QSlider, QColorDialog, QVBoxLayout, QHBoxLayout, QGridLayout)
import lighting as led


class Stream(QThread):
    status = Signal(str)

    def __init__(self):
        super().__init__()
        self.stop = Event()
        self.latest = None

    def run(self):
        fd = None
        try:
            fd = led.connect()
            last = None
            sent = 0
            while not self.stop.is_set():
                start = time.monotonic()
                packet = self.latest
                if packet != last or start - sent >= 2:
                    led.send(fd, packet)
                    if last is None:
                        self.status.emit("Live  •  Changes apply immediately")
                    last, sent = packet, start
                self.stop.wait(max(0, start + 1/7 - time.monotonic()))
        except PermissionError:
            self.status.emit("Access denied. Install the udev rule and reconnect the cable.")
        except BlockingIOError:
            self.status.emit("Keyboard busy. Close other lighting apps and retry.")
        except OSError as error:
            self.status.emit(str(error))
        finally:
            if fd is not None:
                os.close(fd)


class Keyboard(QWidget):
    packet = bytes(520)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        scale = min(self.width()/730, self.height()/260)
        p.translate(self.width()/2, self.height()/2)
        p.scale(scale, scale)
        p.translate(-380, -137)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#10141c"))
        p.drawRoundedRect(QRectF(15, 9, 730, 256), 15, 15)
        for x, y, w, h, i in led.KEYS:
            c = QColor(*self.packet[8+3*i:11+3*i])
            rect = QRectF(x-w/2, y-h/2, w, h)
            p.setBrush(c.lighter(115))
            p.drawRoundedRect(rect, 5, 5)
            p.setBrush(QColor(33, 40, 54, 213))
            p.drawRoundedRect(rect.adjusted(2, 2, -2, -3), 4, 4)
            p.setBrush(c)
            p.drawRoundedRect(QRectF(x-5, y-2, 10, 4), 2, 2)
        p.end()


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Excalibur RGB")
        self.setMinimumWidth(660)
        self.resize(790, 560)
        self.color = QColor("#22dec7")
        self.phase = 0
        self.last = time.monotonic()
        self.stream = Stream()
        box = QVBoxLayout(self)
        box.setContentsMargins(26, 22, 26, 22)
        box.setSpacing(14)
        header = QHBoxLayout()
        title = QLabel("Excalibur L")
        title.setStyleSheet("font-size: 25px; font-weight: bold")
        header.addWidget(title)
        header.addStretch()
        header.addWidget(QLabel("WHITE SHARK    /    258A : 019D"))
        box.addLayout(header)
        self.board = Keyboard()
        self.board.setMinimumHeight(220)
        box.addWidget(self.board, 1)
        controls = QGridLayout()
        controls.setHorizontalSpacing(16)
        controls.setVerticalSpacing(10)
        box.addLayout(controls)
        self.mode = QComboBox()
        self.mode.addItems(led.MODES)
        self.mode.setCurrentText("Rainbow")
        self.mode.setMinimumWidth(155)
        self.picker = QPushButton()
        self.picker.clicked.connect(self.pick)
        self.set_color(self.color)
        controls.addWidget(QLabel("Effect"), 0, 0)
        controls.addWidget(self.mode, 1, 0)
        controls.addWidget(QLabel("Color / start hue"), 0, 1)
        controls.addWidget(self.picker, 1, 1)
        controls.setColumnStretch(3, 1)
        self.brightness = self.slider(controls, 0, "Brightness", 75, 0)
        self.speed = self.slider(controls, 1, "Speed", 40, 1)
        self.mode.currentTextChanged.connect(self.update_controls)
        self.update_controls()
        box.addSpacing(6)
        footer = QHBoxLayout()
        box.addLayout(footer)
        self.status = QLabel(self.detect())
        self.status.setWordWrap(True)
        footer.addWidget(self.status, 1)
        self.toggle = QPushButton("Start lighting")
        self.toggle.setStyleSheet("background:#49e0c5;color:#09241e;font-weight:bold;padding:10px 20px")
        self.toggle.clicked.connect(self.switch)
        footer.addWidget(self.toggle)
        self.stream.status.connect(self.status.setText)
        self.stream.finished.connect(self.finished)
        self.timer = QTimer(self)
        self.tray = None
        self.settings = None
        self.wanted = False
        self.retry = QTimer(self)
        self.retry.setSingleShot(True)
        self.retry.timeout.connect(self.start_stream)
        self.timer.timeout.connect(self.tick)
        self.tick()
        self.timer.start(40)

    def desktop(self, settings, background):
        self.settings = settings
        self.mode.setCurrentText(settings.value("effect", "Rainbow"))
        color = QColor(settings.value("color", "#22dec7"))
        if color.isValid():
            self.set_color(color)
        self.brightness.setValue(settings.value("brightness", 75, type=int))
        self.speed.setValue(settings.value("speed", 40, type=int))
        self.mode.currentTextChanged.connect(self.save)
        self.brightness.valueChanged.connect(self.save)
        self.speed.valueChanged.connect(self.save)
        self.setWindowIcon(QIcon.fromTheme("input-keyboard"))
        self.tray = QSystemTrayIcon(self.windowIcon(), self)
        menu = QMenu(self)
        menu.addAction("Show Excalibur RGB", self.reveal)
        menu.addSeparator()
        menu.addAction("Quit Excalibur RGB", QApplication.quit)
        self.tray.setContextMenu(menu)
        self.tray.setToolTip("Excalibur RGB")
        self.tray.activated.connect(self.activate_tray)
        self.tray.show()
        QApplication.instance().aboutToQuit.connect(self.shutdown)
        if not background:
            self.reveal()
        else:
            self.timer.setInterval(150)
        if settings.value("enabled", True, type=bool):
            self.switch()

    def save(self):
        if self.settings is None:
            return
        for key, value in (("effect", self.mode.currentText()), ("color", self.color.name()),
                           ("brightness", self.brightness.value()), ("speed", self.speed.value()),
                           ("enabled", self.wanted)):
            self.settings.setValue(key, value)
        self.settings.sync()

    def activate_tray(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.reveal()

    def reveal(self):
        self.timer.setInterval(40)
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def shutdown(self):
        self.save()
        self.retry.stop()
        self.stream.stop.set()
        self.stream.wait()
        if self.tray:
            self.tray.hide()

    def detect(self):
        paths = list(led.devices())
        if len(paths) != 1:
            return "Preview only  •  Connect one wired EXCALIBUR"
        if not os.access(paths[0], os.R_OK | os.W_OK):
            return "Keyboard detected  •  Install the udev rule to enable access"
        return f"Preview only  •  Ready on {paths[0]}"

    def slider(self, grid, row, name, initial, minimum):
        slider = QSlider(Qt.Horizontal)
        slider.setRange(minimum, 100)
        label = QLabel()
        label.setMinimumWidth(50)
        slider.valueChanged.connect(lambda v: label.setText(f"{v}%"))
        slider.setValue(initial)
        grid.addWidget(QLabel(name), row, 2)
        grid.addWidget(slider, row, 3)
        grid.addWidget(label, row, 4)
        return slider

    def update_controls(self):
        mode = self.mode.currentText()
        self.speed.setEnabled(mode not in ("Solid", "Off"))
        self.brightness.setEnabled(mode != "Off")
        self.picker.setEnabled(mode != "Off")
        self.phase = 0

    def pick(self):
        color = QColorDialog.getColor(self.color, self, "Choose LED color")
        if color.isValid():
            self.set_color(color)
            self.save()
            self.phase = 0

    def set_color(self, color):
        self.color = color
        self.picker.setText(color.name().upper())
        ink = "#10141c" if color.lightness() > 150 or color.green() > 155 else "white"
        self.picker.setStyleSheet(f"background:{color.name()};color:{ink};font-weight:bold")

    def tick(self):
        if not self.isVisible() and not self.wanted and self.tray:
            return
        now = time.monotonic()
        self.phase += (now - self.last) * (.04 + .76 * (self.speed.value()/100)**2)
        self.last = now
        packet = led.frame(self.mode.currentText(), self.color.getRgb()[:3],
                           self.brightness.value(), self.phase)
        self.board.packet = self.stream.latest = packet
        self.board.update()

    def switch(self):
        self.wanted = not self.wanted
        self.save()
        if self.wanted:
            self.start_stream()
        else:
            self.retry.stop()
            self.toggle.setEnabled(False)
            self.status.setText("Stopping…")
            self.stream.stop.set()
            if not self.stream.isRunning():
                self.finished()

    def start_stream(self):
        if not self.wanted or self.stream.isRunning():
            return
        self.tick()
        self.stream.stop.clear()
        self.status.setText("Connecting…")
        self.toggle.setText("Stop streaming")
        self.stream.start()

    def finished(self):
        self.toggle.setEnabled(True)
        if self.wanted and self.tray:
            self.status.setText(self.status.text() + "  •  Retrying in 5 s")
            self.retry.start(5000)
        else:
            self.wanted = False
            self.toggle.setText("Start lighting")
            if self.stream.stop.is_set():
                self.status.setText(self.detect())

    def closeEvent(self, event):
        if self.tray:
            self.save()
            self.hide()
            self.timer.setInterval(150)
            event.ignore()
        else:
            self.shutdown()
            event.accept()


def single_instance(window, background):
    path = QStandardPaths.writableLocation(QStandardPaths.RuntimeLocation) + "/excalibur-rgb"
    window.lock = QLockFile(path + ".lock")
    if not window.lock.tryLock(0):
        if not background:
            client = QLocalSocket()
            client.connectToServer(path)
            if not client.waitForConnected(1000):
                raise RuntimeError("Could not contact running Excalibur RGB")
            client.disconnectFromServer()
        return False
    QLocalServer.removeServer(path)
    server = window.server = QLocalServer(window)
    server.setSocketOptions(QLocalServer.UserAccessOption)

    def open_existing():
        client = server.nextPendingConnection()
        if client:
            client.deleteLater()
            window.reveal()

    server.newConnection.connect(open_existing)
    if not server.listen(path):
        raise RuntimeError(server.errorString())
    return True


if __name__ == "__main__":
    if "--probe" in sys.argv:
        paths = list(led.devices())
        if not paths:
            print("No matching wired EXCALIBUR feature interface")
            sys.exit(1)
        for path in paths:
            print(path, "258a:019d interface 01, feature 09, 520 bytes, access:",
                  os.access(path, os.R_OK | os.W_OK))
        sys.exit(0)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet("""
        QWidget {background:#1c2330;color:#e3edf8;font-size:14px}
        QPushButton, QComboBox {border:1px solid #536278;border-radius:7px;padding:8px}
        QSlider::groove:horizontal {height:6px;background:#424e62;border-radius:3px}
        QSlider::sub-page:horizontal {background:#49e0c5;border-radius:3px}
        QSlider::handle:horizontal {background:#eefaff;width:16px;margin:-5px 0;border-radius:8px}
        :disabled {color:#738097}
    """)
    window = Window()
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("Excalibur RGB")
    app.setDesktopFileName("excalibur-rgb")
    background = "--background" in sys.argv
    if not single_instance(window, background):
        sys.exit(0)
    signal.signal(signal.SIGTERM, lambda *_: app.quit())
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    window.desktop(QSettings("ExcaliburRGB", "lighting"), background)
    sys.exit(app.exec())
