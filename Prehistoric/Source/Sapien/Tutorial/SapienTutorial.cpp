#include "Tutorial/SapienTutorial.h"
#include "Tutorial/SSapienCaption.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/GameViewportClient.h"
#include "Entities/SapienCampfireActor.h"
#include "Entities/SapienCraftingTableActor.h"
#include "Entities/SapienEntityActor.h"
#include "Entities/SapienPickupActor.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "SapienCharacter.h"
#include "UnrealClient.h"
#include "World/SapienBiomeWorld.h"
#include "World/SapienClockSubsystem.h"
#include "World/SapienTerrainGen.h"

namespace
{
	const SapienTerrain::Vertex& VertexAt(const FVector& P)
	{
		namespace T = SapienTerrain;
		const int32 I = FMath::Clamp(FMath::RoundToInt((P.X * 0.01f - T::X0) / T::Step), 0, T::NX - 1);
		const int32 J = FMath::Clamp(FMath::RoundToInt((P.Y * 0.01f - T::Y0) / T::Step), 0, T::NY - 1);
		return T::Get().Inner.At(I, J);
	}
}

ASapienTutorial::ASapienTutorial()
{
	PrimaryActorTick.bCanEverTick = true;
	Glow = CreateDefaultSubobject<UPointLightComponent>(TEXT("Glow"));
	RootComponent = Glow;
	Glow->SetIntensityUnits(ELightUnits::Candelas);
	Glow->SetIntensity(0.f);
	Glow->SetLightColor(FLinearColor(1.f, 0.62f, 0.18f));
	Glow->SetAttenuationRadius(160.f);
	Glow->SetCastShadows(false);
}

void ASapienTutorial::BeginPlay()
{
	Super::BeginPlay();
	bTest = FParse::Param(FCommandLine::Get(), TEXT("SapienTutorialTest"));
}

void ASapienTutorial::EndPlay(const EEndPlayReason::Type Reason)
{
	if (Caption.IsValid() && GetWorld() && GetWorld()->GetGameViewport())
	{
		GetWorld()->GetGameViewport()->RemoveViewportWidgetContent(Caption.ToSharedRef());
	}
	Caption.Reset();
	Super::EndPlay(Reason);
}

int32 ASapienTutorial::Count(const TCHAR* Item) const
{
	int32 N = 0;
	if (const ASapienCharacter* C = Player.Get())
	{
		for (const FString& Held : C->InventoryItems) N += Held == Item;
	}
	return N;
}

/** Deep, level, dry woodland well away from the camp. */
FVector ASapienTutorial::FindForestStart() const
{
	FVector Best(-18000.f, 6000.f, 0.f);
	float BestScore = -MAX_flt;
	for (float Radius = 17000.f; Radius <= 30000.f; Radius += 1500.f)
	{
		for (int32 Angle = 0; Angle < 360; Angle += 10)
		{
			const FVector P = FVector(Radius * FMath::Cos(FMath::DegreesToRadians(float(Angle))), Radius * FMath::Sin(FMath::DegreesToRadians(float(Angle))), 0.f);
			const SapienTerrain::Vertex& V = VertexAt(P);
			if (V.Water > SapienTerrain::NoWater || V.Snow > 0.1f || V.Sand > 0.1f || V.Desert > 0.1f) continue;
			float Forest = 0.f, Slope = 0.f;
			for (int32 k = 0; k < 8; ++k)
			{
				const FVector Q = P + FRotator(0.f, k * 45.f, 0.f).Vector() * 1200.f;
				Forest += VertexAt(Q).Forest;
				Slope = FMath::Max(Slope, FMath::Abs(VertexAt(Q).H - V.H));
			}
			// A glade, not a thicket: conifer branches at eye height black out the view in full forest.
			const float Score = -FMath::Abs(Forest / 8.f - 0.3f) - Slope * 0.15f - Radius / 200000.f;
			if (Score > BestScore)
			{
				BestScore = Score;
				Best = P;
			}
		}
	}
	return Best;
}

FVector ASapienTutorial::FindCampLocation() const
{
	if (TActorIterator<ASapienCraftingTableActor> It{ GetWorld() })
	{
		return It->GetActorLocation();
	}
	FVector Fallback = FVector::ZeroVector;
	if (TActorIterator<ASapienBiomeWorld> Terrain{ GetWorld() })
	{
		Fallback.Z = Terrain->GetTerrainHeightAt(0.f, 0.f);
	}
	return Fallback;
}

