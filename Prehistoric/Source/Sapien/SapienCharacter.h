// Copyright Epic Games, Inc. All Rights Reserved.
// Use of this file is governed by the Unreal Engine End User License Agreement in LICENSE.txt (https://www.unrealengine.com/eula), unless a custom license from Epic governs your use.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "Logging/LogMacros.h"
#include "SapienCharacter.generated.h"

class UInputComponent;
class USkeletalMeshComponent;
class UCameraComponent;
class UInputAction;
struct FInputActionValue;

DECLARE_LOG_CATEGORY_EXTERN(LogTemplateCharacter, Log, All);

/**
 *  A basic first person character
 */
UENUM(BlueprintType)
enum class EFatigueState : uint8 { Normal, Tired, Exhausted, Collapsed };

/** What is underfoot: decides footsteps, landing sounds and how much of a fall the ground absorbs. */
enum class ESapienSurface : uint8 { Rock, Dirt, Grass, Leaves, Sand, Snow, Mud, Water };

UCLASS(abstract)
class ASapienCharacter : public ACharacter
{
	GENERATED_BODY()

	/** Pawn mesh: first person view (arms; seen only by self) */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	USkeletalMeshComponent* FirstPersonMesh;

	/** First person camera */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Components", meta = (AllowPrivateAccess = "true"))
	UCameraComponent* FirstPersonCameraComponent;

protected:

	/** Jump Input Action */
	UPROPERTY(EditAnywhere, Category ="Input")
	UInputAction* JumpAction;

	/** Move Input Action */
	UPROPERTY(EditAnywhere, Category ="Input")
	UInputAction* MoveAction;

	/** Look Input Action */
	UPROPERTY(EditAnywhere, Category ="Input")
	class UInputAction* LookAction;

	/** Mouse Look Input Action */
	UPROPERTY(EditAnywhere, Category ="Input")
	class UInputAction* MouseLookAction;
	
public:
	ASapienCharacter();

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival")
	float FoodBar = 100.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival")
	float MaxFoodBar = 100.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival")
	float ThirstBar = 100.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival")
	float MaxThirstBar = 100.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival")
	float FatigueBar = 100.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival")
	float MaxFatigueBar = 100.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival")
	float StaminaBar = 100.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival")
	float MaxStaminaBar = 100.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival")
	float OxygenBar = 100.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival")
	float MaxOxygenBar = 100.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival")
	float HealthBar = 100.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival")
	float MaxHealthBar = 100.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival")
	int32 InventorySlotsUsed = 0;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival")
	int32 MaxInventorySlots = 25;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival")
	TArray<FString> InventoryItems;

	bool bInventoryOpen = false;
	bool bCraftingOpen = false;
	bool bAltHeld = false;
	int32 ActiveHotbarSlot = 0;
	FString CraftingInputItem;
	FString CraftingInputItem2;

	void SelectHotbarSlot(int32 SlotIdx) { ActiveHotbarSlot = FMath::Clamp(SlotIdx, 0, 4); }
	void SelectHotbar0() { SelectHotbarSlot(0); }
	void SelectHotbar1() { SelectHotbarSlot(1); }
	void SelectHotbar2() { SelectHotbarSlot(2); }
	void SelectHotbar3() { SelectHotbarSlot(3); }
	void SelectHotbar4() { SelectHotbarSlot(4); }

	void ToggleInventory();
	void StartAlt() { bAltHeld = true; UpdateCursorState(); }
	void StopAlt() { bAltHeld = false; UpdateCursorState(); }
	void UpdateCursorState();

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival")
	float HygieneBar = 100.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival")
	float GutHealthBar = 100.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival")
	float SanityBar = 100.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival")
	float BodyTemp = 37.0f;

	float StaminaRegenDelayRemaining = 0.f;
	bool bHeadUnderwater = false;
	UPROPERTY() TObjectPtr<class UMaterialInstanceDynamic> UnderwaterMID;
	void TickWater(float DeltaSeconds);
	void TickBody(float DeltaSeconds);
	void Die(const FString& Cause);

	// Damage and permadeath.
	bool bDead = false;
	FString DeathCause;
	float TimeAlive = 0.f;
	float StaggerLeft = 0.f;
	float LastHealthSeen = 100.f;
	/** Turns health lost since last tick (bites, rocks) into trauma, and ends the life at 1 HP or less. */
	void TickDamage(float DeltaSeconds);
	/** Camera, audio, stagger and hit-stop for one blow. From is where it came from. */
	void Hurt(float Lost, const FVector& From);
	FString DamageSource(FVector& OutFrom) const;

	// Falling.
	virtual void Landed(const FHitResult& Hit) override;
	ESapienSurface SurfaceBelow(float* OutWaterDepthCm = nullptr) const;
	/** Health lost for hitting a surface at SpeedCms downwards. */
	static float FallDamage(float SpeedCms, ESapienSurface Surface, float WaterDepthCm);
	void ResolveImpact(float SpeedCms);

