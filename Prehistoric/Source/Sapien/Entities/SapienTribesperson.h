#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SapienTribesperson.generated.h"

class UPoseableMeshComponent;

/** What a tribe member is busy with. */
UENUM()
enum class ESapienRoutine : uint8
{
	Stand,   // at ease
	Watch,   // looking out, a hand shading the eyes now and then
	Knap,    // squatting, striking a core with a hammerstone
	Scrape,  // kneeling low, working a hide with both hands
	Tend,    // squatting by the fire, poking it
	Sit      // seated on the ground
};

/** A tribe member at a camp task. Legs and arms use two-bone inverse kinematics, so both soles meet uneven ground. */
UCLASS()
class ASapienTribesperson : public AActor
{
	GENERATED_BODY()
public:
	ASapienTribesperson();
	bool Setup(const FString& Name, ESapienRoutine InRoutine = ESapienRoutine::Stand);
	virtual void Tick(float DeltaSeconds) override;
private:
	UPROPERTY() TObjectPtr<UPoseableMeshComponent> Body;
	ESapienRoutine Routine = ESapienRoutine::Stand;
	float Phase = 0.f;
	float SoleToAnkle[2] = { 8.f, 8.f };
	float HipHeight = 95.f;
	bool bPosed = false;
};