FVector ASapienTutorial::ClearSpot(const FVector& Near, float Radius) const
{
	const TActorIterator<ASapienBiomeWorld> Terrain{ GetWorld() };
	FVector At = Near;
	for (int32 Try = 0; Try < 40; ++Try)
	{
		const FVector2D Offset = Try ? FMath::RandPointInCircle(Radius) : FVector2D::ZeroVector;
		At = Near + FVector(Offset, 0.f);
		if (Terrain) At.Z = Terrain->GetTerrainHeightAt(At.X, At.Y);
		const bool bBlocked = GetWorld()->OverlapAnyTestByObjectType(At + FVector(0.f, 0.f, 90.f), FQuat::Identity,
			FCollisionObjectQueryParams(ECC_WorldStatic), FCollisionShape::MakeSphere(60.f));
		if (!bBlocked && VertexAt(At).Water <= SapienTerrain::NoWater) break;
	}
	return At;
}

ASapienPickupActor* ASapienTutorial::Drop(const TCHAR* Item, const FVector& At)
{
	ASapienPickupActor* Pickup = GetWorld()->SpawnActor<ASapienPickupActor>(At, FRotator(0.f, FMath::FRandRange(0.f, 360.f), 0.f));
	if (Pickup)
	{
		Pickup->SetItem(Item);
		Pickups.Add(Pickup);
	}
	return Pickup;
}

ASapienPickupActor* ASapienTutorial::Nearest(const TCHAR* Item) const
{
	ASapienPickupActor* Best = nullptr;
	for (ASapienPickupActor* Pickup : Pickups)
	{
		if (IsValid(Pickup) && Pickup->ItemName == Item && Player.IsValid()
			&& (!Best || FVector::DistSquared(Pickup->GetActorLocation(), Player->GetActorLocation()) < FVector::DistSquared(Best->GetActorLocation(), Player->GetActorLocation())))
		{
			Best = Pickup;
		}
	}
	return Best;
}

ASapienEntityActor* ASapienTutorial::SpawnDeer(const FVector& Near, float Distance)
{
	const FSapienEntityDef* Def = GetSapienEntityDefs().FindByPredicate([](const FSapienEntityDef& D) { return D.Type == ESapienEntityType::Deer; });
	if (!Def || !Player.IsValid()) return nullptr;
	// The most open spot the player can see, roughly ahead: never inside a thicket.
	const FVector Ahead = Player->GetActorForwardVector().GetSafeNormal2D();
	FVector At = ClearSpot(Near + Ahead * Distance, 400.f);
	float BestScore = MAX_flt;
	FCollisionQueryParams Query;
	Query.AddIgnoredActor(Player.Get());
	for (int32 Angle = -180; Angle < 180; Angle += 20)
	{
		const FVector Direction = Ahead.RotateAngleAxis(Angle, FVector::UpVector);
		const FVector Spot = ClearSpot(Near + Direction * Distance, 200.f);
		float Forest = VertexAt(Spot).Forest;
		for (int32 k = 0; k < 6; ++k)
		{
			Forest += VertexAt(Spot + FRotator(0.f, k * 60.f, 0.f).Vector() * 600.f).Forest;
		}
		FHitResult Hit;
		const bool bHidden = GetWorld()->LineTraceSingleByChannel(Hit, Near + FVector(0.f, 0.f, 90.f), Spot + FVector(0.f, 0.f, 110.f), ECC_Visibility, Query);
		const float Score = Forest / 7.f + (bHidden ? 1.f : 0.f) + FMath::Abs(Angle) / 1000.f;
		if (Score < BestScore)
		{
			BestScore = Score;
			At = Spot;
		}
	}
	// Face the deer away from the player so a crouched approach from behind is possible.
	const float AwayYaw = (At - Near).GetSafeNormal2D().Rotation().Yaw;
	ASapienEntityActor* Deer = GetWorld()->SpawnActor<ASapienEntityActor>(At, FRotator(0.f, AwayYaw, 0.f));
	if (Deer && Deer->InitFromDef(*Def))
	{
		Deer->Home = At;
		Deer->SetActorRotation(FRotator(0.f, AwayYaw, 0.f));
		return Deer;
	}
	return nullptr;
}

