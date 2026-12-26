// Copyright Epic Games, Inc. All Rights Reserved.
// Use of this file is governed by the Unreal Engine End User License Agreement in LICENSE.txt (https://www.unrealengine.com/eula), unless a custom license from Epic governs your use.

#include "SapienCharacter.h"
#include "SapienConsumeComponent.h"
#include "SapienFirstPersonRigComponent.h"
#include "Entities/SapienItems.h"
#include "UI/SapienDisplaySettings.h"
#include "PhysicsEngine/PhysicsHandleComponent.h"
#include "Entities/SapienPickupActor.h"
#include "Entities/SapienCraftingTableActor.h"
#include "Entities/SapienCampfireActor.h"
#include "EngineUtils.h"
#include "World/SapienClockSubsystem.h"
#include "Entities/SapienEntityActor.h"
#include "InputCoreTypes.h"
#include "Animation/AnimInstance.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "EnhancedInputComponent.h"
#include "InputActionValue.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Sapien.h"
#include "Audio/SapienAudioSubsystem.h"

ASapienCharacter::ASapienCharacter()
{
	Handle = CreateDefaultSubobject<UPhysicsHandleComponent>(TEXT("GrabHandle"));
	Consume = CreateDefaultSubobject<USapienConsumeComponent>(TEXT("Consume"));
	FPRig = CreateDefaultSubobject<USapienFirstPersonRigComponent>(TEXT("FirstPersonRig"));
	// Set size for collision capsule
	GetCapsuleComponent()->InitCapsuleSize(55.f, 96.0f);
	
	// Create the first person mesh that will be viewed only by this character's owner
	FirstPersonMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("First Person Mesh"));

	FirstPersonMesh->SetupAttachment(GetMesh());
	FirstPersonMesh->SetOnlyOwnerSee(true);
	FirstPersonMesh->FirstPersonPrimitiveType = EFirstPersonPrimitiveType::FirstPerson;
	FirstPersonMesh->SetCollisionProfileName(FName("NoCollision"));

	// Create the Camera Component	
	FirstPersonCameraComponent = CreateDefaultSubobject<UCameraComponent>(TEXT("First Person Camera"));
	FirstPersonCameraComponent->SetupAttachment(FirstPersonMesh, FName("head"));
	FirstPersonCameraComponent->SetRelativeLocationAndRotation(FVector(-2.8f, 5.89f, 0.0f), FRotator(0.0f, 90.0f, -90.0f));
	FirstPersonCameraComponent->bUsePawnControlRotation = true;
	FirstPersonCameraComponent->bEnableFirstPersonFieldOfView = true;
	FirstPersonCameraComponent->bEnableFirstPersonScale = true;
	FirstPersonCameraComponent->FirstPersonFieldOfView = 70.0f;
	FirstPersonCameraComponent->FirstPersonScale = 0.6f;

	// configure the character comps
	GetMesh()->SetOwnerNoSee(true);
	GetMesh()->FirstPersonPrimitiveType = EFirstPersonPrimitiveType::WorldSpaceRepresentation;

	GetCapsuleComponent()->SetCapsuleSize(34.0f, 96.0f);

	// Configure character movement
	GetCharacterMovement()->BrakingDecelerationFalling = 1500.0f;
	GetCharacterMovement()->AirControl = 0.5f;
	InventoryItems.Init(TEXT(""), MaxInventorySlots);

	HeldMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Held Item"));
	HeldMesh->SetupAttachment(FirstPersonCameraComponent);
	HeldMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	HeldMesh->SetOnlyOwnerSee(true);
	HeldMesh->SetCastShadow(false);
	HeldMesh->SetVisibility(false);
}

