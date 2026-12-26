// Water (swimming, breathing, underwater view), body temperature, recovery, drinking, eating and death.
#include "SapienCharacter.h"
#include "SapienConsumeComponent.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Audio/SapienAudioSubsystem.h"
#include "Entities/SapienCampfireActor.h"
#include "Entities/SapienEntityActor.h"
#include "Entities/SapienPickupActor.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PhysicsVolume.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "World/SapienClockSubsystem.h"
#include "World/SapienTerrainGen.h"
#include "World/SapienBiomeWorld.h"
#include "Lab/SapienModelLab.h"

namespace
{
	/** Water surface height in cm at a world position, or a very low number on dry land. */
	float WaterSurfaceAt(const FVector& P, float* OutGroundCm = nullptr, float* OutSand = nullptr)
	{
		namespace T = SapienTerrain;
		const int32 I = FMath::Clamp(FMath::RoundToInt((P.X * 0.01f - T::X0) / T::Step), 0, T::NX - 1);
		const int32 J = FMath::Clamp(FMath::RoundToInt((P.Y * 0.01f - T::Y0) / T::Step), 0, T::NY - 1);
		const T::Vertex& V = T::Get().Inner.At(I, J);
		if (OutGroundCm) *OutGroundCm = V.H * 100.f;
		if (OutSand) *OutSand = V.Sand;
		return V.Water > T::NoWater ? V.Water * 100.f + ASapienBiomeWorld::WaterOffsetCm(V.Water) : -BIG_NUMBER;
	}
}