void ASapienTutorial::Enter(EStep NewStep)
{
	Step = NewStep;
	StepTime = 0.f;
	ASapienCharacter* C = Player.Get();
	const FVector Here = C->GetActorLocation();
	const FVector Ahead = C->GetActorForwardVector();
	const FVector Side = C->GetActorRightVector();
	Target = nullptr;

	switch (Step)
	{
	case EStep::Stick:
		Target = Drop(TEXT("Stick"), ClearSpot(Here + Ahead * 600.f, 150.f));
		Caption->Show(TEXT("You are alone. Before night falls, find a *stick*, then press *E* to pick it up."));
		break;
	case EStep::Sticks:
		Drop(TEXT("Stick"), ClearSpot(Here + Ahead * 500.f + Side * 450.f, 200.f));
		Drop(TEXT("Stick"), ClearSpot(Here + Ahead * 300.f - Side * 600.f, 200.f));
		Caption->Show(TEXT("You will need more wood. Gather *two more sticks*."));
		break;
	case EStep::Flint:
		Target = Drop(TEXT("Flint"), ClearSpot(Here + Ahead * 700.f, 250.f));
		Caption->Show(TEXT("Wood will not light itself. Find a *flint* stone."));
		break;
	case EStep::Fire:
		Caption->Show(TEXT("Press *G* to strike the flint and build a *fire*."));
		break;
	case EStep::Spear:
		Caption->Show(TEXT("The fire will hold. Press *G* again to lash the flint to a stick: your first *spear*."));
		break;
	case EStep::Hunt:
		FleeTimer = 0.f;
		Prey = SpawnDeer(Here, 1600.f);
		Target = Prey.Get();
		Caption->Show(TEXT("A *deer* is nearby. Hold *C* to *sneak* up behind it and strike with your *spear* before it sees you."));
		break;
	case EStep::Camp:
	{
		CampLocation = FindCampLocation();
		HintCooldown = 10.f;
		// Place placeholder food and water sources along the route to the camp.
		for (float Alpha : { 0.08f, 0.30f, 0.58f, 0.80f })
		{
			const FVector Along = FMath::Lerp(Here, CampLocation, Alpha);
			Drop(TEXT("Berries"), ClearSpot(Along + Side * FMath::FRandRange(-400.f, 400.f), 300.f));
		}
		Drop(TEXT("Fresh Water"), ClearSpot(FMath::Lerp(Here, CampLocation, 0.42f), 350.f));
		Caption->Show(TEXT("Good kill. Press *E* on the carcass to eat, then venture out and find the *camp*."));
		break;
	}
	case EStep::Done:
		Caption->Show(TEXT("You found the *camp*. Keep *fed*, *hydrated*, and armed to survive."));
		break;
	default:
		break;
	}
}

