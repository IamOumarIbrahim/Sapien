"""Slight tribal differences only. Type 1 is the original man / woman. Joint limits are not per type."""
VARIANTS={
 1:dict(stature=0.0,braid=1.0,macro={},race={"african":.45,"caucasian":.40,"asian":.15},face={}),
 # Type 2: a little shorter and broader, wide cheekbones, broad low nose, square jaw
 2:dict(stature=-.035,braid=.75,macro={"muscle":.04,"weight":.05},race={"african":.30,"caucasian":.25,"asian":.45},
        face={"cheek/*-cheek-bones-incr":.55,"nose/nose-width2-incr":.3,"nose/nose-scale-depth-decr":.25,
              "chin/chin-bones-incr":.3,"head/head-square":.3,"forehead/forehead-scale-vert-decr":.25,
              "torso/measure-shoulder-dist-incr":.3,"torso/torso-scale-depth-incr":.2,"hip/hip-scale-horiz-incr":.15}),
 # Type 3: a little taller and leaner, long narrow face, high nose bridge, narrower shoulders
 3:dict(stature=.045,braid=1.2,macro={"muscle":-.07,"weight":-.05,"proportions":.1},race={"african":.65,"caucasian":.30,"asian":.05},
        face={"head/head-oval":.45,"head/head-scale-vert-incr":.15,"nose/nose-scale-vert-incr":.25,"nose/nose-hump-incr":.25,
              "mouth/mouth-lowerlip-volume-incr":.25,"mouth/mouth-upperlip-volume-incr":.2,"chin/chin-height-incr":.2,
              "torso/measure-shoulder-dist-decr":.3,"torso/measure-napetowaist-dist-incr":.2}),
 # Type 4: slim build, lean muscle, healthy adult
 4:dict(stature=.01,braid=1.0,macro={"muscle":-.22,"weight":-.24},race={"african":.35,"caucasian":.35,"asian":.30},
        face={"head/head-oval":.3,"torso/measure-shoulder-dist-decr":.15,"torso/measure-waist-circ-decr":.3,"hip/hip-scale-horiz-decr":.2}),
}
