#!/usr/bin/env python3
"""NASA SVS Deep Star Maps 2020 (public domain) -> 8K sRGB PNG for the star dome.
Needs numpy, pillow and OpenEXR. The sRGB curve keeps faint Milky Way detail in 8 bits."""
import os, urllib.request
import numpy as np, OpenEXR
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
URL = "https://svs.gsfc.nasa.gov/vis/a000000/a004800/a004851/starmap_2020_8k.exr"
EXR = os.path.join(HERE, "cache", "starmap_2020_8k.exr")
if not os.path.exists(EXR):
    os.makedirs(os.path.dirname(EXR), exist_ok=True)
    urllib.request.urlretrieve(URL, EXR)
a = np.clip(OpenEXR.File(EXR).channels()["RGB"].pixels, 0.0, 1.0)
s = np.where(a <= 0.0031308, a * 12.92, 1.055 * np.power(a, 1 / 2.4) - 0.055)
dither = np.random.default_rng(1).uniform(-0.5, 0.5, s.shape)
Image.fromarray(np.clip(s * 255.0 + dither, 0, 255).astype(np.uint8)).save(os.path.join(HERE, "T_Celestial_StarmapNASA.png"))
