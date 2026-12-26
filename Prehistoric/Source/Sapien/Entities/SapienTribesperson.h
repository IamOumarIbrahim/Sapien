#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SapienTribesperson.generated.h"

class UPoseableMeshComponent;

/** A tribe member standing idle. Legs use two-bone inverse kinematics so both soles meet uneven ground. */
UCLASS()
class ASapienTribesperson : public AActor
{
	GENERATED_BODY()
public:
	ASapienTribesperson();
	bool Setup(const FString& Name);
	virtual void Tick(float DeltaSeconds) override;
private:
	UPROPERTY() TObjectPtr<UPoseableMeshComponent> Body;
	float Phase = 0.f;
	float SoleToAnkle[2] = { 8.f, 8.f };
};
