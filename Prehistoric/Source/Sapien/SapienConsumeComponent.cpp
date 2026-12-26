#include "SapienConsumeComponent.h"

#include "SapienCharacter.h"
#include "Animation/AnimSequence.h"
#include "Audio/SapienAudioSubsystem.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Entities/SapienEntityActor.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "UnrealClient.h"
#include "World/SapienClockSubsystem.h"
#include "World/SapienTerrainGen.h"

namespace
{
	/** Minimum-jerk step: zero speed and acceleration at both ends, as in real reaching movements. */
	float MinJerk(float T) { T = FMath::Clamp(T, 0.f, 1.f); return T * T * T * (10.f - 15.f * T + 6.f * T * T); }

	// Clips, events and head motion share one clock, run slower than authored so hand speed stays natural.
	constexpr float PlayRate = 0.75f;

	struct FCurveKey { float Time, Value; };
	float Sample(TArrayView<const FCurveKey> Keys, float T)
	{
		for (int32 i = 1; i < Keys.Num(); ++i)
		{
			if (T <= Keys[i].Time)
			{
				return FMath::Lerp(Keys[i - 1].Value, Keys[i].Value, MinJerk((T - Keys[i - 1].Time) / (Keys[i].Time - Keys[i - 1].Time)));
			}
		}
		return Keys.Last().Value;
	}

	// Times in seconds match the keys in ReviewAssets/Consume/build_fp_consume.py.
	struct FConsumeEvent { float Time; const TCHAR* Sound; float Volume, Food, Water, Gut; };
	const FConsumeEvent EatEvents[] = {
		{ 0.55f, TEXT("pickup"), 0.25f, 0, 0, 0 },
		{ 1.88f, TEXT("eat_tear"), 0.9f, 10, 0, -4 },
		{ 2.35f, TEXT("eat_chew"), 0.6f, 0, 0, 0 }, { 2.78f, TEXT("eat_chew"), 0.55f, 0, 0, 0 }, { 3.2f, TEXT("eat_chew"), 0.45f, 0, 0, 0 },
		{ 3.55f, TEXT("swallow"), 0.5f, 0, 0, 0 },
		{ 4.18f, TEXT("eat_tear"), 0.9f, 10, 0, -4 },
		{ 4.62f, TEXT("eat_chew"), 0.6f, 0, 0, 0 }, { 5.05f, TEXT("eat_chew"), 0.5f, 0, 0, 0 },
		{ 5.5f, TEXT("swallow"), 0.5f, 0, 0, 0 } };
	const FConsumeEvent DrinkEvents[] = {
		{ 1.2f, TEXT("water_scoop"), 0.8f, 0, 0, 0 }, { 1.85f, TEXT("water_drip"), 0.45f, 0, 0, 0 },
		{ 2.65f, TEXT("drink_sip"), 0.8f, 0, 0, 0 }, { 3.35f, TEXT("swallow"), 0.6f, 0, 12.5f, 0 },
		{ 3.65f, TEXT("water_drip"), 0.4f, 0, 0, 0 },
		{ 4.5f, TEXT("water_scoop"), 0.8f, 0, 0, 0 }, { 5.15f, TEXT("water_drip"), 0.45f, 0, 0, 0 },
		{ 5.95f, TEXT("drink_sip"), 0.8f, 0, 0, 0 }, { 6.65f, TEXT("swallow"), 0.6f, 0, 12.5f, 0 } };

	// Head pitch in degrees: look down at the food or water, tip back to pour the water in.
	const FCurveKey EatPitch[] = { { 0.f, 0 }, { 0.8f, -22 }, { 1.6f, -10 }, { 2.15f, -14 }, { 3.0f, -12 }, { 3.9f, -8 }, { 4.45f, -14 }, { 5.2f, -12 }, { 5.9f, -10 } };
	const FCurveKey DrinkPitch[] = { { 0.f, 0 }, { 0.85f, -44 }, { 1.65f, -42 }, { 2.6f, -12 }, { 3.2f, 6 }, { 3.55f, -10 }, { 4.25f, -44 },
		{ 4.95f, -42 }, { 5.9f, -12 }, { 6.5f, 6 }, { 6.85f, -10 }, { 7.6f, -12 } };
	// 1 = head lowered to the water.
	const FCurveKey DrinkDip[] = { { 0.f, 0 }, { 0.95f, 1 }, { 1.7f, 1 }, { 2.6f, 0.3f }, { 3.5f, 0.3f }, { 4.35f, 1 }, { 5.0f, 1 }, { 5.9f, 0.3f }, { 6.8f, 0.3f }, { 7.6f, 0 } };
}

