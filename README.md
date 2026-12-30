# Excalibur RGB

Control the **White Shark Excalibur L** keyboard from CachyOS KDE. Pick a color, preview an effect and close the window to keep the lights running from the system tray.

![Excalibur RGB showing a rainbow across the keyboard with brightness and speed sliders](screenshots/rainbow.png)

*Rainbow in preview mode. The app streams lighting over wired USB and saves your choices on the computer. It never flashes firmware or writes onboard profiles.*

[Download ZIP](https://github.com/GeorgiosIoannou02/ExcaliburRGB/archive/refs/heads/main.zip) · [Install](#install) · [Gallery](#gallery) · [Troubleshooting](#troubleshooting) · [Uninstall](#uninstall)

## Compatibility

| Component | Support |
| --- | --- |
| Keyboard | White Shark Excalibur L, SINO WEALTH USB ID `258a:019d` |
| Connection | USB cable in wired mode. Bluetooth and the 2.4 GHz receiver are unsupported. |
| Desktop | Developed on CachyOS x86-64 with KDE Plasma 6 and Wayland |
| Runtime | System Python 3 and PySide6 (Qt 6) |
| Lighting | Main key backlight. The two side strips use the keyboard knob. |

The app checks USB interface 01 and its HID report descriptor. Other firmware revisions with a different descriptor may be skipped even if the USB ID matches.

## Install

Use **fish** as your regular desktop user. Close other lighting controllers and connect the keyboard in wired mode.

### 1. Download the source

Choose **Code → Download ZIP** on GitHub and extract the archive with Ark. Open the extracted folder containing `install.fish` in Konsole. If you extracted the main branch in Downloads, run

```fish
cd ~/Downloads/ExcaliburRGB-main
```

Alternatively, if you have Git installed, clone the repository instead of downloading the ZIP.

```fish
git clone https://github.com/GeorgiosIoannou02/ExcaliburRGB.git
cd ExcaliburRGB
```

### 2. Check the dependencies

```fish
pacman -Q python pyside6
```

If either package is missing, the following command installs it as part of a full system upgrade. Review the package list before confirming.

```fish
sudo pacman -Syu --needed python pyside6
```

### 3. Install the app and enable USB access

```fish
fish install.fish
sudo install -Dm644 70-excalibur-rgb.rules /etc/udev/rules.d/70-excalibur-rgb.rules
sudo udevadm control --reload-rules
```

The installer adds a KDE menu entry and enables startup at desktop login for your user. The system-wide udev rule grants the active local user raw access to interface 01 on matching devices. This interface also carries input reports, so other programs running as your user can access them. Excalibur RGB does not read keystrokes.

**Unplug and reconnect the USB cable** after reloading the rule. Never launch the GUI with sudo.

### 4. Verify and launch

```fish
python ~/.local/share/excalibur-rgb/excalibur.py --probe
```

Look for `access: True`. The probe checks the descriptor and file permissions without sending lighting commands. The device number can change after reconnecting.

Open **Excalibur RGB** from the KDE application menu or run

```fish
python ~/.local/share/excalibur-rgb/excalibur.py
```

On first launch the app starts Rainbow at 75% brightness and 40% speed. Select **Solid**, click the color button, enter `#22DEC7` and set brightness to 37% for a dim teal backlight. Changes apply immediately while streaming.

## Effects

| Effect | What you see |
| --- | --- |
| Solid | One steady color across the keys |
| Breathe | The selected color gently fades in and out |
| Wave | A band of light travels across the keys |
| Rainbow | A moving spectrum starting from the selected hue |
| Color cycle | All keys change hue together |
| Twinkle | Individual keys brighten and fade at different times |
| Off | The app keeps sending black frames to the main backlight |

**Brightness** scales the output. **Speed** adjusts the animation rate and is disabled for Solid and Off. Rainbow and Color cycle use the hue of your selection at full saturation.

## Gallery

| Solid · teal | Wave · orange |
| --- | --- |
| ![Solid teal key lighting](screenshots/solid.png) | ![A band of orange light crossing the keyboard](screenshots/wave.png) |
| **Twinkle · violet** | **Color picker** |
| ![Violet keys at different brightness levels](screenshots/twinkle.png) | ![Qt color picker with RGB, HSV and hexadecimal input](screenshots/picker.png) |

*Screenshots show the Qt preview. The layout approximates the physical keyboard. Hardware updates run at about seven frames per second.*

## System tray and startup

- **Close the window** to keep streaming in the background. Click the keyboard tray icon or launch the app again to reopen the controls.
- **Stop streaming** pauses USB updates and leaves the preview available. The keyboard may hold its last color. Choose **Off** to actively darken the keys.
- **Quit Excalibur RGB** from the tray menu to exit completely. If the keyboard stays on the last frame, reconnect the cable.
- **At KDE login**, the app starts hidden and restores the effect, color, brightness, speed and streaming state. If you stopped streaming, click **Start lighting** to resume.
- **Disable automatic startup** under System Settings → Autostart. The installer enables it again when rerun.

Preferences are stored in `~/.config/ExcaliburRGB/lighting.conf` by default. To update, quit from the tray, download the latest source, run `fish install.fish` in the new folder and reopen the app.

## Troubleshooting

| Symptom | What to try |
| --- | --- |
| No matching device | Check the wired switch position and cable. Run `lsusb -d 258a:019d` if you have usbutils installed. Connect only one matching keyboard. |
| Access denied | Reload the rule, reconnect the cable and run the probe again in your local KDE session. Check the actual node with `udevadm info -q property /dev/hidraw1`, replacing the number as needed. Look for `ID_USB_INTERFACE_NUM=01` and `uaccess`. |
| Keyboard busy | Quit competing controllers. The app retries a failed connection every five seconds while streaming is enabled. |
| Side lights stay unchanged | Hold the metal knob for two seconds to enter side-light mode. Press to cycle ten effects and Off. Turn to adjust brightness. Hold it again to return to volume control. See the [White Shark manual](https://whiteshark.gg/Documents/product_document/excalibur_l_manual_en-hr-4.pdf). |
| Can't find the window | Check hidden tray icons or reopen Excalibur RGB from the application menu. |

## How it works

[`excalibur.py`](excalibur.py) handles the Qt preview, tray, preferences and background worker. [`lighting.py`](lighting.py) renders 126 RGB slots and sends Linux hidraw feature reports. The only outgoing command is the temporary lighting stream.

| Bytes (zero-based) | Contents |
| --- | --- |
| 0–7 | `09 08 00 00 01 00 7A 01` including report ID 09 |
| 8–385 | 126 red, green, blue triples |
| 386–519 | Zero padding |

The worker repeats unchanged frames about every two seconds. It skips the persistent mode commands described by InputFX.

### Run the tests

From the source folder with Python and PySide6 installed, run

```fish
python -m unittest -v
fish -n install.fish
udevadm verify 70-excalibur-rgb.rules
```

The tests use Qt offscreen and simulated USB transfers. They check packet contents, effects, permission failures, background operation and saved settings. Physical LED behavior needs a connected keyboard.

## Uninstall

Quit from the tray first. With the default KDE configuration paths, run

```fish
rm -f ~/.config/autostart/excalibur-rgb.desktop
rm -f ~/.local/share/applications/excalibur-rgb.desktop
rm -rf ~/.local/share/excalibur-rgb
sudo rm -f /etc/udev/rules.d/70-excalibur-rgb.rules
sudo udevadm control --reload-rules
```

Reconnect the keyboard. To also remove saved preferences, run `rm -f ~/.config/ExcaliburRGB/lighting.conf`. If you set `XDG_CONFIG_HOME`, use that directory in place of `~/.config`.

## Credits

Thanks to [hunterprom/InputFX](https://github.com/hunterprom/InputFX) for the [keyboard implementation](https://github.com/hunterprom/InputFX/blob/aea60acd5f5a83cfc644513a23f5753aafa8e28e/src/InputFX/KeyboardLights.cs#L251-L324) and [protocol notes](https://github.com/hunterprom/InputFX/blob/aea60acd5f5a83cfc644513a23f5753aafa8e28e/docs/PROTOCOL.md). The [key layout](layout.csv) comes from InputFX and is distributed with its [MIT notice](InputFX-LICENSE).

Excalibur RGB is an independent project with no affiliation to White Shark or SINO WEALTH.
