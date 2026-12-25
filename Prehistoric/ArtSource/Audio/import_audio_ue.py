"""Imports wav/*.wav into /Game/Audio/SFX and marks the loops.
UnrealEditor-Cmd Sapien.uproject -run=pythonscript -script=<this file>"""
import pathlib, sys
import unreal

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sounds import SOUNDS

DEST = "/Game/Audio/SFX"
if unreal.EditorAssetLibrary.does_directory_exist(DEST):
    unreal.EditorAssetLibrary.delete_directory(DEST)

tasks = []
for wav in sorted((HERE / "wav").glob("S_*.wav")):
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
    name = t.destination_name[2:].rsplit("_", 1)[0]
    if SOUNDS[name][0] in ("loop", "mono"):
        sound.set_editor_property("looping", True)
        # A loop faded to silence must keep running, not restart.
        sound.set_editor_property("virtualization_mode", unreal.VirtualizationMode.PLAY_WHEN_SILENT)
    unreal.EditorAssetLibrary.save_loaded_asset(sound)
    count += 1
unreal.log(f"Audio import: {count} of {len(tasks)} assets saved")
