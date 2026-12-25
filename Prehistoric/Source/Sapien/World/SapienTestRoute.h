#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SapienTestRoute.generated.h"

class UInstancedStaticMeshComponent;

/** An authored walking route, marked by stacked-stone cairns grounded on the runtime terrain. */
UCLASS()
class SAPIEN_API ASapienTestRoute : public AActor
{
	GENERATED_BODY()

public:
	ASapienTestRoute();

	/** World XY in cm, in walking order. The first point is the spawn. */
	UPROPERTY(EditAnywhere, Category = "Route")
	TArray<FVector2D> Waypoints;

	virtual void BeginPlay() override;

private:
	UPROPERTY()
	TObjectPtr<UInstancedStaticMeshComponent> Stones;
};
