"""Creates /Game/Maps/L_TestPath. Terrain, sky bodies and clock are spawned at runtime by USapienClockSubsystem."""
import unreal

PATH = "/Game/Maps/L_TestPath"
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

if unreal.EditorAssetLibrary.does_asset_exist(PATH):
    raise RuntimeError(PATH + " already exists; edit it in the editor or delete it first")
assert levels.new_level(PATH)

# Terrain height at the origin is 939 cm; the pawn's half height is 96 cm. Yaw faces the first cairn.
start = actors.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(0, 0, 1060), unreal.Rotator(roll=0, pitch=0, yaw=-20))
start.set_actor_label("Spawn")
route = actors.spawn_actor_from_class(unreal.load_class(None, "/Script/Sapien.SapienTestRoute"), unreal.Vector(0, 0, 0))
route.set_actor_label("TestRoute")
# ASapienCelestialSky drives these; it does not create them.
for cls in (unreal.DirectionalLight, unreal.SkyLight, unreal.SkyAtmosphere,
            unreal.ExponentialHeightFog, unreal.VolumetricCloud):
    env = actors.spawn_actor_from_class(cls, unreal.Vector(0, 0, 2000))
    env.set_actor_label(cls.__name__)
    if cls is unreal.DirectionalLight:
        # Outranks the sky actor's moonlight, which silences the "multiple directional lights" warning.
        env.light_component.set_editor_property("forward_shading_priority", 1)
assert levels.save_current_level()
unreal.log("L_TestPath saved")
