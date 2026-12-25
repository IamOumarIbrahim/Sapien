#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SapienCampfireActor.generated.h"

class UStaticMeshComponent;
class UTextRenderComponent;

UCLASS()
class SAPIEN_API ASapienCampfireActor : public AActor
{
	GENERATED_BODY()

protected:
	virtual void BeginPlay() override;


public:
	ASapienCampfireActor();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Fire")
	TObjectPtr<UStaticMeshComponent> FireMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Fire")
	TObjectPtr<UTextRenderComponent> LabelText;
};
