#include "Cinematics/SapienIntroCutscene.h"
#include "Animation/AnimSequence.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Audio/SapienAudioSubsystem.h"
#include "Camera/CameraComponent.h"
#include "Components/DecalComponent.h"
#include "Components/AudioComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Engine/GameViewportClient.h"
#include "Engine/SkeletalMesh.h"
#include "Entities/SapienEntityActor.h"
#include "Components/StaticMeshComponent.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Sound/SoundWave.h"
#include "Styling/CoreStyle.h"
#include "UnrealClient.h"
#include "Widgets/SLeafWidget.h"
#include "World/SapienBiomeWorld.h"
#include "World/SapienClockSubsystem.h"

extern ENGINE_API bool GAreScreenMessagesEnabled;

/** Eyelids, the red pulse of fear and the skip prompt. */
class SSapienIntroOverlay : public SLeafWidget
{
public:
	SLATE_BEGIN_ARGS(SSapienIntroOverlay) {}
	SLATE_END_ARGS()
	void Construct(const FArguments&) {}

	float Closed = 1.f, Red = 0.f, Skip = 0.f;
	FString Line, Card;
	float CardAlpha = 0.f, Fade = 1.f;

	virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(16.f, 16.f); }

	virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&, FSlateWindowElementList& Out,
		int32 Layer, const FWidgetStyle&, bool) const override
	{
		const FVector2f S(G.GetLocalSize());
		const FSlateBrush* White = FCoreStyle::Get().GetBrush("GenericWhiteBox");
		auto Box = [&](float X, float Y, float W, float H, const FLinearColor& C)
		{
			if (W > 0.f && H > 0.f && C.A > 0.f)
			{
				FSlateDrawElement::MakeBox(Out, Layer, G.ToPaintGeometry(FVector2f(W, H), FSlateLayoutTransform(FVector2f(X, Y))), White, ESlateDrawEffect::None, C);
			}
		};
		if (!Card.IsEmpty())
		{
			// The time skip: black, the words fading in and out.
			Box(0, 0, S.X, S.Y, FLinearColor(0, 0, 0, Fade));
			const float Width = Card.Len() * 34.f * 0.62f;
			FSlateDrawElement::MakeText(Out, Layer + 1, G.ToPaintGeometry(FVector2f(Width, 80.f), FSlateLayoutTransform(FVector2f((S.X - Width) * 0.5f, S.Y * 0.45f))),
				Card, FCoreStyle::GetDefaultFontStyle("Light", 34), ESlateDrawEffect::None, FLinearColor(0.9f, 0.86f, 0.8f, CardAlpha));
			return Layer + 1;
		}
		Box(0, 0, S.X, S.Y, FLinearColor(0.12f, 0.f, 0.f, Red));
		if (Closed >= 0.98f)
		{
			Box(0, 0, S.X, S.Y, FLinearColor::Black);
		}
		else if (Closed > 0.f)
		{
			// Soft-edged lids: thin bands fading towards the gap.
			const float Lid = Closed * S.Y * 0.5f, Soft = S.Y * 0.16f * FMath::Min(1.f, Closed * 4.f);
			Box(0, 0, S.X, Lid, FLinearColor::Black);
			Box(0, S.Y - Lid, S.X, Lid, FLinearColor::Black);
			for (int32 i = 0; i < 16; ++i)
			{
				const FLinearColor C(0, 0, 0, FMath::Square(1.f - (i + 0.5f) / 16.f));
				Box(0, Lid + i * Soft / 16.f, S.X, Soft / 16.f, C);
				Box(0, S.Y - Lid - (i + 1) * Soft / 16.f, S.X, Soft / 16.f, C);
			}
		}
		++Layer;
		auto Text = [&](const FString& T, int32 Size, float Y, const FLinearColor& C)
		{
			const FSlateFontInfo Font = FCoreStyle::GetDefaultFontStyle("Regular", Size);
			// Rough centring is enough for two short lines.
			const float Width = T.Len() * Size * 0.68f;
			FSlateDrawElement::MakeText(Out, Layer, G.ToPaintGeometry(FVector2f(Width, Size * 2.f), FSlateLayoutTransform(FVector2f((S.X - Width) * 0.5f, Y))), T, Font, ESlateDrawEffect::None, C);
		};
		if (!Line.IsEmpty()) Text(Line, 20, S.Y * 0.82f, FLinearColor(0.9f, 0.86f, 0.8f));
		Text(TEXT("Hold SPACE to skip"), 11, S.Y - 40.f, FLinearColor(1, 1, 1, 0.55f));
		Box(S.X * 0.5f - 80.f, S.Y - 16.f, 160.f * FMath::Min(Skip, 1.f), 3.f, FLinearColor(1, 1, 1, 0.8f));
		return Layer;
	}
};

