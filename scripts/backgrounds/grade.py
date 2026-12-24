# Bloom and shading for a render: python grade.py IN.png OUT.webp [ink hex]
import sys
import numpy as np
from PIL import Image, ImageFilter
im = Image.open(sys.argv[1]).convert("RGB"); W, H = im.size
ink = np.array([int((sys.argv[3] if len(sys.argv) > 3 else "0b0d13")[i:i+2], 16) for i in (0, 2, 4)], np.float32)
a = np.asarray(im, np.float32)/255
hot = Image.fromarray((np.clip(a-.32, 0, 1)/.68*a.max(2, keepdims=True)*255).astype("uint8"))
glow = sum(k*np.asarray(hot.resize((W//4, H//4)).filter(ImageFilter.GaussianBlur(r*W/4)).resize((W, H), Image.BICUBIC), np.float32)/255 for r, k in ((.004, .4), (.014, .4), (.05, .5)))
a = 1-(1-a)*(1-np.clip(glow, 0, 1))
g = a.mean(2, keepdims=True); a = np.clip(g+(a-g)*1.22, 0, 1)          # colour back where the light was strongest
x = np.linspace(0, 1, W, dtype=np.float32)[None, :, None]; y = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
sm = lambda e0, e1, v: (lambda t: t*t*(3-2*t))(np.clip((v-e0)/(e1-e0), 0, 1))
keep = (.09+.91*sm(.28, .6, x))*(1-.88*(1-sm(.07, .2, y)))*(1-.87*sm(.82, .93, y))   # dark where the words are
o = a*255*keep+ink*(1-.6*keep)*(1-a.max(2, keepdims=True)*keep)
o += np.random.default_rng(1).normal(0, .8, (H, W, 1))                      # grain, so dark steps don't band
Image.fromarray(np.clip(o, 0, 255).astype("uint8")).save(sys.argv[2], quality=86, method=6)
