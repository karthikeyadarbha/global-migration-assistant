#!/bin/sh
# Paint scripts/intro_picture.html with headless Chrome (macOS) and save it as
# the introduction's picture. The site itself runs no script.
set -e
cd "$(dirname "$0")/.."
shot=$(mktemp -d)
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new \
  --user-data-dir="$shot/profile" --window-size=1000,500 --force-device-scale-factor=2 \
  --hide-scrollbars --screenshot="$shot/intro.png" "file://$PWD/scripts/intro_picture.html" 2>/dev/null
sips -s format jpeg -s formatOptions 85 "$shot/intro.png" --out app/web/static/intro.jpg >/dev/null
rm -r "$shot"
