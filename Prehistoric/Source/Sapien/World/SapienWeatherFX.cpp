#include "World/SapienWeatherFX.h"
#include "World/SapienClockSubsystem.h"
#include "World/SapienCelestialSky.h"
#include "World/SapienBiomeWorld.h"
#include "World/SapienTerrainGen.h"
#include "UI/SapienDisplaySettings.h"
#include "Entities/SapienCampfireActor.h"
#include "SapienCharacter.h"
#include "ProceduralMeshComponent.h"
#include "Camera/CameraComponent.h"
#include "Components/VolumetricCloudComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialParameterCollection.h"
#include "Misc/CommandLine.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	const FVector VolcanoTop(-46800.f, 11200.f, 0.f);

	void SetFall(UProceduralMeshComponent* C, const FVector& Velocity, float Width, float Streak, const FLinearColor& Color, float Opacity, float Flutter)
	{
		if (UMaterialInstanceDynamic* M = C ? Cast<UMaterialInstanceDynamic>(C->GetMaterial(0)) : nullptr)
		{
			M->SetScalarParameterValue(TEXT("VX"), Velocity.X);
			M->SetScalarParameterValue(TEXT("VY"), Velocity.Y);
			M->SetScalarParameterValue(TEXT("VZ"), Velocity.Z);
			M->SetScalarParameterValue(TEXT("W"), Width);
			M->SetScalarParameterValue(TEXT("L"), Streak);
			M->SetScalarParameterValue(TEXT("Flutter"), Flutter);
			M->SetScalarParameterValue(TEXT("Opacity"), Opacity);
			M->SetVectorParameterValue(TEXT("Color"), Color);
		}
	}

	void Follow(UProceduralMeshComponent* C, const FVector& Centre, bool bShow)
	{
		if (!C) return;
		C->SetVisibility(bShow);
		if (!bShow) return;
		C->SetWorldLocation(Centre);
		if (UMaterialInstanceDynamic* M = Cast<UMaterialInstanceDynamic>(C->GetMaterial(0)))
		{
			M->SetVectorParameterValue(TEXT("Centre"), FLinearColor(Centre.X, Centre.Y, Centre.Z));
		}
	}
}

