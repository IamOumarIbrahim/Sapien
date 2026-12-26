#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SapienPhysicsProp.generated.h"

class UPrimitiveComponent;
class UProceduralMeshComponent;
class UStaticMesh;
class UStaticMeshComponent;

/** A loose object under rigid body physics: it falls, rolls, can be thrown or dragged, and floats or sinks. */
UCLASS()
class ASapienPhysicsProp : public AActor
{
	GENERATED_BODY()

public:
	ASapienPhysicsProp();
	/** Density in kg per cubic metre of the bounding box; below 1000 it floats. */
	void Init(UStaticMesh* InMesh, const FVector& Scale, float Density);
	void Launch(const FVector& Velocity, AActor* Thrower);
	virtual void Tick(float DeltaSeconds) override;
	UPrimitiveComponent* GetBody() const;

private:
	UPROPERTY() TObjectPtr<UProceduralMeshComponent> Body;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Mesh;
	TWeakObjectPtr<AActor> Owner_;
	float Density_ = 700.f, Height = 10.f;
	bool bArmed = false;

	UFUNCTION()
	void OnBodyHit(UPrimitiveComponent* Self, AActor* Other, UPrimitiveComponent* OtherComp, FVector Impulse, const FHitResult& Hit);
};