namespace
{
	constexpr float SceneEnd = 27.f, CardEnd = 32.f, Length = 33.5f;

	/** Piecewise linear value over time: {time, value} pairs. */
	float Curve(float T, std::initializer_list<FVector2D> Keys)
	{
		FVector2D Last = *Keys.begin();
		for (const FVector2D& K : Keys)
		{
			if (T <= K.X) return K.X > Last.X ? FMath::Lerp(Last.Y, K.Y, FMath::SmoothStep(0.f, 1.f, float((T - Last.X) / (K.X - Last.X)))) : K.Y;
			Last = K;
		}
		return Last.Y;
	}

	float Noise(float T, float Seed) { return FMath::PerlinNoise1D(T + Seed * 17.31f); }
}

ASapienIntroCutscene::ASapienIntroCutscene()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Eyes"));
	Camera->SetupAttachment(RootComponent);
	Camera->bConstrainAspectRatio = false;

	FPostProcessSettings& P = Camera->PostProcessSettings;
#define SET(Name, Value) P.bOverride_##Name = true; P.Name = Value
	SET(FilmGrainIntensity, 0.55f);
	SET(SceneFringeIntensity, 0.0f);   // no chromatic aberration
	SET(VignetteIntensity, 0.65f);
		SET(MotionBlurMax, 8.f);
	SET(ColorSaturation, FVector4(0.9f, 0.9f, 0.9f, 1.f));
	SET(MotionBlurAmount, 0.45f);
	SET(AutoExposureBias, 0.1f);
	SET(ColorGainShadows, FVector4(0.82f, 0.95f, 1.3f, 1.f));
	SET(ColorGainMidtones, FVector4(0.93f, 0.98f, 1.1f, 1.f));
	SET(ColorContrast, FVector4(1.1f, 1.1f, 1.1f, 1.f));
#undef SET

	auto Body = [this](const TCHAR* Name)
	{
		USkeletalMeshComponent* C = CreateDefaultSubobject<USkeletalMeshComponent>(Name);
		C->SetupAttachment(RootComponent);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
		return C;
	};
	Mother = Body(TEXT("Mother"));
	Father = Body(TEXT("Father"));
	Mammoth = Body(TEXT("Mammoth"));
	Embers = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Embers"));
	Embers->SetupAttachment(RootComponent);
	Embers->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Embers->SetCastShadow(false);

	FireLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("FireLight"));
	FireLight->SetupAttachment(RootComponent);
	FireLight->SetIntensityUnits(ELightUnits::Candelas);
	FireLight->SetLightColor(FLinearColor(1.f, 0.42f, 0.1f));
	FireLight->SetAttenuationRadius(1600.f);
}

FVector ASapienIntroCutscene::At(float Forward, float Right, float Up) const
{
	FVector P = Origin + FRotator(0.f, Facing, 0.f).RotateVector(FVector(Forward, Right, 0.f));
	if (TActorIterator<ASapienBiomeWorld> Terrain{ GetWorld() })
	{
		P.Z = Terrain->GetTerrainHeightAt(P.X, P.Y);
	}
	P.Z += Up;
	return P;
}

UAudioComponent* ASapienIntroCutscene::Sound(const TCHAR* Path, float Volume, float Pitch)
{
	const FString Name = FPaths::GetCleanFilename(Path);
	USoundWave* Wave = LoadObject<USoundWave>(nullptr, *FString::Printf(TEXT("/Game/Audio/%s.%s"), Path, *Name));
	const float Gain = Volume * FSapienAudioSettings::Get().EffectsGain();
	if (!Wave || Gain <= 0.f) return nullptr;
	UAudioComponent* C = UGameplayStatics::SpawnSound2D(this, Wave, Gain, Pitch);
	if (C) Sounds.Add(C);
	return C;
}