void ASapienCharacter::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{	
	// Set up action bindings
	if (UEnhancedInputComponent* EnhancedInputComponent = Cast<UEnhancedInputComponent>(PlayerInputComponent))
	{
		// Jumping
		EnhancedInputComponent->BindAction(JumpAction, ETriggerEvent::Started, this, &ASapienCharacter::DoJumpStart);
		EnhancedInputComponent->BindAction(JumpAction, ETriggerEvent::Completed, this, &ASapienCharacter::DoJumpEnd);

		// Moving
		EnhancedInputComponent->BindAction(MoveAction, ETriggerEvent::Triggered, this, &ASapienCharacter::MoveInput);

		// Looking/Aiming
		EnhancedInputComponent->BindAction(LookAction, ETriggerEvent::Triggered, this, &ASapienCharacter::LookInput);
		EnhancedInputComponent->BindAction(MouseLookAction, ETriggerEvent::Triggered, this, &ASapienCharacter::MouseLookInput);
	}
	else
	{
		UE_LOG(LogSapien, Error, TEXT("'%s' Failed to find an Enhanced Input Component! This template is built to use the Enhanced Input system. If you intend to use the legacy system, then you will need to update this C++ file."), *GetNameSafe(this));
	}
	PlayerInputComponent->BindKey(EKeys::LeftMouseButton, IE_Pressed, this, &ASapienCharacter::PerformAttack);
	PlayerInputComponent->BindKey(EKeys::RightMouseButton, IE_Pressed, this, &ASapienCharacter::PerformHeavyAttack);
	PlayerInputComponent->BindKey(EKeys::Q, IE_Pressed, this, &ASapienCharacter::ThrowPressed);
	PlayerInputComponent->BindKey(EKeys::V, IE_Pressed, this, &ASapienCharacter::GrabPressed);
	PlayerInputComponent->BindKey(EKeys::V, IE_Released, this, &ASapienCharacter::GrabReleased);
	PlayerInputComponent->BindKey(EKeys::MouseScrollUp, IE_Pressed, this, &ASapienCharacter::ReachFurther);
	PlayerInputComponent->BindKey(EKeys::MouseScrollDown, IE_Pressed, this, &ASapienCharacter::ReachCloser);
	PlayerInputComponent->BindKey(EKeys::E, IE_Pressed, this, &ASapienCharacter::InteractPressed);
	PlayerInputComponent->BindKey(EKeys::G, IE_Pressed, this, &ASapienCharacter::CraftByHand);
	PlayerInputComponent->BindKey(EKeys::I, IE_Pressed, this, &ASapienCharacter::ToggleInventory);
	PlayerInputComponent->BindKey(EKeys::LeftAlt, IE_Pressed, this, &ASapienCharacter::StartAlt);
	PlayerInputComponent->BindKey(EKeys::LeftAlt, IE_Released, this, &ASapienCharacter::StopAlt);
	PlayerInputComponent->BindKey(EKeys::One, IE_Pressed, this, &ASapienCharacter::SelectHotbar0);
	PlayerInputComponent->BindKey(EKeys::Two, IE_Pressed, this, &ASapienCharacter::SelectHotbar1);
	PlayerInputComponent->BindKey(EKeys::Three, IE_Pressed, this, &ASapienCharacter::SelectHotbar2);
	PlayerInputComponent->BindKey(EKeys::Four, IE_Pressed, this, &ASapienCharacter::SelectHotbar3);
	PlayerInputComponent->BindKey(EKeys::Five, IE_Pressed, this, &ASapienCharacter::SelectHotbar4);
	PlayerInputComponent->BindKey(EKeys::LeftShift, IE_Pressed, this, &ASapienCharacter::StartSprint);
	PlayerInputComponent->BindKey(EKeys::LeftShift, IE_Released, this, &ASapienCharacter::StopSprint);
	PlayerInputComponent->BindKey(EKeys::LeftControl, IE_Pressed, this, &ASapienCharacter::StartCrouch);
	PlayerInputComponent->BindKey(EKeys::LeftControl, IE_Released, this, &ASapienCharacter::StopCrouch);
	PlayerInputComponent->BindKey(EKeys::C, IE_Pressed, this, &ASapienCharacter::StartCrouch);
	PlayerInputComponent->BindKey(EKeys::C, IE_Released, this, &ASapienCharacter::StopCrouch);
	PlayerInputComponent->BindKey(EKeys::F, IE_Pressed, this, &ASapienCharacter::ToggleFlyMode);
}

void ASapienCharacter::MoveInput(const FInputActionValue& Value)
{
	// get the Vector2D move axis
	FVector2D MovementVector = Value.Get<FVector2D>();

	// pass the axis values to the move input
	DoMove(MovementVector.X, MovementVector.Y);

}

void ASapienCharacter::LookInput(const FInputActionValue& Value)
{
	// get the Vector2D look axis
	FVector2D LookAxisVector = Value.Get<FVector2D>();

	// pass the axis values to the aim input
	DoAim(LookAxisVector.X, LookAxisVector.Y);

}

void ASapienCharacter::MouseLookInput(const FInputActionValue& Value)
{
	const FVector2D Look = Value.Get<FVector2D>() * FSapienDisplaySettings::Get().MouseSensitivity;
	DoAim(Look.X, Look.Y);
}

void ASapienCharacter::DoAim(float Yaw, float Pitch)
{
	if (bAltHeld)
	{
		return;
	}
	if (GetController())
	{
		// pass the rotation inputs
		AddControllerYawInput(Yaw);
		AddControllerPitchInput(Pitch);
	}
}

void ASapienCharacter::DoMove(float Right, float Forward)
{
	if (GetController())
	{
		if (bFlyMode)
		{
			const FRotator ControlRot = GetControlRotation();
			const FVector Fwd = ControlRot.Vector();
			const FVector Rgt = FRotationMatrix(ControlRot).GetUnitAxis(EAxis::Y);
			AddMovementInput(Rgt, Right);
			AddMovementInput(Fwd, Forward);
			return;
		}
		// pass the move inputs
		AddMovementInput(GetActorRightVector(), Right);
		AddMovementInput(GetActorForwardVector(), Forward);
	}
}

void ASapienCharacter::DoJumpStart()
{
	if (bFlyMode || GetCharacterMovement()->IsSwimming())
	{
		bFlyUpHeld = true;
		return;
	}
	if (GetFatigueState() == EFatigueState::Collapsed || InventorySlotsUsed >= MaxInventorySlots)
	{
		return;
	}
	// pass Jump to the character
	Jump();
}