void ASapienTutorial::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (!Player.IsValid())
	{
		Player = PC ? Cast<ASapienCharacter>(PC->GetPawn()) : nullptr;
		UGameViewportClient* Viewport = GetWorld()->GetGameViewport();
		if (!Player.IsValid() || !Viewport) return;

		Start = ClearSpot(FindForestStart(), 500.f);
		const float Half = Player->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
		Player->SetActorLocation(Start + FVector(0.f, 0.f, Half + 20.f), false, nullptr, ETeleportType::TeleportPhysics);
		PC->SetControlRotation(FRotator(-8.f, 0.f, 0.f));
		Player->SetActorRotation(FRotator::ZeroRotator);
		// No hunters stalking the first lesson.
		for (TActorIterator<ASapienEntityActor> It(GetWorld()); It; ++It)
		{
			if (It->IsDangerous() && FVector::Dist2D(It->GetActorLocation(), Start) < 12000.f) It->Destroy();
		}
		PC->PlayerCameraManager->StartCameraFade(1.f, 0.f, 2.5f, FLinearColor::Black);
		SAssignNew(Caption, SSapienCaption);
		Caption->Player = PC;
		Viewport->AddViewportWidgetContent(Caption.ToSharedRef(), 8);
		return;
	}

	StepTime += DeltaSeconds;
	// The first lessons are held in daylight: late afternoon rolls back to mid-morning.
	if (Step < EStep::Camp)
	{
		if (USapienClockSubsystem* Clock = GetWorld()->GetSubsystem<USapienClockSubsystem>())
		{
			const double Fraction = Clock->Clock.GetDayFraction();
			if (Fraction < 0.12 || Fraction > 0.4) Clock->Clock.Elapsed += FMath::Fmod(1.18 - Fraction, 1.0) * FSapienClock::DaySeconds;
		}
	}
	switch (Step)
	{
	case EStep::Wake:
		if (StepTime > 2.f) Enter(EStep::Stick);
		break;
	case EStep::Stick:
		if (Count(TEXT("Stick")) >= 1) Enter(EStep::Sticks);
		break;
	case EStep::Sticks:
		Target = Nearest(TEXT("Stick"));
		if (Count(TEXT("Stick")) >= 3) Enter(EStep::Flint);
		break;
	case EStep::Flint:
		if (Count(TEXT("Flint")) >= 1) Enter(EStep::Fire);
		break;
	case EStep::Fire:
		for (TActorIterator<ASapienCampfireActor> It(GetWorld()); It; ++It)
		{
			if (FVector::Dist2D(It->GetActorLocation(), Player->GetActorLocation()) < 600.f)
			{
				Enter(EStep::Spear);
				break;
			}
		}
		break;
	case EStep::Spear:
		if (Count(TEXT("Flint Spear")) >= 1) Enter(EStep::Hunt);
		break;
	case EStep::Hunt:
	{
		ASapienEntityActor* Deer = Prey.Get();
		if (!IsValid(Deer))
		{
			Prey = SpawnDeer(Player->GetActorLocation(), 1600.f);
			Target = Prey.Get();
			FleeTimer = 0.f;
		}
		else if (!Deer->IsAlive())
		{
			Enter(EStep::Camp);
		}
		else if (Deer->GetState() == ESapienCreatureState::Flee)
		{
			FleeTimer += DeltaSeconds;
			const float Dist = FVector::Dist2D(Deer->GetActorLocation(), Player->GetActorLocation());
			if (FleeTimer > 3.5f || Dist > 2400.f)
			{
				Prey = SpawnDeer(Player->GetActorLocation(), 1700.f);
				Target = Prey.Get();
				FleeTimer = 0.f;
				Caption->Show(TEXT("It saw you and bolted. Another *deer* is close by — hold *C* to *sneak* up behind it."));
			}
		}
		else
		{
			FleeTimer = 0.f;
		}
		break;
	}
	case EStep::Camp:
	{
		HintCooldown = FMath::Max(0.f, HintCooldown - DeltaSeconds);
		if (HintCooldown <= 0.f)
		{
			if (Player->ThirstBar < 65.f)
			{
				Caption->Show(TEXT("You are getting *thirsty*. Find a *water source* and press *E* to drink."));
				HintCooldown = 22.f;
			}
			else if (Player->FoodBar < 65.f)
			{
				Caption->Show(TEXT("You are getting *hungry*. Find *berries* or hunt prey and press *E* to eat."));
				HintCooldown = 22.f;
			}
			else if (StepTime > 12.f)
			{
				Caption->Show(TEXT("Follow the marker to find the *camp*."));
				HintCooldown = 30.f;
			}
		}
		if (FVector::Dist2D(Player->GetActorLocation(), CampLocation) < 1400.f)
		{
			Enter(EStep::Done);
		}
		break;
	}
	case EStep::Done:
		if (StepTime > 6.f) Caption->Show(FString());
		break;
	}

	// A warm, breathing light on pickups and a marker over whatever comes next.
	const AActor* Goal = Target.Get();
	const bool bIsPickup = Goal && Goal != Prey.Get();
	if (Goal)
	{
		SetActorLocation(Goal->GetActorLocation() + FVector(0.f, 0.f, 35.f));
		Caption->Marker = Goal->GetActorLocation() + FVector(0.f, 0.f, bIsPickup ? 75.f : 145.f);
	}
	else if (Step == EStep::Camp)
	{
		Caption->Marker = CampLocation + FVector(0.f, 0.f, 220.f);
	}
	else
	{
		Caption->Marker.Reset();
	}
	Glow->SetIntensity(bIsPickup ? 1.6f + 1.2f * FMath::Sin(GetWorld()->GetTimeSeconds() * 3.5f) : 0.f);

	if (bTest) TickTest(DeltaSeconds);
}

