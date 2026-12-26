# Maps every arm joint of the rig to its human joint and measures the baked actions, frame by frame,
# as anatomical angles. Limits: American Academy of Orthopaedic Surgeons (AAOS) normal range of motion.
# blender -b --python-exit-code 1 --python joints.py
import bpy, os, math, json
from mathutils import Vector as V
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, "FPConsume.blend"))
sc = bpy.context.scene; rig = bpy.data.objects["SKEL_Man_T1"]; B = rig.pose.bones; D = math.degrees

LIMITS = {  # joint motion: (min, max) in degrees
    "shoulder flexion": (-60, 180), "shoulder abduction": (-45, 180), "shoulder rotation (+ external)": (-70, 90),
    "elbow flexion": (0, 150), "forearm rotation (+ supination)": (-80, 80),
    "wrist flexion": (-70, 80), "wrist deviation (+ radial)": (-30, 20),
    "finger MCP flexion": (-45, 90), "finger MCP abduction": (-20, 20), "finger PIP flexion": (0, 100), "finger DIP flexion": (-10, 90),
    "thumb MCP flexion": (-10, 55), "thumb IP flexion": (-15, 80)}

def angle(a, b): return D(a.angle(b, 0.0))
def signed(a, b, axis):
    a = a - axis * a.dot(axis); b = b - axis * b.dot(axis)
    return D(math.atan2(a.cross(b).dot(axis), a.dot(b))) if a.length > 1e-6 and b.length > 1e-6 else 0.0

def rest_hand(s):
    J = {b.name: b.head_local for b in rig.data.bones}
    h, i, p = J["hand_" + s], J["index_01_" + s], J["pinky_01_" + s]
    f = (J["middle_01_" + s] - h).normalized(); palm = (i - h).cross(p - h).normalized()
    if palm.dot(V((-1 if h.x > 0 else 1, 0, -1))) < 0: palm = -palm
    palm = (palm - f * palm.dot(f)).normalized()
    radial = (i - p); radial = (radial - f * radial.dot(f) - palm * radial.dot(palm)).normalized()
    return f, palm, radial

def measure():
    out = {}
    for s in "lr":
        side = 1 if s == "l" else -1                      # +x is the left of the body, -y is forward
        sh, el, wr = B["upperarm_" + s].head, B["lowerarm_" + s].head, B["hand_" + s].head
        hum, fore = (el - sh).normalized(), (wr - el).normalized()
        out[("shoulder flexion", s)] = D(math.atan2(-hum.y, -hum.z))
        out[("shoulder abduction", s)] = D(math.asin(max(-1, min(1, hum.x * side))))
        out[("elbow flexion", s)] = angle(hum, fore)
        hinge = hum.cross(fore).normalized()              # elbow flexion axis
        med = hinge * side                                # anatomical, follows the humerus when it rotates
        fwd = V((0, -1, 0)); fwd = (fwd - hum * fwd.dot(hum)).normalized()
        bent = (fore - hum * fore.dot(hum)).normalized()
        out[("shoulder rotation (+ external)", s)] = side * signed(fwd, bent, V((0, 0, 1)) if abs(hum.z) < .2 else -hum)
        # carry the rest hand frame onto the posed hand
        M = B["hand_" + s].matrix.to_3x3() @ B["hand_" + s].bone.matrix_local.to_3x3().inverted()
        f, palm, radial = (M @ v for v in rest_hand(s))
        pn = (palm - fore * palm.dot(fore)).normalized()
        up = -hum + fore * hum.dot(fore); up.normalize()  # where the palm faces when fully supinated
        out[("forearm rotation (+ supination)", s)] = D(math.atan2(pn.dot(up), pn.dot(med)))
        out[("wrist flexion", s)] = D(math.atan2(-fore.dot(palm), fore.dot(f)))
        out[("wrist deviation (+ radial)", s)] = D(math.asin(max(-1, min(1, -fore.dot(radial)))))
        for fi in ("index", "middle", "ring", "pinky", "thumb"):
            p1, p2, p3 = (B[f"{fi}_0{k}_{s}"] for k in (1, 2, 3))
            d1, d2, d3 = ((p.tail - p.head).normalized() for p in (p1, p2, p3))
            if fi == "thumb":
                out[("thumb MCP flexion", s, fi)] = angle(d1, d2); out[("thumb IP flexion", s, fi)] = angle(d2, d3); continue
            meta = (p1.head - wr).normalized()            # metacarpal: wrist to knuckle
            n = (palm - meta * palm.dot(meta)).normalized(); lat = meta.cross(n).normalized()
            out[("finger MCP flexion", s, fi)] = D(math.atan2(d1.dot(n), d1.dot(meta)))
            out[("finger MCP abduction", s, fi)] = D(math.asin(max(-1, min(1, d1.dot(lat)))))
            h = meta.cross(n).normalized()               # one hinge axis for the whole finger: flexion is positive
            out[("finger PIP flexion", s, fi)] = signed(d1, d2, h)
            out[("finger DIP flexion", s, fi)] = signed(d2, d3, h)
    return out

report = {}
for act in ("eat", "drink"):
    a = bpy.data.actions["A_FP_" + act.title()]; rig.animation_data.action = a; rig.animation_data.action_slot = a.slots[0]
    worst = {}
    for i in range(int(a.frame_range[0]), int(a.frame_range[1]) + 1):
        sc.frame_set(i)
        for k, v in measure().items():
            lo, hi = worst.get(k[0], (v, v)); worst[k[0]] = (min(lo, v), max(hi, v))
    report[act] = {n: [round(lo), round(hi)] for n, (lo, hi) in worst.items()}
    for n, (lo, hi) in LIMITS.items():
        a_, b_ = report[act][n]
        print(f"ROM {act:5s} {n:32s} {a_:5d} .. {b_:4d}   limit {lo:4d} .. {hi:4d}   {'OK' if a_ >= lo and b_ <= hi else 'FAIL'}")
json.dump(report, open(os.path.join(OUT, "rom.json"), "w"), indent=1)