USapienConsumeComponent::USapienConsumeComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.TickGroup = TG_PrePhysics;
}

ASapienCharacter* USapienConsumeComponent::Character() const
{
	return Cast<ASapienCharacter>(GetOwner());
}

bool USapienConsumeComponent::Prepare()
{
	if (Arms)
	{
		return EatClip && DrinkClip && Arms->GetSkeletalMeshAsset();
	}
	const TCHAR* Dir = TEXT("/Game/Characters/FPConsume/");
	USkeletalMesh* Mesh = LoadObject<USkeletalMesh>(nullptr, *FString::Printf(TEXT("%sSK_FPConsume.SK_FPConsume"), Dir));
	EatClip = LoadObject<UAnimSequence>(nullptr, *FString::Printf(TEXT("%sA_FP_Eat.A_FP_Eat"), Dir));
	DrinkClip = LoadObject<UAnimSequence>(nullptr, *FString::Printf(TEXT("%sA_FP_Drink.A_FP_Drink"), Dir));
	ASapienCharacter* Owner = Character();
	if (!Mesh || !EatClip || !DrinkClip || !Owner)
	{
		UE_LOG(LogTemp, Error, TEXT("Consume: first-person arm assets are missing"));
		return false;
	}

	Arms = NewObject<USkeletalMeshComponent>(Owner, TEXT("ConsumeArms"));
	Arms->SetupAttachment(Owner->GetFirstPersonCameraComponent());
	// The mesh faces +Y with its eyes at (0, 12.5, 166.5): turn it to face +X and put the eyes on the camera.
	Arms->SetRelativeLocationAndRotation(FVector(-12.5f, 0.f, -166.5f), FRotator(0.f, -90.f, 0.f));
	Arms->SetSkeletalMeshAsset(Mesh);
	Arms->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Arms->SetOnlyOwnerSee(true);
	Arms->SetCastShadow(false);
	Arms->SetBoundsScale(4.f);
	Arms->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	Arms->RegisterComponent();
	Arms->SetVisibility(false);

	Drops = NewObject<UInstancedStaticMeshComponent>(Owner, TEXT("ConsumeDrops"));
	Drops->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere")));
	Drops->SetMaterial(0, LoadObject<UMaterialInterface>(nullptr, *FString::Printf(TEXT("%sM_FP_Water.M_FP_Water"), Dir)));
	Drops->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Drops->SetCastShadow(false);
	Drops->RegisterComponent();   // no parent: drops live in world space
	return true;
}

bool USapienConsumeComponent::BeginEat(float Food, float Gut)
{
	if (IsBusy() || !Prepare())
	{
		return false;
	}
	FoodScale = Food / 20.f;
	GutScale = Gut / -8.f;
	Begin(EAction::Eat, EatClip);
	return true;
}

bool USapienConsumeComponent::BeginDrink(float WaterSurfaceZ)
{
	if (IsBusy() || !Prepare())
	{
		return false;
	}
	WaterZ = WaterSurfaceZ;
	// Find where the water starts ahead, so the drinker can step up to it.
	namespace T = SapienTerrain;
	ASapienCharacter* Owner = Character();
	const FVector Start = Owner->GetActorLocation();
	const FVector Ahead = FRotator(0.f, Owner->GetControlRotation().Yaw, 0.f).Vector();
	Approach = 0.f;
	for (float D = 0.f; D <= 250.f; D += 10.f)
	{
		const FVector At = (Start + Ahead * D) / 100.f;
		const T::Vertex& V = T::Get().Inner.At(FMath::Clamp(FMath::RoundToInt((At.X - T::X0) / T::Step), 0, T::NX - 1),
			FMath::Clamp(FMath::RoundToInt((At.Y - T::Y0) / T::Step), 0, T::NY - 1));
		if (V.Water > T::NoWater && V.Water > V.H + 0.05f)
		{
			Approach = FMath::Max(0.f, D - 15.f);   // stop with the hands just over the edge
			break;
		}
	}
	Begin(EAction::Drink, DrinkClip);
	return true;
}

