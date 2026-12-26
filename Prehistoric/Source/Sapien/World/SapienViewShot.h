#pragma once

#include "CoreMinimal.h"

class APlayerController;

/**
 * Picture checks from the command line: -SapienView=name [-SapienX= -SapienY= -SapienYaw= -SapienPitch=]
 * [-SapienTime=seconds] [-SapienAimSun] [-SapienFire] [-SapienItem="Flint Spear"]
 * [-SapienDrop=Flint -SapienDropX= -SapienDropY= -SapienCam=distance,height,degrees] saves Saved/Views/name.png and quits.
 */
namespace SapienViewShot
{
	void Start(APlayerController* PC);
}