ASapienWeatherFX::ASapienWeatherFX()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bTickEvenWhenPaused = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Fall(TEXT("/Game/Environment/Weather/M_Precipitation.M_Precipitation"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Ember(TEXT("/Game/Environment/Weather/M_Ember.M_Ember"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Shimmer(TEXT("/Game/Environment/Weather/M_HeatHaze.M_HeatHaze"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Cloud(TEXT("/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud_Inst.m_SimpleVolumetricCloud_Inst"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Smoke(TEXT("/Game/Environment/Weather/M_AshPlume.M_AshPlume"));
	static ConstructorHelpers::FObjectFinder<UMaterialParameterCollection> Mpc(TEXT("/Game/Environment/Weather/MPC_Weather.MPC_Weather"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Plane(TEXT("/Engine/BasicShapes/Plane.Plane"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Glare(TEXT("/Game/Environment/Sky/M_Glare.M_Glare"));
	GlareMaterial = Glare.Object;
	FallMaterial = Fall.Object;
	EmberMaterial = Ember.Object;
	HazeMaterial = Shimmer.Object;
	CloudMaterial = Cloud.Object;
	PlumeMaterial = Smoke.Object;
	Params = Mpc.Object;

	Clouds = CreateDefaultSubobject<UVolumetricCloudComponent>(TEXT("Clouds"));
	Clouds->SetupAttachment(RootComponent);

	Haze = CreateDefaultSubobject<UPostProcessComponent>(TEXT("HeatPost"));
	Haze->SetupAttachment(RootComponent);
	Haze->bUnbound = true;
	Haze->Priority = 11.f;

	Lightning = CreateDefaultSubobject<UDirectionalLightComponent>(TEXT("Lightning"));
	Lightning->SetupAttachment(RootComponent);
	Lightning->SetRelativeRotation(FRotator(-55.f, 40.f, 0.f));
	Lightning->SetLightColor(FLinearColor(0.75f, 0.82f, 1.f));
	Lightning->SetIntensity(0.f);
	Lightning->SetCastShadows(false);
	Lightning->SetAtmosphereSunLight(false);
	Lightning->SetVisibility(false);

	Crater = CreateDefaultSubobject<UPointLightComponent>(TEXT("CraterGlow"));
	Crater->SetupAttachment(RootComponent);
	Crater->SetUsingAbsoluteLocation(true);
	Crater->SetLightColor(FLinearColor(1.f, 0.28f, 0.05f));
	Crater->SetIntensityUnits(ELightUnits::Candelas);
	Crater->SetAttenuationRadius(9000.f);
	Crater->SetCastShadows(false);
	Crater->SetVisibility(false);

	for (int32 i = 0; i < 22; ++i)
	{
		UStaticMeshComponent* Card = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("Plume%d"), i));
		Card->SetupAttachment(RootComponent);
		Card->SetUsingAbsoluteLocation(true);
		Card->SetStaticMesh(Plane.Object);
		Card->SetMaterial(0, PlumeMaterial);
		Card->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Card->SetCastShadow(false);
		Card->SetVisibility(false);
		Plume.Add(Card);
	}
}

UProceduralMeshComponent* ASapienWeatherFX::MakeParticles(FName Name, UMaterialInterface* Material, int32 Count, float Box, float Height)
{
	UProceduralMeshComponent* Mesh = NewObject<UProceduralMeshComponent>(this, Name);
	Mesh->SetupAttachment(RootComponent);
	Mesh->SetUsingAbsoluteLocation(true);
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Mesh->SetCastShadow(false);
	Mesh->bUseAsyncCooking = false;

	TArray<FVector> Verts, Normals;
	TArray<int32> Tris;
	TArray<FVector2D> UV0, UV1, UV2, UV3;
	FRandomStream Rng(GetTypeHash(Name));
	for (int32 i = 0; i < Count; ++i)
	{
		const FVector Seed(Rng.FRand(), Rng.FRand(), Rng.FRand());
		const int32 Base = Verts.Num();
		for (const FVector2D& Corner : { FVector2D(0, 0), FVector2D(1, 0), FVector2D(1, 1), FVector2D(0, 1) })
		{
			// the material places every corner; these positions only give the mesh its bounds
			Verts.Add((Seed - FVector(0.5f)) * FVector(Box, Box, Height));
			UV0.Add(Corner);
			UV1.Add(FVector2D(Seed.X, Seed.Y));
			UV2.Add(FVector2D(Seed.Z, 0.f));
		}
		Tris.Append({ Base, Base + 1, Base + 2, Base, Base + 2, Base + 3 });
	}
	Mesh->CreateMeshSection_LinearColor(0, Verts, Tris, Normals, UV0, UV1, UV2, UV3, TArray<FLinearColor>(), TArray<FProcMeshTangent>(), false);
	if (Material)
	{
		UMaterialInstanceDynamic* MID = UMaterialInstanceDynamic::Create(Material, this);
		MID->SetScalarParameterValue(TEXT("Box"), Box);
		MID->SetScalarParameterValue(TEXT("BoxZ"), Height);
		Mesh->SetMaterial(0, MID);
	}
	Mesh->RegisterComponent();
	Mesh->SetVisibility(false);
	return Mesh;
}

void ASapienWeatherFX::BeginPlay()
{
	Super::BeginPlay();
	Rain = MakeParticles(TEXT("Rain"), FallMaterial, 9000, 2600.f, 1800.f);
	Snow = MakeParticles(TEXT("Snow"), FallMaterial, 8000, 2800.f, 1600.f);
	Dust = MakeParticles(TEXT("Dust"), FallMaterial, 4000, 3000.f, 900.f);
	Ash = MakeParticles(TEXT("Ash"), FallMaterial, 4000, 3000.f, 1600.f);
	Lava = MakeParticles(TEXT("Lava"), EmberMaterial, 900, 4000.f, 9000.f);
	Cinders = MakeParticles(TEXT("Cinders"), EmberMaterial, 260, 2600.f, 1500.f);
	for (UStaticMeshComponent* Card : Plume) PlumeMID.Add(Card->CreateDynamicMaterialInstance(0));
	if (CloudMaterial) Clouds->SetMaterial(CloudMaterial);
	Clouds->SetVisibility(false);
	if (HazeMaterial)
	{
		HazeMID = UMaterialInstanceDynamic::Create(HazeMaterial, this);
	}
	if (GlareMaterial)
	{
		GlareMID = UMaterialInstanceDynamic::Create(GlareMaterial, this);
	}
	const TCHAR* Cmd = FCommandLine::Get();
	bAuto = !FCString::Stristr(Cmd, TEXT("SapienBenchmark")) && !FCString::Stristr(Cmd, TEXT("Audit")) && !FCString::Stristr(Cmd, TEXT("Shots"));
}

void ASapienWeatherFX::Flash(const UWorld* World, float Strength, float DistanceCm)
{
	for (TActorIterator<ASapienWeatherFX> It(const_cast<UWorld*>(World)); It; ++It)
	{
		It->FlashLeft = FlashTime;
		It->FlashDistance = DistanceCm;
		It->FlashStrength = Strength;
	}
}

/** Weather changes every few minutes; what comes next depends on season, hour and where the player stands. */
void ASapienWeatherFX::Direct(float DeltaSeconds, FSapienClock& Clock, const FVector& Eye)
{
	// a change from the debug panel (or a test) holds for a while
	if (Clock.Weather != LastWeather)
	{
		LastWeather = Clock.Weather;
		NextChange = 240.f;
	}
	if (EventLeft > 0.f && (EventLeft -= DeltaSeconds) <= 0.f)
	{
		Clock.CurrentEvent = ESapienEvent::None;
	}
	if (Clock.Omen != ESapienEvent::None && (OmenLeft -= DeltaSeconds) <= 0.f)
	{
		Clock.CurrentEvent = Clock.Omen;
		Clock.Omen = ESapienEvent::None;
		EventLeft = Clock.CurrentEvent == ESapienEvent::Earthquake ? 25.f : Clock.CurrentEvent == ESapienEvent::Drought ? 600.f : 120.f;
	}
	if (!bAuto || (NextChange -= DeltaSeconds) > 0.f) return;
	NextChange = FMath::FRandRange(90.f, 200.f);

	const SapienTerrain::Climate C = SapienTerrain::ClimateAt(Eye.X * 0.01f, Eye.Y * 0.01f);
	const ESapienSeason Season = Clock.GetSeason();
	const float NightFactor = Clock.IsDay() ? 0.6f : 1.4f;
	float W[7] = { 3.f, 1.f, 0.f, 2.f, 2.f, 0.8f, 1.2f }; // Clear, Rain, Snow, Sunny, Cloudy, Foggy, Overcast
	switch (Season)
	{
	case ESapienSeason::Spring: W[1] = 2.f; break;
	case ESapienSeason::Summer: W[1] = 0.4f; W[3] = 6.f; W[5] = 0.3f; break;
	case ESapienSeason::Autumn: W[1] = 3.f; W[4] = 3.f; W[5] = 1.5f; break;
	case ESapienSeason::Winter: W[1] = 1.f; W[2] = 3.f; W[3] = 0.5f; W[4] = 3.f; break;
	}
	W[1] *= NightFactor * (1.f + 1.5f * C.Rainforest) * (1.f - 0.9f * C.Desert);
	W[2] = (W[2] + 3.f * C.Snow) * NightFactor * (1.f - C.Desert);
	W[3] *= 1.f + 3.f * C.Desert;
	W[5] *= 1.f + 2.f * C.Rainforest;
	// mountains catch the clouds: more rain, snow and mist the higher you stand
	const float High = FMath::SmoothStep(1500.f, 5000.f, static_cast<float>(Eye.Z));
	W[1] *= 1.f + 1.2f * High;
	W[2] += High * (Season == ESapienSeason::Summer ? 0.3f : 2.5f);
	W[4] *= 1.f + High;
	W[5] *= 1.f + High;
	float Total = 0.f;
	for (float V : W) Total += V;
	float Roll = FMath::FRand() * Total;
	int32 Pick = 0;
	while (Pick < 6 && (Roll -= W[Pick]) > 0.f) ++Pick;
	Clock.Weather = LastWeather = static_cast<EWeatherType>(Pick);

	// rare events that suit the place and the season
	if (Clock.CurrentEvent == ESapienEvent::None && Clock.Omen == ESapienEvent::None && FMath::FRand() < 0.06f)
	{
		TArray<ESapienEvent> Possible = { ESapienEvent::Earthquake, ESapienEvent::VolcanoEruption };
		if (Season == ESapienSeason::Spring || Season == ESapienSeason::Autumn) Possible.Add(ESapienEvent::Flood);
		if (Season == ESapienSeason::Summer) Possible.Add(ESapienEvent::Drought);
		if (C.Desert > 0.5f) Possible.Add(ESapienEvent::Sandstorm);
		if (C.Snow > 0.5f || Season == ESapienSeason::Winter) Possible.Add(ESapienEvent::Snowstorm);
		if (Clock.GetMoonPhase() == ESapienMoonPhase::NewMoon && Clock.IsDay()) Possible.Add(ESapienEvent::SolarEclipse);
		if (Clock.GetMoonPhase() == ESapienMoonPhase::FullMoon && !Clock.IsDay()) Possible.Add(ESapienEvent::LunarEclipse);
		Clock.Omen = Possible[FMath::RandHelper(Possible.Num())];
		OmenLeft = 35.f;
	}
}

void ASapienWeatherFX::UpdateFires()
{
	for (TActorIterator<ASapienCampfireActor> It(GetWorld()); It; ++It)
	{
		if (Fires.Contains(*It)) continue;
		Fires.Add(*It, It->FindComponentByClass<UPointLightComponent>());
		UProceduralMeshComponent* Sparks = MakeParticles(*FString::Printf(TEXT("Embers%d"), Fires.Num()), EmberMaterial, 60, 55.f, 230.f);
		SetFall(Sparks, FVector(6.f, 3.f, 85.f), 1.1f, 2.6f, FLinearColor(14.f, 4.2f, 0.6f), 0.9f, 9.f);
		Follow(Sparks, It->GetActorLocation() + FVector(0.f, 0.f, 150.f), true);
	}
}

void ASapienWeatherFX::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	UWorld* World = GetWorld();
	if (World->IsPaused())
	{
		// the settings page previews the glare slider while the game stands still
		if (GlareMID) GlareMID->SetScalarParameterValue(TEXT("Amount"), FSapienDisplaySettings::Get().Glare);
		return;
	}
	USapienClockSubsystem* Sub = World->GetSubsystem<USapienClockSubsystem>();
	APlayerController* PC = World->GetFirstPlayerController();
	if (!Sub || !PC || !PC->PlayerCameraManager) return;
	FSapienClock& Clock = Sub->Clock;
	const FVector Eye = PC->PlayerCameraManager->GetCameraLocation();
	const FVector Look = PC->PlayerCameraManager->GetCameraRotation().Vector();
	const float Now = World->GetTimeSeconds();
	Direct(DeltaSeconds, Clock, Eye);

	// visual checks: -SapienWeather=0..5 -SapienEvent=0..8 -SapienSeason=0..3 hold the sky in one state
	int32 Forced = 0;
	if (FParse::Value(FCommandLine::Get(), TEXT("SapienWeather="), Forced)) Clock.Weather = LastWeather = static_cast<EWeatherType>(FMath::Clamp(Forced, 0, 6));
	if (FParse::Value(FCommandLine::Get(), TEXT("SapienEvent="), Forced)) { Clock.CurrentEvent = static_cast<ESapienEvent>(FMath::Clamp(Forced, 0, 8)); EventLeft = 0.f; }
	if (FParse::Value(FCommandLine::Get(), TEXT("SapienSeason="), Forced))
	{
		Clock.Elapsed = FMath::Clamp(Forced, 0, 3) * FSapienClock::SeasonSeconds + FMath::Fmod(Clock.Elapsed, FSapienClock::DaySeconds);
	}

	const SapienTerrain::Climate C = SapienTerrain::ClimateAt(Eye.X * 0.01f, Eye.Y * 0.01f);
	const ESapienEvent Event = Clock.CurrentEvent;
	const ESapienSeason Season = Clock.GetSeason();
	const bool bSnowStorm = Event == ESapienEvent::Snowstorm;
	const bool bSandStorm = Event == ESapienEvent::Sandstorm;
	const bool bEruption = Event == ESapienEvent::VolcanoEruption;
	const bool bRainW = Clock.Weather == EWeatherType::Rain || Event == ESapienEvent::Flood;
	const bool bSnowW = Clock.Weather == EWeatherType::Snow;

	// clouds gather before anything falls; the omen of a storm already darkens the sky
	const bool bForcedSky = FCString::Stristr(FCommandLine::Get(), TEXT("SapienWeather=")) || FCString::Stristr(FCommandLine::Get(), TEXT("SapienEvent="));
	const ESapienEvent Omen = Clock.Omen;
	const float WantOvercast = bRainW || bSnowW || bSnowStorm || bEruption || Omen == ESapienEvent::Flood || Omen == ESapienEvent::Snowstorm ? 1.f
		: Clock.Weather == EWeatherType::Overcast ? 0.92f : Clock.Weather == EWeatherType::Cloudy ? 0.55f : Clock.Weather == EWeatherType::Foggy ? 0.45f : bSandStorm ? 0.55f : Omen == ESapienEvent::Sandstorm ? 0.4f : 0.f;
	Clock.Overcast = bForcedSky ? WantOvercast : FMath::FInterpConstantTo(Clock.Overcast, WantOvercast, DeltaSeconds, 1.f / 20.f);
	const float Gathered = FMath::SmoothStep(0.45f, 0.95f, Clock.Overcast);

	// altitude: cold air up high turns rain to snow, and cloud sitting on the heights drizzles
	const float High = FMath::SmoothStep(1500.f, 5000.f, static_cast<float>(Eye.Z));
	const float Cold = High * (Season == ESapienSeason::Winter ? 1.2f : Season == ESapienSeason::Summer ? 0.3f : 0.8f);
	const float Frozen = FMath::Max(C.Snow, FMath::SmoothStep(0.45f, 0.75f, Cold));
	const float Falling = bRainW ? 1.f : Clock.Weather == EWeatherType::Cloudy ? 0.35f * FMath::SmoothStep(0.6f, 1.f, High) : 0.f;
	const float WantRain = !bSnowStorm ? Falling * (1.f - Frozen) * Gathered : 0.f;
	const float WantSnow = Gathered * (bSnowStorm ? 1.f : bSnowW ? (0.7f + 0.3f * High) * (1.f - C.Desert) : 0.8f * Falling * Frozen);
	RainNow = FMath::FInterpConstantTo(RainNow, WantRain, DeltaSeconds, 0.35f);
	SnowNow = FMath::FInterpConstantTo(SnowNow, WantSnow, DeltaSeconds, 0.35f);
	DustNow = FMath::FInterpConstantTo(DustNow, bSandStorm ? 1.f : 0.f, DeltaSeconds, 0.25f);
	AshNow = FMath::FInterpConstantTo(AshNow, bEruption ? 1.f : 0.f, DeltaSeconds, 0.15f);

	const ASapienCelestialSky* Sky = nullptr;
	if (TActorIterator<ASapienCelestialSky> It{ World }) { Sky = *It; }
	const float SunUp = Sky ? static_cast<float>(Sky->GetSunDirection().Z) : 1.f;
	const float Day = FMath::SmoothStep(-0.08f, 0.2f, SunUp);
	const float Golden = FMath::SmoothStep(-0.05f, 0.1f, SunUp) * (1.f - FMath::SmoothStep(0.18f, 0.45f, SunUp));
	const float Lum = FMath::Lerp(0.02f, 1.f, Day);
	const float Gust = 1.f + 0.35f * FMath::Sin(Now * 0.43f) * FMath::Sin(Now * 0.17f);

	const FVector SnowWind = FVector(800.f, 250.f, 0.f) * (bSnowStorm ? SnowNow : 0.f);
	const FVector SandWind = FVector(1500.f, 500.f, 0.f) * DustNow;
	const float Squall = FMath::Max(0.35f, Gust + 0.3f * FMath::PerlinNoise1D(Now * 0.8f));
	// the same vector drives the blown particles and whoever stands in them
	StormWind = (SandWind.SizeSquared() > SnowWind.SizeSquared() ? SandWind : SnowWind) * Squall;

	// ------------------------------------------------------------ precipitation
	const FVector Ahead = Eye + FVector(Look.X, Look.Y, 0.f) * 700.f;
	Follow(Rain, Ahead + FVector(0, 0, 300), RainNow > 0.02f);
	SetFall(Rain, FVector(160.f * Gust, 60.f, -1500.f), 0.7f, 60.f, FLinearColor(0.55f, 0.62f, 0.72f) * FMath::Max(Lum, 0.08f), 0.55f * RainNow, 0.f);
	Follow(Snow, Ahead + FVector(0, 0, 200), SnowNow > 0.02f);
	SetFall(Snow, FVector(bSnowStorm ? StormWind.X : 50.f, bSnowStorm ? StormWind.Y : 20.f, bSnowStorm ? -260.f : -110.f),
		bSnowStorm ? 2.6f : 2.2f, bSnowStorm ? 7.f : 2.2f, FLinearColor(0.85f, 0.88f, 0.95f) * FMath::Max(Lum, 0.1f), 0.9f * SnowNow, bSnowStorm ? 20.f : 35.f);
	Follow(Dust, Ahead + FVector(0, 0, 100), DustNow > 0.02f);
	SetFall(Dust, FVector(StormWind.X, StormWind.Y, -30.f), 2.f, 26.f, FLinearColor(0.55f, 0.34f, 0.17f) * FMath::Max(Lum, 0.08f), 0.7f * DustNow, 40.f);
	Follow(Ash, Ahead + FVector(0, 0, 200), AshNow > 0.02f);
	SetFall(Ash, FVector(90.f, 40.f, -70.f), 2.4f, 2.4f, FLinearColor(0.05f, 0.045f, 0.045f), 0.85f * AshNow, 45.f);

	// ------------------------------------------------------------ ground: wet, snow, season
	Wetness = FMath::Clamp(Wetness + DeltaSeconds * (RainNow > 0.1f ? RainNow / 25.f : Clock.Weather == EWeatherType::Sunny ? -1.f / 45.f : -1.f / 120.f), 0.f, 1.f);
	Puddle = FMath::Clamp(Puddle + DeltaSeconds * (RainNow > 0.1f ? RainNow / 90.f : -1.f / (Clock.Weather == EWeatherType::Sunny ? 100.f : 260.f)), 0.f, 1.f);
	const float Base = FMath::Max(Season == ESapienSeason::Winter ? 0.5f : 0.f, Season == ESapienSeason::Summer ? 0.f : 0.45f * High * (Season == ESapienSeason::Winter ? 1.f : 0.3f));
	const float WantCover = SnowNow > 0.1f ? 1.f : Base;
	const float Rate = SnowNow > 0.1f ? SnowNow / (bSnowStorm ? 20.f : 60.f) : Season == ESapienSeason::Summer ? 1.f / 30.f : 1.f / 100.f;
	SnowCover = FMath::FInterpConstantTo(SnowCover, WantCover, DeltaSeconds, Rate);
	if (FCString::Stristr(FCommandLine::Get(), TEXT("SapienWeather=")) || FCString::Stristr(FCommandLine::Get(), TEXT("SapienEvent=")))
	{
		SnowCover = WantCover; // a held state starts settled
		Wetness = WantRain > 0.1f ? 1.f : Wetness;
		Puddle = WantRain > 0.1f ? 1.f : Puddle;
		RainNow = WantRain;
		SnowNow = WantSnow;
		SnowCover = WantSnow > 0.1f ? 1.f : SnowCover;
	}
	// leaves turn and fade back over a minute, not in one frame
	const float WantAutumn = Season == ESapienSeason::Autumn ? 1.f : 0.f;
	AutumnNow = FCString::Stristr(FCommandLine::Get(), TEXT("SapienSeason=")) ? WantAutumn : FMath::FInterpConstantTo(AutumnNow, WantAutumn, DeltaSeconds, 1.f / 60.f);
	const float WantDrought = Event == ESapienEvent::Drought ? 1.f : 0.f;
	DroughtNow = bForcedSky ? WantDrought : FMath::FInterpConstantTo(DroughtNow, WantDrought, DeltaSeconds, 1.f / 25.f);
	if (Params)
	{
		UKismetMaterialLibrary::SetScalarParameterValue(this, Params, TEXT("Wetness"), Wetness);
		UKismetMaterialLibrary::SetScalarParameterValue(this, Params, TEXT("SnowCover"), SnowCover * (1.f - C.Desert));
		UKismetMaterialLibrary::SetScalarParameterValue(this, Params, TEXT("Autumn"), AutumnNow);
		UKismetMaterialLibrary::SetScalarParameterValue(this, Params, TEXT("Puddle"), Puddle * (1.f - 0.9f * C.Desert));
		UKismetMaterialLibrary::SetScalarParameterValue(this, Params, TEXT("Rain"), RainNow);
		UKismetMaterialLibrary::SetScalarParameterValue(this, Params, TEXT("Drought"), DroughtNow);
		UKismetMaterialLibrary::SetScalarParameterValue(this, Params, TEXT("Wind"), bSnowStorm || bSandStorm ? 5.f : bRainW ? 2.2f : 1.f);
	}

	// ------------------------------------------------------------ water level
	const float WantWater = Event == ESapienEvent::Flood ? 130.f : Event == ESapienEvent::Drought ? -75.f : 0.f;
	WaterOffset = FMath::FInterpConstantTo(WaterOffset, WantWater, DeltaSeconds, 8.f);
	for (TActorIterator<ASapienBiomeWorld> It(World); It; ++It) {
		// two tides a day, strongest at full moon
		const float Tide = 3.f * Clock.GetTideLevel() * FMath::Sin(static_cast<float>(Clock.GetDayFraction()) * 4.f * PI);
		It->SetWaterOffset(WaterOffset, Tide);
	}

	// ------------------------------------------------------------ haze and fog
	float Density = 0.022f;
	switch (Clock.Weather)
	{
	case EWeatherType::Sunny:  Density = 0.016f; break;
	case EWeatherType::Cloudy: Density = 0.035f; break;
	case EWeatherType::Overcast: Density = 0.055f; break;
	case EWeatherType::Foggy:  Density = 0.6f;  break;
	default: break;
	}
	// morning mist lies in the forests, the desert air is clearer
	const float Dawn = FMath::Max(0.f, 1.f - FMath::Abs(static_cast<float>(Clock.GetGameHour()) - 7.f) / 2.5f);
	Density *= (1.f + 0.6f * C.Rainforest + Dawn * (0.5f + C.Rainforest)) * (1.f - 0.4f * C.Desert);
	Density = FMath::Max(Density, FMath::Max3(RainNow * 0.09f, SnowNow * (bSnowStorm ? 0.8f : 0.15f), DustNow * 0.45f));
	Density = FMath::Max(Density, AshNow * 0.1f);
	FogNow = FMath::FInterpTo(FogNow, Density, DeltaSeconds, 0.6f);

	FLinearColor FogColor = FMath::Lerp(FLinearColor(0.30f, 0.40f, 0.52f), FLinearColor(0.62f, 0.36f, 0.20f), Golden * 0.7f);
	FogColor = FMath::Lerp(FogColor, FLinearColor(0.34f, 0.36f, 0.39f), FMath::Clamp(FMath::Max(CloudNow, SnowNow), 0.f, 1.f));
	FogColor = FMath::Lerp(FogColor, FLinearColor(0.50f, 0.28f, 0.13f), DustNow);
	FogColor = FMath::Lerp(FogColor, FLinearColor(0.17f, 0.10f, 0.07f), AshNow);
	FogColor = FMath::Lerp(FogColor, FLinearColor(0.60f, 0.46f, 0.28f), DroughtNow * 0.6f);
	FogColor = FMath::Lerp(FogColor, FLinearColor(0.55f, 0.40f, 0.27f), C.Desert * 0.4f);
	FogColor *= Event == ESapienEvent::SolarEclipse ? 0.05f : Lum;
	for (TActorIterator<AExponentialHeightFog> It(World); It; ++It)
	{
		UExponentialHeightFogComponent* Fog = It->GetComponent();
		Fog->SetMobility(EComponentMobility::Movable); // a static fog ignores every change below
		It->SetActorLocation(FVector(Eye.X, Eye.Y, 300.f));
		const bool bHaze = ASapienBiomeWorld::FadeStyle == ASapienBiomeWorld::EFadeStyle::Haze;
		// Haze: thicker air the shorter the render distance, veiling where props drop out.
		static const float Thicken[] = { 1.6f, 1.4f, 1.2f, 1.05f };
		Fog->SetFogDensity(FogNow * (bHaze ? Thicken[ASapienBiomeWorld::GetRenderDistance()] : 1.f));
		Fog->SetFogHeightFalloff(FMath::Lerp(0.09f, 0.04f, FMath::SmoothStep(0.05f, 0.3f, FogNow)));
		Fog->SetFogInscatteringColor(FogColor);
		Fog->SetStartDistance(FMath::Lerp(2500.f, 0.f, FMath::SmoothStep(0.03f, 0.3f, FogNow)));
		Fog->SetFogMaxOpacity(FMath::Lerp(0.72f, 0.98f, FMath::SmoothStep(0.03f, 0.3f, FogNow)));
		Fog->SetFogCutoffDistance(600000.f); // sun, moon and stars lie beyond
		const bool bVolumetric = ASapienBiomeWorld::GetRenderDistance() >= 2;
		Fog->SetVolumetricFog(bVolumetric);
		Fog->SetVolumetricFogDistance(7000.f);
		// cool the low warm sun out of fog and driven snow
		Fog->SetVolumetricFogAlbedo(DustNow > 0.3f ? FColor(190, 118, 58) : Clock.Weather == EWeatherType::Foggy || SnowNow > 0.5f ? FColor(170, 195, 235) : FColor::White);
		Fog->SetVolumetricFogExtinctionScale(FogNow > 0.5f ? 1.8f : 0.8f); // thick fog and blizzards close in
		Fog->SetVolumetricFogScatteringDistribution(0.6f); // forward scattering: light shafts through the trees
	}

	// ------------------------------------------------------------ clouds and lightning
	CloudNow = Clock.Overcast;
	Clouds->SetVisibility(CloudNow > 0.3f && CloudNow < 0.65f && FogNow < 0.2f); // heavier skies are the storm deck alone

	if (FlashLeft > 0.f) FlashLeft -= DeltaSeconds;
	const float Bright = GetFlash();
	Lightning->SetVisibility(Bright > 0.f);
	Lightning->SetIntensity(14.f * Bright);

	// ------------------------------------------------------------ summer heat: shimmer, mirage, glare
	const float Summer = Season == ESapienSeason::Summer ? 1.f : Season == ESapienSeason::Winter ? 0.f : 0.25f;
	const bool bHot = (Clock.Weather == EWeatherType::Sunny || Clock.Weather == EWeatherType::Clear) && Event != ESapienEvent::SolarEclipse && Clock.Overcast < 0.3f;
	const float Noon = FMath::SmoothStep(0.15f, 0.55f, SunUp);
	const float Heat = bHot ? FMath::Clamp(FMath::Max3(Summer, C.Desert * 0.8f, DroughtNow * 1.2f) * (1.f - C.Snow) * Noon * (1.f + 0.6f * C.Desert), 0.f, 1.6f) : 0.f;
	if (HazeMID)
	{
		HazeMID->SetScalarParameterValue(TEXT("Heat"), Heat);
		HazeMID->SetScalarParameterValue(TEXT("Mirage"), Heat * FMath::Clamp(0.25f + C.Desert, 0.f, 1.f));
		Haze->Settings.WeightedBlendables.Array.Reset();
		if (Heat > 0.02f) Haze->Settings.WeightedBlendables.Array.Add(FWeightedBlendable(1.f, HazeMID));
	}
	else Haze->Settings.WeightedBlendables.Array.Reset();
	UpdateGlare(PC, Sky, Clock, Eye, Day);
	Haze->Settings.bOverride_LensFlareIntensity = true;
	Haze->Settings.LensFlareIntensity = 0.6f * Heat;
	Haze->Settings.bOverride_WhiteTemp = Heat > 0.02f;
	Haze->Settings.WhiteTemp = 6500.f + 900.f * FMath::Min(Heat, 1.f);
	// falling ash turns the daylight brown; drought bleaches it
	FLinearColor Tint = FMath::Lerp(FLinearColor::White, FLinearColor(1.0f, 0.74f, 0.56f), AshNow);
	Tint = FMath::Lerp(Tint, FLinearColor(1.08f, 0.98f, 0.82f), DroughtNow);
	Haze->Settings.bOverride_SceneColorTint = true;
	Haze->Settings.SceneColorTint = Tint;

	// ------------------------------------------------------------ eruption
	for (TActorIterator<ASapienBiomeWorld> It(World); It; ++It)
	{
		const float Top = It->GetTerrainHeightAt(VolcanoTop.X, VolcanoTop.Y);
		const FVector Mouth(VolcanoTop.X, VolcanoTop.Y, Top);
		Crater->SetVisibility(AshNow > 0.01f);
		Crater->SetWorldLocation(Mouth + FVector(0, 0, 2500));
		Crater->SetIntensity(AshNow * 3.0e5f * (0.8f + 0.2f * FMath::Sin(Now * 7.f)));
		Follow(Lava, Mouth + FVector(0, 0, 4500), AshNow > 0.02f);
		SetFall(Lava, FVector(250.f, 120.f, 1400.f), 55.f, 140.f, FLinearColor(40.f, 8.f, 0.8f), AshNow, 120.f);
		// a column of rolling puffs: each rises, swells, leans downwind and starts again at the mouth
		const float Yaw = (Eye - Mouth).Rotation().Yaw + 90.f;
		for (int32 i = 0; i < Plume.Num(); ++i)
		{
			const float Age = FMath::Frac(Now / 38.f + static_cast<float>(i) / Plume.Num());
			const float Size = (55.f + 260.f * Age) * FMath::Max(AshNow, 0.05f);
			const FVector At = Mouth + FVector(14000.f * Age * Age + 900.f * FMath::Sin(i * 2.4f), 6000.f * Age * Age + 900.f * FMath::Cos(i * 1.7f), 1500.f + 34000.f * Age);
			Plume[i]->SetVisibility(AshNow > 0.03f);
			Plume[i]->SetWorldLocationAndRotation(At, FRotator(0.f, Yaw, 90.f));
			Plume[i]->SetWorldScale3D(FVector(Size, Size, 1.f));
			if (PlumeMID.IsValidIndex(i) && PlumeMID[i])
			{
				PlumeMID[i]->SetScalarParameterValue(TEXT("Opacity"), AshNow * 0.95f * FMath::Min(1.f, Age * 12.f) * (1.f - FMath::SmoothStep(0.65f, 1.f, Age)));
				PlumeMID[i]->SetScalarParameterValue(TEXT("Heat"), FMath::Square(1.f - FMath::Min(1.f, Age * 3.5f)));
				PlumeMID[i]->SetScalarParameterValue(TEXT("Seed"), i * 3.17f);
				PlumeMID[i]->SetScalarParameterValue(TEXT("Lum"), FMath::Max(Lum, 0.08f));
			}
		}
	}
	// glowing cinders drifting down around the player
	Follow(Cinders, Eye + FVector(Look.X, Look.Y, 0.f) * 600.f + FVector(0, 0, 300), AshNow > 0.05f);
	SetFall(Cinders, FVector(110.f, 50.f, -95.f), 1.6f, 3.f, FLinearColor(9.f, 2.2f, 0.25f), 0.8f * AshNow, 70.f);

	// ------------------------------------------------------------ campfires
	if ((FireScan -= DeltaSeconds) <= 0.f)
	{
		FireScan = 1.5f;
		UpdateFires();
	}
	for (auto& Pair : Fires)
	{
		if (UPointLightComponent* Glow = Pair.Value.Get())
		{
			const float N = FMath::PerlinNoise1D(Now * 6.3f) * 0.6f + FMath::PerlinNoise1D(Now * 17.f) * 0.4f;
			Glow->SetIntensity(9.f * FSapienDisplaySettings::Get().Firelight * (1.f + 0.22f * N));
		}
	}

	// ------------------------------------------------------------ earthquake
	if (const ASapienCharacter* Char = Cast<ASapienCharacter>(PC->GetPawn()))
	{
		if (UCameraComponent* Cam = Char->GetFirstPersonCameraComponent())
		{
			const FVector Shake = Event == ESapienEvent::Earthquake
				? FVector(FMath::PerlinNoise1D(Now * 11.f), FMath::PerlinNoise1D(Now * 13.f + 7.f), FMath::PerlinNoise1D(Now * 17.f + 3.f)) * 7.f
				: Event == ESapienEvent::VolcanoEruption
				? FVector(0.f, FMath::PerlinNoise1D(Now * 9.f), FMath::PerlinNoise1D(Now * 12.f + 5.f)) * 1.6f * AshNow
				: FVector::ZeroVector;
			if (Shake != LastShake) Cam->AddWorldOffset(Shake - LastShake);
			LastShake = Shake;
		}
	}
}

/** Feeds M_Glare: slot 0 is the sun (or the moon at night), slots 1-3 the nearest fires. */
void ASapienWeatherFX::UpdateGlare(APlayerController* PC, const ASapienCelestialSky* Sky, const FSapienClock& Clock, const FVector& Eye, float Day)
{
	if (!GlareMID) return;
	int32 Width = 0, Height = 0;
	PC->GetViewportSize(Width, Height);
	const FSapienDisplaySettings& Display = FSapienDisplaySettings::Get();
	const float Amount = Display.Glare;
	const FVector Look = PC->PlayerCameraManager->GetCameraRotation().Vector();

	GlareMID->SetVectorParameterValue(TEXT("S0"), FLinearColor(0.f, 0.f, 0.f, 0.f));
	int32 Slot = 0;
	auto Put = [&](const FVector& Where, float Strength, const FLinearColor& Color, float Size)
	{
		FVector2D Screen;
		if (Slot > 3 || Strength <= 0.002f || Width <= 0 || Height <= 0 || (Where - Eye).GetSafeNormal().Dot(Look) < 0.25f) return;
		if (!PC->ProjectWorldLocationToScreen(Where, Screen)) return;
		const FVector2D UV(Screen.X / Width, Screen.Y / Height);
		if (UV.X < -0.3f || UV.X > 1.3f || UV.Y < -0.3f || UV.Y > 1.3f) return;
		GlareMID->SetVectorParameterValue(*FString::Printf(TEXT("S%d"), Slot), FLinearColor(UV.X, UV.Y, FVector::Dist(Where, Eye), Strength));
		GlareMID->SetVectorParameterValue(*FString::Printf(TEXT("C%d"), Slot), FLinearColor(Color.R, Color.G, Color.B, Size));
		++Slot;
	};

	// thick air swallows the glare of anything in the sky
	const float Clear = (1.f - 0.85f * CloudNow) * (1.f - FMath::Clamp(FogNow * 1.6f, 0.f, 0.9f)) * (1.f - 0.8f * DustNow);
	if (Sky && Clock.CurrentEvent != ESapienEvent::SolarEclipse)
	{
		const FVector Sun = Sky->GetSunDirection();
		const FVector Moon = Sky->GetMoonDirection();
		if (Sun.Z > -0.03f)
		{
			const float High = FMath::SmoothStep(0.05f, 0.4f, static_cast<float>(Sun.Z));
			const FLinearColor Warm = FMath::Lerp(FLinearColor(1.f, 0.55f, 0.22f), FLinearColor(1.f, 0.93f, 0.80f), High);
			Put(Eye + Sun * 340000.f, FMath::SmoothStep(-0.03f, 0.08f, static_cast<float>(Sun.Z)) * Clear * 0.9f * Display.SunGlare, Warm, 1.f);
		}
		else if (Moon.Z > 0.f)
		{
			const float Lit = 0.5f * (1.f - FMath::Cos(Clock.GetMoonPhaseFraction() * 2.f * PI));
			Put(Eye + Moon * 300000.f, Lit * Clear * 0.22f * (1.f - Day) * Display.MoonGlare, FLinearColor(0.62f, 0.74f, 1.f), 0.6f);
		}
	}
	Slot = FMath::Max(Slot, 1); // ghosts belong to the sky source only
	TArray<FVector> Flames;
	for (auto& Pair : Fires)
	{
		if (Pair.Key.IsValid() && Pair.Value.IsValid() && Pair.Value->IsVisible())
		{
			const FVector Flame = Pair.Key->GetActorLocation() + FVector(0.f, 0.f, 45.f);
			if (FVector::DistSquared(Flame, Eye) < FMath::Square(6000.f)) Flames.Add(Flame);
		}
	}
	Flames.Sort([&Eye](const FVector& A, const FVector& B) { return FVector::DistSquared(A, Eye) < FVector::DistSquared(B, Eye); });
	const float Flicker = 1.f + 0.18f * FMath::PerlinNoise1D(GetWorld()->GetTimeSeconds() * 7.f);
	for (const FVector& Flame : Flames)
	{
		const float Size = FMath::Clamp(320.f / FVector::Dist(Flame, Eye), 0.12f, 1.1f);
		Put(Flame, FMath::Lerp(0.20f, 0.06f, Day) * Flicker, FLinearColor(1.f, 0.46f, 0.12f), Size);
	}
	// empty the slots nobody took
	for (int32 i = Slot; i < 4; ++i)
	{
		GlareMID->SetVectorParameterValue(*FString::Printf(TEXT("S%d"), i), FLinearColor(0.f, 0.f, 0.f, 0.f));
	}
	GlareMID->SetScalarParameterValue(TEXT("Amount"), Amount);
	GlareMID->SetScalarParameterValue(TEXT("Dust"), DustNow);
	GlareMID->SetScalarParameterValue(TEXT("DustLum"), FMath::Lerp(0.05f, 1.f, Day));
	Haze->Settings.WeightedBlendables.Array.Add(FWeightedBlendable(1.f, GlareMID));
}