	// What the surroundings do to the body, recomputed every tick.
	void TickEnvironment(float DeltaSeconds);
	float Wetness = 0.f;
	/** 0 lowland to 1 the highest summits. */
	float Altitude = 0.f;
	float ShiverAmount = 0.f;
	float HeatAmount = 0.f;
	float OxygenCap = 100.f;
	float EnvFoodMult = 1.f, EnvThirstMult = 1.f, EnvStaminaCost = 1.f, EnvStaminaRegen = 1.f, EnvSpeed = 1.f;
	bool bShaded = false;
	float ShadeCheckIn = 0.f;
	/** Stamina spent by attacks: it tires the arm but must not sound like running. */
	float AttackStaminaDebt = 0.f;
	/** Drops every held input and looping body sound, for the pause menu. */
	void SuspendForPause();
	bool TryEatOrDrink();
	/** First-person eating and drinking, and the spear jab. */
	UPROPERTY() TObjectPtr<class USapienConsumeComponent> Consume;
	/** First-person arms: held items, attacks, crafting, butchery and body motion. */
	UPROPERTY() TObjectPtr<class USapienFirstPersonRigComponent> FPRig;
	float OxygenRegenDelayRemaining = 0.f;

	UFUNCTION(BlueprintCallable, Category = "Survival")
	EFatigueState GetFatigueState() const;

	UFUNCTION(BlueprintCallable, Category = "Survival")
	void ConsumeStamina(float Amount);

	UFUNCTION(BlueprintCallable, Category = "Survival")
	void ConsumeFoodForAttack();

	bool bWantsToSprint = false;
	bool bFlyMode = false;
	bool bFlyUpHeld = false;
	bool bFlyDownHeld = false;

	void StartSprint() { bWantsToSprint = true; }
	void StopSprint() { bWantsToSprint = false; }
	void StartCrouch();
	void StopCrouch();
	void SetFlyMode(bool bEnable);
	void ToggleFlyMode() { SetFlyMode(!bFlyMode); }
	bool IsFlyModeEnabled() const { return bFlyMode; }

	/** Q: throws the selected stick or flint. */
	void ThrowPressed();
	/** V (held): takes hold of a loose object, log or stone to drag, push or pull it. */
	void GrabPressed();
	void GrabReleased();
	void ReachFurther() { GrabDistance = FMath::Min(GrabDistance + 30.f, 350.f); }
	void ReachCloser() { GrabDistance = FMath::Max(GrabDistance - 30.f, 90.f); }
	void TickGrab();
	UPROPERTY() TObjectPtr<class UPhysicsHandleComponent> Handle;
	float GrabDistance = 180.f;

	void PerformAttack();
	void PerformHeavyAttack();
	void InteractPressed();
	/** G: fire from two sticks and a flint, otherwise a flint spear from one of each. */
	void CraftByHand();
	bool IsHolding(const TCHAR* Item) const;

	// Items: picking up, equipping, using (SapienCharacterItems.cpp).
	FString HeldItemName() const;
	int32 CountItem(const FString& Item) const;
	/** Hotbar first, then the pack. False if there is no room. */
	bool AddItem(const FString& Item);
	bool RemoveItem(const FString& Item);
	/** Adds to the pack, or drops it at the feet if the pack is full. */
	void GiveItem(const FString& Item);
	void EquipSlot(int32 Slot);
	void UseSlot(int32 Slot);
	bool Craft(const FString& Result);
	static TArray<TPair<FString, int32>> Recipe(const FString& Result);
	class ASapienPickupActor* FocusedPickup() const;
	class ASapienCampfireActor* FocusedFire() const;
	class ASapienEntityActor* FocusedCarcass() const;
	/** What E or left click would do now. Empty when nothing is in reach. */
	FString FocusPrompt() const;
	void Notify(const FString& Text);
	FString Notice;
	double NoticeUntil = 0.0;
	/** Left click with the held item. Returns true if it was used up by that. */
	bool UseHeldItem();
	bool Butcher(class ASapienEntityActor& Carcass);
	void Shoot(const FString& Ammo, float Speed, float Damage);
	double NextUse = 0.0;
	FString ShownItem;
	/** Shows the spear in hand while it is the selected item. */
	void UpdateHeldItem();
	UPROPERTY() TObjectPtr<class UStaticMeshComponent> HeldMesh;

	virtual void Tick(float DeltaSeconds) override;
	virtual void OnJumped_Implementation() override;

protected:

	/** Called from Input Actions for movement input */
	void MoveInput(const FInputActionValue& Value);

	/** Called from Input Actions for looking input */
	void LookInput(const FInputActionValue& Value);
	/** Mouse only: scaled by the player's sensitivity setting. */
	void MouseLookInput(const FInputActionValue& Value);

	/** Handles aim inputs from either controls or UI interfaces */
	UFUNCTION(BlueprintCallable, Category="Input")
	virtual void DoAim(float Yaw, float Pitch);

	/** Handles move inputs from either controls or UI interfaces */
	UFUNCTION(BlueprintCallable, Category="Input")
	virtual void DoMove(float Right, float Forward);

	/** Handles jump start inputs from either controls or UI interfaces */
	UFUNCTION(BlueprintCallable, Category="Input")
	virtual void DoJumpStart();

	/** Handles jump end inputs from either controls or UI interfaces */
	UFUNCTION(BlueprintCallable, Category="Input")
	virtual void DoJumpEnd();

protected:

	/** Set up input action bindings */
	virtual void SetupPlayerInputComponent(UInputComponent* InputComponent) override;
	

public:

	/** Returns the first person mesh **/
	USkeletalMeshComponent* GetFirstPersonMesh() const { return FirstPersonMesh; }

	/** Returns first person camera component **/
	UCameraComponent* GetFirstPersonCameraComponent() const { return FirstPersonCameraComponent; }

};

