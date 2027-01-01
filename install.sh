#!/bin/sh
# Installs Zamify for the current user. "./install.sh --uninstall" removes it;
# your history in ~/.local/share/zamify is kept.
set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
prefix=${PREFIX:-$HOME/.local}
lib=$prefix/lib/zamify
bin=$prefix/bin/zamify
desktop=$prefix/share/applications/zamify.desktop
icon=$prefix/share/icons/hicolor/scalable/apps/zamify.svg

if [ "${1:-}" = "--uninstall" ]; then
    rm -rf -- "$lib/zamify"
    rmdir -- "$lib" 2>/dev/null || true
    rm -f -- "$bin" "$desktop" "$icon"
    echo "Zamify was removed."
    exit 0
fi

if ! /usr/bin/python3 -c 'import numpy, PySide6.QtQuickControls2' 2>/dev/null ||
    ! command -v parec >/dev/null; then
    echo "Missing dependencies. On Arch Linux:" >&2
    echo "  sudo pacman -S --needed pyside6 python-numpy kirigami qqc2-desktop-style libpulse" >&2
    exit 1
fi

rm -rf -- "$lib/zamify"
mkdir -p "$lib" "$(dirname "$bin")" "$(dirname "$desktop")" "$(dirname "$icon")"
cp -r "$here/zamify" "$lib/zamify"
cp "$here/zamify/zamify.svg" "$icon"
cat >"$bin" <<EOF
#!/bin/sh
PYTHONPATH="$lib" exec /usr/bin/python3 -m zamify "\$@"
EOF
chmod +x "$bin"
# An absolute path works even where ~/.local/bin is not in the session's PATH.
sed "s|^Exec=zamify|Exec=\"$bin\"|" "$here/data/zamify.desktop" >"$desktop"
# A running Plasma session remembers which icons are missing and what they looked
# like. Outdate the theme's icon cache and tell the session to load icons again.
touch "$prefix/share/icons/hicolor"
dbus-send --session --type=signal /KIconLoader org.kde.KIconLoader.iconChanged int32:0 \
    2>/dev/null || true
echo "Installed. Start Zamify from the application launcher or run: $bin"
