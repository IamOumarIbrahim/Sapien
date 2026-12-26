// Copyright Epic Games, Inc. All Rights Reserved.
// Use of this file is governed by the Unreal Engine End User License Agreement in LICENSE.txt (https://www.unrealengine.com/eula), unless a custom license from Epic governs your use.

#pragma once

#include "CoreMinimal.h"
#include "Camera/PlayerCameraManager.h"
#include "SapienCameraManager.generated.h"

/**
 *  Basic First Person camera manager.
 *  Limits min/max look pitch.
 */
UCLASS()
class ASapienCameraManager : public APlayerCameraManager
{
	GENERATED_BODY()
	
public:

	/** Constructor */
	ASapienCameraManager();

	/** A blow: Severity 0..1, From is the direction of the attacker (X ahead, Y right). */
	void AddHit(float Severity, const FVector2D& From);
	/** A landing: the head dips and jolts. */
	void AddLanding(float Severity);

protected:
	virtual void UpdateViewTarget(FTViewTarget& OutVT, float DeltaTime) override;

private:
	float Trauma = 0.f, Flash = 0.f, Dip = 0.f, DipSpeed = 0.f, Dead = 0.f, Clock = 0.f;
	FRotator Kick = FRotator::ZeroRotator;
};