void USapienConsumeComponent::Begin(EAction NewAction, UAnimSequence* Clip)
{
	ASapienCharacter* Owner = Character();
	APlayerController* PC = Cast<APlayerController>(Owner->GetController());
	Action = NewAction;
	Time = 0.f;
	Length = Clip->GetPlayLength();
	NextEvent = 0;
	StartHealth = Owner->HealthBar;
	StartPitch = PC ? FRotator::NormalizeAxis(PC->GetControlRotation().Pitch) : 0.f;
	bWasCrouched = Owner->bIsCrouched;
	Owner->Crouch();
	if (PC)
	{
		PC->SetIgnoreMoveInput(true);
		PC->SetIgnoreLookInput(true);
	}
	if (!bHaveBase)
	{
		CameraBase = Owner->GetFirstPersonCameraComponent()->GetRelativeLocation();
		bHaveBase = true;
	}
	Owner->GetFirstPersonMesh()->SetHiddenInGame(true, false);
	Arms->SetVisibility(true);
	Arms->UnHideBoneByName(TEXT("prop_food"));
	Arms->UnHideBoneByName(TEXT("prop_water"));
	Arms->HideBoneByName(NewAction == EAction::Eat ? FName(TEXT("prop_water")) : FName(TEXT("prop_food")), PBO_None);
	Arms->PlayAnimation(Clip, false);
	Arms->SetPlayRate(PlayRate);
}

void USapienConsumeComponent::Finish()
{
	ASapienCharacter* Owner = Character();
	Action = EAction::None;
	Arms->Stop();
	Arms->SetVisibility(false);
	Owner->GetFirstPersonMesh()->SetHiddenInGame(false, false);
	Owner->GetFirstPersonCameraComponent()->SetRelativeLocation(CameraBase);
	if (!bWasCrouched)
	{
		Owner->UnCrouch();
	}
	if (APlayerController* PC = Cast<APlayerController>(Owner->GetController()))
	{
		PC->SetIgnoreMoveInput(false);
		PC->SetIgnoreLookInput(false);
	}
}

void USapienConsumeComponent::TickHead()
{
	ASapienCharacter* Owner = Character();
	APlayerController* PC = Cast<APlayerController>(Owner->GetController());
	const bool bDrink = Action == EAction::Drink;
	if (PC)
	{
		const float Target = Sample(bDrink ? MakeArrayView(DrinkPitch) : MakeArrayView(EatPitch), Time);
		FRotator Look = PC->GetControlRotation();
		Look.Pitch = FMath::Lerp(StartPitch, Target, MinJerk(Time / 0.8f));
		PC->SetControlRotation(Look);
	}
	UCameraComponent* Camera = Owner->GetFirstPersonCameraComponent();
	Camera->SetRelativeLocation(CameraBase);
	if (PC)
	{
		const FQuat Level = FRotator(-FRotator::NormalizeAxis(PC->GetControlRotation().Pitch), 0.f, 0.f).Quaternion();
		Arms->SetRelativeLocationAndRotation(Level.RotateVector(FVector(-12.5f, 0.f, -166.5f)), Level * FRotator(0.f, -90.f, 0.f).Quaternion());
	}
	if (bDrink && Camera->GetAttachParent())
	{
		const FTransform Parent = Camera->GetAttachParent()->GetSocketTransform(Camera->GetAttachSocketName());
		const FVector Eye = Parent.TransformPosition(CameraBase);
		// The hands scoop 35 cm below the eyes: lower the eyes until the palms reach the surface.
		// Never so low that the elbows sink into the bank.
		namespace T = SapienTerrain;
		const FVector At = Owner->GetActorLocation() / 100.f;
		const float Ground = 100.f * T::Get().Inner.At(FMath::Clamp(FMath::RoundToInt((At.X - T::X0) / T::Step), 0, T::NX - 1),
			FMath::Clamp(FMath::RoundToInt((At.Y - T::Y0) / T::Step), 0, T::NY - 1)).H;
		const float Drop = FMath::Clamp(Eye.Z - FMath::Max(WaterZ + 44.f, Ground + 62.f), 0.f, 130.f) * Sample(DrinkDip, Time);
		Camera->SetRelativeLocation(CameraBase + Parent.InverseTransformVector(FVector(0.f, 0.f, -Drop)));
	}
}