void ASapienCharacter::DoJumpEnd()
{
	if (bFlyMode || bFlyUpHeld)
	{
		bFlyUpHeld = false;
		return;
	}
	// pass StopJumping to the character
	StopJumping();
}

void ASapienCharacter::StartCrouch()
{
	if (bFlyMode || GetCharacterMovement()->IsSwimming())
	{
		bFlyDownHeld = true;
		return;
	}
	Crouch();
}

void ASapienCharacter::StopCrouch()
{
	if (bFlyMode || bFlyDownHeld)
	{
		bFlyDownHeld = false;
		return;
	}
	UnCrouch();
}

void ASapienCharacter::SetFlyMode(bool bEnable)
{
	bFlyMode = bEnable;
	bFlyUpHeld = false;
	bFlyDownHeld = false;
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		if (bFlyMode)
		{
			UnCrouch();
			Move->SetMovementMode(MOVE_Flying);
			Move->GravityScale = 0.f;
			Move->MaxFlySpeed = 2400.f;
			Move->BrakingDecelerationFlying = 4000.f;
		}
		else
		{
			Move->SetMovementMode(MOVE_Walking);
			Move->GravityScale = 1.f;
		}
	}
}

void ASapienCharacter::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (bFlyMode)
	{
		if (UCharacterMovementComponent* Move = GetCharacterMovement())
		{
			if (Move->MovementMode != MOVE_Flying)
			{
				Move->SetMovementMode(MOVE_Flying);
			}
			Move->MaxFlySpeed = bWantsToSprint ? 6000.f : 2400.f;
		}
		if (bFlyUpHeld)
		{
			AddMovementInput(FVector::UpVector, 1.f);
		}
		if (bFlyDownHeld)
		{
			AddMovementInput(FVector::UpVector, -1.f);
		}
		return;
	}

	TickDamage(DeltaSeconds);
	if (bDead)
	{
		HealthBar = 0.f;
		return;
	}
	TimeAlive += DeltaSeconds;
	UpdateHeldItem();
	TickEnvironment(DeltaSeconds);
	TickWater(DeltaSeconds);
	TickGrab();

	float Mult = 1.f;
	const USapienClockSubsystem* ClockSub = nullptr;
	if (const UWorld* World = GetWorld())
	{
		ClockSub = World->GetSubsystem<USapienClockSubsystem>();
		if (ClockSub)
		{
			Mult = ClockSub->Clock.GetDifficultyMultiplier();
		}
	}

	float FoodDrainPerSec = 15.f / (15.f * 60.f);    // standing/idle: -15 per 15 min
	float ThirstDrainPerSec = 20.f / (15.f * 60.f);  // standing/idle: -20 per 15 min
	float FatigueDrainPerSec = 5.f / (15.f * 60.f);  // standing/idle: -5 per 15 min
	if (const UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		const float Speed2D = Move->Velocity.Size2D();
		if (Move->IsSwimming())
		{
			FoodDrainPerSec = 15.f / 60.f;    // swimming: -15 per 1 min
			ThirstDrainPerSec = 20.f / 60.f;  // swimming: -20 per 1 min
			FatigueDrainPerSec = 10.f / 60.f; // swimming: -10 per 1 min
		}
		else if (bIsCrouched)
		{
			FoodDrainPerSec = 15.f / (10.f * 60.f);   // sneaking/crouching: -15 per 10 min
			ThirstDrainPerSec = 20.f / (10.f * 60.f); // sneaking/crouching: -20 per 10 min
			FatigueDrainPerSec = 5.f / (10.f * 60.f); // sneaking/crouching: -5 per 10 min
		}
		else if (Speed2D > 350.f)
		{
			FoodDrainPerSec = 10.f / 60.f;   // running: -10 per 1 min
			ThirstDrainPerSec = 15.f / 60.f; // running: -15 per 1 min
			FatigueDrainPerSec = 5.f / 60.f; // running: -5 per 1 min
		}
		else if (Speed2D > 10.f)
		{
			FoodDrainPerSec = 15.f / (5.f * 60.f);    // walking: -15 per 5 min
			ThirstDrainPerSec = 20.f / (5.f * 60.f);  // walking: -20 per 5 min
			FatigueDrainPerSec = 10.f / (5.f * 60.f); // walking: -10 per 5 min
		}
	}

	// Encumbrance modifiers
	const bool bOverCap = InventorySlotsUsed > MaxInventorySlots;
	const bool bOverburdened = InventorySlotsUsed == MaxInventorySlots;
	const bool bEncumbered = InventorySlotsUsed >= 20 && InventorySlotsUsed < MaxInventorySlots;
	const float EncWalkMult = bOverCap ? 0.40f : bOverburdened ? 0.65f : bEncumbered ? 0.90f : 1.0f;
	const float EncRunMult = bEncumbered ? 0.85f : 1.0f;
	const float EncStamCostMult = (bOverburdened || bOverCap) ? 1.30f : bEncumbered ? 1.15f : 1.0f;
	const float EncFatigueMult = bOverCap ? 1.50f : bOverburdened ? 1.30f : bEncumbered ? 1.15f : 1.0f;
	const bool bEncCanSprint = !bOverburdened && !bOverCap;

	// Hygiene, Gut Health, Sanity, Body Temp tick
	const UCharacterMovementComponent* MoveConst = GetCharacterMovement();
	const float SpeedNow = MoveConst ? MoveConst->Velocity.Size2D() : 0.f;
	const bool bSwimmingNow = MoveConst && MoveConst->IsSwimming();
	if (bSwimmingNow)
	{
		HygieneBar = FMath::Clamp(HygieneBar + (20.f / 60.f) * DeltaSeconds, 0.f, 100.f);
	}
	else
	{
		float HygDrain = 5.f / 900.f;
		if (SpeedNow > 350.f) HygDrain += 5.f / 300.f;
		HygieneBar = FMath::Clamp(HygieneBar - HygDrain * Mult * DeltaSeconds, 0.f, 100.f);
	}

	if (HygieneBar <= 0.f)
	{
		GutHealthBar = FMath::Clamp(GutHealthBar - (5.f / 600.f) * DeltaSeconds, 0.f, 100.f);
		SanityBar = FMath::Clamp(SanityBar - (10.f / 600.f) * DeltaSeconds, 0.f, 100.f);
	}
	else if (HygieneBar <= 30.f)
	{
		SanityBar = FMath::Clamp(SanityBar - (5.f / 600.f) * DeltaSeconds, 0.f, 100.f);
	}

	if (FoodBar < 25.f || ThirstBar < 25.f || FatigueBar < 25.f)
	{
		SanityBar = FMath::Clamp(SanityBar - (5.f / 300.f) * Mult * DeltaSeconds, 0.f, 100.f);
	}

	float ExtraFoodMult = EnvFoodMult;
	float ExtraThirstMult = EnvThirstMult;
	float ExtraFatigueMult = EncFatigueMult;
	float ExtraStamRegenMult = EnvStaminaRegen;
	float ExtraWalkMult = EncWalkMult * EnvSpeed;
	bool bExtraCanSprint = bEncCanSprint;

	if (ClockSub)
	{
		const FSapienClock& C = ClockSub->Clock;
		if (!C.IsDay() && C.GetMoonPhase() == ESapienMoonPhase::NewMoon)
		{
			SanityBar = FMath::Clamp(SanityBar - (10.f / 300.f) * Mult * DeltaSeconds, 0.f, 100.f);
		}
	}

	if (GutHealthBar <= 15.f)
	{
		ThirstBar = FMath::Clamp(ThirstBar - (5.f / 60.f) * DeltaSeconds, 0.f, MaxThirstBar);
		FatigueBar = FMath::Clamp(FatigueBar - (10.f / 300.f) * DeltaSeconds, 0.f, MaxFatigueBar);
		HealthBar = FMath::Clamp(HealthBar - (1.f / 60.f) * DeltaSeconds, 0.f, MaxHealthBar);
	}
	else if (GutHealthBar <= 40.f)
	{
		ExtraStamRegenMult *= 0.85f;
	}

	if (SanityBar <= 0.f)
	{
		bExtraCanSprint = false;
		ExtraWalkMult *= 0.75f;
		HealthBar = FMath::Clamp(HealthBar - (5.f / 300.f) * DeltaSeconds, 0.f, MaxHealthBar);
	}
	else if (SanityBar <= 15.f)
	{
		ExtraFatigueMult *= 1.25f;
	}
	else if (SanityBar <= 40.f)
	{
		ExtraStamRegenMult *= 0.90f;
	}

	if (BodyTemp <= 33.0f)
	{
		bExtraCanSprint = false;
		ExtraFoodMult *= 1.50f;
		ExtraWalkMult *= 0.70f;
		HealthBar = FMath::Clamp(HealthBar - (2.f / 60.f) * DeltaSeconds, 0.f, MaxHealthBar);
	}
	else if (BodyTemp <= 35.0f)
	{
		ExtraFoodMult *= 1.25f;
		ExtraWalkMult *= 0.90f;
	}
	else if (BodyTemp >= 40.0f)
	{
		bExtraCanSprint = false;
		ExtraThirstMult *= 1.60f;
		ExtraFatigueMult *= 1.30f;
		HealthBar = FMath::Clamp(HealthBar - (2.f / 60.f) * DeltaSeconds, 0.f, MaxHealthBar);
	}
	else if (BodyTemp >= 38.5f)
	{
		ExtraThirstMult *= 1.30f;
		ExtraStamRegenMult *= 0.85f;
	}

	FoodBar = FMath::Clamp(FoodBar - FoodDrainPerSec * Mult * ExtraFoodMult * DeltaSeconds, 0.f, MaxFoodBar);
	ThirstBar = FMath::Clamp(ThirstBar - ThirstDrainPerSec * Mult * ExtraThirstMult * DeltaSeconds, 0.f, MaxThirstBar);
	FatigueBar = FMath::Clamp(FatigueBar - FatigueDrainPerSec * Mult * ExtraFatigueMult * DeltaSeconds, 0.f, MaxFatigueBar);

	const EFatigueState FatigueState = GetFatigueState();
	const float MaxStamMult = FatigueState == EFatigueState::Collapsed ? 0.50f : FatigueState == EFatigueState::Exhausted ? 0.70f : FatigueState == EFatigueState::Tired ? 0.85f : 1.0f;
	const float StamRegenMult = FatigueState == EFatigueState::Collapsed ? 0.0f : FatigueState == EFatigueState::Exhausted ? 0.75f : FatigueState == EFatigueState::Tired ? 0.90f : 1.0f;
	const float OxyDrainMult = FatigueState == EFatigueState::Exhausted ? 1.30f : FatigueState == EFatigueState::Tired ? 1.15f : 1.0f;
	const float OxyRegenMult = FatigueState == EFatigueState::Exhausted ? 0.70f : FatigueState == EFatigueState::Tired ? 0.85f : 1.0f;
	const float WalkMult = FatigueState == EFatigueState::Collapsed ? 0.50f : FatigueState == EFatigueState::Exhausted ? 0.70f : FatigueState == EFatigueState::Tired ? 0.85f : 1.0f;
	const float SwimMult = FatigueState == EFatigueState::Collapsed ? 0.20f : FatigueState == EFatigueState::Exhausted ? 0.60f : FatigueState == EFatigueState::Tired ? 0.80f : 1.0f;

	MaxStaminaBar = 100.f * MaxStamMult;
	StaminaBar = FMath::Min(StaminaBar, MaxStaminaBar);

	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->NavAgentProps.bCanCrouch = true;
		const bool bCanSprint = bExtraCanSprint && (FatigueState < EFatigueState::Exhausted) && (StaminaBar > 0.f);
		const float Stagger = StaggerLeft > 0.f ? 0.45f : 1.f;
		const float BaseWalk = (bWantsToSprint && bCanSprint) ? (600.f * EncRunMult) : 300.f;
		Move->MaxWalkSpeed = BaseWalk * WalkMult * ExtraWalkMult * Stagger;
		Move->MaxSwimSpeed = 300.f * SwimMult * (1.f - 0.3f * ShiverAmount);

		const float Speed2D = Move->Velocity.Size2D();
		if (Move->IsSwimming())
		{
			ConsumeStamina(15.f * DeltaSeconds);
			const float OxyDrain = FatigueState == EFatigueState::Collapsed
				? 10.f
				: ((Speed2D <= 10.f) ? 2.5f : (Speed2D > 350.f ? 5.f : 3.5f)) * OxyDrainMult;
			// Breath runs out only while the head is under; at the surface it comes back.
			OxygenBar = FMath::Clamp(OxygenBar + (bHeadUnderwater ? -OxyDrain : 25.f * OxyRegenMult) * DeltaSeconds, 0.f, MaxOxygenBar);
			OxygenRegenDelayRemaining = 0.5f;
			if (FatigueState == EFatigueState::Collapsed)
			{
				HealthBar = FMath::Clamp(HealthBar - 15.f * DeltaSeconds, 0.f, MaxHealthBar);
			}
		}
		else if (Speed2D > 350.f)
		{
			ConsumeStamina(10.f * DeltaSeconds);
			OxygenRegenDelayRemaining = FMath::Max(0.f, OxygenRegenDelayRemaining - DeltaSeconds);
			if (OxygenRegenDelayRemaining <= 0.f)
			{
				OxygenBar = FMath::Clamp(OxygenBar + 25.f * OxyRegenMult * DeltaSeconds, 0.f, MaxOxygenBar);
			}
		}
		else
		{
			StaminaRegenDelayRemaining = FMath::Max(0.f, StaminaRegenDelayRemaining - DeltaSeconds);
			if (StaminaRegenDelayRemaining <= 0.f)
			{
				const float RegenPerSec = ((Speed2D <= 10.f && !bIsCrouched) ? 15.f : 10.f) * StamRegenMult * ExtraStamRegenMult;
				StaminaBar = FMath::Clamp(StaminaBar + RegenPerSec * DeltaSeconds, 0.f, MaxStaminaBar);
			}
			OxygenRegenDelayRemaining = FMath::Max(0.f, OxygenRegenDelayRemaining - DeltaSeconds);
			if (OxygenRegenDelayRemaining <= 0.f)
			{
				OxygenBar = FMath::Clamp(OxygenBar + 25.f * OxyRegenMult * DeltaSeconds, 0.f, MaxOxygenBar);
			}
		}

		if (OxygenBar <= 0.f)
		{
			HealthBar = FMath::Clamp(HealthBar - 10.f * DeltaSeconds, 0.f, MaxHealthBar);
		}
	}

	// Thin air: the lungs cannot be filled past what the height allows.
	if (OxygenBar > OxygenCap) OxygenBar = FMath::Max(OxygenCap, OxygenBar - 30.f * DeltaSeconds);
	AttackStaminaDebt = FMath::Clamp(AttackStaminaDebt - 10.f * DeltaSeconds, 0.f, FMath::Max(0.f, MaxStaminaBar - StaminaBar));

	TickBody(DeltaSeconds);
	LastHealthSeen = HealthBar;
}

