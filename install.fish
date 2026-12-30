#!/usr/bin/fish
# Run as your normal desktop user.
cd (dirname (status filename)); or exit 1
/usr/bin/python -c 'from PySide6.QtWidgets import QApplication'; or exit 1
set -l dest "$HOME/.local/share/excalibur-rgb"
set -l apps "$HOME/.local/share/applications"
mkdir -p "$dest" "$apps"; or exit 1
install -m 644 lighting.py excalibur.py layout.csv InputFX-LICENSE README.md "$dest/"; or exit 1
printf '%s\n' '[Desktop Entry]' 'Type=Application' 'Name=Excalibur RGB' 'Icon=input-keyboard' "Exec=/usr/bin/python \"$dest/excalibur.py\"" 'Terminal=false' 'Categories=Utility;Qt;' > "$apps/excalibur-rgb.desktop"; or exit 1
echo 'Installed Excalibur RGB in the KDE application menu.'
set -l config "$HOME/.config"
if set -q XDG_CONFIG_HOME; and test -n "$XDG_CONFIG_HOME"
    set config "$XDG_CONFIG_HOME"
end
mkdir -p "$config/autostart"; or exit 1
sed '/^Exec=/s/$/ --background/' "$apps/excalibur-rgb.desktop" > "$config/autostart/excalibur-rgb.desktop"; or exit 1
echo 'Enabled background startup at desktop login.'
