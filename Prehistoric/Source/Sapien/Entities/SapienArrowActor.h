#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SapienArrowActor.generated.h"

/** An arrow, sling stone or thrown spear in flight. Where it lands it becomes a pickup again. */
UCLASS()
class ASapienArrowActor : public AActor
{
	GENERATED_BODY()

public:
	ASapienArrowActor();
	void Launch(const FString& InItem, const FVector& InVelocity, float InDamage, AActor* InThrower);
	virtual void Tick(float DeltaSeconds) override;

private:
	UPROPERTY() TObjectPtr<class UStaticMeshComponent> Mesh;
	FString Item;
	FVector Velocity = FVector::ZeroVector;
	FQuat Along = FQuat::Identity;   // turns the mesh's long axis to +X
	float Damage = 0.f, Age = 0.f;
	TWeakObjectPtr<AActor> Thrower;
};