void ASapienCharacter::OnJumped_Implementation()
{
	Super::OnJumped_Implementation();
	USapienAudioSubsystem::Cue(this, TEXT("grunt_jump"), 0.35f);
	float Mult = 1.f;
	const USapienClockSubsystem* ClockSub = nullptr;
	if (const UWorld* World = GetWorld())
	{
		ClockSub = World->GetSubsystem<USapienClockSubsystem>();
		if (ClockSub)
		{
			Mult = ClockSub->Clock.GetDifficultyMultiplier();
		}
	}
	FoodBar = FMath::Clamp(FoodBar - 0.5f * Mult, 0.f, MaxFoodBar);
	ThirstBar = FMath::Clamp(ThirstBar - 1.0f * Mult, 0.f, MaxThirstBar);
	FatigueBar = FMath::Clamp(FatigueBar - 0.5f * Mult, 0.f, MaxFatigueBar);
	ConsumeStamina(10.f);
	if (const UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		if (Move->IsSwimming())
		{
			OxygenBar = FMath::Clamp(OxygenBar - 5.f, 0.f, MaxOxygenBar);
			OxygenRegenDelayRemaining = 0.5f;
		}
	}
}

void ASapienCharacter::ConsumeFoodForAttack()
{
	float Mult = 1.f;
	const USapienClockSubsystem* ClockSub = nullptr;
	if (const UWorld* World = GetWorld())
	{
		ClockSub = World->GetSubsystem<USapienClockSubsystem>();
		if (ClockSub)
		{
			Mult = ClockSub->Clock.GetDifficultyMultiplier();
		}
	}
	FoodBar = FMath::Clamp(FoodBar - 1.0f * Mult, 0.f, MaxFoodBar);
	ThirstBar = FMath::Clamp(ThirstBar - 1.5f * Mult, 0.f, MaxThirstBar);
	FatigueBar = FMath::Clamp(FatigueBar - 1.0f * Mult, 0.f, MaxFatigueBar);
	ConsumeStamina(10.f);
	AttackStaminaDebt += 10.f * EnvStaminaCost;
	if (const UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		if (Move->IsSwimming())
		{
			OxygenBar = FMath::Clamp(OxygenBar - 5.f, 0.f, MaxOxygenBar);
			OxygenRegenDelayRemaining = 0.5f;
		}
	}
}

