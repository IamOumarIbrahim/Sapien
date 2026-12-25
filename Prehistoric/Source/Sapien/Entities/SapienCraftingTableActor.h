#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SapienCraftingTableActor.generated.h"

class UStaticMeshComponent;
class UTextRenderComponent;

UCLASS()
class SAPIEN_API ASapienCraftingTableActor : public AActor
{
	GENERATED_BODY()

protected:
	virtual void BeginPlay() override;


public:
	ASapienCraftingTableActor();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Crafting")
	TObjectPtr<UStaticMeshComponent> CubeMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Crafting")
	TObjectPtr<UTextRenderComponent> LabelText;
};
