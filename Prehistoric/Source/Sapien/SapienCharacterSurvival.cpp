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
#include "SapienCameraManager.h"
#include "SapienPlayerController.h"
#include "Containers/Ticker.h"
#include "Kismet/GameplayStatics.h"

namespace
{
	const SapienTerrain::Vertex& SurvivalVertexAt(const FVector& P)
	{
		namespace T = SapienTerrain;
		return T::Get().Inner.At(FMath::Clamp(FMath::RoundToInt((P.X * 0.01f - T::X0) / T::Step), 0, T::NX - 1),
			FMath::Clamp(FMath::RoundToInt((P.Y * 0.01f - T::Y0) / T::Step), 0, T::NY - 1));
	}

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
		if (Move->IsFalling()) ResolveImpact(-Move->Velocity.Z); // no Landed() when a fall ends in deep water
		if (bDead) return;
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

void ASapienCharacter::TickEnvironment(float DeltaSeconds)
{
	const USapienClockSubsystem* ClockSub = GetWorld()->GetSubsystem<USapienClockSubsystem>();
	if (!ClockSub || SapienLab::bActive) return;
	const FSapienClock& C = ClockSub->Clock;
	const FVector Here = GetActorLocation();
	const SapienTerrain::Climate Climate = SapienTerrain::ClimateAt(Here.X * 0.01f, Here.Y * 0.01f);
	const bool bSwim = GetCharacterMovement()->IsSwimming();
	const ESapienEvent Event = C.CurrentEvent;
	const bool bRain = C.Weather == EWeatherType::Rain;
	const bool bSnowing = C.Weather == EWeatherType::Snow || Event == ESapienEvent::Snowstorm;
	float Fire = 0.f;
	for (TActorIterator<ASapienCampfireActor> It(GetWorld()); It; ++It)
	{
		Fire = FMath::Max(Fire, 1.f - FVector::Dist(Here, It->GetActorLocation()) / 600.f);
	}

	if ((ShadeCheckIn -= DeltaSeconds) <= 0.f)
	{
		ShadeCheckIn = 0.5f;
		FHitResult Roof;
		FCollisionQueryParams Query;
		Query.AddIgnoredActor(this);
		bShaded = SurvivalVertexAt(Here).Forest > 0.45f
			|| GetWorld()->LineTraceSingleByChannel(Roof, Here + FVector(0, 0, 100), Here + FVector(0, 0, 2500), ECC_Visibility, Query);
	}

	Altitude = FMath::Clamp((Here.Z - 3500.f) / 9500.f, 0.f, 1.f);
	const bool bSun = C.IsDay() && (C.Weather == EWeatherType::Sunny || C.Weather == EWeatherType::Clear);

	// Skin: rain and water soak it; fire, sun and time dry it.
	const float Soak = bRain ? (bShaded ? 0.3f : 1.f) / 40.f : 0.f;
	const float Dry = bRain ? Fire / 40.f : 1.f / 180.f + Fire / 25.f + (bSun ? 1.f / 90.f : 0.f);
	Wetness = bSwim ? 1.f : FMath::Clamp(Wetness + (Soak - Dry) * DeltaSeconds, 0.f, 1.f);

	const float Cold = Wetness * 2.f + (bSnowing ? 2.5f : 0.f) + (Event == ESapienEvent::Snowstorm ? 1.5f : 0.f) + (C.IsDay() ? 0.f : 1.f)
		+ (C.GetSeason() == ESapienSeason::Winter ? 1.2f : 0.f) + Climate.Snow * 1.5f + Altitude * 3.f + (bSwim ? 2.5f : 0.f);
	float Heat = (bSun ? 0.8f : 0.f) + (C.IsDay() ? Climate.Desert * 1.8f : 0.f) + (Event == ESapienEvent::Drought ? 1.5f : 0.f)
		+ (C.GetSeason() == ESapienSeason::Summer && C.IsDay() ? 0.4f : 0.f);
	Heat *= (bShaded ? 0.35f : 1.f) * (1.f - 0.7f * Wetness) * (1.f - Altitude);

	float Target = FMath::Clamp(37.f - Cold + Heat, 31.f, 40.8f);
	Target = FMath::Max(Target, FMath::Lerp(Target, 37.6f, FMath::Min(Fire * 2.f, 1.f)));
	const float Rate = Fire > 0.f && BodyTemp < Target ? 0.08f : 0.012f + 0.02f * Wetness + (bSwim ? 0.03f : 0.f);
	BodyTemp = FMath::FInterpTo(BodyTemp, Target, DeltaSeconds, Rate);

	ShiverAmount = FMath::Clamp((36.2f - BodyTemp) / 3.f, 0.f, 1.f);
	HeatAmount = FMath::Clamp((BodyTemp - 37.8f) / 2.2f, 0.f, 1.f);

	const SapienTerrain::Vertex& V = SurvivalVertexAt(Here);
	const bool bDeepSnow = !bSwim && V.Snow > 0.6f;
	const bool bMud = !bSwim && V.Wet > 0.6f && V.Sand < 0.5f && V.Snow < 0.35f;
	EnvFoodMult = 1.f + FMath::Min(Cold, 5.f) * 0.12f;
	EnvThirstMult = 1.f + Heat * 0.35f + HeatAmount * 0.6f + (Event == ESapienEvent::Drought && !bShaded ? 0.5f : 0.f);
	EnvStaminaCost = 1.f + 0.8f * Altitude + (bDeepSnow ? 0.4f : bMud ? 0.25f : 0.f) + (bSwim ? 0.3f * ShiverAmount : 0.f);
	EnvStaminaRegen = (1.f - 0.55f * Altitude) * (1.f - 0.5f * ShiverAmount) * (1.f - 0.4f * HeatAmount);
	EnvSpeed = (1.f - 0.3f * ShiverAmount) * (1.f - 0.22f * HeatAmount) * (bDeepSnow ? 0.8f : bMud ? 0.85f : 1.f);
	OxygenCap = MaxOxygenBar * (1.f - 0.45f * Altitude);

	// Sand and snow storms push. The direction matches the drifting particles in SapienWeatherFX.
	float Accel = 2048.f;
	if (Event == ESapienEvent::Sandstorm || Event == ESapienEvent::Snowstorm)
	{
		const FVector Wind(0.95f, 0.316f, 0.f);
		const float T = GetWorld()->GetTimeSeconds();
		const float Gust = 1.f + 0.35f * FMath::Sin(T * 1.3f) * FMath::Sin(T * 0.47f);
		const FVector Input = GetLastMovementInputVector().GetSafeNormal2D();
		const float Into = FMath::Max(0.f, -float(FVector::DotProduct(Input, Wind)));
		EnvSpeed *= 1.f - 0.35f * Into;
		Accel *= 1.f - 0.65f * Into;
		const bool bAir = GetCharacterMovement()->IsFalling();
		if (!bSwim && (bAir || Input.IsNearlyZero()))
		{
			AddActorWorldOffset(Wind * (bAir ? 130.f : 40.f) * Gust * DeltaSeconds, true);
		}
	}
	GetCharacterMovement()->MaxAcceleration = Accel;
}

void ASapienCharacter::TickBody(float DeltaSeconds)
{
	float FireWarmth = 0.f;
	for (TActorIterator<ASapienCampfireActor> It(GetWorld()); It; ++It)
	{
		FireWarmth = FMath::Max(FireWarmth, 1.f - FVector::Dist(GetActorLocation(), It->GetActorLocation()) / 600.f);
	}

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
		FVector From;
		Die(DamageSource(From));
	}
}

