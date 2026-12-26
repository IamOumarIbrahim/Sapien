#!/bin/sh
cd "$(dirname "$0")"
while [ $(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits) -lt 5500 ]; do sleep 10; done
./shot.sh cord_near -RenderOffscreen -SapienDrop=Cord -SapienCam=60,45,20
echo DONE
