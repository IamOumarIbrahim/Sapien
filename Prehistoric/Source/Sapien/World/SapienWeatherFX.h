#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "World/SapienClock.h"
#include "SapienWeatherFX.generated.h"

class UProceduralMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UMaterialParameterCollection;
class UVolumetricCloudComponent;
class UPostProcessComponent;
class UDirectionalLightComponent;
class UPointLightComponent;
class UStaticMeshComponent;
class ASapienCampfireActor;

/**
 * Everything the sky does to the land: picks the weather (and rare disasters) by season, hour and region,
 * and shows it: rain, snow, dust and ash, haze and fog, clouds, lightning, wet and snowy ground, heat shimmer,
 * flood and drought water levels, earthquake shake, the erupting volcano, and campfire embers and flicker.
 */
UCLASS()
class SAPIEN_API ASapienWeatherFX : public AActor
{
	GENERATED_BODY()

public:
	ASapienWeatherFX();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	/** A lightning flash. The audio subsystem calls this and plays the thunder after it. */
	static void Flash(const UWorld* World, float Strength, float DistanceCm = 40000.f);
	/** How far off the current bolt is, so what is drawn matches when the thunder arrives. */
	float GetFlashDistance() const { return FlashDistance; }
	/** Ground wind of a sand or snow storm in cm/s, gusts included; zero in ordinary weather. Read-only for movement. */
	FVector GetStormWindVelocity() const { return StormWind; }

	/** What is falling and lying right now, for the immersion layer. */
	float GetRain() const { return RainNow; }
	float GetSnow() const { return SnowNow; }
	float GetDust() const { return DustNow; }
	float GetAsh() const { return AshNow; }
	float GetWetness() const { return Wetness; }
	float GetSnowCover() const { return SnowCover; }
	/** Brightness of the lightning flash this frame, 0 when dark. */
	float GetFlash() const
	{
		// stepped leader, main stroke, a dark gap, then a weaker re-strike: under a quarter second in all
		if (FlashLeft <= 0.f) return 0.f;
		const float Age = FlashTime - FlashLeft;
		const float Level = Age < 0.02f ? 0.45f : Age < 0.035f ? 0.f : Age < 0.085f ? 1.f : Age < 0.14f ? 0.f : Age < 0.17f ? 0.65f : Age < 0.19f ? 0.f : Age < 0.215f ? 0.35f : 0.f;
		return Level * FlashStrength;
	}

private:
	UPROPERTY() TObjectPtr<UMaterialInterface> FallMaterial;
	UPROPERTY() TObjectPtr<UMaterialInterface> EmberMaterial;
	UPROPERTY() TObjectPtr<UMaterialInterface> HazeMaterial;
	UPROPERTY() TObjectPtr<UMaterialInterface> CloudMaterial;
	UPROPERTY() TObjectPtr<UMaterialInterface> SmokeMaterial;
	UPROPERTY() TObjectPtr<UMaterialParameterCollection> Params;

	UPROPERTY() TObjectPtr<UProceduralMeshComponent> Rain;
	UPROPERTY() TObjectPtr<UProceduralMeshComponent> Snow;
	UPROPERTY() TObjectPtr<UProceduralMeshComponent> Dust;
	UPROPERTY() TObjectPtr<UProceduralMeshComponent> Ash;
	UPROPERTY() TObjectPtr<UProceduralMeshComponent> Lava;
	UPROPERTY() TObjectPtr<UVolumetricCloudComponent> Clouds;
	UPROPERTY() TObjectPtr<UPostProcessComponent> Haze;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> HazeMID;
	UPROPERTY() TObjectPtr<UMaterialInterface> GlareMaterial;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> GlareMID;
	UPROPERTY() TObjectPtr<UDirectionalLightComponent> Lightning;
	UPROPERTY() TObjectPtr<UPointLightComponent> Crater;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Plume;
	UPROPERTY() TArray<TObjectPtr<UMaterialInstanceDynamic>> PlumeMID;
	UPROPERTY() TObjectPtr<UMaterialInterface> PlumeMaterial;
	UPROPERTY() TObjectPtr<UProceduralMeshComponent> Cinders;

	static constexpr float FlashTime = 0.24f;
	float FlashDistance = 40000.f, DroughtNow = 0.f;
	FVector StormWind = FVector::ZeroVector;

	TMap<TWeakObjectPtr<ASapienCampfireActor>, TWeakObjectPtr<UPointLightComponent>> Fires;

	EWeatherType LastWeather = EWeatherType::Clear;
	bool bAuto = true;
	float NextChange = 150.f, EventLeft = 0.f, FireScan = 0.f, FlashLeft = 0.f, FlashStrength = 0.f;
	float RainNow = 0.f, SnowNow = 0.f, DustNow = 0.f, AshNow = 0.f, CloudNow = 0.f, FogNow = 0.008f;
	float Wetness = 0.f, SnowCover = 0.f, WaterOffset = 0.f, Puddle = 0.f, AutumnNow = 0.f, OmenLeft = 0.f;
	FVector LastShake = FVector::ZeroVector;

	UProceduralMeshComponent* MakeParticles(FName Name, UMaterialInterface* Material, int32 Count, float Box, float Height);
	void Direct(float DeltaSeconds, struct FSapienClock& Clock, const FVector& Eye);
	void UpdateFires();
	void UpdateGlare(class APlayerController* PC, const class ASapienCelestialSky* Sky, const struct FSapienClock& Clock, const FVector& Eye, float Day);
};