FString ASapienCharacter::DamageSource(FVector& OutFrom) const
{
	const FVector Here = GetActorLocation();
	OutFrom = Here + GetActorForwardVector() * 100.f;
	const ASapienEntityActor* Best = nullptr;
	float BestDist = 700.f;
	for (TActorIterator<ASapienEntityActor> It(GetWorld()); It; ++It)
	{
		const float D = FVector::Dist(It->GetActorLocation(), Here);
		const bool bBiting = It->IsAlive() && It->IsDangerous() && (It->GetState() == ESapienCreatureState::Attack || D < 220.f);
		if (bBiting && D < BestDist)
		{
			Best = *It;
			BestDist = D;
		}
	}
	if (Best)
	{
		OutFrom = Best->GetActorLocation();
		return FString::Printf(TEXT("Killed by a %s"), *Best->EntityName);
	}
	if (OxygenBar <= 0.f) return GetCharacterMovement()->IsSwimming() ? TEXT("Drowned") : TEXT("Suffocated");
	if (BodyTemp <= 34.f) return TEXT("Froze to death");
	if (BodyTemp >= 39.5f) return TEXT("Died of heat exhaustion");
	if (ThirstBar <= 0.f) return TEXT("Died of thirst");
	if (FoodBar <= 0.f) return TEXT("Starved to death");
	if (GutHealthBar <= 15.f) return TEXT("Died of gut sickness");
	if (SanityBar <= 0.f) return TEXT("The mind gave out, then the body");
	return TEXT("Died of their wounds");
}

