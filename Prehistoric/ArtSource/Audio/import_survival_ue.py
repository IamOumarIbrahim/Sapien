"""Imports only the survival cues into /Game/Audio/SFX, leaving every other asset as it is.
UnrealEditor-Cmd Sapien.uproject -run=pythonscript -script=<this file>"""
import pathlib
import unreal

HERE = pathlib.Path(__file__).resolve().parent
NAMES = ["breath_calm", "breath_jog", "breath_hard", "breath_tired", "breath_pant", "breath_hurt", "breath_cold", "breath_thin",
         "breath_hold", "chatter", "water_scoop", "drink_sip", "swallow", "thunder", "thunder_far", "land_hard", "land_soft",
         "water_slap", "ear_ring", "tension", "bed_forest_day"]
LOOPS = {"tension", "bed_forest_day"}
DEST = "/Game/Audio/SFX"
tasks = []
for wav in sorted((HERE / "wav").glob("S_*.wav")):
    if wav.stem[2:].rsplit("_", 1)[0] not in NAMES:
        continue
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = str(wav), DEST, wav.stem
    t.automated, t.save, t.replace_existing = True, False, True
    tasks.append(t)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
count = 0
for t in tasks:
    sound = unreal.load_asset(f"{DEST}/{t.destination_name}")
    if not sound:
        unreal.log_error(f"Audio import failed: {t.destination_name}")
        continue
    loop = t.destination_name[2:].rsplit("_", 1)[0] in LOOPS
    sound.set_editor_property("looping", loop)
    sound.set_editor_property("virtualization_mode", unreal.VirtualizationMode.PLAY_WHEN_SILENT if loop else unreal.VirtualizationMode.RESTART)
    unreal.EditorAssetLibrary.save_loaded_asset(sound)
    count += 1
unreal.log(f"Survival audio import: {count} of {len(tasks)} assets saved")