EFatigueState ASapienCharacter::GetFatigueState() const
{
	if (FatigueBar <= 0.f)  return EFatigueState::Collapsed;
	if (FatigueBar <= 10.f) return EFatigueState::Exhausted;
	if (FatigueBar <= 25.f) return EFatigueState::Tired;
	return EFatigueState::Normal;
}

void ASapienCharacter::ConsumeStamina(float Amount)
{
	StaminaBar = FMath::Clamp(StaminaBar - Amount * EnvStaminaCost, 0.f, MaxStaminaBar);
	StaminaRegenDelayRemaining = 1.5f;
}

void ASapienCharacter::ToggleInventory()
{
	bInventoryOpen = !bInventoryOpen;
	USapienAudioSubsystem::Cue(this, TEXT("inventory"), 0.5f);
	if (!bInventoryOpen)
	{
		bCraftingOpen = false;
	}
	UpdateCursorState();
}

void ASapienCharacter::UpdateCursorState()
{
	if (APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		const bool bShow = bInventoryOpen || bCraftingOpen || bAltHeld;
		PC->bShowMouseCursor = bShow;
		if (bShow)
		{
			FInputModeGameAndUI Mode;
			Mode.SetHideCursorDuringCapture(false);
			PC->SetInputMode(Mode);
		}
		else
		{
			PC->SetInputMode(FInputModeGameOnly());
		}
	}
}

