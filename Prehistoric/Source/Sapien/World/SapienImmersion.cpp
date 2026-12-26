#include "World/SapienImmersion.h"
#include "World/SapienClockSubsystem.h"
#include "World/SapienWeatherFX.h"
#include "World/SapienCelestialSky.h"
#include "World/SapienBiomeWorld.h"
#include "World/SapienTerrainGen.h"
#include "Tutorial/SSapienCaption.h"
#include "Entities/SapienEntityActor.h"
#include "SapienCharacter.h"
#include "ProceduralMeshComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameViewportClient.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	constexpr int32 TrackPx = 1024;
	constexpr float TrackCm = 4800.f; // 4.7 cm per texel

	/** One-section mesh that is rewritten every frame; the triangle layout only changes with the quad count. */
	struct FQuads
	{
		TArray<FVector> P, N;
		TArray<FVector2D> UV0, UV1, None;
		TArray<FLinearColor> C;
		TArray<int32> Tris;

		void Add(const FVector& A, const FVector& B, const FVector& D, const FVector& E, const FVector2D& Data, const FLinearColor& Color)
		{
			const int32 Base = P.Num();
			P.Append({ A, B, D, E });
			UV0.Append({ FVector2D(0, 0), FVector2D(1, 0), FVector2D(1, 1), FVector2D(0, 1) });
			for (int32 i = 0; i < 4; ++i) { UV1.Add(Data); C.Add(Color); }
			Tris.Append({ Base, Base + 1, Base + 2, Base, Base + 2, Base + 3 });
		}

		void Commit(UProceduralMeshComponent* Mesh)
		{
			if (P.IsEmpty() && Mesh->GetNumSections() == 0) return;
			UMaterialInterface* Material = Mesh->GetMaterial(0);
			Mesh->ClearAllMeshSections();
			if (!P.IsEmpty()) Mesh->CreateMeshSection_LinearColor(0, P, Tris, N, UV0, UV1, None, None, C, TArray<FProcMeshTangent>(), false);
			Mesh->SetMaterial(0, Material);
		}
	};
}

