// First-person eating and drinking: arm animation, sounds on the bites and sips, head motion and falling water.
#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "SapienConsumeComponent.generated.h"

class ASapienCharacter;
class USkeletalMeshComponent;
class UInstancedStaticMeshComponent;
class UAnimSequence;

UCLASS()
class USapienConsumeComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	USapienConsumeComponent();

	bool IsBusy() const { return Action != EAction::None; }
	/** Returns false if the assets are missing, so the caller can fall back to an instant meal. */
	/** Food and gut are the totals the whole meal gives. */
	bool BeginEat(float Food = 20.f, float Gut = -8.f);
	bool BeginDrink(float WaterSurfaceZ);
	/** A spear jab: fast out, slower back. */
	void Thrust() { ThrustTime = 0.f; }

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* Function) override;

private:
	enum class EAction : uint8 { None, Eat, Drink };
	EAction Action = EAction::None;

	UPROPERTY() TObjectPtr<USkeletalMeshComponent> Arms;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Drops;
	UPROPERTY() TObjectPtr<UAnimSequence> EatClip;
	UPROPERTY() TObjectPtr<UAnimSequence> DrinkClip;

	float Time = 0.f, Length = 0.f, WaterZ = 0.f, StartPitch = 0.f, StartHealth = 0.f, DropDebt = 0.f;
	float ThrustTime = -1.f;
	float FoodScale = 1.f, GutScale = 1.f;
	int32 NextEvent = 0;
	bool bWasCrouched = false, bHaveBase = false;
	FVector CameraBase = FVector::ZeroVector, HeldBase = FVector::ZeroVector;
	TArray<FVector> DropVelocity;
	float Approach = 0.f;   // cm still to walk to reach the water

	ASapienCharacter* Character() const;
	bool Prepare();
	void Begin(EAction NewAction, UAnimSequence* Clip);
	void Finish();
	void TickHead();
	void TickDrops(float DeltaTime);
	void TickThrust(float DeltaTime);

	// Scripted end-to-end check, run with -ConsumeTest.
	void TickTest(float DeltaTime);
	float TestTime = 0.f;
	int32 TestStep = 0;
	TWeakObjectPtr<AActor> TestPrey;
};
