#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SapienBiomeWorld.generated.h"

UENUM()
enum class ESapienBiome : uint8
{
	Highland,
	Inland,
	Coastal
};

UCLASS()
class SAPIEN_API ASapienBiomeWorld : public AActor
{
	GENERATED_BODY()

public:
	ASapienBiomeWorld();

	virtual void BeginPlay() override;

	static constexpr float PortionSize = 4000.f;

	ESapienBiome GetBiomeAtLocation(const FVector& Location) const;
};
