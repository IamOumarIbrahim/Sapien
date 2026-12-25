#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SapienBiomeWorld.generated.h"

class UProceduralMeshComponent;
class UStaticMesh;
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

	/** Evaluates the procedural multi-scale fractal noise terrain height (in cm) at world (X, Y). */
	float GetTerrainHeightAt(float WorldX, float WorldY) const;

private:
	static constexpr int32 GridNX = 481;
	static constexpr int32 GridNY = 161;
	static constexpr float WorldMinX = -PortionSize * 1.5f; // -60000 cm (-600 m)
	static constexpr float WorldMaxX =  PortionSize * 1.5f; // +60000 cm (+600 m)
	static constexpr float WorldMinY = -PortionSize * 0.5f; // -20000 cm (-200 m)
	static constexpr float WorldMaxY =  PortionSize * 0.5f; // +20000 cm (+200 m)

	TArray<float> HeightGridM; // Stored in meters [GridNY * GridNX]

	struct FLandmarkPlacement
	{
		const TCHAR* CompName;
		const TCHAR* AssetPath;
		float WorldX;
		float WorldY;
		float PerimEmbedM;
		float YawDeg;
		float UniformScale;
		UStaticMesh* LoadedMesh = nullptr;
		FBox LocalBounds = FBox(ForceInit);
		float ComputedBaseZCm = 0.f;
	};

	TArray<FLandmarkPlacement> Landmarks;

	UPROPERTY()
	UMaterialInterface* TerrainBiomeMaterial = nullptr;

	void InitLandmarkSpecs();
	void BuildHeightGrid();
	void ConformHeightGridToLandmarks();
	void BuildProceduralTerrainChunks(USceneComponent* Root);
	void PlaceBiomeLandmarks(USceneComponent* Root);
	void BuildBiomeDressingAndTraces(USceneComponent* Root);
	void StartMapAuditSweep();
	void StartBiomeDressingAuditSweep();
};
