#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SapienPickupActor.generated.h"

class UStaticMeshComponent;
class UTextRenderComponent;

UCLASS()
class SAPIEN_API ASapienPickupActor : public AActor
{
	GENERATED_BODY()

protected:
	virtual void BeginPlay() override;

	/** Rests the mesh on the drawn ground, leaning with the slope. */
	void Settle();


public:
	ASapienPickupActor();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Pickup")
	TObjectPtr<UStaticMeshComponent> SphereMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Pickup")
	TObjectPtr<UTextRenderComponent> LabelText;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Pickup")
	FString ItemName = TEXT("Stick");

	/** Changes what lies here; things without a model yet are plain spheres. */
	void SetItem(const FString& Name);
};