ASapienImmersion::ASapienImmersion()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Sky(TEXT("/Game/Environment/Weather/M_StormSky.M_StormSky"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Soft_(TEXT("/Game/Environment/Weather/M_Soft.M_Soft"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Glow_(TEXT("/Game/Environment/Weather/M_SoftGlow.M_SoftGlow"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Splash_(TEXT("/Game/Environment/Weather/M_Splash.M_Splash"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Lens_(TEXT("/Game/Environment/Weather/M_Lens.M_Lens"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Sphere(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Rock(TEXT("/Game/Environment/PropsRealistic/boulder_01/boulder_01_1k/StaticMeshes/boulder_01_1k.boulder_01_1k"));
	DomeMaterial = Sky.Object;
	SoftMaterial = Soft_.Object;
	GlowMaterial = Glow_.Object;
	SplashMaterial = Splash_.Object;
	LensMaterial = Lens_.Object;
	RockMesh = Rock.Object;
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Log(TEXT("/Game/Environment/PropsRealistic/dead_tree_trunk/dead_tree_trunk_1k/StaticMeshes/dead_tree_trunk_1k.dead_tree_trunk_1k"));
	LogMesh = Log.Object;

	Dome = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("StormSky"));
	Dome->SetupAttachment(RootComponent);
	Dome->SetUsingAbsoluteLocation(true);
	Dome->SetStaticMesh(Sphere.Object);
	Dome->SetWorldScale3D(FVector(6000.f)); // 3 km: nearer than sun and moon, beyond the land in sight
	Dome->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Dome->SetCastShadow(false);
	Dome->bVisibleInRayTracing = false;
	Dome->bAffectDistanceFieldLighting = false;
	Dome->SetVisibility(false);

	Lens = CreateDefaultSubobject<UPostProcessComponent>(TEXT("Lens"));
	Lens->SetupAttachment(RootComponent);
	Lens->bUnbound = true;
	Lens->Priority = 12.f;
}

void ASapienImmersion::BeginPlay()
{
	Super::BeginPlay();
	auto Make = [this](const TCHAR* Name, UMaterialInterface* Material)
	{
		UProceduralMeshComponent* Mesh = NewObject<UProceduralMeshComponent>(this, Name);
		Mesh->SetupAttachment(RootComponent);
		Mesh->SetUsingAbsoluteLocation(true);
		Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Mesh->SetCastShadow(false);
		Mesh->bVisibleInRayTracing = false; // rebuilt often: acceleration structures for them would only burn memory
		Mesh->SetMaterial(0, Material);
		Mesh->RegisterComponent();
		return Mesh;
	};
	if (DomeMaterial)
	{
		DomeMID = UMaterialInstanceDynamic::Create(DomeMaterial, this);
		Dome->SetMaterial(0, DomeMID);
	}
	if (SplashMaterial) SplashMID = UMaterialInstanceDynamic::Create(SplashMaterial, this);
	if (LensMaterial) LensMID = UMaterialInstanceDynamic::Create(LensMaterial, this);
	Soft = Make(TEXT("SoftBits"), SoftMaterial);
	Glow = Make(TEXT("GlowBits"), GlowMaterial);
	Bolt = Make(TEXT("Bolt"), GlowMaterial);
	Splash = Make(TEXT("Splashes"), SplashMID);
	Splash->SetVisibility(false);

	Birds = Make(TEXT("Birds"), SoftMaterial);
	for (int32 i = 0; i < 6; ++i)
	{
		UPointLightComponent* Light = NewObject<UPointLightComponent>(this);
		Light->SetupAttachment(RootComponent);
		Light->SetUsingAbsoluteLocation(true);
		Light->SetIntensityUnits(ELightUnits::Candelas);
		Light->SetAttenuationRadius(260.f);
		Light->SetLightColor(FLinearColor(1.f, 0.78f, 0.22f));
		Light->SetCastShadows(false);
		Light->RegisterComponent();
		Light->SetVisibility(false);
		FlyLights.Add(Light);
	}
	Tracks.SetNumZeroed(TrackPx * TrackPx * 4);
	TrackTexture = UTexture2D::CreateTransient(TrackPx, TrackPx, PF_B8G8R8A8);
	TrackTexture->SRGB = false;
	TrackTexture->AddressX = TA_Clamp;
	TrackTexture->AddressY = TA_Clamp;
	TrackTexture->UpdateResource();
	bTracksDirty = true;

	if (GEngine && GEngine->GameViewport)
	{
		SAssignNew(Caption, SSapienCaption);
		Caption->SetVisibility(EVisibility::HitTestInvisible);
		Caption->Player = GetWorld()->GetFirstPlayerController();
		GEngine->GameViewport->AddViewportWidgetContent(Caption.ToSharedRef(), 40);
	}
}

void ASapienImmersion::EndPlay(const EEndPlayReason::Type Reason)
{
	if (Caption && GEngine && GEngine->GameViewport) GEngine->GameViewport->RemoveViewportWidgetContent(Caption.ToSharedRef());
	Caption.Reset();
	Super::EndPlay(Reason);
}

void ASapienImmersion::Say(const TCHAR* Text)
{
	if (!Caption) return;
	Caption->Show(Text);
	CaptionLeft = 7.f;
}

/** The land tells what is coming; no meters or countdowns. */
void ASapienImmersion::Announce(const FSapienClock& Clock)
{
	const ESapienSeason Season = Clock.GetSeason();
	if (!bFirstTick && Season != LastSeason)
	{
		static const TCHAR* Lines[] = {
			TEXT("*Spring.* The ice loosens and the rivers run high."),
			TEXT("*Summer.* The days grow long and the ground hardens."),
			TEXT("*Autumn.* The leaves turn. Lay in food while you can."),
			TEXT("*Winter.* The cold has come. Stay near fire.") };
		Say(Lines[static_cast<int32>(Season)]);
	}
	LastSeason = Season;
	if (Clock.Omen != LastOmen && Clock.Omen != ESapienEvent::None)
	{
		switch (Clock.Omen)
		{
		case ESapienEvent::Earthquake:      Say(TEXT("The birds have gone *quiet*. The animals are restless.")); break;
		case ESapienEvent::VolcanoEruption: Say(TEXT("A smell of *sulphur* drifts from the mountain.")); break;
		case ESapienEvent::Flood:           Say(TEXT("Heavy cloud over the hills. The *water* is turning brown.")); break;
		case ESapienEvent::Drought:         Say(TEXT("No rain for too long. The streams are *shrinking*.")); break;
		case ESapienEvent::Sandstorm:       Say(TEXT("A brown *wall* stands on the horizon. Find shelter.")); break;
		case ESapienEvent::Snowstorm:       Say(TEXT("The wind bites and the sky turns white. Find *shelter*.")); break;
		default:                            Say(TEXT("The light is *changing*.")); break;
		}
	}
	LastOmen = Clock.Omen;
	if (Clock.CurrentEvent != LastEvent && !bFirstTick)
	{
		if (Clock.CurrentEvent == ESapienEvent::Earthquake) Say(TEXT("The ground *moves*! Get clear of the rocks."));
		else if (Clock.CurrentEvent == ESapienEvent::VolcanoEruption) Say(TEXT("The mountain *breaks open*."));
		else if (Clock.CurrentEvent == ESapienEvent::Flood) Say(TEXT("The river is *rising*. Make for high ground."));
		else if (Clock.CurrentEvent == ESapienEvent::None) Say(TEXT("It has *passed*."));
	}
	LastEvent = Clock.CurrentEvent;
}

/** A jagged forked channel from the cloud base to the ground, a few hundred metres off. */
void ASapienImmersion::Strike(const FVector& Eye, ASapienBiomeWorld& Land)
{
	const float Angle = FMath::FRandRange(0.f, 2.f * PI);
	float Far = 40000.f;
	if (TActorIterator<ASapienWeatherFX> It{ GetWorld() }) Far = It->GetFlashDistance();
	FVector Foot = Eye + FVector(FMath::Cos(Angle), FMath::Sin(Angle), 0.f) * Far;
	Foot.Z = FMath::Max(0.f, Land.GetTerrainHeightAt(Foot.X, Foot.Y));
	const FVector Top = Foot + FVector(FMath::FRandRange(-8000.f, 8000.f), FMath::FRandRange(-8000.f, 8000.f), 45000.f);
	BoltDir = (FMath::Lerp(Foot, Top, 0.7f) - Eye).GetSafeNormal();
	FQuads Q;
	auto Path = [&](const FVector& From, const FVector& To, int32 Steps, float Width, bool bFork, auto& Self) -> void
	{
		FVector Last = From;
		for (int32 i = 1; i <= Steps; ++i)
		{
			FVector Next = FMath::Lerp(From, To, static_cast<float>(i) / Steps);
			if (i < Steps) Next += FVector(FMath::FRandRange(-1.f, 1.f), FMath::FRandRange(-1.f, 1.f), FMath::FRandRange(-0.4f, 0.4f)) * 1600.f;
			const FVector Side = ((Next - Last) ^ (Last - Eye)).GetSafeNormal() * Width;
			const int32 First = Q.UV0.Num();
			Q.Add(Last - Side, Last + Side, Next + Side, Next - Side, FVector2D(3.f, 0.f), FLinearColor(9.f, 11.f, 18.f, 1.f));
			for (int32 k = 0; k < 4; ++k) Q.UV0[First + k].Y = 0.5f; // the glow falls off across the channel only
			if (bFork && i % 4 == 0 && i < Steps)
			{
				Self(Next, Next + FVector(FMath::FRandRange(-9000.f, 9000.f), FMath::FRandRange(-9000.f, 9000.f), -FMath::FRandRange(5000.f, 12000.f)), 6, Width * 0.45f, false, Self);
			}
			Last = Next;
		}
	};
	Path(Top, Foot, 18, Far * 0.0035f, true, Path);
	Q.Commit(Bolt);
}

/** Ring quads on the ground round the player, fixed to world cells so they never swim with the camera. */
void ASapienImmersion::MakeSplashes(const FVector& Eye, ASapienBiomeWorld& Land)
{
	constexpr float Cell = 120.f;
	const FIntPoint At(FMath::FloorToInt(Eye.X / 400.f), FMath::FloorToInt(Eye.Y / 400.f));
	if (At == SplashCell) return;
	SplashCell = At;
	FQuads Q;
	const int32 Cx = FMath::FloorToInt(Eye.X / Cell), Cy = FMath::FloorToInt(Eye.Y / Cell);
	for (int32 j = Cy - 12; j <= Cy + 12; ++j)
	{
		for (int32 i = Cx - 12; i <= Cx + 12; ++i)
		{
			FRandomStream Rng(i * 73856093 ^ j * 19349663);
			for (int32 k = 0; k < 3; ++k)
			{
				const float X = (i + Rng.FRand()) * Cell, Y = (j + Rng.FRand()) * Cell;
				const float Z = Land.GetTerrainHeightAt(X, Y) + 1.5f;
				const float S = Rng.FRandRange(4.f, 9.f);
				auto Corner = [&](float Dx, float Dy) { return FVector(X + Dx, Y + Dy, Land.GetTerrainHeightAt(X + Dx, Y + Dy) + 1.5f); };
				Q.Add(Corner(-S, -S), Corner(S, -S), Corner(S, S), Corner(-S, S), FVector2D(Rng.FRand(), Rng.FRand()), FLinearColor::White);
			}
		}
	}
	Q.Commit(Splash);
}

void ASapienImmersion::Emit(float DeltaSeconds, const FSapienClock& Clock, ASapienBiomeWorld& Land, const FVector& Eye, const FRotator& Look)
{
	const ESapienSeason Season = Clock.GetSeason();
	const SapienTerrain::Climate C = SapienTerrain::ClimateAt(Eye.X * 0.01f, Eye.Y * 0.01f);
	const bool bCalm = Clock.CurrentEvent == ESapienEvent::None && Clock.Weather != EWeatherType::Rain && Clock.Weather != EWeatherType::Snow;

	// breath shows when the air is cold
	const bool bCold = Season == ESapienSeason::Winter || Clock.Weather == EWeatherType::Snow || Clock.CurrentEvent == ESapienEvent::Snowstorm
		|| C.Snow > 0.5f || Eye.Z > 4000.f || (Season == ESapienSeason::Autumn && !Clock.IsDay());
	if (bCold && (BreathIn -= DeltaSeconds) <= 0.f)
	{
		BreathIn = FMath::FRandRange(2.8f, 3.8f);
		const FVector Fwd = Look.Vector();
		for (int32 i = 0; i < 9; ++i)
		{
			FBit B;
			B.P = Eye + Fwd * (32.f + i) + FVector(0, 0, -11.f);
			B.V = Fwd * FMath::FRandRange(18.f, 55.f) + FMath::VRand() * 7.f + FVector(0, 0, 7.f);
			B.Color = FLinearColor(0.75f, 0.8f, 0.86f, 0.16f);
			B.Life = FMath::FRandRange(1.1f, 1.8f);
			B.Size = 3.f; B.Grow = 9.f; B.Seed = FMath::FRand();
			Bits.Add(B);
		}
	}

	if ((DriftIn -= DeltaSeconds) > 0.f || Bits.Num() > 700) return;
	DriftIn = 0.1f;
	auto Around = [&](float Near, float Far)
	{
		const FVector2D R = FVector2D(FMath::VRand()).GetSafeNormal() * FMath::FRandRange(Near, Far);
		const FVector P = Eye + FVector(R.X, R.Y, 0.f);
		return FVector(P.X, P.Y, Land.GetTerrainHeightAt(P.X, P.Y));
	};
	const float Trees = SapienTerrain::Get().Inner.At(
		FMath::Clamp(FMath::RoundToInt((Eye.X * 0.01f - SapienTerrain::X0) / SapienTerrain::Step), 0, SapienTerrain::NX - 1),
		FMath::Clamp(FMath::RoundToInt((Eye.Y * 0.01f - SapienTerrain::Y0) / SapienTerrain::Step), 0, SapienTerrain::NY - 1)).Forest;
	const float Windy = Clock.Weather == EWeatherType::Rain || Clock.Weather == EWeatherType::Cloudy ? 2.5f : 1.f;

	if (Season == ESapienSeason::Autumn && C.Desert < 0.5f)
	{
		// leaves come down from the crowns and lie where they land
		static const FLinearColor Hues[] = { { 0.42f, 0.14f, 0.012f }, { 0.50f, 0.27f, 0.02f }, { 0.25f, 0.045f, 0.008f }, { 0.20f, 0.10f, 0.025f } };
		for (int32 i = 0, N = 1 + FMath::RoundToInt(3.f * Trees); i < N; ++i)
		{
			FBit B;
			B.P = Around(100.f, 1600.f) + FVector(0, 0, FMath::FRandRange(250.f, 700.f));
			B.V = FVector(45.f * Windy, 20.f * Windy, -FMath::FRandRange(55.f, 90.f));
			B.Color = Hues[FMath::RandHelper(4)]; B.Color.A = 1.f;
			B.Life = 22.f; B.Size = FMath::FRandRange(3.5f, 6.f); B.Flutter = 75.f; B.Seed = FMath::FRand();
			B.Shape = EShape::Leaf; B.bLands = true;
			Bits.Add(B);
		}
	}
	if (Season == ESapienSeason::Spring && bCalm && Clock.IsDay() && C.Desert < 0.5f && C.Snow < 0.3f)
	{
		FBit B;
		B.P = Around(100.f, 1400.f) + FVector(0, 0, FMath::FRandRange(80.f, 450.f));
		B.V = FVector(30.f, 14.f, -18.f);
		B.Color = FLinearColor(0.85f, 0.72f, 0.70f, 0.9f);
		B.Life = 12.f; B.Size = 1.6f; B.Flutter = 40.f; B.Seed = FMath::FRand(); B.Shape = EShape::Petal; B.bLands = true;
		Bits.Add(B);
	}
	const bool bDusk = Clock.GetGameHour() > 18.2 || Clock.GetGameHour() < 4.5;
	if ((Season == ESapienSeason::Summer || (Season == ESapienSeason::Spring && Trees > 0.35f)) && bCalm && bDusk && C.Desert < 0.4f && C.Snow < 0.2f && FMath::FRand() < 0.35f + 0.5f * Trees)
	{
		FBit B;
		B.P = Around(300.f, 1800.f) + FVector(0, 0, FMath::FRandRange(30.f, 180.f));
		B.V = FVector(FMath::VRand()) * 18.f;
		B.Color = FLinearColor(3.0f, 4.2f, 0.5f, 1.f);
		B.Life = FMath::FRandRange(3.f, 7.f); B.Size = 3.f; B.Flutter = 30.f; B.Seed = FMath::FRand(); B.Shape = EShape::Glow;
		Bits.Add(B);
	}
	// disasters that raise the dust, and storms that tear litter off the ground
	const bool bQuake = Clock.CurrentEvent == ESapienEvent::Earthquake;
	const bool bGale = Clock.CurrentEvent == ESapienEvent::Sandstorm || (Clock.CurrentEvent == ESapienEvent::Drought && FMath::FRand() < 0.08f);
	if ((bQuake || bGale) && C.Snow < 0.5f)
	{
		for (int32 i = 0; i < (bQuake ? 3 : 2); ++i)
		{
			FBit B;
			B.P = Around(200.f, 2000.f) + FVector(0, 0, 10.f);
			B.V = bQuake ? FVector(0, 0, FMath::FRandRange(20.f, 90.f)) : FVector(FMath::FRandRange(400.f, 800.f), 200.f, 30.f);
			B.Color = FLinearColor(0.20f, 0.13f, 0.075f, 0.45f);
			B.Life = FMath::FRandRange(1.8f, 3.5f); B.Size = 25.f; B.Grow = 60.f; B.Seed = FMath::FRand();
			Bits.Add(B);
		}
	}
}

void ASapienImmersion::DrawBits(float DeltaSeconds, ASapienBiomeWorld& Land, const FRotator& Look, float Light)
{
	const FRotationMatrix Cam(Look);
	const FVector Right = Cam.GetUnitAxis(EAxis::Y), Up = Cam.GetUnitAxis(EAxis::Z);
	const float Now = GetWorld()->GetTimeSeconds();
	FQuads Matte, Bright;
	for (int32 i = Bits.Num() - 1; i >= 0; --i)
	{
		FBit& B = Bits[i];
		if ((B.Age += DeltaSeconds) >= B.Life) { Bits.RemoveAtSwap(i); continue; }
		const float Phase = Now * 2.3f + B.Seed * 37.f;
		if (!B.bDown)
		{
			B.P += (B.V + FVector(FMath::Sin(Phase), FMath::Cos(Phase * 0.8f), 0.4f * FMath::Sin(Phase * 1.9f)) * B.Flutter) * DeltaSeconds;
			if (B.bLands)
			{
				const float Ground = Land.GetTerrainHeightAt(B.P.X, B.P.Y) + 2.f;
				if (B.P.Z <= Ground) { B.P.Z = Ground; B.bDown = true; }
			}
		}
		B.Size += B.Grow * DeltaSeconds;
		FLinearColor Color = B.Color;
		Color.A *= FMath::Min3(1.f, B.Age * 4.f, (B.Life - B.Age) * 1.5f);
		FVector R = Right * B.Size, U = Up * B.Size;
		if (B.Shape == EShape::Leaf || B.Shape == EShape::Petal)
		{
			// leaves tumble while they fall and lie flat once down
			const FQuat Turn = B.bDown ? FQuat(FVector::UpVector, B.Seed * 2.f * PI)
				: FQuat(FVector(FMath::Sin(B.Seed * 50.f), FMath::Cos(B.Seed * 91.f), 0.5f).GetSafeNormal(), Phase * 1.4f);
			R = Turn.RotateVector(FVector::ForwardVector) * B.Size;
			U = Turn.RotateVector(FVector::RightVector) * B.Size * 1.35f;
		}
		if (B.Shape != EShape::Glow) Color *= FLinearColor(Light, Light, Light, 1.f);
		else Color *= FMath::Max(0.f, FMath::Sin(Phase * 1.3f)); // fireflies blink
		(B.Shape == EShape::Glow ? Bright : Matte).Add(B.P - R - U, B.P + R - U, B.P + R + U, B.P - R + U,
			FVector2D(static_cast<float>(B.Shape), B.Seed), Color);
	}
	Matte.Commit(Soft);
	Bright.Commit(Glow);
}

/** Stones shaken loose fall from above, bounce, and lie on the ground until they settle into it. */
void ASapienImmersion::Quake(float DeltaSeconds, bool bShaking, ASapienBiomeWorld& Land, const FVector& Eye)
{
	if (bShaking && RockMesh && Rocks.Num() < 30 && (RockIn -= DeltaSeconds) <= 0.f)
	{
		RockIn = FMath::FRandRange(0.25f, 0.7f);
		int32 Index = RockParts.IndexOfByPredicate([](const UStaticMeshComponent* C) { return !C->IsVisible(); });
		if (Index == INDEX_NONE)
		{
			UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(this);
			Part->SetupAttachment(RootComponent);
			Part->SetUsingAbsoluteLocation(true);
			Part->SetUsingAbsoluteRotation(true);
			Part->SetStaticMesh(RockMesh);
			Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Part->RegisterComponent();
			Index = RockParts.Add(Part);
		}
		const float Size = FMath::FRandRange(18.f, 60.f); // cm across
		const float Scale = Size / FMath::Max(1.f, RockMesh->GetBounds().BoxExtent.GetMax() * 2.f);
		RockParts[Index]->SetWorldScale3D(FVector(Scale));
		RockParts[Index]->SetVisibility(true);
		// stones only come off something: a steep face, or rock overhead
		FRock R{ Index };
		bool bSource = false;
		for (int32 Try = 0; Try < 24 && !bSource; ++Try)
		{
			const FVector2D Off = FVector2D(FMath::VRand()).GetSafeNormal() * FMath::FRandRange(150.f, 3000.f);
			const float X = Eye.X + Off.X, Y = Eye.Y + Off.Y;
			const float Z = Land.GetTerrainHeightAt(X, Y);
			const FVector2D Grad((Land.GetTerrainHeightAt(X + 100.f, Y) - Land.GetTerrainHeightAt(X - 100.f, Y)) / 200.f,
				(Land.GetTerrainHeightAt(X, Y + 100.f) - Land.GetTerrainHeightAt(X, Y - 100.f)) / 200.f);
			if (Grad.Size() > 0.9f) // steeper than about 42 degrees
			{
				const FVector2D Down = -Grad.GetSafeNormal();
				R.P = FVector(X, Y, Z + 40.f);
				R.V = FVector(Down.X * 180.f, Down.Y * 180.f, 30.f);
				bSource = true;
			}
			else
			{
				FHitResult Hit;
				const FVector From(X, Y, FMath::Max(Z + 150.f, Eye.Z));
				if (GetWorld()->LineTraceSingleByObjectType(Hit, From, From + FVector(0, 0, 1500.f), FCollisionObjectQueryParams(ECC_WorldStatic)))
				{
					const FString On = GetNameSafe(Hit.GetComponent());
					if (On.StartsWith(TEXT("Outcrop")) || On.StartsWith(TEXT("Talus")) || On.Contains(TEXT("Cave")))
					{
						R.P = Hit.ImpactPoint - FVector(0, 0, 45.f);
						R.V = FVector(FMath::FRandRange(-40.f, 40.f), FMath::FRandRange(-40.f, 40.f), 0.f);
						bSource = true;
					}
				}
			}
		}
		if (!bSource) { RockParts[Index]->SetVisibility(false); }
		R.R = FRotator(FMath::FRandRange(0.f, 360.f), FMath::FRandRange(0.f, 360.f), 0.f);
		R.Spin = FRotator(FMath::FRandRange(-220.f, 220.f), FMath::FRandRange(-220.f, 220.f), 0.f);
		R.Half = RockMesh->GetBounds().BoxExtent.Z * Scale * 0.8f;
		if (bSource) Rocks.Add(R);
	}
	ASapienCharacter* Player = Cast<ASapienCharacter>(GetWorld()->GetFirstPlayerController()->GetPawn());
	for (int32 i = Rocks.Num() - 1; i >= 0; --i)
	{
		FRock& R = Rocks[i];
		UStaticMeshComponent* Part = RockParts[R.Index];
		const float Ground = Land.GetTerrainHeightAt(R.P.X, R.P.Y);
		if (R.Rest <= 0.f)
		{
			R.V.Z -= 980.f * DeltaSeconds;
			R.P += R.V * DeltaSeconds;
			R.R += R.Spin * DeltaSeconds;
			if (!R.bHit && Player && !Player->IsFlyModeEnabled() && FVector::Dist(R.P, Player->GetActorLocation() + FVector(0, 0, 50)) < 55.f)
			{
				R.bHit = true;
				Player->HealthBar = FMath::Max(1.f, Player->HealthBar - 8.f);
			}
			if (R.P.Z - R.Half <= Ground)
			{
				R.P.Z = Ground + R.Half;
				const FVector2D Grad((Land.GetTerrainHeightAt(R.P.X + 50.f, R.P.Y) - Land.GetTerrainHeightAt(R.P.X - 50.f, R.P.Y)) / 100.f,
					(Land.GetTerrainHeightAt(R.P.X, R.P.Y + 50.f) - Land.GetTerrainHeightAt(R.P.X, R.P.Y - 50.f)) / 100.f);
				if (Grad.Size() > 0.55f) // too steep to stop on: skip and tumble on downhill
				{
					const FVector2D Down = -Grad.GetSafeNormal();
					R.V = FVector(Down.X * 320.f, Down.Y * 320.f, FMath::Min(220.f, -R.V.Z * 0.22f + 90.f));
				}
				else if (R.V.Z < -350.f) { R.V = FVector(R.V.X * 0.5f, R.V.Y * 0.5f, -R.V.Z * 0.22f); R.Spin *= 0.4f; }
				else R.Rest = 0.001f;
				for (int32 k = 0; k < 5; ++k)
				{
					FBit B;
					B.P = R.P - FVector(0, 0, R.Half); B.V = FVector(FMath::VRand().GetSafeNormal2D()) * 70.f + FVector(0, 0, 35.f);
					B.Color = FLinearColor(0.20f, 0.14f, 0.09f, 0.5f); B.Life = 1.6f; B.Size = 12.f; B.Grow = 45.f; B.Seed = FMath::FRand();
					Bits.Add(B);
				}
			}
		}
		else if ((R.Rest += DeltaSeconds) > 40.f)
		{
			R.P.Z = Ground + R.Half - (R.Rest - 40.f) * 8.f; // sinks into the soil
			if (R.Rest > 40.f + R.Half / 4.f) { Part->SetVisibility(false); Rocks.RemoveAt(i); continue; }
		}
		Part->SetWorldLocationAndRotation(R.P, R.R);
	}
}

/** Keeps the footprint window centred on the player, carrying the old prints across. */
void ASapienImmersion::Recentre(const FVector& Eye)
{
	const FVector2D Centre = TrackOrigin + FVector2D(TrackCm * 0.5f);
	if (!bFirstTick && FVector2D::Distance(Centre, FVector2D(Eye)) < 1200.f) return;
	const float Texel = TrackCm / TrackPx;
	TrackOrigin = FVector2D(FMath::GridSnap(Eye.X - TrackCm * 0.5f, Texel), FMath::GridSnap(Eye.Y - TrackCm * 0.5f, Texel));
	Redraw();
}

void ASapienImmersion::Redraw()
{
	FMemory::Memzero(Tracks.GetData(), Tracks.Num());
	for (const FPrint& Print : Prints) Press(Print);
	bTracksDirty = true;
}

void ASapienImmersion::Stamp(const FVector& At, float Yaw, float PrintLen, float Width, EPrint Shape)
{
	if (Prints.Num() >= 4000) Prints.RemoveAt(0, 400);
	Prints.Add({ FVector2D(At), Yaw, PrintLen, Width, 1.f, Shape });
	Press(Prints.Last());
	bTracksDirty = true;
}

/** One print. In its own frame u runs forward and v sideways, both -1 to 1. */
void ASapienImmersion::Press(const FPrint& Print)
{
	const float Texel = TrackCm / TrackPx;
	const FVector2D Mid = (Print.P - TrackOrigin) / Texel;
	const float Hl = FMath::Max(Print.Len * 0.5f / Texel, 1.2f), Hw = FMath::Max(Print.Width * 0.5f / Texel, 1.2f);
	const float Cs = FMath::Cos(FMath::DegreesToRadians(Print.Yaw)), Sn = FMath::Sin(FMath::DegreesToRadians(Print.Yaw));
	const int32 R = FMath::CeilToInt(FMath::Max(Hl, Hw)) + 1;
	if (Mid.X < -R || Mid.Y < -R || Mid.X > TrackPx + R || Mid.Y > TrackPx + R) return;
	auto Blob = [](float U, float V, float Cu, float Cv, float Ru, float Rv)
	{
		return FMath::Clamp((1.25f - FMath::Sqrt(FMath::Square((U - Cu) / Ru) + FMath::Square((V - Cv) / Rv))) * 2.f, 0.f, 1.f);
	};
	for (int32 y = FMath::FloorToInt(Mid.Y) - R; y <= FMath::FloorToInt(Mid.Y) + R; ++y)
	{
		for (int32 x = FMath::FloorToInt(Mid.X) - R; x <= FMath::FloorToInt(Mid.X) + R; ++x)
		{
			if (x < 0 || y < 0 || x >= TrackPx || y >= TrackPx) continue;
			const float Px = x + 0.5f - Mid.X, Py = y + 0.5f - Mid.Y;
			const float U = (Px * Cs + Py * Sn) / Hl, V = (-Px * Sn + Py * Cs) / Hw;
			float D = 0.f;
			switch (Print.Shape)
			{
			case EPrint::Human:
			case EPrint::Round: D = Blob(U, V, 0.f, 0.f, 1.f, 1.f); break;
			case EPrint::Hoof: // two cloven halves
				D = FMath::Max(Blob(U, V, 0.f, -0.45f, 0.95f, 0.38f), Blob(U, V, 0.f, 0.45f, 0.95f, 0.38f)); break;
			case EPrint::Paw:
			case EPrint::Claw: // heel pad and four toes, claw points ahead of them
				D = Blob(U, V, -0.4f, 0.f, 0.45f, 0.6f);
				for (int32 t = 0; t < 4; ++t)
				{
					const float Tv = -0.66f + 0.44f * t, Tu = (t == 0 || t == 3) ? 0.2f : 0.45f;
					D = FMath::Max(D, Blob(U, V, Tu, Tv, 0.22f, 0.2f));
					if (Print.Shape == EPrint::Claw) D = FMath::Max(D, Blob(U, V, Tu + 0.42f, Tv, 0.14f, 0.09f));
				}
				break;
			case EPrint::Bird: // three toes forward, one back
				D = FMath::Max(Blob(U, V, 0.4f, 0.f, 0.6f, 0.13f), Blob(U, V, -0.45f, 0.f, 0.35f, 0.12f));
				D = FMath::Max(D, Blob(U, V - 0.75f * U, 0.3f, 0.f, 0.55f, 0.16f));
				D = FMath::Max(D, Blob(U, V + 0.75f * U, 0.3f, 0.f, 0.55f, 0.16f));
				break;
			}
			const uint8 Value = static_cast<uint8>(255.f * D * Print.Strength);
			uint8* Pixel = &Tracks[(y * TrackPx + x) * 4];
			if (Value > Pixel[2]) Pixel[0] = Pixel[1] = Pixel[2] = Value;
		}
	}
}

void ASapienImmersion::Walk(float DeltaSeconds, float SnowNow, ASapienBiomeWorld& Land, ASapienCharacter* Player)
{
	float Wet = 0.f, SnowCover = 0.f, Rain = 0.f;
	if (TActorIterator<ASapienWeatherFX> It{ GetWorld() }) { Wet = It->GetWetness(); SnowCover = It->GetSnowCover(); Rain = It->GetRain(); }
	// only snow, mud and wet sand hold a print
	auto Soft_ = [&](const FVector& At)
	{
		namespace T = SapienTerrain;
		const int32 I = FMath::Clamp(FMath::RoundToInt((At.X * 0.01f - T::X0) / T::Step), 0, T::NX - 1);
		const int32 J = FMath::Clamp(FMath::RoundToInt((At.Y * 0.01f - T::Y0) / T::Step), 0, T::NY - 1);
		const T::Vertex& V = T::Get().Inner.At(I, J);
		if (V.Rock > 0.5f || V.Ice > 0.5f) return false;
		return V.Snow > 0.3f || SnowCover > 0.25f || V.Wet > 0.4f || Wet > 0.35f;
	};
	auto Step = [&](AActor* Who, float Stride, float Side, float PrintLen, float Width, EPrint Shape)
	{
		const FVector At = Who->GetActorLocation();
		TPair<FVector, bool>* Last = Walkers.Find(Who);
		if (!Last) { Walkers.Add(Who, { At, false }); return; }
		const FVector Move = At - Last->Key;
		if (Move.Size2D() < Stride) return;
		const float Yaw = Move.Rotation().Yaw;
		const FVector Foot = At + FRotator(0.f, Yaw, 0.f).RotateVector(FVector(0.f, Last->Value ? Side : -Side, 0.f));
		if (Move.Size2D() < Stride * 4.f && Soft_(Foot)) Stamp(Foot, Yaw, PrintLen, Width, Shape);
		*Last = { At, !Last->Value };
	};
	if (Player && !Player->IsFlyModeEnabled() && !Player->GetCharacterMovement()->IsFalling()) Step(Player, 68.f, 12.f, 29.f, 14.f, EPrint::Human);
	const FVector2D Centre = TrackOrigin + FVector2D(TrackCm * 0.5f);
	for (TActorIterator<ASapienEntityActor> It(GetWorld()); It; ++It)
	{
		const FVector At = It->GetActorLocation();
		if (!It->IsAlive() || FVector2D::DistSquared(FVector2D(At), Centre) > FMath::Square(3500.f)) continue;
		if (At.Z - Land.GetTerrainHeightAt(At.X, At.Y) > 60.f) continue; // on the wing
		using ET = ESapienEntityType;
		switch (It->GetType())
		{ //                        stride side length width
		case ET::Deer:          Step(*It, 55.f, 11.f, 12.f, 10.f, EPrint::Hoof); break;
		case ET::Ibex:          Step(*It, 48.f, 10.f, 11.f, 10.f, EPrint::Hoof); break;
		case ET::Boar:          Step(*It, 42.f, 12.f, 12.f, 11.f, EPrint::Hoof); break;
		case ET::Dog:           Step(*It, 45.f, 9.f, 11.f, 10.f, EPrint::Claw); break;
		case ET::Wolf:          Step(*It, 60.f, 11.f, 15.f, 13.f, EPrint::Claw); break;
		case ET::CaveHyena:     Step(*It, 58.f, 13.f, 15.f, 14.f, EPrint::Claw); break;
		case ET::CaveBear:      Step(*It, 75.f, 24.f, 34.f, 24.f, EPrint::Claw); break;
		case ET::CaveLion:
		case ET::SabertoothCat: Step(*It, 75.f, 16.f, 20.f, 20.f, EPrint::Paw); break;
		case ET::WoollyMammoth: Step(*It, 130.f, 48.f, 48.f, 46.f, EPrint::Round); break;
		case ET::Hare:          Step(*It, 40.f, 6.f, 12.f, 6.f, EPrint::Paw); break;
		case ET::Porcupine:     Step(*It, 25.f, 7.f, 9.f, 8.f, EPrint::Claw); break;
		case ET::Crocodile:     Step(*It, 45.f, 26.f, 20.f, 16.f, EPrint::Claw); break;
		case ET::Turtle:        Step(*It, 18.f, 14.f, 9.f, 9.f, EPrint::Round); break;
		case ET::Goose:         Step(*It, 26.f, 7.f, 11.f, 10.f, EPrint::Bird); break;
		case ET::Crow:          Step(*It, 18.f, 5.f, 9.f, 8.f, EPrint::Bird); break;
		default: break;
		}
	}
	// fresh snow fills the prints and rain washes them out
	const float Wash = (SnowNow > 0.1f ? 0.04f * SnowNow : 0.f) + (Rain > 0.1f ? 0.02f * Rain : 0.f);
	if ((TrackFade -= DeltaSeconds) <= 0.f)
	{
		TrackFade = 3.f;
		if (Wash > 0.f && !Prints.IsEmpty())
		{
			for (FPrint& Print : Prints) Print.Strength -= Wash;
			Prints.RemoveAll([](const FPrint& Print) { return Print.Strength <= 0.05f; });
			Redraw();
		}
	}
	if (bTracksDirty && TrackTexture && TrackTexture->GetResource())
	{
		bTracksDirty = false;
		uint8* Copy = static_cast<uint8*>(FMemory::Malloc(Tracks.Num()));
		FMemory::Memcpy(Copy, Tracks.GetData(), Tracks.Num());
		FUpdateTextureRegion2D* Region = new FUpdateTextureRegion2D(0, 0, 0, 0, TrackPx, TrackPx);
		TrackTexture->UpdateTextureRegions(0, 1, Region, TrackPx * 4, 4, Copy,
			[](uint8* Data, const FUpdateTextureRegion2D* R) { FMemory::Free(Data); delete R; });
	}
	if (UMaterialInstanceDynamic* M = Land.GetTerrainMID())
	{
		M->SetTextureParameterValue(TEXT("Tracks"), TrackTexture);
		M->SetVectorParameterValue(TEXT("TrackRect"), FLinearColor(TrackOrigin.X, TrackOrigin.Y, 1.f / TrackCm, 0.f));
	}
}

/** Small flocks wheeling high up, with a few broad-winged raptors riding the thermals. */
void ASapienImmersion::FlyBirds(float DeltaSeconds, const FSapienClock& Clock, const FVector& Eye, float Day)
{
	const bool bFair = Clock.CurrentEvent == ESapienEvent::None && Clock.Omen == ESapienEvent::None && Day > 0.35f
		&& Clock.Weather != EWeatherType::Rain && Clock.Weather != EWeatherType::Snow && Clock.Weather != EWeatherType::Foggy;
	Flock = bFirstTick ? (bFair ? 1.f : 0.f) : FMath::FInterpConstantTo(Flock, bFair ? 1.f : 0.f, DeltaSeconds, 0.2f);
	const float Now = GetWorld()->GetTimeSeconds();
	FQuads Q;
	for (int32 i = 0; Flock > 0.01f && i < 25; ++i)
	{
		const bool bRaptor = i >= 22;
		const int32 Group = bRaptor ? 2 + i - 22 : i / 11;
		const float Radius = 2600.f + 1300.f * Group;
		const float Turn = Now * (bRaptor ? 0.07f : 0.16f) * (Group % 2 ? 1.f : -1.f) + Group * 2.1f - (bRaptor ? 0.f : (i % 11) * 0.035f);
		// circles drift round a slowly moving point, so they are not tied to the camera
		const FVector Hub(FMath::GridSnap(Eye.X, 20000.f) + 2500.f * FMath::Sin(Group * 4.f), FMath::GridSnap(Eye.Y, 20000.f) + 2500.f * FMath::Cos(Group * 3.f), Eye.Z + 2200.f + 500.f * Group);
		const float Jitter = bRaptor ? 0.f : 1.f;
		const FVector P = Hub + FVector(FMath::Cos(Turn) * (Radius + Jitter * 190.f * FMath::Sin(i * 7.f)), FMath::Sin(Turn) * (Radius + Jitter * 190.f * FMath::Cos(i * 5.f)), Jitter * 120.f * FMath::Sin(Now * 0.8f + i));
		const float Size = bRaptor ? 95.f : 34.f;
		const FVector Fwd = FVector(-FMath::Sin(Turn), FMath::Cos(Turn), 0.f) * (Group % 2 ? 1.f : -1.f);
		const FVector Right = FVector::CrossProduct(FVector::UpVector, Fwd) * Size;
		const float Beat = bRaptor ? 0.12f * FMath::Sin(Now * 0.9f + i) : 0.5f * FMath::Sin(Now * 11.f + i * 1.7f);
		const FVector Tip(0.f, 0.f, Beat * Size);
		Q.Add(P - Fwd * Size * 0.5f - Right + Tip, P - Fwd * Size * 0.5f + Right + Tip, P + Fwd * Size * 0.5f + Right + Tip, P + Fwd * Size * 0.5f - Right + Tip,
			FVector2D(4.f, bRaptor ? 1.f : 0.f), FLinearColor(0.012f, 0.010f, 0.009f, 0.95f * Flock));
	}
	Q.Commit(Birds);
}

/** The six nearest fireflies also light the leaves round them. */
void ASapienImmersion::LightFireflies(const FVector& Eye)
{
	TArray<const FBit*> Flies;
	for (const FBit& B : Bits) if (B.Shape == EShape::Glow) Flies.Add(&B);
	Flies.Sort([&Eye](const FBit& A, const FBit& B) { return FVector::DistSquared(A.P, Eye) < FVector::DistSquared(B.P, Eye); });
	const float Now = GetWorld()->GetTimeSeconds();
	for (int32 i = 0; i < FlyLights.Num(); ++i)
	{
		const bool bLit = Flies.IsValidIndex(i);
		FlyLights[i]->SetVisibility(bLit);
		if (!bLit) continue;
		const FBit& B = *Flies[i];
		FlyLights[i]->SetWorldLocation(B.P);
		FlyLights[i]->SetIntensity(0.35f * FMath::Max(0.f, FMath::Sin((Now * 2.3f + B.Seed * 37.f) * 1.3f)) * FMath::Min3(1.f, B.Age, B.Life - B.Age));
	}
}

/** Drowned timber riding the flood water. */
void ASapienImmersion::Float(const FSapienClock& Clock, ASapienBiomeWorld& Land, const FVector& Eye)
{
	namespace T = SapienTerrain;
	const bool bFlood = Clock.CurrentEvent == ESapienEvent::Flood && LogMesh;
	while (bFlood && Debris.Num() < 28)
	{
		UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(this);
		Part->SetupAttachment(RootComponent);
		Part->SetUsingAbsoluteLocation(true);
		Part->SetUsingAbsoluteRotation(true);
		Part->SetStaticMesh(LogMesh);
		Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Part->RegisterComponent();
		Part->SetWorldScale3D(FVector(FMath::FRandRange(0.35f, 1.f)));
		Debris.Add(Part);
	}
	const float Now = GetWorld()->GetTimeSeconds();
	for (int32 i = 0; i < Debris.Num(); ++i)
	{
		FRandomStream Rng(i * 977 + 13);
		// fixed lanes in a 60 m tile that wraps round the player, drifting with the current
		const float Span = 6000.f;
		float X = Rng.FRand() * Span + Now * 90.f, Y = Rng.FRand() * Span + Now * 35.f;
		X = Eye.X + FMath::Fmod(FMath::Fmod(X - Eye.X, Span) + Span, Span) - Span * 0.5f;
		Y = Eye.Y + FMath::Fmod(FMath::Fmod(Y - Eye.Y, Span) + Span, Span) - Span * 0.5f;
		const int32 I = FMath::Clamp(FMath::RoundToInt((X * 0.01f - T::X0) / T::Step), 0, T::NX - 1);
		const int32 J = FMath::Clamp(FMath::RoundToInt((Y * 0.01f - T::Y0) / T::Step), 0, T::NY - 1);
		const float Water = T::Get().Inner.At(I, J).Water;
		const float Surface = Water * 100.f + 130.f;
		const bool bAfloat = bFlood && Water > T::NoWater + 1.f && Land.GetTerrainHeightAt(X, Y) < Surface - 25.f;
		Debris[i]->SetVisibility(bAfloat);
		if (bAfloat) Debris[i]->SetWorldLocationAndRotation(FVector(X, Y, Surface - 8.f + 5.f * FMath::Sin(Now * 1.6f + i)),
			FRotator(4.f * FMath::Sin(Now + i), Rng.FRand() * 360.f + Now * 3.f, 5.f * FMath::Sin(Now * 1.3f + i)));
	}
}

void ASapienImmersion::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	UWorld* World = GetWorld();
	USapienClockSubsystem* Sub = World->GetSubsystem<USapienClockSubsystem>();
	APlayerController* PC = World->GetFirstPlayerController();
	if (!Sub || !PC || !PC->PlayerCameraManager) return;
	ASapienBiomeWorld* Land = nullptr;
	if (TActorIterator<ASapienBiomeWorld> It{ World }) Land = *It;
	ASapienWeatherFX* Weather = nullptr;
	if (TActorIterator<ASapienWeatherFX> It{ World }) Weather = *It;
	const ASapienCelestialSky* Sky = nullptr;
	if (TActorIterator<ASapienCelestialSky> It{ World }) Sky = *It;
	if (!Land || !Weather || !Sky) return;

	const FSapienClock& Clock = Sub->Clock;
	const FVector Eye = PC->PlayerCameraManager->GetCameraLocation();
	const FRotator Look = PC->PlayerCameraManager->GetCameraRotation();
	ASapienCharacter* Player = Cast<ASapienCharacter>(PC->GetPawn());
	const FVector Sun = Sky->GetSunDirection();
	const float Day = FMath::SmoothStep(-0.08f, 0.2f, static_cast<float>(Sun.Z));
	const float Rain = Weather->GetRain(), Snow = Weather->GetSnow();

	Announce(Clock);
	if (CaptionLeft > 0.f && (CaptionLeft -= DeltaSeconds) <= 0.f && Caption) Caption->Show(FString());

	// ------------------------------------------------------------ sky: storm deck, lightning, rainbow
	const float Flash = Weather->GetFlash();
	if (Flash > 0.f && FlashWas <= 0.f && Bolt->GetNumSections() == 0) Strike(Eye, *Land);
	if (Flash <= 0.f && FlashWas > 0.f) Bolt->SetVisibility(false);
	else Bolt->SetVisibility(Flash > 0.f);
	static float Dark = 0.f;
	if ((Dark = Flash > 0.f ? 0.f : Dark + DeltaSeconds) > 1.f) Bolt->ClearAllMeshSections(); // the next flash draws a new channel
	FlashWas = Flash;

	// a rainbow stands opposite a low sun when rain has just passed
	const bool bBow = Weather->GetWetness() > 0.3f && Rain < 0.45f && Clock.Overcast < 0.75f && Sun.Z > 0.02f && Sun.Z < 0.65f;
	Rainbow = bFirstTick && FParse::Param(FCommandLine::Get(), TEXT("SapienRainbow")) ? 1.f
		: FParse::Param(FCommandLine::Get(), TEXT("SapienRainbow")) ? 1.f : FMath::FInterpConstantTo(Rainbow, bBow ? 1.f : 0.f, DeltaSeconds, 0.08f);
	Dome->SetVisibility(Clock.Overcast > 0.01f || Rainbow > 0.01f);
	Dome->SetWorldLocation(Eye);
	if (DomeMID)
	{
		FLinearColor Tint = FMath::Lerp(FLinearColor(0.004f, 0.006f, 0.011f), FLinearColor(0.20f, 0.22f, 0.26f), Day);
		Tint *= FMath::Lerp(1.f, 0.55f, Rain);
		if (Snow > 0.2f) Tint = FMath::Lerp(Tint, Tint * FLinearColor(1.6f, 1.65f, 1.7f), Snow);
		Tint = FMath::Lerp(Tint, FLinearColor(0.30f, 0.17f, 0.07f) * FMath::Max(Day, 0.04f), Weather->GetDust());
		Tint = FMath::Lerp(Tint, FLinearColor(0.035f, 0.028f, 0.026f) * FMath::Max(Day, 0.15f), Weather->GetAsh());
		DomeMID->SetVectorParameterValue(TEXT("Tint"), Tint);
		DomeMID->SetScalarParameterValue(TEXT("Cover"), Clock.Overcast);
		DomeMID->SetScalarParameterValue(TEXT("Wind"), Snow > 0.8f || Weather->GetDust() > 0.3f ? 6.f : 1.5f);
		DomeMID->SetScalarParameterValue(TEXT("Rainbow"), Rainbow * Day);
		DomeMID->SetVectorParameterValue(TEXT("SunDir"), FLinearColor(Sun.X, Sun.Y, Sun.Z));
		DomeMID->SetScalarParameterValue(TEXT("Flash"), Flash);
		DomeMID->SetVectorParameterValue(TEXT("FlashDir"), FLinearColor(BoltDir.X, BoltDir.Y, BoltDir.Z));
	}

	// ------------------------------------------------------------ splashes
	Splash->SetVisibility(Rain > 0.05f);
	if (Rain > 0.05f) MakeSplashes(Eye, *Land);
	if (SplashMID)
	{
		SplashMID->SetScalarParameterValue(TEXT("Amount"), Rain);
		SplashMID->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.55f, 0.62f, 0.72f) * FMath::Max(Day * 0.7f, 0.06f));
	}

	// ------------------------------------------------------------ on the eyes
	if (LensMID)
	{
		const float Up = FMath::Clamp(Look.Pitch / 45.f, 0.f, 1.f);
		const bool bStorm = Clock.CurrentEvent == ESapienEvent::Snowstorm;
		Frost = bFirstTick && bStorm ? 1.f : FMath::FInterpConstantTo(Frost, bStorm ? 1.f : Snow > 0.3f ? 0.25f : 0.f, DeltaSeconds, 0.07f);
		const float Drops = Rain * (0.25f + 0.75f * Up);
		const float Grit = FMath::Max(Weather->GetDust(), Weather->GetAsh() * 0.6f);
		LensMID->SetScalarParameterValue(TEXT("Drops"), Drops);
		Mist = bFirstTick ? Rain * 0.7f : FMath::FInterpConstantTo(Mist, Rain, DeltaSeconds, Rain > Mist ? 0.06f : 0.12f);
		LensMID->SetScalarParameterValue(TEXT("Mist"), Mist);
		LensMID->SetScalarParameterValue(TEXT("Frost"), Frost);
		LensMID->SetScalarParameterValue(TEXT("Grit"), Grit);
		LensMID->SetScalarParameterValue(TEXT("Lum"), FMath::Lerp(0.05f, 0.7f, Day));
		LensMID->SetVectorParameterValue(TEXT("GritColor"), Weather->GetAsh() > Weather->GetDust() ? FLinearColor(0.04f, 0.035f, 0.033f) : FLinearColor(0.34f, 0.19f, 0.08f));
		Lens->Settings.WeightedBlendables.Array.Reset();
		if (Drops + Frost + Grit + Mist > 0.02f) Lens->Settings.WeightedBlendables.Array.Add(FWeightedBlendable(1.f, LensMID));
	}

	// ------------------------------------------------------------ air, ground
	Emit(DeltaSeconds, Clock, *Land, Eye, Look);
	Quake(DeltaSeconds, Clock.CurrentEvent == ESapienEvent::Earthquake, *Land, Eye);
	DrawBits(DeltaSeconds, *Land, Look, FMath::Lerp(0.05f, 1.f, Day) * (1.f - 0.6f * Clock.Overcast));
	LightFireflies(Eye);
	FlyBirds(DeltaSeconds, Clock, Eye, Day);
	Float(Clock, *Land, Eye);

	Recentre(Eye);
	// visual checks: -SapienTracks lays a walked trail in front of the player
	if (FParse::Param(FCommandLine::Get(), TEXT("SapienTracks")) && GFrameCounter % 120 == 0 && Player)
	{
		const FRotator Ahead(0.f, Look.Yaw, 0.f);
		for (int32 i = 0; i < 24; ++i)
		{
			Stamp(Eye + Ahead.RotateVector(FVector(150.f + i * 45.f, (i % 2 ? 13.f : -13.f) + 60.f * FMath::Sin(i * 0.2f), 0.f)), Look.Yaw + 6.f, 29.f, 14.f);
			for (int32 k = 1; k < 5; ++k)
			{
				Stamp(Eye + Ahead.RotateVector(FVector(150.f + i * 45.f, k * 55.f - 30.f * (i % 2), 0.f)), Look.Yaw, k == 4 ? 34.f : 16.f, k == 4 ? 26.f : 14.f, static_cast<EPrint>(k));
			}
		}
	}
	Walk(DeltaSeconds, Snow, *Land, Player);
	bFirstTick = false;
}
