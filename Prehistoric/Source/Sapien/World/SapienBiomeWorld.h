#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SapienBiomeWorld.generated.h"

class UProceduralMeshComponent;
class UMaterialInterface;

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

	static constexpr float PortionSize = 40000.f;

	ESapienBiome GetBiomeAtLocation(const FVector& Location) const;

	/** Evaluates the eroded terrain height (in cm) at world (X, Y). */
	float GetTerrainHeightAt(float WorldX, float WorldY) const;

private:
	// Terrain extents and resolution live in SapienTerrainGen.h.
	UPROPERTY()
	UMaterialInterface* TerrainBiomeMaterial = nullptr;

	UPROPERTY()
	UMaterialInterface* WaterMaterial = nullptr;

	void BuildProceduralTerrainChunks(USceneComponent* Root);
	void BuildWaterSurfaces(USceneComponent* Root);
	void BuildBiomeDressingAndTraces(USceneComponent* Root);
	void StartMapAuditSweep();
	void StartBiomeDressingAuditSweep();
};