void ASapienCharacter::InteractPressed()
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	const FVector MyLoc = GetActorLocation();

	for (TActorIterator<ASapienCraftingTableActor> It(World); It; ++It)
	{
		ASapienCraftingTableActor* Table = *It;
		if (Table && FVector::DistSquared(MyLoc, Table->GetActorLocation()) <= 250.f * 250.f)
		{
			bCraftingOpen = !bCraftingOpen;
			bInventoryOpen = bCraftingOpen;
			UpdateCursorState();
			return;
		}
	}

	// Meat on and off the spit, and butchering, come before eating from a carcass.
	if (ASapienCampfireActor* Fire = FocusedFire())
	{
		FString Raw;
		ESapienDoneness Done;
		FString Species;
		auto Roastable = [&](const FString& N) { return SapienItems::ParseMeat(N, Done, Species) && Done <= ESapienDoneness::Seared; };
		if (Roastable(HeldItemName())) Raw = HeldItemName();
		else if (const FString* Found = InventoryItems.FindByPredicate(Roastable)) Raw = *Found;
		if (!Raw.IsEmpty() && Fire->Roasts.Num() < ASapienCampfireActor::SpitPlaces && Fire->PlaceMeat(Raw))
		{
			RemoveItem(Raw);
			Notify(FString::Printf(TEXT("%s is on the spit"), *Raw));
			USapienAudioSubsystem::Cue(this, TEXT("pickup"), 0.6f);
			return;
		}
		if (Fire->Roasts.Num() && InventorySlotsUsed < MaxInventorySlots)
		{
			const FString Taken = Fire->TakeMeat();
			AddItem(Taken);
			Notify(FString::Printf(TEXT("Took %s"), *Taken));
			USapienAudioSubsystem::Cue(this, TEXT("pickup"), 0.6f);
			return;
		}
	}
	if (HeldItemName() == TEXT("Stone Axe"))
	{
		if (ASapienEntityActor* Carcass = FocusedCarcass())
		{
			Butcher(*Carcass);
			return;
		}
	}
	if (FPRig->TryInteract())
	{
		return;
	}

	ASapienPickupActor* Pickup = FocusedPickup();
	// Berries are eaten from the bush when hungry and carried away when not.
	const bool bEatFirst = !Pickup || (Pickup->ItemName == TEXT("Berries") && FoodBar < MaxFoodBar - 5.f);
	if (bEatFirst && TryEatOrDrink())
	{
		return;
	}
	if (Pickup && AddItem(Pickup->ItemName))
	{
		Notify(FString::Printf(TEXT("Picked up %s"), *Pickup->ItemName));
		Pickup->Destroy();
		USapienAudioSubsystem::Cue(this, TEXT("pickup"), 0.7f);
	}
	else if (Pickup)
	{
		Notify(TEXT("Your pack is full"));
	}
}

