// Copyright Epic Games, Inc. All Rights Reserved.
// Use of this file is governed by the Unreal Engine End User License Agreement in LICENSE.txt (https://www.unrealengine.com/eula), unless a custom license from Epic governs your use.


#include "SapienCameraManager.h"
#include "SapienCharacter.h"

ASapienCameraManager::ASapienCameraManager()
{
	// set the min/max pitch
	ViewPitchMin = -70.0f;
	ViewPitchMax = 80.0f;
}

void ASapienCameraManager::AddHit(float Severity, const FVector2D& From)
{
	Trauma = FMath::Min(1.f, Trauma + 0.3f + 0.6f * Severity);
	Flash = FMath::Max(Flash, Severity);
	// The head is thrown away from the blow.
	Kick += FRotator(From.X * 9.f, -From.Y * 5.f, -From.Y * 10.f) * (0.35f + Severity);
}

void ASapienCameraManager::AddLanding(float Severity)
{
	DipSpeed -= 260.f * Severity;
	Trauma = FMath::Min(1.f, Trauma + 0.55f * Severity);
}

void ASapienCameraManager::UpdateViewTarget(FTViewTarget& OutVT, float DeltaTime)
{
	Super::UpdateViewTarget(OutVT, DeltaTime);
	const ASapienCharacter* Body = Cast<ASapienCharacter>(OutVT.Target);
	if (!Body) return;
	const float Step = FMath::Min(DeltaTime, 0.05f);
	Clock += DeltaTime;
	Trauma = FMath::Max(0.f, Trauma - 1.3f * DeltaTime);
	Flash = FMath::Max(0.f, Flash - 0.9f * DeltaTime);
	Kick = FMath::RInterpTo(Kick, FRotator::ZeroRotator, DeltaTime, 6.f);
	DipSpeed += (-140.f * Dip - 16.f * DipSpeed) * Step; // damped spring
	Dip += DipSpeed * Step;
	Dead = Body->bDead ? FMath::Min(1.f, Dead + DeltaTime / 1.4f) : 0.f;

	auto Noise = [this](float Rate, float Seed) { return FMath::PerlinNoise1D(Clock * Rate + Seed); };
	const float Shake = Trauma * Trauma;
	const float Shiver = Body->bDead ? 0.f : Body->ShiverAmount;
	// Shivering comes in bouts, fast and small.
	const float Bout = Shiver * (0.6f + 0.4f * Noise(0.7f, 5.f));
	FRotator Add = Kick;
	Add.Pitch += Shake * 6.f * Noise(19.f, 1.f) + Bout * 0.55f * Noise(23.f, 11.f);
	Add.Yaw += Shake * 5.f * Noise(17.f, 2.f) + Bout * 0.45f * Noise(27.f, 13.f);
	Add.Roll += Shake * 7.f * Noise(15.f, 3.f) + Bout * 0.3f * Noise(21.f, 17.f);
	const float Fall = FMath::InterpEaseIn(0.f, 1.f, Dead, 2.f);
	Add.Roll += 68.f * Fall;
	Add.Pitch -= 12.f * Fall;
	OutVT.POV.Rotation = (FQuat(OutVT.POV.Rotation) * FQuat(Add)).Rotator();
	OutVT.POV.Location.Z += FMath::Clamp(Dip, -45.f, 10.f) - 105.f * Fall;

	const float Health = Body->HealthBar / FMath::Max(1.f, Body->MaxHealthBar);
	const float Critical = FMath::Clamp((0.35f - Health) / 0.35f, 0.f, 1.f);
	const float Pulse = 0.75f + 0.25f * FMath::Pow(FMath::Max(0.f, FMath::Sin(Clock * (5.f + 3.f * Critical))), 4.f);
	FPostProcessSettings& Post = OutVT.POV.PostProcessSettings;
	const float Vignette = FMath::Max3(Critical * 1.3f * Pulse, Flash * 1.1f, FMath::Max(Shiver, Body->HeatAmount) * 0.7f);
	const float Base = Post.bOverride_VignetteIntensity ? Post.VignetteIntensity : 0.4f;
	Post.bOverride_VignetteIntensity = true;
	Post.VignetteIntensity = FMath::Max(Base, 0.4f + FMath::Max(Vignette, Dead));
	const float Saturation = FMath::Clamp(1.f - FMath::Max(Critical * 0.7f, Flash * 0.85f) - 0.3f * Shiver - Dead, 0.f, 1.f);
	Post.bOverride_ColorSaturation = true;
	Post.ColorSaturation = FVector4(Saturation, Saturation, Saturation, 1.f);
	Post.bOverride_SceneColorTint = true;
	Post.SceneColorTint = FMath::Lerp(FLinearColor::White, FLinearColor(0.82f, 0.9f, 1.f), Shiver);
	OutVT.POV.PostProcessBlendWeight = 1.f;
}