void ASapienTutorial::Shot(const TCHAR* Name)
{
	FScreenshotRequest::RequestScreenshot(FPaths::ProjectSavedDir() / TEXT("Tutorial") / FString::Printf(TEXT("%02d_%s.png"), TestShot++, Name), true, false);
	UE_LOG(LogTemp, Display, TEXT("TUTORIALTEST shot %s step %d sticks %d flint %d spear %d"), Name, int32(Step),
		Count(TEXT("Stick")), Count(TEXT("Flint")), Count(TEXT("Flint Spear")));
}

/** Plays the sequence through the same calls the keys make, saving a picture of each step. */
void ASapienTutorial::TickTest(float DeltaSeconds)
{
	TestTime += DeltaSeconds;
	static float Acted = 0.f;
	static EStep Last = EStep::Wake;
	static bool bPictured = false;
	if (Step != Last)
	{
		Last = Step;
		Acted = TestTime;
		bPictured = false;
	}
	ASapienCharacter* C = Player.Get();
	APlayerController* PC = Cast<APlayerController>(C->GetController());
	auto Face = [&](const FVector& At, float Distance)
	{
		const FVector From = At - (At - C->GetActorLocation()).GetSafeNormal2D() * Distance;
		C->SetActorLocation(FVector(From.X, From.Y, At.Z + C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 30.f), false, nullptr, ETeleportType::TeleportPhysics);
		FRotator Look = (At - (From + FVector(0.f, 0.f, 170.f))).Rotation();
		PC->SetControlRotation(Look);
		C->SetActorRotation(FRotator(0.f, Look.Yaw, 0.f));
	};
	const float Waited = TestTime - Acted;
	const TCHAR* Names[] = { TEXT("wake"), TEXT("stick"), TEXT("sticks"), TEXT("flint"), TEXT("fire"), TEXT("spear"), TEXT("hunt"), TEXT("camp"), TEXT("done") };

	if (Step != EStep::Wake && !bPictured && Waited > 1.f)
	{
		if (const AActor* Goal = Target.Get()) Face(Goal->GetActorLocation(), 380.f);
		if (Waited > 4.f)
		{
			Shot(Names[int32(Step)]);
			bPictured = true;
		}
		return;
	}
	if (!bPictured || Waited < 5.f) return;

	switch (Step)
	{
	case EStep::Stick:
	case EStep::Sticks:
	case EStep::Flint:
		if (const AActor* Goal = Target.Get())
		{
			Face(Goal->GetActorLocation(), 130.f);
			C->InteractPressed();
		}
		break;
	case EStep::Fire:
	case EStep::Spear:
		C->CraftByHand();
		break;
	case EStep::Hunt:
		if (ASapienEntityActor* Deer = Prey.Get())
		{
			if (Deer->IsAlive())
			{
				C->StartCrouch();
				const FVector Behind = Deer->GetActorLocation() - Deer->GetActorForwardVector().GetSafeNormal2D() * 220.f;
				C->SetActorLocation(FVector(Behind.X, Behind.Y, Deer->GetActorLocation().Z + 40.f), false, nullptr, ETeleportType::TeleportPhysics);
				FRotator Look = (Deer->GetActorLocation() - C->GetActorLocation()).Rotation();
				PC->SetControlRotation(Look);
				C->SetActorRotation(FRotator(0.f, Look.Yaw, 0.f));
				C->PerformAttack();
				C->StopCrouch();
			}
		}
		break;
	case EStep::Camp:
	{
		const FVector Approach = CampLocation + FVector(0.f, 600.f, 0.f);
		C->SetActorLocation(FVector(Approach.X, Approach.Y, CampLocation.Z + C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 60.f), false, nullptr, ETeleportType::TeleportPhysics);
		FRotator Look = (CampLocation - C->GetActorLocation()).Rotation();
		PC->SetControlRotation(Look);
		C->SetActorRotation(FRotator(0.f, Look.Yaw, 0.f));
		break;
	}
	case EStep::Done:
		UE_LOG(LogTemp, Display, TEXT("TUTORIALTEST finished"));
		FPlatformMisc::RequestExit(false);
		break;
	default:
		break;
	}
	Acted = TestTime - 4.f; // try again shortly if nothing changed
}
