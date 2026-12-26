#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "World/SapienClock.h"
#include "World/SapienBiomeWorld.h"
#include "World/SapienCelestialSky.h"
#include "World/SapienWeatherFX.h"
#include "World/SapienImmersion.h"
#include "Engine/World.h"
#include "Lab/SapienModelLab.h"
#include "SapienClockSubsystem.generated.h"

/** Owns the one clock of the running game world and advances it. */
UCLASS()
class SAPIEN_API USapienClockSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	FSapienClock Clock;

	virtual void OnWorldBeginPlay(UWorld& InWorld) override
	{
		Super::OnWorldBeginPlay(InWorld);
		// The model lab stands outside the game world: none of its terrain, sky, weather or lens.
		if (SapienLab::IsLab(&InWorld))
		{
			InWorld.SpawnActor<ASapienModelLab>();
			return;
		}
		InWorld.SpawnActor<ASapienBiomeWorld>(FVector::ZeroVector, FRotator::ZeroRotator);
		InWorld.SpawnActor<ASapienCelestialSky>(FVector::ZeroVector, FRotator::ZeroRotator);
		InWorld.SpawnActor<ASapienWeatherFX>(FVector::ZeroVector, FRotator::ZeroRotator);
		InWorld.SpawnActor<ASapienImmersion>(FVector::ZeroVector, FRotator::ZeroRotator);
	}

	virtual void Tick(float DeltaTime) override
	{
		Super::Tick(DeltaTime);
		Clock.Advance(DeltaTime);
	}

	virtual TStatId GetStatId() const override
	{
		RETURN_QUICK_DECLARE_CYCLE_STAT(USapienClockSubsystem, STATGROUP_Tickables);
	}

protected:
	virtual bool DoesSupportWorldType(const EWorldType::Type Type) const override
	{
		return Type == EWorldType::Game || Type == EWorldType::PIE;
	}
};
