#!/bin/bash
# installs RomDrop on Batocera (v40+). run this over ssh:
#   curl -fsSL https://raw.githubusercontent.com/waifoof/RomDrop/main/install.sh | bash
set -e
SRC="https://raw.githubusercontent.com/waifoof/RomDrop/main/romdrop"
DEST=/userdata/system/romdrop
mkdir -p "$DEST" /userdata/system/services /userdata/romdrop/drop
for f in romdrop.py icon-180.png icon-192.png icon-512.png; do
    curl -fsSL "$SRC/$f" -o "$DEST/$f"
done
curl -fsSL "$SRC/service" -o /userdata/system/services/romdrop
chmod +x /userdata/system/services/romdrop
if command -v batocera-services >/dev/null 2>&1; then
    batocera-services enable romdrop
    # restart in the background so an update run from RomDrop's own terminal doesn't cut itself off
    setsid sh -c 'batocera-services stop romdrop; sleep 1; batocera-services start romdrop' >/dev/null 2>&1 < /dev/null &
else
    echo "batocera-services not found - start it with: /userdata/system/services/romdrop start"
    setsid sh -c '/userdata/system/services/romdrop stop; sleep 1; /userdata/system/services/romdrop start' >/dev/null 2>&1 < /dev/null &
fi
IP=$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for(i=1;i<=NF;i++) if($i=="src") print $(i+1)}')
echo
echo "RomDrop is running. Open this on your phone or computer (same Wi-Fi):"
echo "    http://${IP:-<your-batocera-ip>}:${ROMDROP_PORT:-8088}"