void USapienConsumeComponent::TickDrops(float DeltaTime)
{
	if (!Drops)
	{
		return;
	}
	// Water leaks from between the fingers while the full hands are lifted.
	const bool bFull = Action == EAction::Drink && ((Time > 1.6f && Time < 3.2f) || (Time > 4.95f && Time < 6.5f));
	if (bFull)
	{
		DropDebt += DeltaTime * 22.f;
		const FVector Hands = Arms->GetSocketLocation(TEXT("prop_water"));
		for (; DropDebt >= 1.f; DropDebt -= 1.f)
		{
			const FVector At = Hands + FVector(FMath::FRandRange(-3.f, 3.f), FMath::FRandRange(-4.f, 4.f), -2.5f);
			Drops->AddInstance(FTransform(FQuat::Identity, At, FVector(FMath::FRandRange(0.003f, 0.006f))), true);
			DropVelocity.Add(FVector(FMath::FRandRange(-6.f, 6.f), FMath::FRandRange(-6.f, 6.f), 0.f));
		}
	}
	for (int32 i = DropVelocity.Num() - 1; i >= 0; --i)
	{
		FTransform T;
		Drops->GetInstanceTransform(i, T, true);
		DropVelocity[i].Z -= 981.f * DeltaTime;   // free fall
		T.AddToTranslation(DropVelocity[i] * DeltaTime);
		if (T.GetLocation().Z < WaterZ || DropVelocity[i].Z < -500.f)
		{
			Drops->RemoveInstance(i);
			DropVelocity.RemoveAt(i);
		}
		else
		{
			Drops->UpdateInstanceTransform(i, T, true, true, true);
		}
	}
}

void USapienConsumeComponent::TickThrust(float DeltaTime)
{
	ASapienCharacter* Owner = Character();
	if (ThrustTime < 0.f || !Owner->HeldMesh)
	{
		return;
	}
	if (ThrustTime == 0.f)
	{
		HeldBase = Owner->HeldMesh->GetRelativeLocation();
	}
	ThrustTime += DeltaTime;
	const float Out = ThrustTime < 0.16f ? MinJerk(ThrustTime / 0.16f) : 1.f - MinJerk((ThrustTime - 0.16f) / 0.42f);
	Owner->HeldMesh->SetRelativeLocation(HeldBase + FVector(55.f, -8.f, 7.f) * Out);
	if (ThrustTime >= 0.58f)
	{
		Owner->HeldMesh->SetRelativeLocation(HeldBase);
		ThrustTime = -1.f;
	}
}

void USapienConsumeComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* Function)
{
	Super::TickComponent(DeltaTime, TickType, Function);
	static const bool bTest = FParse::Param(FCommandLine::Get(), TEXT("ConsumeTest"));
	if (bTest)
	{
		TickTest(DeltaTime);
	}
	TickThrust(DeltaTime);
	if (!IsBusy())
	{
		TickDrops(DeltaTime);
		return;
	}
	ASapienCharacter* Owner = Character();
	if (Owner->HealthBar < StartHealth - 3.f)   // attacked: drop everything
	{
		Finish();
		return;
	}
	if (Action == EAction::Drink && Approach > 0.f)
	{
		// Walk there (crouched), so the ground is followed; give up once the reach down begins.
		const FVector Ahead = FRotator(0.f, Owner->GetControlRotation().Yaw, 0.f).Vector();
		Approach -= FMath::Max(0.f, FVector::DotProduct(Owner->GetVelocity(), Ahead)) * DeltaTime;
		Owner->AddMovementInput(Ahead, 1.f, true);
		if (Time > 1.2f) Approach = 0.f;
	}
	Time += DeltaTime * PlayRate;
	const TArrayView<const FConsumeEvent> Events = Action == EAction::Eat ? MakeArrayView(EatEvents) : MakeArrayView(DrinkEvents);
	for (; NextEvent < Events.Num() && Time >= Events[NextEvent].Time; ++NextEvent)
	{
		const FConsumeEvent& E = Events[NextEvent];
		USapienAudioSubsystem::Cue(this, E.Sound, E.Volume);
		Owner->FoodBar = FMath::Min(Owner->MaxFoodBar, Owner->FoodBar + E.Food * (Action == EAction::Eat ? FoodScale : 1.f));
		Owner->ThirstBar = FMath::Min(Owner->MaxThirstBar, Owner->ThirstBar + E.Water);
		Owner->GutHealthBar = FMath::Max(0.f, FMath::Min(100.f, Owner->GutHealthBar + E.Gut * GutScale));
	}
	TickHead();
	TickDrops(DeltaTime);
	if (Time >= Length)
	{
		Finish();
	}
}