void ASapienCharacter::TickWater(float DeltaSeconds)
{
	if (SapienLab::bActive) return; // the lab has no water or underwater view
	UCharacterMovementComponent* Move = GetCharacterMovement();
	const FVector Location = GetActorLocation();
	float Ground = 0.f;
	const float Surface = WaterSurfaceAt(Location, &Ground);
	// Swim once the water reaches the chest; stand up again where it is shallow enough.
	const bool bDeep = Surface - Ground > 125.f && Location.Z < Surface + 10.f;
	if (APhysicsVolume* Volume = Move->GetPhysicsVolume())
	{
		Volume->bWaterVolume = bDeep;
		Volume->FluidFriction = 0.3f;
	}
	if (bDeep && !Move->IsSwimming())
	{
		UnCrouch();
		Move->SetMovementMode(MOVE_Swimming);
		Move->Velocity.Z *= 0.3f;
	}
	else if (!bDeep && Move->IsSwimming())
	{
		Move->SetMovementMode(MOVE_Falling);
		bFlyUpHeld = bFlyDownHeld = false;
	}
	if (Move->IsSwimming())
	{
		if (bFlyUpHeld) AddMovementInput(FVector::UpVector, 1.f);
		if (bFlyDownHeld) AddMovementInput(FVector::UpVector, -1.f);
		// Stay at the surface with the head out instead of rising above it.
		if (Location.Z > Surface - 25.f)
		{
			Move->Velocity.Z = FMath::Min(Move->Velocity.Z, 0.f);
			SetActorLocation(FVector(Location.X, Location.Y, Surface - 25.f), true);
		}
	}

	UCameraComponent* Camera = GetFirstPersonCameraComponent();
	const APlayerController* PC = Cast<APlayerController>(GetController());
	const FVector Eye = PC && PC->PlayerCameraManager ? PC->PlayerCameraManager->GetCameraLocation() : Camera->GetComponentLocation();
	float EyeGround = 0.f;
	bHeadUnderwater = Eye.Z < WaterSurfaceAt(Eye, &EyeGround) && Eye.Z > EyeGround - 100.f;

	if (!UnderwaterMID)
	{
		if (UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Environment/Materials/M_Underwater.M_Underwater")))
		{
			UnderwaterMID = UMaterialInstanceDynamic::Create(Base, this);
		}
	}
	if (UnderwaterMID)
	{
		const USapienClockSubsystem* Clock = GetWorld()->GetSubsystem<USapienClockSubsystem>();
		UnderwaterMID->SetScalarParameterValue(TEXT("Light"), Clock && !Clock->Clock.IsDay() ? 0.12f : 1.f);
		Camera->PostProcessSettings.AddBlendable(UnderwaterMID, bHeadUnderwater ? 1.f : 0.f);
	}
	FPostProcessSettings& Post = Camera->PostProcessSettings;
	Post.bOverride_VignetteIntensity = bHeadUnderwater;
	Post.VignetteIntensity = 0.75f;
}

void ASapienCharacter::TickBody(float DeltaSeconds)
{
	const USapienClockSubsystem* ClockSub = GetWorld()->GetSubsystem<USapienClockSubsystem>();
	float FireWarmth = 0.f;
	for (TActorIterator<ASapienCampfireActor> It(GetWorld()); It; ++It)
	{
		FireWarmth = FMath::Max(FireWarmth, 1.f - FVector::Dist(GetActorLocation(), It->GetActorLocation()) / 600.f);
	}

	// Body temperature drifts towards what the surroundings impose.
	float Target = 37.f;
	if (ClockSub)
	{
		const FSapienClock& C = ClockSub->Clock;
		if (C.Weather == EWeatherType::Rain) Target -= 1.5f;
		if (C.Weather == EWeatherType::Snow) Target -= 3.f;
		if (C.Weather == EWeatherType::Sunny && C.IsDay()) Target += 0.8f;
		if (!C.IsDay()) Target -= 1.2f;
		if (C.GetSeason() == ESapienSeason::Winter) Target -= 1.5f;
	}
	if (GetCharacterMovement()->IsSwimming()) Target -= 3.f;
	Target = FMath::Max(Target, FMath::Lerp(Target, 37.8f, FMath::Min(FireWarmth * 2.f, 1.f)));
	BodyTemp = FMath::FInterpTo(BodyTemp, Target, DeltaSeconds, FireWarmth > 0.f ? 0.08f : 0.015f);

	// A fed, watered body mends; rest means crouching still.
	const bool bNourished = FoodBar > 40.f && ThirstBar > 40.f;
	const bool bResting = bIsCrouched && GetVelocity().Size2D() < 10.f;
	if (bNourished)
	{
		HealthBar = FMath::Min(MaxHealthBar, HealthBar + (bResting ? 0.4f : 0.08f) * DeltaSeconds);
		GutHealthBar = FMath::Min(100.f, GutHealthBar + 0.03f * DeltaSeconds);
	}
	if (bResting)
	{
		FatigueBar = FMath::Min(MaxFatigueBar, FatigueBar + (FireWarmth > 0.f ? 1.2f : 0.6f) * DeltaSeconds);
	}
	if (FireWarmth > 0.f)
	{
		SanityBar = FMath::Min(100.f, SanityBar + 0.25f * DeltaSeconds);
	}
	if (FoodBar <= 0.f) HealthBar -= 0.15f * DeltaSeconds;
	if (ThirstBar <= 0.f) HealthBar -= 0.3f * DeltaSeconds;

	if (HealthBar <= 0.f)
	{
		Die();
	}
}

/** No respawn design exists yet: wake up at the starting camp with the body partly restored. */
void ASapienCharacter::Die()
{
	HealthBar = MaxHealthBar;
	FoodBar = ThirstBar = 60.f;
	FatigueBar = StaminaBar = 100.f;
	OxygenBar = MaxOxygenBar;
	GutHealthBar = SanityBar = 70.f;
	BodyTemp = 37.f;
	GetCharacterMovement()->StopMovementImmediately();
	float Ground = 0.f;
	WaterSurfaceAt(FVector::ZeroVector, &Ground);
	SetActorLocation(FVector(0.f, 0.f, Ground + GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 50.f), false, nullptr, ETeleportType::TeleportPhysics);
	if (GEngine) GEngine->AddOnScreenDebugMessage(-1, 6.f, FColor::White, TEXT("You collapsed and woke at the camp."));
}

/** E on a fresh carcass eats from it; E facing fresh water drinks. */
bool ASapienCharacter::TryEatOrDrink()
{
	const FVector Location = GetActorLocation();
	if (Consume->IsBusy()) return true;
	if (FoodBar < MaxFoodBar - 5.f)
	{
		for (TActorIterator<ASapienEntityActor> It(GetWorld()); It; ++It)
		{
			if (!It->IsAlive() && It->bHasHealth && It->Meat > 0 && FVector::Dist2D(Location, It->GetActorLocation()) < 260.f)
			{
				--It->Meat;
				// Food arrives with each bite; without the arm assets it is granted at once.
				if (!Consume->BeginEat())
				{
					FoodBar = FMath::Min(MaxFoodBar, FoodBar + 20.f);
					GutHealthBar = FMath::Max(0.f, GutHealthBar - 8.f); // raw meat
				}
				return true;
			}
		}
		for (TActorIterator<ASapienPickupActor> It(GetWorld()); It; ++It)
		{
			if (It->ItemName == TEXT("Berries") && FVector::Dist2D(Location, It->GetActorLocation()) < 250.f)
			{
				FoodBar = FMath::Min(MaxFoodBar, FoodBar + 20.f);
				ThirstBar = FMath::Min(MaxThirstBar, ThirstBar + 6.f);
				It->Destroy();
				USapienAudioSubsystem::Cue(this, TEXT("pickup"), 0.7f);
				return true;
			}
		}
	}
	if (ThirstBar < MaxThirstBar - 2.f)
	{
		for (TActorIterator<ASapienPickupActor> It(GetWorld()); It; ++It)
		{
			if (It->ItemName == TEXT("Fresh Water") && FVector::Dist2D(Location, It->GetActorLocation()) < 260.f)
			{
				if (!Consume->BeginDrink(It->GetActorLocation().Z))
				{
					ThirstBar = FMath::Min(MaxThirstBar, ThirstBar + 30.f);
				}
				return true;
			}
		}
		for (float Reach : { 0.f, 90.f, 180.f })
		{
			const FVector At = Location + GetActorForwardVector() * Reach;
			float Ground = 0.f, Sand = 0.f;
			const float Surface = WaterSurfaceAt(At, &Ground, &Sand);
			// Sandy water is the sea: salt water does not quench.
			if (Surface > Ground && Sand < 0.3f && Location.Z - Surface < 200.f)
			{
				if (!Consume->BeginDrink(Surface))
				{
					ThirstBar = FMath::Min(MaxThirstBar, ThirstBar + 25.f);
				}
				return true;
			}
		}
	}
	return false;
}
