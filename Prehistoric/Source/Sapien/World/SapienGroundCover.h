#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SapienGroundCover.generated.h"

class UInstancedStaticMeshComponent;

/**
 * Grass, flowers and pebbles, placed only around the camera (the usual open-world "grass ring").
 * The cost depends on the ring radius, not on the world size. Placement is deterministic per cell.
 */
UCLASS()
class SAPIEN_API ASapienGroundCover : public AActor
{
	GENERATED_BODY()

public:
	ASapienGroundCover();
	virtual void Tick(float DeltaSeconds) override;
	/** Circles (X, Y, radius in cm) left bare, so grass never grows through a hand-made prop. */
	TArray<FVector> Clearings;

	/** Forces a rebuild, for example after the render distance changed. */
	void Refresh() { Centre = FIntPoint(MAX_int32, MAX_int32); }

private:
	struct FCell { TArray<TArray<FTransform>> PerMesh; };
	FCell BuildCell(const FIntPoint& Id) const;

	UPROPERTY()
	TArray<UInstancedStaticMeshComponent*> CoverLayers;

	TMap<FIntPoint, FCell> Cells;
	FIntPoint Centre = FIntPoint(MAX_int32, MAX_int32);
};
