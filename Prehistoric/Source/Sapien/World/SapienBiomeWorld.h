#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SapienBiomeWorld.generated.h"

class UProceduralMeshComponent;
class UMaterialInterface;
class UStaticMesh;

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

	/** Render distance level: 0 Low, 1 Medium, 2 High (default), 3 Epic. Saved in GameUserSettings.ini. */
	static constexpr int32 NumRenderDistances = 4;
	static int32 GetRenderDistance();
	static const TCHAR* GetRenderDistanceName();
	void SetRenderDistance(int32 Level);
	/** How scattered props leave at the render distance, for side-by-side comparison in the debug panel. */
	enum class EFadeStyle : uint8 { Sharp, Staggered, Haze };
	static inline EFadeStyle FadeStyle = EFadeStyle::Sharp;
	void SetFadeStyle(EFadeStyle Style) { FadeStyle = Style; ApplyRenderDistance(); }

	/** Evaluates the eroded terrain height (in cm) at world (X, Y). */
	float GetTerrainHeightAt(float WorldX, float WorldY) const;

private:
	/** Raises (flood) or lowers (drought) every water surface, in cm. */
public:
	void SetWaterOffset(float Cm);

private:
	UPROPERTY()
	UProceduralMeshComponent* WaterMesh = nullptr;

	// Terrain extents and resolution live in SapienTerrainGen.h.
	UPROPERTY()
	UMaterialInterface* TerrainBiomeMaterial = nullptr;

	UPROPERTY()
	UMaterialInterface* WaterMaterial = nullptr;

	void BuildWorld();
	void ScatterProps();
	void ApplyRenderDistance();
	void BuildProceduralTerrainChunks(USceneComponent* Root);
	void BuildWaterSurfaces(USceneComponent* Root);
	void BuildBiomeDressingAndTraces(USceneComponent* Root);
	void StartMapAuditSweep();
	void StartBiomeDressingAuditSweep();
};
