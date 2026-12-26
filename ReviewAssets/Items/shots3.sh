#!/bin/sh
cd "$(dirname "$0")"
./shot.sh stone_near -RenderOffscreen -SapienDrop=Stone -SapienCam=60,35,20
./shot.sh fibre_near -RenderOffscreen -SapienDrop="Plant Fibre" -SapienCam=80,55,20
./shot.sh cord_near -RenderOffscreen -SapienDrop=Cord -SapienCam=60,45,20
echo DONE
