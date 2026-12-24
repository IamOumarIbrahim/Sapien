// Copyright Epic Games, Inc. All Rights Reserved.
// Use of this file is governed by the Unreal Engine End User License Agreement in LICENSE.txt (https://www.unrealengine.com/eula), unless a custom license from Epic governs your use.

#include "SapienCharacter.h"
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

ASapienCharacter::ASapienCharacter()
{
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
		EnhancedInputComponent->BindAction(MouseLookAction, ETriggerEvent::Triggered, this, &ASapienCharacter::LookInput);
	}
	else
	{
		UE_LOG(LogSapien, Error, TEXT("'%s' Failed to find an Enhanced Input Component! This template is built to use the Enhanced Input system. If you intend to use the legacy system, then you will need to update this C++ file."), *GetNameSafe(this));
	}
	PlayerInputComponent->BindKey(EKeys::LeftMouseButton, IE_Pressed, this, &ASapienCharacter::PerformAttack);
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

void ASapienCharacter::DoAim(float Yaw, float Pitch)
{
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
		// pass the move inputs
		AddMovementInput(GetActorRightVector(), Right);
		AddMovementInput(GetActorForwardVector(), Forward);
	}
}

void ASapienCharacter::DoJumpStart()
{
	// pass Jump to the character
	Jump();
}

void ASapienCharacter::DoJumpEnd()
{
	// pass StopJumping to the character
	StopJumping();
}

void ASapienCharacter::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	float Mult = 1.f;
	if (const UWorld* World = GetWorld())
	{
		if (const USapienClockSubsystem* ClockSub = World->GetSubsystem<USapienClockSubsystem>())
		{
			Mult = ClockSub->Clock.GetDifficultyMultiplier();
		}
	}

	float FoodDrainPerSec = 15.f / (15.f * 60.f);   // standing/idle: -15 per 15 min
	float ThirstDrainPerSec = 20.f / (15.f * 60.f); // standing/idle: -20 per 15 min
	if (const UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		const float Speed2D = Move->Velocity.Size2D();
		if (Move->IsSwimming())
		{
			FoodDrainPerSec = 15.f / 60.f;   // swimming: -15 per 1 min
			ThirstDrainPerSec = 20.f / 60.f; // swimming: -20 per 1 min
		}
		else if (bIsCrouched)
		{
			FoodDrainPerSec = 15.f / (10.f * 60.f);   // sneaking/crouching: -15 per 10 min
			ThirstDrainPerSec = 20.f / (10.f * 60.f); // sneaking/crouching: -20 per 10 min
		}
		else if (Speed2D > 350.f)
		{
			FoodDrainPerSec = 10.f / 60.f;   // running: -10 per 1 min
			ThirstDrainPerSec = 15.f / 60.f; // running: -15 per 1 min
		}
		else if (Speed2D > 10.f)
		{
			FoodDrainPerSec = 15.f / (5.f * 60.f);   // walking: -15 per 5 min
			ThirstDrainPerSec = 20.f / (5.f * 60.f); // walking: -20 per 5 min
		}
	}

	FoodBar = FMath::Clamp(FoodBar - FoodDrainPerSec * Mult * DeltaSeconds, 0.f, MaxFoodBar);
	ThirstBar = FMath::Clamp(ThirstBar - ThirstDrainPerSec * Mult * DeltaSeconds, 0.f, MaxThirstBar);
}

void ASapienCharacter::OnJumped_Implementation()
{
	Super::OnJumped_Implementation();
	float Mult = 1.f;
	if (const UWorld* World = GetWorld())
	{
		if (const USapienClockSubsystem* ClockSub = World->GetSubsystem<USapienClockSubsystem>())
		{
			Mult = ClockSub->Clock.GetDifficultyMultiplier();
		}
	}
	FoodBar = FMath::Clamp(FoodBar - 0.5f * Mult, 0.f, MaxFoodBar);
	ThirstBar = FMath::Clamp(ThirstBar - 1.0f * Mult, 0.f, MaxThirstBar);
}

void ASapienCharacter::ConsumeFoodForAttack()
{
	float Mult = 1.f;
	if (const UWorld* World = GetWorld())
	{
		if (const USapienClockSubsystem* ClockSub = World->GetSubsystem<USapienClockSubsystem>())
		{
			Mult = ClockSub->Clock.GetDifficultyMultiplier();
		}
	}
	FoodBar = FMath::Clamp(FoodBar - 1.0f * Mult, 0.f, MaxFoodBar);
	ThirstBar = FMath::Clamp(ThirstBar - 1.5f * Mult, 0.f, MaxThirstBar);
}

void ASapienCharacter::PerformAttack()
{
	ConsumeFoodForAttack();
	if (UWorld* World = GetWorld())
	{
		FVector Start = FirstPersonCameraComponent ? FirstPersonCameraComponent->GetComponentLocation() : GetActorLocation();
		FVector End = Start + (FirstPersonCameraComponent ? FirstPersonCameraComponent->GetForwardVector() : GetActorForwardVector()) * 250.f;
		FHitResult Hit;
		FCollisionQueryParams Params;
		Params.AddIgnoredActor(this);
		if (World->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params))
		{
			if (ASapienEntityActor* Entity = Cast<ASapienEntityActor>(Hit.GetActor()))
			{
				if (Entity->bHasHealth)
				{
					Entity->Health = FMath::Max(0.f, Entity->Health - 25.f);
					Entity->UpdateHealthText();
					if (Entity->Health <= 0.f)
					{
						Entity->Destroy();
					}
				}
			}
		}
	}
}
