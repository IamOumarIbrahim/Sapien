#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SapienCelestialSky.generated.h"

class UStaticMeshComponent;
class UDirectionalLightComponent;
class UPostProcessComponent;
class UMaterialInstanceDynamic;
class ADirectionalLight;
class ASkyLight;

/**
 * Real orbiting Sun, 2K cratered single-angle phase-shaded Moon with atmospheric halo,
 * asymmetric Solar Corona, and 3D-direction prehistoric starfield + Milky Way.
 * Synced every tick to USapienClockSubsystem::Clock (time of day, lunar phase, seasons, weather, and eclipses).
 */
UCLASS()
class SAPIEN_API ASapienCelestialSky : public AActor
{
	GENERATED_BODY()

public:
	ASapienCelestialSky();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	FVector GetSunDirection() const { return CurrentSunDir; }
	FVector GetMoonDirection() const { return CurrentMoonDir; }

private:
	UPROPERTY()
	UStaticMeshComponent* SunMeshComp = nullptr;

	UPROPERTY()
	UStaticMeshComponent* MoonMeshComp = nullptr;

	UPROPERTY()
	UStaticMeshComponent* MoonHaloComp = nullptr;

	UPROPERTY()
	UStaticMeshComponent* CoronaPlaneComp = nullptr;

	UPROPERTY()
	UStaticMeshComponent* RaysComp = nullptr;

	UPROPERTY()
	UMaterialInstanceDynamic* RaysMID = nullptr;

	/** 0 to 1, eased so an eclipse never switches the light off in one frame. */
	float SolarCover = -1.f;

	UPROPERTY()
	UStaticMeshComponent* StarDomeComp = nullptr;

	UPROPERTY()
	UDirectionalLightComponent* MoonLightComp = nullptr;

	UPROPERTY()
	UPostProcessComponent* ExposurePPComp = nullptr;

	UPROPERTY()
	UMaterialInstanceDynamic* SunMID = nullptr;

	UPROPERTY()
	UMaterialInstanceDynamic* MoonMID = nullptr;

	UPROPERTY()
	UMaterialInstanceDynamic* MoonHaloMID = nullptr;

	UPROPERTY()
	UMaterialInstanceDynamic* CoronaMID = nullptr;

	UPROPERTY()
	UMaterialInstanceDynamic* StarMID = nullptr;

	TWeakObjectPtr<ADirectionalLight> LevelSunLight;
	TWeakObjectPtr<ASkyLight> LevelSkyLight;

	FVector ShadowSunDir = FVector::ZeroVector;
	FVector ShadowMoonDir = FVector::ZeroVector;
	FVector CurrentSunDir = FVector(0.f, 0.f, 1.f);
	FVector CurrentMoonDir = FVector(0.f, 0.f, -1.f);

	// Optional audit-only overrides (unused during normal gameplay)
	bool bAuditOverrideActive = false;
	float AuditPhaseDeg = 180.f;
	bool bAuditPinMoonSky = false;
	float AuditMoonElevDeg = 26.f;
	float AuditMoonAzimDeg = 12.f;

	void UpdateCelestialBodies(float DeltaSeconds);
	void StartSkyAuditSweep();

private:
	float CanopyAdapt = 0.f;
};