void ASapienCharacter::TickDamage(float DeltaSeconds)
{
	StaggerLeft = FMath::Max(0.f, StaggerLeft - DeltaSeconds);
	if (bDead) return;
	// The wildlife code floors its bites at 1 HP, so 1 HP or less is a mortal wound.
	const float Lost = LastHealthSeen - HealthBar;
	const bool bMortal = HealthBar <= 1.f;
	if (Lost >= 2.f || bMortal)
	{
		FVector From;
		const FString Source = DamageSource(From);
		if (Lost > 0.f) Hurt(Lost, From);
		if (bMortal) Die(Source);
	}
	LastHealthSeen = HealthBar;
}

void ASapienCharacter::Hurt(float Lost, const FVector& From)
{
	const float Severity = FMath::Clamp(Lost / 35.f, 0.1f, 1.f);
	const FVector Local = GetActorTransform().InverseTransformVectorNoScale((From - GetActorLocation()).GetSafeNormal2D());
	APlayerController* PC = Cast<APlayerController>(GetController());
	if (ASapienCameraManager* Camera = PC ? Cast<ASapienCameraManager>(PC->PlayerCameraManager) : nullptr)
	{
		Camera->AddHit(Severity, FVector2D(Local.X, Local.Y));
	}
	if (USapienAudioSubsystem* Audio = GetWorld()->GetSubsystem<USapienAudioSubsystem>())
	{
		Audio->Impact(Severity);
	}
	if (Lost < 12.f) return;
	StaggerLeft = 0.35f + 0.6f * Severity;
	if (GetCharacterMovement()->IsMovingOnGround() && !From.Equals(GetActorLocation(), 1.f))
	{
		GetCharacterMovement()->Velocity = (GetActorLocation() - From).GetSafeNormal2D() * 350.f * Severity;
	}
	if (Lost >= 18.f)
	{
		// Hit-stop, timed in real seconds.
		UGameplayStatics::SetGlobalTimeDilation(this, 0.1f);
		TWeakObjectPtr<UWorld> World = GetWorld();
		FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([World](float)
		{
			if (World.IsValid()) UGameplayStatics::SetGlobalTimeDilation(World.Get(), 1.f);
			return false;
		}), 0.09f);
	}
}

/** Permadeath: the body stays where it fell and nothing brings it back. */
void ASapienCharacter::Die(const FString& Cause)
{
	if (bDead) return;
	bDead = true;
	DeathCause = Cause;
	HealthBar = 0.f;
	bWantsToSprint = bFlyUpHeld = bFlyDownHeld = false;
	bInventoryOpen = bCraftingOpen = bAltHeld = false;
	GrabReleased();
	HeldMesh->SetVisibility(false);
	GetCharacterMovement()->StopMovementImmediately();
	GetCharacterMovement()->DisableMovement();
	UE_LOG(LogTemp, Display, TEXT("Death: %s after %.0f s"), *Cause, TimeAlive);
	if (ASapienPlayerController* PC = Cast<ASapienPlayerController>(GetController()))
	{
		DisableInput(PC);
		PC->ShowDeathScreen(Cause, TimeAlive);
	}
}

ESapienSurface ASapienCharacter::SurfaceBelow(float* OutWaterDepthCm) const
{
	const FVector Here = GetActorLocation();
	const float Feet = Here.Z - GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	float Ground = 0.f;
	const float Surface = WaterSurfaceAt(Here, &Ground);
	// Depth of the water column, when the feet are in it or under its surface.
	const float Depth = Surface > Ground && Feet < Surface + 20.f ? Surface - Ground : 0.f;
	if (OutWaterDepthCm) *OutWaterDepthCm = Depth;
	if (Depth > 8.f) return ESapienSurface::Water;
	const UPrimitiveComponent* Floor = GetCharacterMovement()->CurrentFloor.HitResult.GetComponent();
	FString On = Floor ? Floor->GetName() : FString();
	FHitResult Hit;
	FCollisionQueryParams Query;
	Query.AddIgnoredActor(this);
	if (GetWorld()->LineTraceSingleByChannel(Hit, Here, FVector(Here.X, Here.Y, Feet - 60.f), ECC_Visibility, Query) && Hit.GetComponent())
	{
		On = Hit.GetComponent()->GetName();
	}
	const SapienTerrain::Vertex& V = SurvivalVertexAt(Here);
	if (On.StartsWith(TEXT("Outcrop")) || On.StartsWith(TEXT("Talus")) || On.StartsWith(TEXT("Mossy")) || On.StartsWith(TEXT("Shore")) || V.Rock > 0.5f || V.Ice > 0.5f) return ESapienSurface::Rock;
	if (V.Snow > 0.35f) return ESapienSurface::Snow;
	if (V.Sand > 0.5f) return ESapienSurface::Sand;
	if (V.Wet > 0.6f) return ESapienSurface::Mud;
	if (V.Forest > 0.4f) return ESapienSurface::Leaves;
	if (V.Ash > 0.4f || V.Desert > 0.5f) return ESapienSurface::Dirt;
	return ESapienSurface::Grass;
}

