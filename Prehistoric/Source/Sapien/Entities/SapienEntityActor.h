#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Entities/SapienEntityTypes.h"
#include "SapienEntityActor.generated.h"

class UStaticMeshComponent;
class USkeletalMeshComponent;
class UTextRenderComponent;

UCLASS()
class SAPIEN_API ASapienEntityActor : public AActor
{
	GENERATED_BODY()

public:
	ASapienEntityActor();

	void InitFromDef(const FSapienEntityDef& Def);
	void UpdateHealthText();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Entity")
	TObjectPtr<UStaticMeshComponent> SphereMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Entity")
	TObjectPtr<USkeletalMeshComponent> SkeletalMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Entity")
	TObjectPtr<UTextRenderComponent> HealthText;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Entity")
	FString EntityName;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Entity")
	bool bHasHealth = false;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Entity")
	float Health = 0.f;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Entity")
	float MaxHealth = 0.f;
};