void ASapienIntroCutscene::Start()
{
	bStarted = true;
	GAreScreenMessagesEnabled = false;
	bShots = FParse::Param(FCommandLine::Get(), TEXT("SapienIntroShots"));

	// Find a gentle, unobstructed lane near the camp: the child walks in along it and flees back out.
	FCollisionQueryParams Query;
	if (APawn* Pawn = UGameplayStatics::GetPlayerPawn(this, 0)) Query.AddIgnoredActor(Pawn);
	float Best = MAX_flt;
	FVector BestOrigin = FVector::ZeroVector;
	float BestFacing = 0.f;
	for (int32 i = 0; i < 64 && Best > 0.f; ++i)
	{
		const float Angle = i * 137.5f, Radius = 1800.f + i * 90.f;
		Origin = FRotator(0.f, Angle, 0.f).RotateVector(FVector(Radius, 0.f, 0.f));
		Facing = Angle;
		float Cost = 0.f, Last = At(-1700.f, 0.f).Z;
		for (float F = -1600.f; F <= 400.f; F += 200.f)
		{
			const FVector P = At(F, 0.f);
			Cost += FMath::Max(0.f, FMath::Abs(P.Z - Last) - 40.f);
			Last = P.Z;
		}
		FHitResult Hit;
		if (GetWorld()->SweepSingleByChannel(Hit, At(-1700.f, 0.f, 110.f), At(300.f, 0.f, 110.f), FQuat::Identity, ECC_Visibility, FCollisionShape::MakeSphere(80.f), Query))
		{
			Cost += 1000.f;
		}
		if (Cost < Best) { Best = Cost; BestOrigin = Origin; BestFacing = Facing; }
	}
	Origin = BestOrigin;
	Facing = BestFacing;

	if (USapienClockSubsystem* Clock = GetWorld()->GetSubsystem<USapienClockSubsystem>())
	{
		SavedElapsed = Clock->Clock.Elapsed;
		Clock->Clock.Elapsed = FSapienClock::DaySeconds * 0.49;   // blue dusk, the fire doing the lighting
		Clock->Clock.Weather = EWeatherType::Clear;
	}

	auto Load = [](const TCHAR* Path) { return LoadObject<USkeletalMesh>(nullptr, Path); };
	auto Actor = [&](USkeletalMeshComponent* C, const TCHAR* Name, bool bScrubbed)
	{
		C->SetSkeletalMesh(Load(*FString::Printf(TEXT("/Game/Cinematics/Intro/%s/SK_%s.SK_%s"), Name, Name, Name)));
		C->BoundsScale = 4.f;
		C->SetReceivesDecals(false);
		if (UAnimSequence* Anim = LoadObject<UAnimSequence>(nullptr, *FString::Printf(TEXT("/Game/Cinematics/Intro/%s/SK_%s_Anim.SK_%s_Anim"), Name, Name, Name)))
		{
			C->PlayAnimation(Anim, !bScrubbed);
			if (bScrubbed) C->Stop();   // posed from the cutscene clock each frame
		}
	};
	Actor(Mother, TEXT("Mother"), true);
	Actor(Mammoth, TEXT("Mammoth"), true);
	Actor(Father, TEXT("Father"), false);
	Father->SetWorldLocationAndRotation(At(-250.f, 190.f), FRotator(0.f, Facing + 20.f, 0.f));
	BuildSet();

	for (TActorIterator<ASapienEntityActor> It(GetWorld()); It; ++It)
	{
		if (FVector::Dist2D(It->GetActorLocation(), At(-700.f, 0.f)) < 3500.f)
		{
			It->SetActorHiddenInGame(true);
			It->SetActorTickEnabled(false);
			Cleared.Add(*It);
		}
	}

	Breath = Sound(TEXT("SFX/S_breath_tired_0"), 0.6f, 1.35f);   // pitched up: a child
	Heart = Sound(TEXT("SFX/S_heartbeat_0"), 0.15f);
	Sound(TEXT("SFX/S_fire_0"), 0.7f);
	Sound(TEXT("SFX/S_bed_wind_trees_0"), 0.45f);
}