void ASapienCharacter::PerformAttack()
{
	if (bInventoryOpen || bAltHeld || Consume->IsBusy() || FPRig->IsBusy() || UseHeldItem() || StaminaBar < 10.f)
	{
		return;
	}
	FPRig->Attack(false);
	ConsumeFoodForAttack();
	USapienAudioSubsystem::Cue(this, TEXT("swing"), 0.6f);
	if (UWorld* World = GetWorld())
	{
		const bool bSpear = HeldItemName().EndsWith(TEXT("Spear"));
		const float Reach = bSpear ? 340.f : 250.f;
		FVector Start = FirstPersonCameraComponent ? FirstPersonCameraComponent->GetComponentLocation() : GetActorLocation();
		FVector End = Start + (FirstPersonCameraComponent ? FirstPersonCameraComponent->GetForwardVector() : GetActorForwardVector()) * Reach;
		FHitResult Hit;
		FCollisionQueryParams Params;
		Params.AddIgnoredActor(this);
		if (World->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params))
		{
			if (ASapienEntityActor* Entity = Cast<ASapienEntityActor>(Hit.GetActor()))
			{
				if (Entity->bHasHealth)
				{
					const float Base = bSpear ? 55.f : 25.f;
					const bool bStealth = bIsCrouched && Entity->GetState() != ESapienCreatureState::Flee && Entity->GetState() != ESapienCreatureState::Chase;
					const float Mult = (GetFatigueState() >= EFatigueState::Exhausted ? 0.85f : 1.f) * (bStealth ? 2.f : 1.f);
					Entity->ApplyHit(Base * Mult, this);
				}
			}
		}
	}
}

void ASapienCharacter::PerformHeavyAttack()
{
	if (bInventoryOpen || bAltHeld || Consume->IsBusy() || FPRig->IsBusy() || UseHeldItem() || StaminaBar < 25.f)
	{
		return;
	}
	FPRig->Attack(true);
	ConsumeFoodForAttack();
	ConsumeStamina(15.f); // ConsumeFoodForAttack already takes 10, +15 = 25 total
	AttackStaminaDebt += 15.f * EnvStaminaCost;
	USapienAudioSubsystem::Cue(this, TEXT("swing"), 0.9f);
	USapienAudioSubsystem::Cue(this, TEXT("grunt_jump"), 0.6f);
	if (UWorld* World = GetWorld())
	{
		const bool bSpear = HeldItemName().EndsWith(TEXT("Spear"));
		const float Reach = bSpear ? 360.f : 250.f;
		FVector Start = FirstPersonCameraComponent ? FirstPersonCameraComponent->GetComponentLocation() : GetActorLocation();
		FVector End = Start + (FirstPersonCameraComponent ? FirstPersonCameraComponent->GetForwardVector() : GetActorForwardVector()) * Reach;
		FHitResult Hit;
		FCollisionQueryParams Params;
		Params.AddIgnoredActor(this);
		if (World->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params))
		{
			if (ASapienEntityActor* Entity = Cast<ASapienEntityActor>(Hit.GetActor()))
			{
				if (Entity->bHasHealth)
				{
					const float Base = bSpear ? 95.f : 50.f;
					const bool bStealth = bIsCrouched && Entity->GetState() != ESapienCreatureState::Flee && Entity->GetState() != ESapienCreatureState::Chase;
					const float Mult = (GetFatigueState() >= EFatigueState::Exhausted ? 0.85f : 1.f) * (bStealth ? 2.f : 1.f);
					Entity->ApplyHit(Base * Mult, this);
				}
			}
		}
	}
}