float ASapienCharacter::FallDamage(float Speed, ESapienSurface Surface, float WaterDepthCm)
{
	// Deep water only hurts from a very great height, when its surface behaves like a floor.
	if (Surface == ESapienSurface::Water && WaterDepthCm > 150.f)
	{
		return Speed <= 2000.f ? 0.f : (Speed - 2000.f) / 800.f * 70.f;
	}
	// Share of the impact speed the body still has to take.
	float Passed = 1.f;
	switch (Surface)
	{
	case ESapienSurface::Snow:
	case ESapienSurface::Mud:    Passed = 0.68f; break;
	case ESapienSurface::Sand:
	case ESapienSurface::Grass:
	case ESapienSurface::Leaves: Passed = 0.85f; break;
	case ESapienSurface::Water:  Passed = FMath::Lerp(0.95f, 0.7f, FMath::Clamp(WaterDepthCm / 150.f, 0.f, 1.f)); break;
	default: break;
	}
	// On hard ground: nothing up to about 2.5 m (7 m/s), death from about 13 m (16 m/s).
	const float Over = FMath::Max(0.f, Speed * Passed - 700.f) / 900.f;
	return 100.f * FMath::Pow(Over, 1.5f);
}

void ASapienCharacter::ResolveImpact(float Speed)
{
	if (bDead || bFlyMode || Speed < 450.f) return;
	float Depth = 0.f;
	const ESapienSurface Surface = SurfaceBelow(&Depth);
	const float Damage = FallDamage(Speed, Surface, Depth);
	const bool bHard = Surface == ESapienSurface::Rock || Surface == ESapienSurface::Dirt;
	const bool bSoft = Surface == ESapienSurface::Snow || Surface == ESapienSurface::Mud || Surface == ESapienSurface::Sand;
	APlayerController* PC = Cast<APlayerController>(GetController());
	if (ASapienCameraManager* Camera = PC ? Cast<ASapienCameraManager>(PC->PlayerCameraManager) : nullptr)
	{
		Camera->AddLanding(FMath::Clamp((Speed - 450.f) / 1100.f, 0.05f, 1.f) * (bHard ? 1.f : bSoft ? 0.45f : 0.7f));
	}
	if (USapienAudioSubsystem* Audio = GetWorld()->GetSubsystem<USapienAudioSubsystem>())
	{
		Audio->Landing(Surface, Speed, Depth);
	}
	UE_LOG(LogTemp, Display, TEXT("Fall: %.0f cm/s on surface %d, depth %.0f, damage %.1f"), Speed, int32(Surface), Depth, Damage);
	if (Damage < 0.5f) return;
	HealthBar = FMath::Max(0.f, HealthBar - Damage);
	LastHealthSeen = HealthBar;
	Hurt(Damage, GetActorLocation());
	if (HealthBar <= 1.f) Die(FString::Printf(TEXT("Fell to their death (%.0f m/s impact)"), Speed / 100.f));
}

void ASapienCharacter::Landed(const FHitResult& Hit)
{
	const float Speed = -GetCharacterMovement()->Velocity.Z;
	Super::Landed(Hit);
	ResolveImpact(Speed);
}

void ASapienCharacter::SuspendForPause()
{
	bWantsToSprint = bFlyUpHeld = bFlyDownHeld = false;
	StopJumping();
	GrabReleased();
	UGameplayStatics::SetGlobalTimeDilation(this, 1.f);
	if (USapienAudioSubsystem* Audio = GetWorld()->GetSubsystem<USapienAudioSubsystem>())
	{
		Audio->SuspendBody();
	}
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
			if (!It->IsAlive() && It->bHasHealth && It->Meat > 0 && FVector::Dist2D(Location, It->GetActorLocation()) < It->EatReach())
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