void ASapienIntroCutscene::BuildSet()
{
	auto Mesh = [this](const FString& Path, const FVector& Location, const FRotator& Rotation, const FVector& Scale, UMaterialInterface* Material = nullptr)
	{
		UStaticMesh* Asset = LoadObject<UStaticMesh>(nullptr, *Path);
		if (!Asset) return;
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
		C->SetStaticMesh(Asset);
		if (Material) { C->SetMaterial(0, Material); C->SetCastShadow(false); }
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetReceivesDecals(false);
		C->SetWorldLocationAndRotation(Location, Rotation);
		C->SetWorldScale3D(Scale);
		C->RegisterComponent();
		Dressing.Add(C);
	};

	// Tall conifers walling in both sides of the lane, a few dead snags among them.
	static const TCHAR* Trees[] = { TEXT("Pine"), TEXT("Spruce"), TEXT("DouglasFirA"), TEXT("Pine"), TEXT("Snag"), TEXT("DouglasFirB") };
	FRandomStream Rng(19);
	for (float F = -2600.f; F <= 2200.f; F += 260.f)
	{
		for (const float Side : { -1.f, 1.f })
		{
			for (int32 Row = 0; Row < 2; ++Row)
			{
				const TCHAR* Tree = Trees[Rng.RandHelper(UE_ARRAY_COUNT(Trees))];
				const float Ahead = F + Rng.FRandRange(-110.f, 110.f), Out = Side * (620.f + Row * 420.f + Rng.FRandRange(-90.f, 160.f));
				Mesh(FString::Printf(TEXT("/Game/Environment/Trees/SM_Tree_%s.SM_Tree_%s"), Tree, Tree), At(Ahead, Out, -10.f),
					FRotator(0.f, Rng.FRandRange(0.f, 360.f), 0.f), FVector(Rng.FRandRange(0.85f, 1.2f)));
			}
		}
	}

	// Framing from the reference shot: rocks to the left, heavy trunks either side, broken wood underfoot.
	const TCHAR* Props = TEXT("/Game/Environment/PropsRealistic");
	auto Prop = [&](const TCHAR* Folder, const TCHAR* Name, float Forward, float Right, float Yaw, float Scale)
	{
		Mesh(FString::Printf(TEXT("%s/%s/%s_1k/StaticMeshes/%s.%s"), Props, Folder, Folder, Name, Name), At(Forward, Right, -8.f), FRotator(0.f, Facing + Yaw, 0.f), FVector(Scale));
	};
	Prop(TEXT("boulder_01"), TEXT("boulder_01_1k"), -260.f, -330.f, 30.f, 1.2f);
	Prop(TEXT("rock_moss_set_01"), TEXT("rock_moss_set_01_rock02"), -380.f, -300.f, 80.f, 1.3f);
	Prop(TEXT("root_cluster_01"), TEXT("root_cluster_01_1k"), -230.f, 390.f, 0.f, 0.9f);
	Prop(TEXT("dead_tree_trunk_02"), TEXT("dead_tree_trunk_02_1k"), 120.f, 520.f, 60.f, 1.f);
	for (int32 i = 0; i < 14; ++i)
	{
		static const TCHAR* Branch[] = { TEXT("dry_branches_medium_01_a"), TEXT("dry_branches_medium_01_b"), TEXT("dry_branches_medium_01_c") };
		const float Side = Rng.FRand() < 0.65f ? 1.f : -1.f;
		Prop(TEXT("dry_branches_medium_01"), Branch[i % 3], Rng.FRandRange(-480.f, 300.f), Side * Rng.FRandRange(110.f, 420.f), Rng.FRandRange(0.f, 360.f), Rng.FRandRange(0.7f, 1.3f));
	}
	for (const FVector& Trunk : { FVector(-110.f, -390.f, 1.25f), FVector(-170.f, 350.f, 1.3f), FVector(430.f, -460.f, 1.1f) })
	{
		Mesh(TEXT("/Game/Environment/Trees/SM_Tree_Pine.SM_Tree_Pine"), At(Trunk.X, Trunk.Y, -15.f), FRotator(0.f, Trunk.X, 0.f), FVector(Trunk.Z));
	}

	// Churned wet mud along the lane.
	for (float F = -900.f; F <= 500.f; F += 450.f)
	{
		UDecalComponent* Mud = NewObject<UDecalComponent>(this);
		Mud->SetDecalMaterial(LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Cinematics/Intro/Materials/M_Mud.M_Mud")));
		Mud->DecalSize = FVector(220.f, 420.f, 420.f);
		Mud->SetWorldLocationAndRotation(At(F, 0.f), FRotator(-90.f, F, 0.f));
		Mud->RegisterComponent();
		Dressing.Add(Mud);
	}

	// Ground fires: ragged clusters of noise-driven flame cards, smoke climbing off them.
	UMaterialInterface* Flame = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Cinematics/Intro/Materials/M_Fire.M_Fire"));
	UMaterialInterface* Smoke = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Cinematics/Intro/Materials/M_Haze.M_Haze"));
	const FString Plane = TEXT("/Engine/BasicShapes/Plane.Plane");
	auto Card = [&](const FVector& Location, float Width, float Height, UMaterialInterface* Material)
	{
		const int32 Before = Dressing.Num();
		Mesh(Plane, Location, FRotator(0.f, Facing + 90.f, 90.f), FVector(Width / 100.f, Height / 100.f, 1.f), Material);
		if (Dressing.Num() > Before) Cards.Add(CastChecked<UStaticMeshComponent>(Dressing.Last()));
	};
	// forward, right, strength
	const FVector Spots[] = { {-190, 270, 1.3}, {40, 390, 1.6}, {230, -210, 0.8}, {330, -340, 1.0}, {420, 310, 1.5}, {780, -120, 1.2}, {950, 280, 2.0}, {-60, -330, 0.5}, {-1200, 420, 1.0} };
	for (const FVector& Spot : Spots)
	{
		const float Size = Spot.Z;
		for (int32 i = 0; i < 26; ++i)
		{
			const float Out = FMath::Square(Rng.FRand());
			const float Angle = Rng.FRandRange(0.f, 2.f * PI);
			const float Height = Size * FMath::Lerp(95.f, 22.f, Out) * Rng.FRandRange(0.5f, 1.2f);
			Card(At(Spot.X + FMath::Cos(Angle) * Out * 110.f * Size, Spot.Y + FMath::Sin(Angle) * Out * 75.f * Size, Height * 0.42f), Height * 0.6f, Height, Flame);
		}
		for (int32 i = 0; i < 5; ++i)
		{
			const float Wide = (170.f + i * 75.f) * Size;
			Card(At(Spot.X + 40.f + i * 25.f, Spot.Y + Rng.FRandRange(-60.f, 60.f), 90.f + i * 120.f), Wide, Wide, Smoke);
		}
		UPointLightComponent* Light = NewObject<UPointLightComponent>(this);
		Light->SetIntensityUnits(ELightUnits::Candelas);
		Light->SetLightColor(FLinearColor(1.f, 0.36f, 0.07f));
		Light->SetAttenuationRadius(1000.f);
		Light->SetCastShadows(false);
		Light->SetWorldLocation(At(Spot.X, Spot.Y, 80.f));
		Light->RegisterComponent();
		Flames.Add(Light);
		Dressing.Add(Light);
	}
	for (int32 i = 0; i < 40; ++i)   // the burning forest's haze behind the beast
	{
		const float Wide = Rng.FRandRange(400.f, 750.f);
		Card(At(Rng.FRandRange(500.f, 1900.f), Rng.FRandRange(-600.f, 600.f), Rng.FRandRange(80.f, 700.f)), Wide, Wide, Smoke);
	}

	// Cold sky fill from high up, and a soft key so her face reads in the held shot.
	auto Lamp = [this](const FVector& Location, const FLinearColor& Colour, float Candelas, float Radius, bool bShadows)
	{
		UPointLightComponent* Light = NewObject<UPointLightComponent>(this);
		Light->SetIntensityUnits(ELightUnits::Candelas);
		Light->SetLightColor(Colour);
		Light->SetIntensity(Candelas);
		Light->SetAttenuationRadius(Radius);
		Light->SetSourceRadius(40.f);
		Light->SetCastShadows(bShadows);
		Light->SetWorldLocation(Location);
		Light->RegisterComponent();
		Dressing.Add(Light);
	};
	Lamp(At(-500.f, -500.f, 800.f), FLinearColor(0.2f, 0.4f, 1.f), 520.f, 3500.f, false);
	Lamp(At(500.f, 300.f, 1100.f), FLinearColor(0.25f, 0.45f, 1.f), 700.f, 3500.f, false);
	Lamp(At(-640.f, 100.f, 185.f), FLinearColor(1.f, 0.7f, 0.5f), 3.5f, 420.f, true);
	Lamp(At(-430.f, -170.f, 170.f), FLinearColor(0.35f, 0.5f, 1.f), 10.f, 350.f, false);

	Embers->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere")));
	Embers->SetMaterial(0, LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Cinematics/Intro/Materials/M_Ember.M_Ember")));
	for (int32 i = 0; i < 260; ++i)
	{
		Embers->AddInstance(FTransform(), true);
	}
}

void ASapienIntroCutscene::Events()
{
	struct FEvent { float At; const TCHAR* Path; float Volume, Pitch; };
	static const FEvent List[] = {
		{ 0.5f,  TEXT("SFX/S_mammoth_far_0"),    0.9f,  0.7f },
		{ 2.4f,  TEXT("Intro/S_intro_scream_0"), 0.6f,  1.f },
		{ 4.0f,  TEXT("SFX/S_branch_snap_1"),    0.8f,  0.8f },
		{ 5.6f,  TEXT("SFX/S_mammoth_far_1"),    0.9f,  0.65f },
		{ 7.0f,  TEXT("SFX/S_surface_gasp_0"),   0.8f,  1.45f },
		{ 9.0f,  TEXT("Intro/S_intro_run_0"),    1.0f,  1.f },
		{ 9.4f,  TEXT("SFX/S_bear_roar_1"),      0.8f,  0.45f },
		{ 10.7f, TEXT("SFX/S_mammoth_far_2"),    1.0f,  0.75f },
		{ 11.6f, TEXT("SFX/S_hit_flesh_0"),      1.0f,  0.7f },
		{ 11.8f, TEXT("Intro/S_intro_scream_0"), 1.0f,  1.f },
		{ 12.3f, TEXT("SFX/S_land_1"),           1.0f,  0.7f },
		{ 13.0f, TEXT("SFX/S_mammoth_far_0"),    0.9f,  0.6f },
		{ 14.2f, TEXT("Intro/S_intro_run_1"),    1.0f,  1.f },
		{ 17.6f, TEXT("SFX/S_grunt_jump_0"),     0.7f,  1.5f },
		{ 19.5f, TEXT("SFX/S_branch_snap_2"),    0.9f,  1.f },
		{ 21.0f, TEXT("SFX/S_mammoth_far_1"),    0.8f,  0.7f },
		{ 23.0f, TEXT("SFX/S_branch_snap_0"),    0.8f,  1.f },
		{ 24.5f, TEXT("SFX/S_mammoth_far_2"),    0.35f, 0.65f },
	};
	for (; NextEvent < UE_ARRAY_COUNT(List) && Time >= List[NextEvent].At; ++NextEvent)
	{
		const FEvent& E = List[NextEvent];
		Sound(E.Path, E.Volume, E.Pitch);
	}
}

void ASapienIntroCutscene::UpdateCamera(float DeltaSeconds)
{
	const float T = Time;
	const bool bRunning = T > 17.8f;
	const bool bWalking = T > 3.f && T < 7.f;

	// The child never falls: walks in, recoils, then runs and keeps running. Eyes about 1.1 m up.
	const float Forward = Curve(T, { {3, -820}, {7, -640}, {10.8, -640}, {12.5, -710}, {17.6, -710}, {19, -860}, {27, -2300} });
	const float Right = Curve(T, { {7, 0}, {8.8, 18}, {11, 18}, {12, 0}, {18, 0}, {20, 55}, {22, -45}, {24, 35}, {27, 0} });
	float Height = Curve(T, { {0, 112}, {8, 112}, {8.8, 116}, {11, 116}, {12.5, 100}, {17.5, 104} });
	// Heading relative to her: 180 is running away. One terrified look back over the shoulder.
	const float Yaw = Curve(T, { {0, -16}, {3, 8}, {6, 0}, {16.6, 0}, {18, 180}, {20.4, 180}, {21, 18}, {22, 8}, {22.7, 182}, {27, 176} });
	float Pitch = Curve(T, { {0, -8}, {3, 3}, {7, 4}, {8.6, 0}, {11.2, 0}, {12.4, -18}, {13, -6}, {13.8, 6}, {16, -8}, {18, -6}, {20.4, -10}, {21.2, 9}, {22.8, -10}, {27, -6} });
	float Roll = 0.f;

	const float Cadence = bRunning ? 3.4f : bWalking ? 1.6f : 0.f;
	const float Before = Stride;
	Stride += DeltaSeconds * Cadence;
	if (Cadence > 0.f && FMath::FloorToInt(Stride) != FMath::FloorToInt(Before))
	{
		Sound(*FString::Printf(TEXT("SFX/S_step_leaves_%d"), FMath::RandRange(0, 7)), bRunning ? 0.9f : 0.45f, 1.15f);
	}
	const float Fear = Curve(T, { {0, 0.3}, {5, 0.7}, {9, 1}, {12, 1.7}, {17, 1.2}, {20, 1.5}, {27, 1.2} });
	if (Cadence > 0.f)
	{
		const float Step = FMath::Abs(FMath::Sin(Stride * PI));
		Height += (Step - 0.6f) * (bRunning ? 15.f : 5.f);
		Roll += FMath::Sin(Stride * PI) * (bRunning ? 3.5f : 1.f);
		Pitch -= (1.f - Step) * (bRunning ? 3.f : 0.8f);
	}
	const float Hold = Curve(T, { {8, 1}, {8.8, 0.3}, {11, 0.3}, {11.5, 1} });   // steadier on the held shot
	const float Gasp = FMath::Sin(T * (2.2f + Fear * 2.2f));
	Height += Gasp * (1.f + Fear) * Hold;
	Pitch += (Gasp * 0.4f * Fear + Noise(T * 2.3f, 1) * 1.5f * Fear + Noise(T * 11.f, 2) * 0.5f * Fear) * Hold;
	Roll += Noise(T * 1.7f, 3) * 2.f * Fear * Hold;
	float Shake = (Noise(T * 2.f, 4) * 1.6f * Fear + Noise(T * 13.f, 5) * 0.4f * Fear) * Hold;
	// The ground jumps as she is struck and as the beast stamps.
	for (const float Hit : { 11.6f, 12.3f, 13.4f, 15.2f })
	{
		if (T > Hit && T < Hit + 0.8f)
		{
			const float Jolt = FMath::Square(1.f - (T - Hit) / 0.8f) * 5.f;
			Pitch += Noise(T * 30.f, 6) * Jolt;
			Roll += Noise(T * 27.f, 7) * Jolt;
			Shake += Noise(T * 33.f, 8) * Jolt;
		}
	}

	// Camera-footage judder: the view updates at about 22 fps and now and then hangs a frame.
	FrameIn -= DeltaSeconds;
	if (FrameIn <= 0.f)
	{
		FrameIn = FMath::FRand() < 0.06f ? 0.11f : 0.045f;
		Camera->SetWorldLocationAndRotation(At(Forward, Right, Height), FRotator(Pitch, Facing + Yaw + Shake, Roll));
	}
	Camera->SetFieldOfView(Curve(T, { {0, 78}, {7, 74}, {9, 68}, {11, 68}, {13, 76}, {17.6, 76}, {19, 96}, {27, 92} }));

	float Closed = Curve(T, { {0, 1}, {0.5, 1}, {1.2, 0.35}, {1.5, 0.9}, {2.1, 0}, {25.2, 0}, {25.7, 0.55}, {26.1, 0.2}, {26.9, 1} });
	for (const float Blink : { 4.6f, 7.4f, 10.2f, 12.6f, 12.9f, 15.8f, 19.4f, 23.6f, 24.6f })
	{
		Closed = FMath::Max(Closed, 1.f - FMath::Abs(T - Blink) / 0.13f);
	}
	Overlay->Closed = FMath::Clamp(Closed, 0.f, 1.f);
	Overlay->Red = FMath::Max(0.f, Fear - 0.9f) * 0.1f * (0.6f + 0.4f * FMath::Sin(T * 9.f));
	Overlay->Line = T > 9.f && T < 10.4f ? TEXT("RUN!") : T > 14.2f && T < 17.f ? TEXT("Run! Don't look back!") : TEXT("");

	const float Volume = FSapienAudioSettings::Get().EffectsGain();
	if (Breath)
	{
		Breath->SetVolumeMultiplier(FMath::Min(1.f, 0.35f + Fear * 0.45f) * Volume);
		Breath->SetPitchMultiplier(1.25f + Fear * 0.2f);
	}
	if (Heart)
	{
		Heart->SetVolumeMultiplier(FMath::Min(1.f, Fear * 0.6f) * Volume);
		Heart->SetPitchMultiplier(0.9f + Fear * 0.4f);
	}

	// She flees towards her child with the mammoth bearing down; both animations run on this clock.
	const float HerAt = Curve(T, { {1.5, -120}, {8.6, -518}, {11.6, -518} });
	Mother->SetWorldLocationAndRotation(At(HerAt, 0.f), FRotator(0.f, Facing + 90.f, 0.f));
	const float BeastAt = Curve(T, { {0, 1000}, {8, 230}, {10.6, 160}, {11.6, -110}, {17.5, -90}, {27, -650} });
	Mammoth->SetWorldLocationAndRotation(At(BeastAt, Curve(T, { {0, 200}, {10.8, 200}, {11.6, 60} })), FRotator(0.f, Facing + 180.f, 0.f));
	Mother->SetPosition(T, false);
	Mammoth->SetPosition(T, false);

	for (UStaticMeshComponent* Card : Cards)
	{
		const FVector To = Camera->GetComponentLocation() - Card->GetComponentLocation();
		Card->SetWorldRotation(FRotator(0.f, To.Rotation().Yaw + 90.f, 90.f));
	}
	for (int32 i = 0; i < Flames.Num(); ++i)
	{
		Flames[i]->SetIntensity(16.f + 9.f * Noise(T * 8.f, 20 + i));
	}
	// A warm glow behind the beast to draw its outline.
	FireLight->SetWorldLocation(At(BeastAt + 450.f, -150.f, 260.f));
	FireLight->SetIntensity(90.f + 25.f * Noise(T * 6.f, 9));

	for (int32 i = 0; i < Embers->GetInstanceCount(); ++i)
	{
		auto Hash = [i](float K) { return FMath::Frac(FMath::Sin((i + 1) * K) * 43758.5f); };
		const float Life = FMath::Frac(T * (0.12f + 0.2f * Hash(3.1f)) + Hash(7.7f));
		const FVector P = At(-1500.f + 2600.f * Hash(12.9f) + Life * 120.f, -550.f + 1100.f * Hash(78.2f) + 40.f * FMath::Sin(T * 2.f + i), 10.f + Life * 420.f);
		Embers->UpdateInstanceTransform(i, FTransform(FRotator::ZeroRotator, P, FVector(0.018f * (1.f - Life))), true, i == Embers->GetInstanceCount() - 1, true);
	}
}

void ASapienIntroCutscene::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	UGameViewportClient* Viewport = GetWorld()->GetGameViewport();
	if (bDone || !PC || !Viewport) return;

	if (!Overlay)
	{
		SAssignNew(Overlay, SSapienIntroOverlay);
		Viewport->AddViewportWidgetContent(Overlay.ToSharedRef(), 15);
	}
	// Stay black while the world builds itself.
	if (!bStarted)
	{
		if ((Warmup += FMath::Min(DeltaSeconds, 0.1f)) < 1.f || !TActorIterator<ASapienBiomeWorld>(GetWorld())) return;
		Start();
	}
	if (!bCard && PC->GetViewTarget() != this)
	{
		PC->SetViewTarget(this);
		if (APawn* Pawn = PC->GetPawn())
		{
			Pawn->DisableInput(PC);
			Pawn->SetActorHiddenInGame(true);
		}
	}

	DeltaSeconds = FMath::Min(DeltaSeconds, 0.1f);
	Time += DeltaSeconds;

	// Holding skip jumps to the time-skip card; holding it again goes straight to the game.
	const bool bSkip = PC->IsInputKeyDown(EKeys::SpaceBar) || PC->IsInputKeyDown(EKeys::Gamepad_FaceButton_Right);
	bSkipArmed |= !bSkip;
	SkipHeld = bSkip && bSkipArmed ? SkipHeld + DeltaSeconds : 0.f;
	Overlay->Skip = SkipHeld / 0.8f;
	if (SkipHeld >= 0.8f)
	{
		bSkipArmed = false;
		SkipHeld = 0.f;
		Time = bCard ? Length : SceneEnd;
	}

	if (!bCard && Time < SceneEnd)
	{
		Events();
		UpdateCamera(DeltaSeconds);
	}
	else
	{
		if (!bCard) Restore();
		const float T = Time - SceneEnd;
		Overlay->Card = TEXT("5 years pass");
		Overlay->CardAlpha = Curve(T, { {0.4, 0}, {1.6, 1}, {3.8, 1}, {4.8, 0} });
		Overlay->Fade = 1.f - FMath::Clamp((Time - CardEnd) / (Length - CardEnd), 0.f, 1.f);
	}

	if (bShots)
	{
		static const float Shots[] = { 2.5f, 6.5f, 10.0f, 11.9f, 14.8f, 21.3f, 24.f, 29.5f };
		if (NextShot < UE_ARRAY_COUNT(Shots) && Time >= Shots[NextShot])
		{
			FScreenshotRequest::RequestScreenshot(FPaths::ProjectSavedDir() / FString::Printf(TEXT("Intro/shot_%d.png"), NextShot++), true, false);
		}
	}
	if (Time >= Length) Finish();
}

void ASapienIntroCutscene::Restore()
{
	bCard = true;
	Cards.Reset();
	if (USapienClockSubsystem* Clock = GetWorld()->GetSubsystem<USapienClockSubsystem>(); Clock && bStarted)
	{
		Clock->Clock.Elapsed = SavedElapsed;
	}
	if (APlayerController* PC = GetWorld()->GetFirstPlayerController())
	{
		if (APawn* Pawn = PC->GetPawn())
		{
			Pawn->SetActorHiddenInGame(false);
			PC->SetViewTarget(Pawn);
		}
	}
	for (UAudioComponent* C : Sounds)
	{
		if (C) C->Stop();
	}
	for (AActor* Animal : Cleared)
	{
		if (Animal)
		{
			Animal->SetActorHiddenInGame(false);
			Animal->SetActorTickEnabled(true);
		}
	}
	for (USceneComponent* C : Dressing)
	{
		if (C) C->DestroyComponent();
	}
	for (USceneComponent* C : TArray<USceneComponent*>{ Mother, Father, Mammoth, Embers, FireLight })
	{
		C->SetVisibility(false);
	}
}

void ASapienIntroCutscene::Finish()
{
	if (bDone) return;
	if (!bCard) Restore();
	bDone = true;
	GAreScreenMessagesEnabled = true;
	if (APlayerController* PC = GetWorld()->GetFirstPlayerController())
	{
		if (APawn* Pawn = PC->GetPawn()) Pawn->EnableInput(PC);
		PC->FlushPressedKeys();
	}
	OnFinished.ExecuteIfBound();
	if (bShots) FPlatformMisc::RequestExit(false);
	Destroy();
}

void ASapienIntroCutscene::EndPlay(const EEndPlayReason::Type Reason)
{
	if (UGameViewportClient* Viewport = GetWorld()->GetGameViewport(); Viewport && Overlay)
	{
		Viewport->RemoveViewportWidgetContent(Overlay.ToSharedRef());
	}
	Overlay.Reset();
	Super::EndPlay(Reason);
}
