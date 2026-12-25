#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SapienIntroCutscene.generated.h"

class UCameraComponent;
class USkeletalMeshComponent;
class UPointLightComponent;
class UAudioComponent;
class UInstancedStaticMeshComponent;

/**
 * The New Game opening, seen through the child's eyes: the camp, the mother fleeing the mammoth,
 * the child's escape and the "5 years pass" card. Hold Space (gamepad B) to skip. -SapienIntroShots saves stills and quits.
 */
UCLASS()
class SAPIEN_API ASapienIntroCutscene : public AActor
{
	GENERATED_BODY()

public:
	ASapienIntroCutscene();
	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	/** Fired once, when the scene ends or is skipped. */
	FSimpleDelegate OnFinished;

private:
	UPROPERTY() TObjectPtr<UCameraComponent> Camera;
	UPROPERTY() TObjectPtr<USkeletalMeshComponent> Mother;
	UPROPERTY() TObjectPtr<USkeletalMeshComponent> Father;
	UPROPERTY() TObjectPtr<USkeletalMeshComponent> Mammoth;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Embers;
	UPROPERTY() TObjectPtr<UPointLightComponent> FireLight;
	UPROPERTY() TArray<TObjectPtr<USceneComponent>> Dressing;   // trees, flames, smoke and their lights
	UPROPERTY() TArray<TObjectPtr<UPointLightComponent>> Flames;
	/** Flame and smoke cards, turned to face the eyes every frame. */
	UPROPERTY(Transient) TArray<TObjectPtr<class UStaticMeshComponent>> Cards;
	UPROPERTY() TArray<TObjectPtr<AActor>> Cleared;   // wildlife kept off the stage
	UPROPERTY() TArray<TObjectPtr<UAudioComponent>> Sounds;
	UPROPERTY() TObjectPtr<UAudioComponent> Breath;
	UPROPERTY() TObjectPtr<UAudioComponent> Heart;

	TSharedPtr<class SSapienIntroOverlay> Overlay;
	FVector Origin = FVector::ZeroVector;
	float Facing = 0.f;
	float Time = 0.f, Warmup = 0.f, SkipHeld = 0.f, FrameIn = 0.f, Stride = 0.f;
	double SavedElapsed = 0.0;
	int32 NextEvent = 0, NextShot = 0;
	bool bCard = false, bSkipArmed = true;
	bool bStarted = false, bDone = false, bShots = false;

	void Start();
	void BuildSet();
	/** Puts the game world back, hidden behind the black card. */
	void Restore();
	void Finish();
	void UpdateCamera(float DeltaSeconds);
	void Events();
	UAudioComponent* Sound(const TCHAR* Path, float Volume, float Pitch = 1.f);
	/** Stage coordinates: cm towards the parents, cm to the right, cm above the ground there. */
	FVector At(float Forward, float Right, float Up = 0.f) const;
};
