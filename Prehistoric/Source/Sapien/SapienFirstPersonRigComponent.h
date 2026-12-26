// The first-person arms: what is in the hands, how they attack and work, and how they move with the body.
#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "SapienFirstPersonRigComponent.generated.h"

class ASapienCharacter;
class ASapienEntityActor;
class USkeletalMeshComponent;
class UAnimSequence;

UCLASS()
class USapienFirstPersonRigComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	USapienFirstPersonRigComponent();

	/** True once the arm assets are in use: the old floating held mesh and template arms stay hidden. */
	bool Owns() const { return Arms != nullptr; }
	/** True during crafting and butchery. */
	bool IsBusy() const { return Sequence.Num() > 0; }
	void Attack(bool bHeavy);
	/** E: butcher the carcass at the feet when a flint knife is in hand. */
	bool TryInteract();
	/** G: knap and bind before the item appears. Returns false when the craft should happen at once. */
	bool BeginCraft();
	/** Camera position without crouch or bob, for other code that moves the camera. */
	FVector CameraRest() const;

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* Function) override;

private:
	struct FStage { FName Clip; const TCHAR* Sound; float SoundEvery; };

	UPROPERTY() TObjectPtr<USkeletalMeshComponent> Arms;
	UPROPERTY() TMap<FName, TObjectPtr<UAnimSequence>> Clips;
	UPROPERTY() TObjectPtr<class UMaterialInstanceDynamic> Skin;

	FName Held = NAME_None, Playing = NAME_None;
	float ActionTime = -1.f, ActionLength = 0.f, Impact = -1.f, Kick = 0.f, Equip = 1.f, Wetness = 0.f;
	bool bPrepared = false, bCraftNow = false;

	TArray<FStage> Sequence;
	int32 Stage = 0;
	float StageTime = 0.f, SoundTime = 0.f, SequencePitch = 0.f, EyeDrop = 0.f, StartHealth = 0.f;
	bool bButcher = false, bMakeAxe = false;
	FVector StandFrom = FVector::ZeroVector, StandAt = FVector::ZeroVector;
	float StandYaw = 0.f;
	TWeakObjectPtr<ASapienEntityActor> Carcass;
	TSet<TWeakObjectPtr<ASapienEntityActor>> Butchered;

	// Procedural motion.
	FVector CameraBase = FVector::ZeroVector;
	bool bHaveBase = false;
	FRotator LastLook = FRotator::ZeroRotator;
	FVector2D Sway = FVector2D::ZeroVector, SwayVel = FVector2D::ZeroVector;
	float Crouch = 0.f, Sprint = 0.f, BobPhase = 0.f, BobAmount = 0.f, Land = 0.f, LandVel = 0.f, LastFall = 0.f;

	ASapienCharacter* Character() const;
	bool Prepare();
	FName ItemInHand() const;
	bool Play(FName Clip, bool bLoop);
	void Start(TArray<FStage>&& Stages, float Pitch);
	void TickSequence(float DeltaTime);
	void EndSequence(bool bComplete);
	void TickMotion(float DeltaTime);

	// Scripted screenshots of every grip and action, run with -FPTest.
	void TickTest(float DeltaTime);
	float TestTime = 0.f;
	int32 TestStep = 0;
};
