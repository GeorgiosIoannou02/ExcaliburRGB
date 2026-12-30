"""White Shark 258a:019d. Only the InputFX volatile RGB stream."""
import colorsys
import csv
import fcntl
import math
import os
from pathlib import Path
import struct

HEADER = bytes.fromhex("09 08 00 00 01 00 7a 01")
# Report 9, 8 bits x 519 feature bytes, from the wired EXCALIBUR.
FEATURE = bytes.fromhex("85 09 15 00 26 ff 00 75 08 95 07 09 02 81 00 "
                        "15 00 26 ff 00 19 01 29 02 75 08 96 07 02 b1 02")
MODES = ("Solid", "Breathe", "Wave", "Rainbow", "Color cycle", "Twinkle", "Off")
with Path(__file__).with_name("layout.csv").open() as source:
    KEYS = [tuple(map(float, row[1:5])) + (int(row[5]),)
            for row in csv.reader(source) if row and row[0].isdigit()]
X = [i // 6 / 20 for i in range(126)]
for x, y, w, h, index in KEYS:
    X[index] = (x - 49) / 661


def frame(mode, rgb, brightness, phase):
    packet = bytearray(520)
    packet[:8] = HEADER
    hue = colorsys.rgb_to_hsv(*(v / 255 for v in rgb))[0]
    for i, x in enumerate(X):
        color = rgb
        level = brightness / 100
        if mode == "Off":
            level = 0
        elif mode == "Breathe":
            level *= .55 - .45 * math.cos(math.tau * phase)
        elif mode == "Wave":
            level *= .12 + .88 * (.5 + .5 * math.cos(math.tau * (phase - x))) ** 2
        elif mode in ("Rainbow", "Color cycle"):
            offset = x if mode == "Rainbow" else 0
            color = [255 * v for v in colorsys.hsv_to_rgb((hue + offset - phase) % 1, 1, 1)]
        elif mode == "Twinkle":
            angle = phase * (1 + i * 17 % 13 / 16) + i * .618034
            level *= .08 + .92 * (.5 + .5 * math.sin(math.tau * angle)) ** 8
        elif mode != "Solid":
            raise ValueError(mode)
        start = 8 + 3*i
        packet[start:start+3] = bytes(int(v * level) for v in color)
    return packet


def devices(root=Path("/sys/class/hidraw")):
    for node in sorted(root.glob("hidraw*")):
        hid = node / "device"
        try:
            if "HID_ID=0003:0000258A:0000019D" not in (hid/"uevent").read_text().splitlines():
                continue
            if (hid/"../bInterfaceNumber").read_text().strip() != "01":
                continue
            if FEATURE in (hid/"report_descriptor").read_bytes():
                yield Path("/dev") / node.name
        except OSError:
            continue


def connect():
    paths = list(devices())
    if len(paths) != 1:
        raise OSError("Connect exactly one compatible wired EXCALIBUR and retry.")
    fd = os.open(paths[0], os.O_RDWR | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        # Recheck the open handle in case of USB renumbering.
        info = fcntl.ioctl(fd, 0x80084803, bytes(8))
        desc = bytearray(4100)
        struct.pack_into("I", desc, 0, 4095)
        fcntl.ioctl(fd, 0x90044802, desc)
        if struct.unpack("IHH", info) != (3, 0x258a, 0x019d) or FEATURE not in desc[4:]:
            raise OSError("Unexpected HID identity or report descriptor.")
        return fd
    except BaseException:
        os.close(fd)
        raise


def send(fd, packet):
    if len(packet) != 520 or packet[:8] != HEADER or any(packet[386:]):
        raise ValueError("Invalid lighting frame")
    # Linux x86_64 HIDIOCSFEATURE(520). A mutable buffer returns the byte count.
    if fcntl.ioctl(fd, 0xc2084806, bytearray(packet)) != 520:
        raise OSError("Incomplete HID feature report")