/** Kill a deer, eat it, go to fresh water and drink, saving screenshots to Saved/Screenshots, then quit. */
void USapienConsumeComponent::TickTest(float DeltaTime)
{
	ASapienCharacter* Owner = Character();
	APlayerController* PC = Cast<APlayerController>(Owner->GetController());
	if (!PC)
	{
		return;
	}
	TestTime += DeltaTime;
	auto Shot = [](const TCHAR* Name) { FScreenshotRequest::RequestScreenshot(FString::Printf(TEXT("consume_%s"), Name), true, false); };
	auto Next = [this]() { ++TestStep; TestTime = 0.f; };
	auto Look = [PC](float Yaw, float Pitch) { PC->SetControlRotation(FRotator(Pitch, Yaw, 0.f)); };
	namespace T = SapienTerrain;
	auto Vertex = [](float Xm, float Ym) -> const T::Vertex&
	{
		return T::Get().Inner.At(FMath::Clamp(FMath::RoundToInt((Xm - T::X0) / T::Step), 0, T::NX - 1),
			FMath::Clamp(FMath::RoundToInt((Ym - T::Y0) / T::Step), 0, T::NY - 1));
	};
	static const TCHAR* EatShots[] = { TEXT("eat_hold"), TEXT("eat_bite"), TEXT("eat_tear"), TEXT("eat_chew") };
	static const float EatAt[] = { 0.9f, 1.7f, 2.1f, 2.9f };
	static const TCHAR* DrinkShots[] = { TEXT("drink_reach"), TEXT("drink_scoop"), TEXT("drink_lift"), TEXT("drink_sip") };
	static const float DrinkAt[] = { 0.95f, 1.6f, 2.2f, 3.0f };
	static int32 ShotIndex = 0;

	switch (TestStep)
	{
	case 0:   // wait for the world, then take a deer
		{
			float Noon = 0.f;   // -SapienTime=<seconds into the day> lights the screenshots the same way every run
			USapienClockSubsystem* Sub = GetWorld()->GetSubsystem<USapienClockSubsystem>();
			if (Sub && FParse::Value(FCommandLine::Get(), TEXT("SapienTime="), Noon) && TestTime < 1.f) Sub->Clock.Elapsed = Noon;
		}
		if (TestTime < 25.f) return;
		for (TActorIterator<ASapienEntityActor> It(GetWorld()); It; ++It)
		{
			if (It->GetType() == ESapienEntityType::Deer && It->IsAlive()
				&& (!TestPrey.IsValid() || It->GetActorLocation().Size2D() < TestPrey->GetActorLocation().Size2D())) TestPrey = *It;
		}
		if (ASapienEntityActor* Deer = Cast<ASapienEntityActor>(TestPrey.Get()))
		{
			Deer->ApplyHit(10000.f, Owner);
			Owner->FoodBar = 40.f;
			Owner->ThirstBar = 40.f;
			UE_LOG(LogTemp, Display, TEXT("ConsumeTest: killed deer, alive=%d"), Deer->IsAlive());
			Next();
		}
		return;
	case 1:
		if (TestTime < 4.f) return;
		{
			const FVector Prey = TestPrey->GetActorLocation();
			Owner->SetActorLocation(Prey + FVector(-190.f, 0.f, 130.f), false, nullptr, ETeleportType::TeleportPhysics);
			Look(0.f, -20.f);
		}
		Next();
		return;
	case 2:
		if (TestTime < 2.f) return;
		Shot(TEXT("carcass"));
		Next();
		return;
	case 3:
		if (TestTime < 1.f) return;
		Owner->InteractPressed();
		UE_LOG(LogTemp, Display, TEXT("ConsumeTest: E on carcass, busy=%d food=%.1f"), IsBusy(), Owner->FoodBar);
		ShotIndex = 0;
		Next();
		return;
	case 4:
		if (ShotIndex < 4 && Time >= EatAt[ShotIndex]) Shot(EatShots[ShotIndex++]);
		if (IsBusy()) return;
		UE_LOG(LogTemp, Display, TEXT("ConsumeTest: after eating food=%.1f"), Owner->FoodBar);
		// Fresh water: the dry bank nearest the start with open water 1 to 2 m ahead.
		for (float R = 5.f; R < 400.f; R += 1.f)
		{
			for (float A = 0.f; A < 360.f; A += 3.f)
			{
				const float X = R * FMath::Cos(FMath::DegreesToRadians(A)), Y = R * FMath::Sin(FMath::DegreesToRadians(A));
				const T::Vertex& Stand = Vertex(X, Y);
				if (Stand.Water > T::NoWater && Stand.Water > Stand.H - 0.02f) continue;
				for (float Yaw = 0.f; Yaw < 360.f; Yaw += 30.f)
				{
					const FVector2D Dir(FMath::Cos(FMath::DegreesToRadians(Yaw)), FMath::Sin(FMath::DegreesToRadians(Yaw)));
					const T::Vertex& Ahead = Vertex(X + Dir.X * 1.6f, Y + Dir.Y * 1.6f);
					if (Ahead.Water > T::NoWater && Ahead.Water > Ahead.H + 0.08f && Ahead.Sand < 0.3f && Stand.H - Ahead.Water < 0.5f)
					{
						Owner->SetActorLocation(FVector(X * 100.f, Y * 100.f, Stand.H * 100.f + 120.f), false, nullptr, ETeleportType::TeleportPhysics);
						Look(Yaw, -25.f);
						UE_LOG(LogTemp, Display, TEXT("ConsumeTest: water bank at %.0f %.0f m"), X, Y);
						Next();
						return;
					}
				}
			}
		}
		UE_LOG(LogTemp, Error, TEXT("ConsumeTest: no fresh water bank found"));
		TestStep = 7;
		return;
	case 5:
		if (TestTime < 3.f) return;
		Shot(TEXT("water"));
		Owner->InteractPressed();
		UE_LOG(LogTemp, Display, TEXT("ConsumeTest: E at water, busy=%d thirst=%.1f, walk %.0f cm from %.0f %.0f"), IsBusy(), Owner->ThirstBar, Approach, Owner->GetActorLocation().X, Owner->GetActorLocation().Y);
		ShotIndex = 0;
		Next();
		return;
	case 6:
		if (ShotIndex < 4 && Time >= DrinkAt[ShotIndex]) Shot(DrinkShots[ShotIndex++]);
		if (IsBusy()) return;
		UE_LOG(LogTemp, Display, TEXT("ConsumeTest: after drinking thirst=%.1f, player at %.0f %.0f %.0f, water z %.0f"), Owner->ThirstBar, Owner->GetActorLocation().X, Owner->GetActorLocation().Y, Owner->GetActorLocation().Z, WaterZ);
		Next();
		return;
	default:
		if (TestTime > 3.f) UKismetSystemLibrary::QuitGame(this, PC, EQuitPreference::Quit, false);
		return;
	}
}
