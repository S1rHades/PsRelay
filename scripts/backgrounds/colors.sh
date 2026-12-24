#!/bin/bash
# Makes <scene>.js and <scene>-<colour>.webp for a rendered background, 10 to 15 minutes on 4 cores:
#   pip install bpy pillow numpy fonttools brotli; scripts/backgrounds/colors.sh chip|joystick|coil [width] [samples]
# The colours are ACCENTS in themes.js (rgb, light, deep, hue, sat); violet is nudged towards purple, or its light turns blue.
set -e
scene=$1
here=$(cd "$(dirname "$0")" && pwd); web=$here/../../psrelay/ui/web; work=$(mktemp -d); cd "$work"
python3 -c "
import sys
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont as at
f = TTFont(sys.argv[1]); f.flavor = None
(at(f, {'wght': 600}) if 'fvar' in f else f).save('Inter.ttf')" "$web"/fonts/inter-latin-wght-normal.woff2
while read -r name accent light deep hue sat; do
  ink=$(python3 -c "
import colorsys, sys
h, s = sys.argv[1:]
print('0b0d13' if h == '-' else ''.join('%02x' % round(c*255) for c in colorsys.hls_to_rgb(float(h)/360, .059, .27*float(s))))" "$hue" "$sat")
  python3 "$here/$scene.py" "${2:-1920}" "${3:-32}" "$name" "$accent" "$light" "$deep"
  python3 "$here/grade.py" "$name.png" "$web/$scene-$name.webp" "$ink"
done <<C
blue 1670d6 6ea8f2 423cc8 - 1
teal 10969e 6fd0d2 145aaa 190 1
violet a044e8 b0a4f6 b03cbe 255 1
rose ce3e90 f09bcb 783cc8 318 1
bronze c4883e e3c08a 964e3c 32 1
silver 8c98ac c9d1dd 54627c 215 .35
C
cp blue.js "$web/$scene.js"