bool ASapienCharacter::IsHolding(const TCHAR* Item) const
{
	// The hotbar is the last five slots; a crafted weapon lands there.
	return InventoryItems.IsValidIndex(20 + ActiveHotbarSlot) && InventoryItems[20 + ActiveHotbarSlot] == Item;
}

void ASapienCharacter::UpdateHeldItem()
{
<<<<<<< HEAD
	if (FPRig->Owns())   // the arm rig holds everything in its hands
	{
		HeldMesh->SetVisibility(false);
		return;
	}
	const bool bSpear = IsHolding(TEXT("Flint Spear"));
	if (bSpear && !HeldMesh->GetStaticMesh())
=======
	const FString Item = HeldItemName();
	if (Item != ShownItem)
>>>>>>> feat/ui-inventory-debug
	{
		ShownItem = Item;
		UStaticMesh* Model = Item.IsEmpty() ? nullptr : SapienItems::Mesh(Item);
		HeldMesh->EmptyOverrideMaterials();
		HeldMesh->SetStaticMesh(Model);
		if (Model)
		{
			const FVector E = Model->GetBounds().BoxExtent;
			const bool bLong = Item.EndsWith(TEXT("Spear")) || Item.EndsWith(TEXT("Arrow"));
			const FRotator Level = E.Z >= FMath::Max(E.X, E.Y) ? FRotator(-86.f, -3.f, 0.f)
				: E.Y > E.X ? FRotator(4.f, -93.f, 0.f) : FRotator(8.f, -6.f, 0.f);
			FRotator Turn = bLong ? Level : FRotator(0.f, 20.f, 0.f);
			FVector Hand(48.f, 20.f, -20.f);
			float Scale = 1.f;
			if (Item == TEXT("Stone Axe")) { Turn = FRotator(-25.f, -10.f, 8.f); Hand = FVector(50.f, 24.f, -18.f); }
			else if (Item == TEXT("Self Bow")) { Turn = FRotator(0.f, 0.f, 8.f); Hand = FVector(60.f, 14.f, -10.f); }
			else if (!bLong)
			{
				Hand = FVector(45.f, 18.f, -19.f);
				Scale = FMath::Min(1.f, 14.f / FMath::Max(1.f, E.GetMax()));
			}
			HeldMesh->SetRelativeScale3D(FVector(Scale));
			HeldMesh->SetRelativeRotation(Turn);
			HeldMesh->SetRelativeLocation(Hand - Turn.RotateVector(Model->GetBounds().Origin * Scale));
			SapienItems::Dress(HeldMesh, Item);
		}
	}
	HeldMesh->SetVisibility(!Item.IsEmpty() && !Consume->IsBusy());
}

void ASapienCharacter::CraftByHand()
{
	if (FPRig->BeginCraft())   // knap and bind first; the rig calls back here when the work is done
	{
		return;
	}
	auto Find = [this](const TCHAR* Item) { return InventoryItems.IndexOfByKey(FString(Item)); };
	auto CountOf = [this](const TCHAR* Item) { int32 N = 0; for (const FString& Held : InventoryItems) N += Held == Item; return N; };
	if ((HeldItemName() == TEXT("Stone") || Find(TEXT("Flint")) == INDEX_NONE) && Craft(TEXT("Stone Axe")))
	{
		return;
	}
	if (Find(TEXT("Flint")) == INDEX_NONE || CountOf(TEXT("Stick")) < 1)
	{
		return;
	}
	bool bFireNear = false;
	for (TActorIterator<ASapienCampfireActor> It(GetWorld()); It; ++It)
	{
		bFireNear |= FVector::Dist2D(It->GetActorLocation(), GetActorLocation()) < 800.f;
	}
	if (!bFireNear && CountOf(TEXT("Stick")) >= 2)
	{
		// The flint is kept: it only strikes the spark.
		InventoryItems[Find(TEXT("Stick"))].Empty();
		InventoryItems[Find(TEXT("Stick"))].Empty();
		const FVector At = GetActorLocation() + GetActorForwardVector() * 180.f;
		GetWorld()->SpawnActor<ASapienCampfireActor>(FVector(At.X, At.Y, At.Z), FRotator::ZeroRotator);
		USapienAudioSubsystem::Cue(this, TEXT("fire_start"), 0.9f);
	}
	else
	{
		InventoryItems[Find(TEXT("Stick"))].Empty();
		InventoryItems[Find(TEXT("Flint"))].Empty();
		int32 Slot = InventoryItems.IsValidIndex(20 + ActiveHotbarSlot) && InventoryItems[20 + ActiveHotbarSlot].IsEmpty()
			? 20 + ActiveHotbarSlot : Find(TEXT(""));
		InventoryItems[Slot] = TEXT("Flint Spear");
		USapienAudioSubsystem::Cue(this, TEXT("craft"), 0.8f);
	}
	int32 Used = 0;
	for (const FString& Item : InventoryItems) Used += !Item.IsEmpty();
	InventorySlotsUsed = Used;
}
