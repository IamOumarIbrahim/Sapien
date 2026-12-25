#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SapienTutorial.generated.h"

class ASapienCharacter;
class ASapienEntityActor;
class ASapienPickupActor;
class UPointLightComponent;

/**
 * "Alone in the forest": the guided first minutes after the opening. The child wakes in the forest,
 * gathers, makes fire and a spear. -SapienTutorial starts it directly; -SapienTutorialTest plays it by itself.
 */
UCLASS()
class SAPIEN_API ASapienTutorial : public AActor
{
	GENERATED_BODY()

public:
	ASapienTutorial();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
	enum class EStep : uint8 { Wake, Stick, Sticks, Flint, Fire, Spear, Hunt, Camp, Done };

	UPROPERTY() TObjectPtr<UPointLightComponent> Glow;
	UPROPERTY() TArray<TObjectPtr<ASapienPickupActor>> Pickups;
	TSharedPtr<class SSapienCaption> Caption;
	TWeakObjectPtr<ASapienCharacter> Player;
	TWeakObjectPtr<AActor> Target;
	TWeakObjectPtr<ASapienEntityActor> Prey;
	EStep Step = EStep::Wake;
	float StepTime = 0.f;
	float FleeTimer = 0.f;
	float HintCooldown = 0.f;
	FVector Start = FVector::ZeroVector;
	FVector CampLocation = FVector::ZeroVector;

	bool bTest = false;
	float TestTime = 0.f;
	int32 TestShot = 0;

	void Enter(EStep NewStep);
	int32 Count(const TCHAR* Item) const;
	FVector FindForestStart() const;
	FVector FindCampLocation() const;
	/** A dry, unobstructed spot on the ground near the given point. */
	FVector ClearSpot(const FVector& Near, float Radius) const;
	ASapienPickupActor* Drop(const TCHAR* Item, const FVector& At);
	ASapienPickupActor* Nearest(const TCHAR* Item) const;
	ASapienEntityActor* SpawnDeer(const FVector& Near, float Distance);
	void TickTest(float DeltaSeconds);
	void Shot(const TCHAR* Name);
};
