"""Cutscene textures -> tex/. Scanned surfaces in tex/ph are CC0 (Poly Haven: brown_leather, hessian_230, brown_mud_03).
Skin, eyes and lashes come from the CC0 MakeHuman asset pack (PACK); hair, wool and ivory are painted here."""
import numpy as np, pathlib, shutil
from PIL import Image
T = pathlib.Path(__file__).parent / 'tex'; PH = T / 'ph'
PACK = T.parent / 'mh'
rng = np.random.default_rng(3)


def noise(size, scales):
    acc = np.zeros(size[::-1])
    for s, a in scales:
        small = Image.fromarray((rng.random((s[1], s[0])) * 255).astype(np.uint8))
        acc += a * np.array(small.resize(size, Image.BICUBIC), float) / 255
    return acc / sum(a for _, a in scales)


def save(rgb, name):
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).save(T / name)


# her skin: soot and mud smeared over the scanned skin
skin = np.array(Image.open(PACK / 'skins/young_asian_female/young_lightskinned_female_diffuse3.png').convert('RGB').resize((2048, 2048)), float)
smear = np.clip((noise((2048, 2048), [((14, 14), 1), ((60, 60), .7), ((300, 300), .5)]) - .47) * 4.5, 0, 1)
speck = np.clip((noise((2048, 2048), [((700, 700), 1), ((90, 90), .5)]) - .66) * 7, 0, 1)
dirt = np.clip(smear * .62 + speck * .7, 0, .85)[..., None]
save(skin * np.array([.78, .64, .52]) * (1 - dirt) + np.array([52, 36, 26]) * dirt, 'T_W_Skin.png')

# strands: u across one strand, v from root (bottom) to tip (top)
def strand(name, root, tip):
    v = np.linspace(1, 0, 512)[:, None, None]                   # row 0 is the tip
    rgb = np.array(root) * (1 - v ** 1.6) + np.array(tip) * v ** 1.6
    streak = .55 + .9 * noise((512, 512), [((48, 3), 1), ((160, 6), .7)])
    save(rgb * streak[..., None], name)


strand('T_Strand_Hair.png', (16, 11, 9), (52, 34, 24))
strand('T_Strand_Wool.png', (30, 18, 11), (112, 72, 42))
strand('T_Strand_Collar.png', (48, 36, 26), (138, 116, 90))

wool = noise((1024, 1024), [((24, 24), .7), ((120, 120), 1), ((512, 512), .8)])
save(np.array([50, 31, 20]) * (.3 + 1.4 * wool[..., None]), 'T_Wool.png')
ivory = noise((512, 1024), [((6, 12), 1), ((80, 6), .5), ((256, 256), .25)])
save(np.array([92, 66, 38]) * (1 - ivory[..., None]) * 1.2 + np.array([214, 196, 158]) * ivory[..., None], 'T_Ivory.png')

shutil.copy(PACK / 'eyes/materials/brown_eye.png', T / 'T_Eye.png')
lash = next((PACK / 'eyelashes/eyelashes02').glob('*.png'))
shutil.copy(lash, T / 'T_Lash.png')
shutil.copy(PACK / 'teeth/teeth_base/teeth.png', T / 'T_Teeth.png')
