#include "World/SapienCelestialSky.h"
#include "World/SapienClockSubsystem.h"
#include "World/SapienBiomeWorld.h"
#include "SapienCharacter.h"
#include "UI/SapienDisplaySettings.h"
#include "Camera/CameraComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Engine/ExponentialHeightFog.h"
#include "Components/PostProcessComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/SkyLight.h"
#include "World/SapienTerrainGen.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "UObject/ConstructorHelpers.h"
#include "UnrealClient.h"
#include "TimerManager.h"
#include "Misc/CommandLine.h"
#include "Misc/Paths.h"
#include "HAL/FileManager.h"

ASapienCelestialSky::ASapienCelestialSky()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bTickEvenWhenPaused = true; // picture settings preview live in the pause menu
	// Tick after camera/pawn movement so sky bodies have 0.000 deg parallax at any camera height!
	PrimaryActorTick.TickGroup = TG_PostUpdateWork;

	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("CelestialRoot"));
	RootComponent = Root;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> SphereFinder(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> PlaneFinder(TEXT("/Engine/BasicShapes/Plane.Plane"));

	StarDomeComp = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("StarDome"));
	StarDomeComp->SetupAttachment(Root);
	StarDomeComp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	StarDomeComp->SetCastShadow(false);
	StarDomeComp->SetRelativeScale3D(FVector(9600.f)); // 480,000 cm radius, beyond the far shore

	// Crisp ~2.15 deg Sun disc (13% tighter for AAA realism) & matched ~2.45 deg Moon disc
	SunMeshComp = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("SunSphere"));
	SunMeshComp->SetupAttachment(Root);
	SunMeshComp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SunMeshComp->SetCastShadow(false);
	SunMeshComp->SetRelativeScale3D(FVector(134.f));

	MoonMeshComp = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("MoonSphere"));
	MoonMeshComp->SetupAttachment(Root);
	MoonMeshComp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	MoonMeshComp->SetCastShadow(false);
	MoonMeshComp->SetRelativeScale3D(FVector(140.f)); // at 328,000 cm -> 2.45 deg

	MoonHaloComp = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("MoonHalo"));
	MoonHaloComp->SetupAttachment(Root);
	MoonHaloComp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	MoonHaloComp->SetCastShadow(false);
	MoonHaloComp->SetRelativeScale3D(FVector(580.f));

	CoronaPlaneComp = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("SolarCorona"));
	CoronaPlaneComp->SetupAttachment(Root);
	CoronaPlaneComp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	CoronaPlaneComp->SetCastShadow(false);
	CoronaPlaneComp->SetRelativeScale3D(FVector(720.f)); // r_limb=0.200 -> exact fit around 36.1 Moon disc!

	RaysComp = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("SolarRays"));
	RaysComp->SetupAttachment(Root);
	RaysComp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	RaysComp->SetCastShadow(false);
	RaysComp->SetRelativeScale3D(FVector(1150.f));
	RaysComp->SetVisibility(false);
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> RaysFinder(TEXT("/Game/Environment/Weather/M_CoronaRays.M_CoronaRays"));
	if (PlaneFinder.Succeeded()) RaysComp->SetStaticMesh(PlaneFinder.Object);
	if (RaysFinder.Succeeded()) RaysComp->SetMaterial(0, RaysFinder.Object);

	if (SphereFinder.Succeeded())
	{
		StarDomeComp->SetStaticMesh(SphereFinder.Object);
		SunMeshComp->SetStaticMesh(SphereFinder.Object);
		MoonMeshComp->SetStaticMesh(SphereFinder.Object);
	}
	if (PlaneFinder.Succeeded())
	{
		CoronaPlaneComp->SetStaticMesh(PlaneFinder.Object);
		MoonHaloComp->SetStaticMesh(PlaneFinder.Object);
	}

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> SunMatFinder(TEXT("/Game/Environment/Sky/M_Celestial_Sun.M_Celestial_Sun"));
	if (SunMatFinder.Succeeded()) SunMeshComp->SetMaterial(0, SunMatFinder.Object);

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> MoonMatFinder(TEXT("/Game/Environment/Sky/M_Celestial_Moon.M_Celestial_Moon"));
	if (MoonMatFinder.Succeeded()) MoonMeshComp->SetMaterial(0, MoonMatFinder.Object);

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> HaloMatFinder(TEXT("/Game/Environment/Sky/M_Celestial_MoonHalo.M_Celestial_MoonHalo"));
	if (HaloMatFinder.Succeeded()) MoonHaloComp->SetMaterial(0, HaloMatFinder.Object);

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> StarMatFinder(TEXT("/Game/Environment/Sky/M_Celestial_StarDome.M_Celestial_StarDome"));
	if (StarMatFinder.Succeeded()) StarDomeComp->SetMaterial(0, StarMatFinder.Object);

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> CoronaMatFinder(TEXT("/Game/Environment/Sky/M_Celestial_Corona.M_Celestial_Corona"));
	if (CoronaMatFinder.Succeeded()) CoronaPlaneComp->SetMaterial(0, CoronaMatFinder.Object);

	MoonLightComp = CreateDefaultSubobject<UDirectionalLightComponent>(TEXT("MoonDirectionalLight"));
	MoonLightComp->SetupAttachment(Root);
	// The root follows the camera. A directional light has no position, so do not move it.
	MoonLightComp->SetUsingAbsoluteLocation(true);
	MoonLightComp->SetIntensity(0.f);
	MoonLightComp->SetLightColor(FLinearColor(0.55f, 0.65f, 1.0f));
	MoonLightComp->SetCastShadows(true);
	MoonLightComp->SetAtmosphereSunLight(false);

	ExposurePPComp = CreateDefaultSubobject<UPostProcessComponent>(TEXT("SkyExposurePP"));
	ExposurePPComp->SetupAttachment(Root);
	ExposurePPComp->bUnbound = true;
	ExposurePPComp->Priority = 10.f;
	ExposurePPComp->Settings.bOverride_AutoExposureMethod = true;
	ExposurePPComp->Settings.AutoExposureMethod = AEM_Histogram;
	ExposurePPComp->Settings.bOverride_AutoExposureMinBrightness = true;
	ExposurePPComp->Settings.bOverride_AutoExposureMaxBrightness = true;
	ExposurePPComp->Settings.bOverride_AutoExposureBias = true;
	ExposurePPComp->Settings.AutoExposureMinBrightness = 1.0f;
	ExposurePPComp->Settings.AutoExposureMaxBrightness = 1.0f;
	ExposurePPComp->Settings.AutoExposureBias = 0.0f;
	ExposurePPComp->Settings.bOverride_BloomIntensity = true;
	ExposurePPComp->Settings.BloomIntensity = 0.35f;
	ExposurePPComp->Settings.bOverride_MotionBlurAmount = true;
	ExposurePPComp->Settings.MotionBlurAmount = 0.0f;

	// Soft, natural shadows: eyes adapt locally, leaves and crevices get some sky light, blacks are not crushed.
	FPostProcessSettings& PP = ExposurePPComp->Settings;
	PP.bOverride_IndirectLightingIntensity = true;           PP.IndirectLightingIntensity = 1.8f;
	PP.bOverride_LumenSkylightLeaking = true;                PP.LumenSkylightLeaking = 0.12f; // keeps deep forest shade readable
	PP.bOverride_LocalExposureShadowContrastScale = true;    PP.LocalExposureShadowContrastScale = 0.55f;
	PP.bOverride_LocalExposureHighlightContrastScale = true; PP.LocalExposureHighlightContrastScale = 0.85f;
	PP.bOverride_LocalExposureDetailStrength = true;         PP.LocalExposureDetailStrength = 1.1f;
	PP.bOverride_LumenSkylightLeaking = true;                PP.LumenSkylightLeaking = 0.12f;
	PP.bOverride_FilmToe = true;                             PP.FilmToe = 0.40f;
}

void ASapienCelestialSky::BeginPlay()
{
	Super::BeginPlay();

	if (UMaterialInterface* M = SunMeshComp->GetMaterial(0)) SunMID = SunMeshComp->CreateDynamicMaterialInstance(0, M);
	if (UMaterialInterface* M = MoonMeshComp->GetMaterial(0)) MoonMID = MoonMeshComp->CreateDynamicMaterialInstance(0, M);
	if (UMaterialInterface* M = MoonHaloComp->GetMaterial(0)) MoonHaloMID = MoonHaloComp->CreateDynamicMaterialInstance(0, M);
	if (UMaterialInterface* M = StarDomeComp->GetMaterial(0)) StarMID = StarDomeComp->CreateDynamicMaterialInstance(0, M);
	if (UMaterialInterface* M = CoronaPlaneComp->GetMaterial(0)) CoronaMID = CoronaPlaneComp->CreateDynamicMaterialInstance(0, M);

	if (UMaterialInterface* M = RaysComp->GetMaterial(0)) RaysMID = RaysComp->CreateDynamicMaterialInstance(0, M);

	{
		TActorIterator<ADirectionalLight> It(GetWorld());
		if (It)
		{
			LevelSunLight = *It;
			if (UDirectionalLightComponent* DLC = Cast<UDirectionalLightComponent>(It->GetLightComponent()))
			{
				DLC->SetMobility(EComponentMobility::Movable);
				DLC->SetAtmosphereSunLight(true);
				// Disable duplicate SkyAtmosphere built-in sun disc so SunMeshComp is the single exact sun disc!
				DLC->SetAtmosphereSunDiskColorScale(FLinearColor::Black);
				DLC->bEnableLightShaftOcclusion = true;
				DLC->bEnableLightShaftBloom = true;
				DLC->BloomScale = 0.22f;
				DLC->LightSourceAngle = 1.2f;       // a little wider than the real sun, for soft shadow edges
				DLC->ContactShadowLength = 0.015f;  // short screen-space shadows seat grass and stones
			}
		}
	}
	{
		TActorIterator<ASkyLight> It(GetWorld());
		if (It)
		{
			LevelSkyLight = *It;
			if (USkyLightComponent* SLC = It->GetLightComponent())
			{
				SLC->SetMobility(EComponentMobility::Movable);
				SLC->bRealTimeCapture = true;
				SLC->bLowerHemisphereIsBlack = false;
				SLC->SetLowerHemisphereColor(FLinearColor(0.05f, 0.07f, 0.12f, 1.f));
			}
		}
	}
	// Aerial perspective: distant land fades towards the sky colour.
	if (TActorIterator<ASkyAtmosphere> It{ GetWorld() })
	{
		if (USkyAtmosphereComponent* Air = It->GetComponent())
		{
			Air->SetAerialPespectiveViewDistanceScale(1.6f);
		}
	}
	// Height fog and haze follow the weather: see ASapienWeatherFX.

	UpdateCelestialBodies(0.f);

	if (FParse::Param(FCommandLine::Get(), TEXT("SapienSkyAudit")))
	{
		StartSkyAuditSweep();
	}
}

void ASapienCelestialSky::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	UpdateCelestialBodies(DeltaSeconds);
}

void ASapienCelestialSky::UpdateCelestialBodies(float DeltaSeconds)
{
	UWorld* World = GetWorld();
	if (!World) return;

	const USapienClockSubsystem* ClockSub = World->GetSubsystem<USapienClockSubsystem>();
	if (!ClockSub) return;
	const FSapienClock& Clock = ClockSub->Clock;

	// Lock sky root to FULL 3D CameraLocation (X, Y, Z) -> ZERO parallax at any ridge elevation!
	FVector AnchorLoc = FVector::ZeroVector;
	if (APlayerController* PC = World->GetFirstPlayerController())
	{
		if (PC->PlayerCameraManager)
		{
			AnchorLoc = PC->PlayerCameraManager->GetCameraLocation();
		}
		else if (APawn* Pawn = PC->GetPawn())
		{
			AnchorLoc = Pawn->GetActorLocation();
		}
	}
	SetActorLocation(AnchorLoc);

	// 1. REAL ORBITAL SUN POSITION
	const float DayFrac = static_cast<float>(Clock.GetDayFraction());
	const float SunAngle = DayFrac * 2.f * PI;
	float SeasonTiltDeg = 24.f;
	switch (Clock.GetSeason())
	{
	case ESapienSeason::Summer: SeasonTiltDeg = 12.f; break;
	case ESapienSeason::Winter: SeasonTiltDeg = 38.f; break;
	default:                    SeasonTiltDeg = 24.f; break;
	}
	const float TiltRad = FMath::DegreesToRadians(SeasonTiltDeg);

	CurrentSunDir = FVector(
		FMath::Sin(SunAngle) * FMath::Sin(TiltRad),
		FMath::Cos(SunAngle),
		FMath::Sin(SunAngle) * FMath::Cos(TiltRad)).GetSafeNormal();

	// 2. REAL ORBITAL MOON POSITION & SINGLE-ANGLE PHASE (Phi = 0 New, 90 First Qtr, 180 Full, 270 Last Qtr)
	const float PhaseFrac = static_cast<float>(Clock.GetMoonPhaseFraction());
	const float PhaseRad = bAuditOverrideActive ? FMath::DegreesToRadians(AuditPhaseDeg) : (PhaseFrac * 2.f * PI);
	const float MoonOrbitAngle = SunAngle - PhaseRad;
	const float MoonInclRad = FMath::DegreesToRadians(5.14f);

	if (bAuditOverrideActive && bAuditPinMoonSky)
	{
		const float El = FMath::DegreesToRadians(AuditMoonElevDeg);
		const float Az = FMath::DegreesToRadians(AuditMoonAzimDeg);
		CurrentMoonDir = FVector(FMath::Cos(El) * FMath::Cos(Az), FMath::Cos(El) * FMath::Sin(Az), FMath::Sin(El)).GetSafeNormal();
	}
	else
	{
		CurrentMoonDir = FVector(
			FMath::Sin(MoonOrbitAngle) * FMath::Sin(TiltRad + MoonInclRad),
			FMath::Cos(MoonOrbitAngle),
			FMath::Sin(MoonOrbitAngle) * FMath::Cos(TiltRad + MoonInclRad)).GetSafeNormal();
	}

	const bool bSolarEclipse = (Clock.CurrentEvent == ESapienEvent::SolarEclipse);
	const bool bLunarEclipse = (Clock.CurrentEvent == ESapienEvent::LunarEclipse);

	if (bSolarEclipse)
	{
		if (bAuditOverrideActive)
		{
			const float El = FMath::DegreesToRadians(26.f);
			const float Az = FMath::DegreesToRadians(15.f);
			CurrentSunDir = FVector(FMath::Cos(El) * FMath::Cos(Az), FMath::Cos(El) * FMath::Sin(Az), FMath::Sin(El)).GetSafeNormal();
		}
		CurrentMoonDir = CurrentSunDir;
	}
	else if (bLunarEclipse && !bAuditPinMoonSky)
	{
		CurrentMoonDir = -CurrentSunDir;
	}

	constexpr float SunOrbitRadiusCm  = 360000.f;
	constexpr float MoonOrbitRadiusCm = 328000.f;

	SunMeshComp->SetRelativeLocation(CurrentSunDir * SunOrbitRadiusCm);
	MoonMeshComp->SetRelativeLocation(CurrentMoonDir * MoonOrbitRadiusCm);

	// Matched 2.45 deg angular diameter; Moon = 1.03x Sun during Solar Eclipse Totality!
	MoonMeshComp->SetRelativeScale3D(FVector(bSolarEclipse ? 144.4f : 140.f));
	MoonMeshComp->SetRelativeRotation((-CurrentMoonDir).Rotation());

	const float SunElev = static_cast<float>(CurrentSunDir.Z);
	const float MoonElev = static_cast<float>(CurrentMoonDir.Z);
	const float DayFactor = FMath::SmoothStep(-0.10f, 0.20f, SunElev);
	const float IllumFrac = bLunarEclipse ? 1.0f : (0.5f * (1.f - FMath::Cos(PhaseRad)));

	const bool bHideDayNewMoon = (!bSolarEclipse && DayFactor > 0.25f && IllumFrac < 0.08f);
	const bool bShowMoon = !bHideDayNewMoon && (MoonElev > -0.05f || bSolarEclipse);
	MoonMeshComp->SetVisibility(bShowMoon);

	// Atmospheric Moon Halo billboard behind Moon
	MoonHaloComp->SetRelativeLocation(CurrentMoonDir * (MoonOrbitRadiusCm + 7200.f));
	MoonHaloComp->SetRelativeRotation(FRotationMatrix::MakeFromZ(-CurrentMoonDir).Rotator());
	const bool bShowHalo = bShowMoon && !bSolarEclipse && IllumFrac > 0.05f;
	MoonHaloComp->SetVisibility(bShowHalo);
	if (MoonHaloMID)
	{
		const float HaloVis = (1.f - DayFactor * 0.85f) * FMath::Clamp(MoonElev * 3.f, 0.f, 1.f);
		MoonHaloMID->SetVectorParameterValue(TEXT("HaloColor"), bLunarEclipse ? FLinearColor(0.85f, 0.22f, 0.08f, 1.f) : FLinearColor(0.68f, 0.80f, 1.0f, 1.f));
		MoonHaloMID->SetScalarParameterValue(TEXT("HaloIntensity"), bShowHalo ? (0.38f * FMath::Pow(IllumFrac, 0.85f) * HaloVis) : 0.f);
	}

	// Solar Corona billboard centered behind pitch-black Moon (crisp asymmetric r^-3 streamers, zero interior leak!)
	CoronaPlaneComp->SetRelativeLocation(CurrentSunDir * (MoonOrbitRadiusCm + 8800.f));
	CoronaPlaneComp->SetRelativeRotation(FRotationMatrix::MakeFromZ(-CurrentSunDir).Rotator());
	CoronaPlaneComp->SetVisibility(bSolarEclipse);
	if (CoronaMID)
	{
		const float T = World->GetTimeSeconds();
		const float Breathe = 1.f + 0.14f * FMath::PerlinNoise1D(T * 0.9f) + 0.07f * FMath::PerlinNoise1D(T * 4.3f);
		CoronaMID->SetScalarParameterValue(TEXT("CoronaIntensity"), bSolarEclipse ? 2.45f * Breathe : 0.f);
	}
	RaysComp->SetRelativeLocation(CurrentSunDir * (MoonOrbitRadiusCm + 8000.f));
	RaysComp->SetRelativeRotation(FRotationMatrix::MakeFromZ(-CurrentSunDir).Rotator());
	RaysComp->SetVisibility(bSolarEclipse);
	if (RaysMID) RaysMID->SetScalarParameterValue(TEXT("Amount"), bSolarEclipse ? 1.f : 0.f);
	const float WantCover = bSolarEclipse ? 1.f : 0.f;
	SolarCover = SolarCover < 0.f || bAuditOverrideActive ? WantCover : FMath::FInterpConstantTo(SolarCover, WantCover, DeltaSeconds, 1.f / 5.f);

	// Hide Sun photosphere completely during Totality!
	SunMeshComp->SetVisibility(!bSolarEclipse && SunElev > -0.05f);

	// 3. NORTHERN-HEMISPHERE SINGLE-ANGLE PHASE SHADING
	// In UE5 left-handed coords (+X Forward, +Y Right, +Z Up):
	// V = -CurrentMoonDir (Moon -> Camera). Looking toward Moon (+CurrentMoonDir), screen-right is Cross(V, Up)!
	// Phi=90 (First Quarter) -> S = +R (RIGHT half lit!). Phi=270 (Last Quarter) -> S = -R (LEFT half lit!).
	if (MoonMID)
	{
		const FVector V = -CurrentMoonDir;
		FVector R = FVector::CrossProduct(V, FVector::UpVector).GetSafeNormal();
		if (R.IsNearlyZero()) R = FVector::RightVector;
		const FVector PhaseLightDir = (FMath::Sin(PhaseRad) * R - FMath::Cos(PhaseRad) * V).GetSafeNormal();

		MoonMID->SetVectorParameterValue(TEXT("SunDirWorld"), FLinearColor(PhaseLightDir.X, PhaseLightDir.Y, PhaseLightDir.Z, 0.f));

		if (bSolarEclipse)
		{
			MoonMID->SetVectorParameterValue(TEXT("MoonTint"), FLinearColor(0.005f, 0.005f, 0.008f, 1.f));
			MoonMID->SetScalarParameterValue(TEXT("Earthshine"), 0.0f);
			MoonMID->SetScalarParameterValue(TEXT("MoonEmissive"), 0.002f);
			MoonMID->SetScalarParameterValue(TEXT("UmbraAmount"), 0.0f);
		}
		else if (bLunarEclipse)
		{
			MoonMID->SetVectorParameterValue(TEXT("SunDirWorld"), FLinearColor(V.X, V.Y, V.Z, 0.f));
			MoonMID->SetVectorParameterValue(TEXT("MoonTint"), FLinearColor(0.95f, 0.95f, 0.94f, 1.f));
			MoonMID->SetScalarParameterValue(TEXT("Earthshine"), 0.015f);
			MoonMID->SetScalarParameterValue(TEXT("MoonEmissive"), 0.95f);
			MoonMID->SetScalarParameterValue(TEXT("UmbraAmount"), 1.0f);
			const FVector UAxis = (R * 0.65f + FVector::UpVector * 0.76f).GetSafeNormal();
			MoonMID->SetVectorParameterValue(TEXT("UmbraAxis"), FLinearColor(UAxis.X, UAxis.Y, UAxis.Z, 0.f));
		}
		else
		{
			MoonMID->SetVectorParameterValue(TEXT("MoonTint"), FLinearColor(0.97f, 0.97f, 0.95f, 1.f));
			const float Seen = FMath::SmoothStep(0.005f, 0.12f, IllumFrac);
			MoonMID->SetScalarParameterValue(TEXT("Earthshine"), 0.028f * Seen);
			MoonMID->SetScalarParameterValue(TEXT("MoonEmissive"), 1.04f * Seen);
			MoonMID->SetScalarParameterValue(TEXT("UmbraAmount"), 0.0f);
		}
	}

	// Turn the lights every frame. Stepping them saved shadow cache work but made every shadow jump.
	ShadowSunDir = CurrentSunDir;
	ShadowMoonDir = CurrentMoonDir;

	// 4. SUN DISC + DIRECTIONAL LIGHT (single disc, 0.000 deg offset, zero totality leak!)
	const float WeatherDim = FMath::Lerp(1.f, 0.05f, FMath::Pow(Clock.Overcast, 0.8f)); // a storm deck swallows the sun and its hard shadows
	const float GoldenFactor = FMath::SmoothStep(-0.04f, 0.14f, SunElev) * (1.f - FMath::SmoothStep(0.20f, 0.42f, SunElev));

	if (SunMID)
	{
		const FLinearColor GoldenCol(1.0f, 0.56f, 0.20f, 1.f);
		const FLinearColor NoonCol(1.0f, 0.96f, 0.86f, 1.f);
		const FLinearColor SunCol = FMath::Lerp(GoldenCol, NoonCol, FMath::SmoothStep(0.05f, 0.35f, SunElev));
		SunMID->SetVectorParameterValue(TEXT("SunColor"), SunCol);
		SunMID->SetScalarParameterValue(TEXT("SunIntensity"), FMath::Lerp(8.5f, 16.0f, DayFactor) * WeatherDim);
	}

	if (ADirectionalLight* SunActor = LevelSunLight.Get())
	{
		if (UDirectionalLightComponent* DLC = Cast<UDirectionalLightComponent>(SunActor->GetLightComponent()))
		{
			SunActor->SetActorRotation((-ShadowSunDir).Rotation());
			DLC->SetAtmosphereSunDiskColorScale(FLinearColor::Black);
			DLC->SetAtmosphereSunLight(SolarCover < 0.99f);
			// wider source when low or behind cloud: longer, softer penumbrae
			DLC->SetLightSourceAngle(1.8f + 1.4f * GoldenFactor + 7.f * Clock.Overcast);
			const FLinearColor WarmHorizon(1.0f, 0.58f, 0.26f, 1.f);
			const FLinearColor CrispDay(1.0f, 0.96f, 0.89f, 1.f);
			DLC->SetLightColor(FMath::Lerp(WarmHorizon, CrispDay, FMath::SmoothStep(0.06f, 0.36f, SunElev)));
			DLC->SetIntensity((1.f - SolarCover) * 9.5f * FMath::Max(DayFactor, GoldenFactor * 0.65f) * FMath::SmoothStep(-0.07f, 0.01f, SunElev) * WeatherDim);
			DLC->BloomScale = FMath::Lerp(0.18f, 0.44f, GoldenFactor);
			DLC->SetCastShadows(DLC->Intensity > 0.01f); // no shadow pass for a dark light
		}
	}

	// 5. REAL MOONLIGHT DIRECTIONAL LIGHT (strictly phase-symmetric between waxing & waning!)
	if (MoonLightComp)
	{
		const float MoonAbove = FMath::SmoothStep(-0.04f, 0.16f, MoonElev);
		const float NightFactor = 1.f - DayFactor;
		// Lux follows the lit fraction continuously: nothing from a new moon, and no floor or step.
		const float PhaseLux = bLunarEclipse ? 0.22f : 2.9f * FMath::Pow(IllumFrac, 1.6f);
		const float MoonLux = PhaseLux * MoonAbove * NightFactor * WeatherDim * (1.f - SolarCover);
		// Starlight and airglow are always there; one light carries both, so blend colour and direction by share.
		const float StarLux = 0.07f * NightFactor * NightFactor * FMath::Max(WeatherDim, 0.3f) * (1.f - SolarCover);
		const float Total = MoonLux + StarLux;
		const float Share = Total > KINDA_SMALL_NUMBER ? MoonLux / Total : 0.f;
		const FVector StarDir = FRotator(55.f, 210.f, 0.f).Vector();
		const FVector Dir = FMath::Lerp(StarDir, ShadowMoonDir, FMath::SmoothStep(0.f, 1.f, Share)).GetSafeNormal(KINDA_SMALL_NUMBER, StarDir);
		MoonLightComp->SetWorldRotation((-Dir).Rotation());
		const FLinearColor MoonCol = bLunarEclipse ? FLinearColor(0.85f, 0.24f, 0.09f) : FLinearColor(0.55f, 0.65f, 1.0f);
		MoonLightComp->SetLightColor(FMath::Lerp(FLinearColor(0.45f, 0.55f, 0.85f), MoonCol, Share));
		MoonLightComp->SetLightSourceAngle(2.2f);
		MoonLightComp->SetIntensity(Total);
		MoonLightComp->SetVisibility(Total > 0.004f); // by day the moon costs nothing
	}

	// 6. CONTINUOUS DOUBLE-PRECISION SIDEREAL STAR ROTATION (15.041 deg/hr around 36 deg celestial pole, zero midnight jump!)
	const float SiderealDeg = static_cast<float>(FMath::Fmod((Clock.Elapsed / FSapienClock::DaySeconds) * 360.9856, 360.0));
	// Rotate StarDome around a 36 deg latitude celestial pole!
	const FQuat PoleTilt = FQuat(FVector::RightVector, FMath::DegreesToRadians(54.f));
	const FQuat SiderealSpin = FQuat(FVector::UpVector, FMath::DegreesToRadians(SiderealDeg));
	StarDomeComp->SetRelativeRotation((PoleTilt * SiderealSpin).Rotator());

	// Twilight factor peaks cleanly during Civil/Nautical Twilight (Sun between -14 deg and +2 deg -> 18:36 Blue Hour & 04:45 Dawn!)
	const float TwilightFactor = FMath::SmoothStep(-0.26f, -0.09f, SunElev) * (1.f - FMath::SmoothStep(-0.01f, 0.10f, SunElev));

	if (StarMID)
	{
		const float Dusk = FMath::SmoothStep(-0.20f, -0.02f, SunElev) * (1.f - FMath::SmoothStep(0.05f, 0.32f, SunElev));
		const float Clear = Clock.BlocksDirectSun() ? 0.25f : 1.f;
		StarMID->SetVectorParameterValue(TEXT("SunDirWorld"), FLinearColor(CurrentSunDir.X, CurrentSunDir.Y, CurrentSunDir.Z, 0.f));
		StarMID->SetVectorParameterValue(TEXT("SunGlowColor"), FLinearColor(0.85f, 0.34f, 0.09f) * (Dusk * Clear));
	}
	if (StarMID)
	{
		const float NightStars = 1.f - FMath::SmoothStep(-0.22f, -0.01f, SunElev);
		const float EclipseStars = bSolarEclipse ? 0.45f : 0.f;
		const float MoonWash = FMath::Lerp(1.0f, 0.12f, IllumFrac * FMath::Clamp(MoonElev * 3.5f, 0.f, 1.f));
		const float WeatherVis = FMath::Lerp(1.f, 0.04f, FMath::SmoothStep(0.05f, 0.85f, Clock.Overcast)) * (Clock.Weather == EWeatherType::Foggy ? 0.3f : 1.f);
		StarMID->SetScalarParameterValue(TEXT("StarIntensity"), FMath::Max(NightStars * MoonWash, EclipseStars) * WeatherVis * 1.48f);

		if (bSolarEclipse)
		{
			StarMID->SetVectorParameterValue(TEXT("HorizonGlowColor"), FLinearColor(0.46f, 0.17f, 0.045f, 1.f));
			StarMID->SetVectorParameterValue(TEXT("ZenithGlowColor"),  FLinearColor(0.025f, 0.044f, 0.115f, 1.f));
		}
		else
		{
			const float NVis = 1.f - DayFactor;
			const float HScale = NVis * (0.75f + 0.50f * IllumFrac);
			// Blend Midnight cool-navy horizon with warm-peach/cobalt Blue-Hour & Dawn Twilight!
			const bool bIsDusk = (DayFrac > 0.45f && DayFrac < 0.72f);
			const FLinearColor TwiHoriz = bIsDusk ? FLinearColor(0.32f, 0.15f, 0.16f, 1.f) : FLinearColor(0.26f, 0.17f, 0.14f, 1.f);
			const FLinearColor TwiZenith = FLinearColor(0.032f, 0.058f, 0.145f, 1.f);
			const FLinearColor MidHoriz(0.008f * HScale, 0.015f * HScale, 0.033f * HScale, 1.f);
			const FLinearColor MidZenith(0.0008f * NVis, 0.0016f * NVis, 0.0050f * NVis, 1.f);

			StarMID->SetVectorParameterValue(TEXT("HorizonGlowColor"), FMath::Lerp(MidHoriz, TwiHoriz, TwilightFactor));
			StarMID->SetVectorParameterValue(TEXT("ZenithGlowColor"),  FMath::Lerp(MidZenith, TwiZenith, TwilightFactor));
		}
	}

	// 7. NAVIGABLE NIGHT + RECOVERED GOLDEN HOUR + TWILIGHT SKYLIGHT & LOCKED REGIME EXPOSURE
	if (ASkyLight* Sky = LevelSkyLight.Get())
	{
		if (USkyLightComponent* SLC = Sky->GetLightComponent())
		{
			if (SolarCover > 0.99f)
			{
				SLC->SetIntensity(0.42f);
				SLC->SetLightColor(FLinearColor(0.28f, 0.42f, 0.78f));
				SLC->SetLowerHemisphereColor(FLinearColor(0.08f, 0.06f, 0.09f, 1.f));
			}
			else
			{
				const float MoonUp = FMath::SmoothStep(-0.04f, 0.16f, MoonElev);
				const float NightSkyInt = bLunarEclipse ? 0.32f : (0.09f + 0.81f * IllumFrac * MoonUp + 0.45f * TwilightFactor);
				const float DaySkyInt = FMath::Lerp(1.6f, 2.5f, GoldenFactor); // more sky fill: gentler shadows
				SLC->SetIntensity(FMath::Lerp(FMath::Lerp(NightSkyInt, DaySkyInt, DayFactor), 0.42f, SolarCover));
				const FLinearColor NightSkyCol = bLunarEclipse ? FLinearColor(0.55f, 0.24f, 0.18f)
					: FMath::Lerp(FLinearColor(0.36f, 0.52f, 0.88f), FLinearColor(0.50f, 0.58f, 0.90f), TwilightFactor);
				const FLinearColor DaySkyCol = FMath::Lerp(FLinearColor::White, FLinearColor(0.78f, 0.86f, 1.0f), GoldenFactor);
				SLC->SetLightColor(FMath::Lerp(FMath::Lerp(NightSkyCol, DaySkyCol, DayFactor), FLinearColor(0.62f, 0.70f, 0.82f), Clock.Overcast * 0.8f));
				const FLinearColor NightBounce = FLinearColor(0.065f, 0.090f, 0.150f, 1.f);
				const FLinearColor GoldenBounce = FLinearColor(0.24f, 0.22f, 0.24f, 1.f); // Subtle cool shadow + warm atmospheric perspective!
				SLC->SetLowerHemisphereColor(FMath::Lerp(NightBounce, FMath::Lerp(FLinearColor(0.18f, 0.16f, 0.14f, 1.f), GoldenBounce, GoldenFactor), DayFactor));
			}
		}
	}

	if (ExposurePPComp)
	{
		float TargetBias = 0.0f;
		if (SolarCover > 0.99f)
		{
			TargetBias = 0.30f; // Crisp dark totality silhouette + readable twilight terrain!
		}
		else
		{
			const float NightBias = bLunarEclipse ? 0.9f : FMath::Lerp(-0.5f, 1.15f, IllumFrac * FMath::SmoothStep(-0.04f, 0.16f, MoonElev)); // a moonless night stays dark
			const float DayBias = FMath::Lerp(0.15f, 0.9f, GoldenFactor);
			TargetBias = FMath::Lerp(FMath::Lerp(NightBias, DayBias, DayFactor), 0.30f, SolarCover);
		}
		ExposurePPComp->Settings.AutoExposureMinBrightness = 1.0f;
		ExposurePPComp->Settings.AutoExposureMaxBrightness = 1.0f;
		const FSapienDisplaySettings& Display = FSapienDisplaySettings::Get();
		// Eyes adapt under the canopy: the locked exposure opens up and more sky light reaches the shade.
		namespace T = SapienTerrain;
		const FVector Eye = GetActorLocation();
		const int32 I = FMath::Clamp(FMath::RoundToInt((Eye.X * 0.01f - T::X0) / T::Step), 0, T::NX - 1);
		const int32 J = FMath::Clamp(FMath::RoundToInt((Eye.Y * 0.01f - T::Y0) / T::Step), 0, T::NY - 1);
		const float Canopy = FMath::Clamp(T::Get().Inner.At(I, J).Forest, 0.f, 1.f) * DayFactor;
		CanopyAdapt = FMath::FInterpTo(CanopyAdapt, Canopy, GetWorld()->GetDeltaSeconds(), 1.5f);
		ExposurePPComp->Settings.LumenSkylightLeaking = 0.12f + 0.2f * CanopyAdapt;
		ExposurePPComp->Settings.AutoExposureBias = TargetBias + Display.Brightness + 1.0f * CanopyAdapt;
		ExposurePPComp->Settings.MotionBlurAmount = Display.MotionBlur;
		FPostProcessSettings& Grade = ExposurePPComp->Settings;
		Grade.LocalExposureShadowContrastScale = Display.ShadowContrast;
		Grade.LocalExposureHighlightContrastScale = Display.HighlightContrast;
		Grade.bOverride_ColorGamma = true;    Grade.ColorGamma = FVector4(1.f, 1.f, 1.f, Display.Gamma);
		Grade.bOverride_ColorContrast = true; Grade.ColorContrast = FVector4(1.f, 1.f, 1.f, Display.Contrast);
		// the player's field of view; the opening cutscene uses its own camera
		if (APlayerController* PC = World->GetFirstPlayerController())
		{
			if (const ASapienCharacter* Char = Cast<ASapienCharacter>(PC->GetPawn()))
			{
				if (UCameraComponent* Cam = Char->GetFirstPersonCameraComponent()) Cam->SetFieldOfView(Display.FieldOfView);
			}
		}
		// Night vision is nearly colourless.
		ExposurePPComp->Settings.bOverride_ColorSaturation = true;
		ExposurePPComp->Settings.ColorSaturation = FVector4(1.f, 1.f, 1.f, FMath::Lerp(0.55f, 1.f, DayFactor) * Display.Saturation);
		ExposurePPComp->Settings.BloomIntensity = (bSolarEclipse ? 0.22f : 0.38f) * Display.Bloom;
	}
}

void ASapienCelestialSky::StartSkyAuditSweep()
{
	struct FSkyShot
	{
		const TCHAR* Name;
		double SetElapsed;
		ESapienEvent Event;
		float PhaseDeg;
		bool bPinMoon;
		float MoonElevDeg;
		float MoonAzimDeg;
		bool bAimSun;
		float PitchDeg;
		float YawDeg;
	};

	// 12-shot AAA review suite — 84 deg FOV, horizon + prehistoric landscape in bottom 30-35% of EVERY shot!
	// Times span 18:36 -> 21:00 -> 23:00 -> 00:00 -> 01:30 -> 02:45 -> 04:45 so sidereal star rotation (15.04 deg/hr) is directly visible!
	static const FSkyShot Shots[] = {
		// 1. Golden Hour Sunrise (06:34 -> Sun ~14 deg up, single disc, warm lit valley!)
		{ TEXT("01_golden_hour"),       42.5, ESapienEvent::None,          45.f, false, 26.f, 12.f, true,   8.f,  80.f },
		// 2. Midday Noon (12:00 -> crisp blue day sky + 35% sunlit terrain)
		{ TEXT("02_midday_noon"),      225.0, ESapienEvent::None,          90.f, false, 26.f, 12.f, false, 10.f,  15.f },
		// 3. Blue Hour Dusk + Waxing Crescent (18:36, Sun=-8 deg twilight!, Phi=45 deg, 15% RIGHT)
		{ TEXT("03_waxing_crescent"),  472.5, ESapienEvent::None,          45.f, true,  24.f, 16.f, false, 12.f,  16.f },
		// 4. First Quarter (21:00, Phi=90 deg, 50% RIGHT, stars rotated +36 deg!)
		{ TEXT("04_first_quarter"),    562.5, ESapienEvent::None,          90.f, true,  25.f, 16.f, false, 12.f,  16.f },
		// 5. Waxing Gibbous (23:00, Phi=135 deg, 85% RIGHT, stars rotated +66 deg!)
		{ TEXT("05_waxing_gibbous"),   637.5, ESapienEvent::None,         135.f, true,  25.f, 16.f, false, 12.f,  16.f },
		// 6. Full Moon (00:00, Phi=180 deg, 100% lit + moon halo + navigable moonlit ridges!)
		{ TEXT("06_full_moon"),        675.0, ESapienEvent::None,         180.f, true,  25.f, 16.f, false, 12.f,  16.f },
		// 7. Waning Gibbous (01:30, Phi=225 deg, 85% LEFT)
		{ TEXT("07_waning_gibbous"),   731.0, ESapienEvent::None,         225.f, true,  25.f, 16.f, false, 12.f,  16.f },
		// 8. Last Quarter (02:45, Phi=270 deg, 50% LEFT, stars rotated +122 deg from 18:36!)
		{ TEXT("08_last_quarter"),     778.0, ESapienEvent::None,         270.f, true,  25.f, 16.f, false, 12.f,  16.f },
		// 9. Pre-Dawn Twilight + Waning Crescent (05:18, Sun=-9 deg dawn!, Phi=315 deg, 15% LEFT)
		{ TEXT("09_waning_crescent"),  873.0, ESapienEvent::None,         315.f, true,  24.f, 16.f, false, 12.f,  16.f },
		// 10. New Moon + Prehistoric Milky Way (00:00, Phi=0 deg, Galactic Core + fragmented Great Rift!)
		{ TEXT("10_new_moon_milkyway"),675.0, ESapienEvent::None,           0.f, false, 25.f, 16.f, false, 16.f,  58.f },
		// 11. Solar Eclipse Totality (12:00, 0.000 deg parallax, pitch-black Moon + crisp r^-3 corona + pink chromosphere + diamond ring + 360 orange horizon!)
		{ TEXT("11_solar_eclipse"),    225.0, ESapienEvent::SolarEclipse,   0.f, false, 26.f, 15.f, true,  12.f,  15.f },
		// 12. Lunar Eclipse Blood Moon (00:00, deep curved Earth umbra gradient + crisp craters!)
		{ TEXT("12_lunar_eclipse"),    675.0, ESapienEvent::LunarEclipse, 180.f, true,  25.f, 16.f, false, 12.f,  16.f },
	};

	const FString OutDir = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("SkyAudit"));
	IFileManager::Get().MakeDirectory(*OutDir, true);

	TSharedRef<int32> StepIdx = MakeShared<int32>(0);
	constexpr int32 NumShots = UE_ARRAY_COUNT(Shots);

	auto TimerHandle = MakeShared<FTimerHandle>();
	GetWorldTimerManager().SetTimer(*TimerHandle, [this, StepIdx, TimerHandle, OutDir]()
	{
		const int32 Step = *StepIdx;
		const int32 ShotIndex = Step / 2;
		const bool bCapturePhase = (Step % 2) == 1;

		if (ShotIndex >= NumShots)
		{
			bAuditOverrideActive = false;
			GetWorldTimerManager().ClearTimer(*TimerHandle);
			FPlatformMisc::RequestExit(false);
			return;
		}

		const FSkyShot& S = Shots[ShotIndex];
		if (!bCapturePhase)
		{
			bAuditOverrideActive = true;
			AuditPhaseDeg = S.PhaseDeg;
			bAuditPinMoonSky = S.bPinMoon;
			AuditMoonElevDeg = S.MoonElevDeg;
			AuditMoonAzimDeg = S.MoonAzimDeg;

			if (USapienClockSubsystem* ClockSub = GetWorld()->GetSubsystem<USapienClockSubsystem>())
			{
				ClockSub->Clock.Elapsed = S.SetElapsed;
				ClockSub->Clock.Weather = EWeatherType::Clear;
				ClockSub->Clock.CurrentEvent = S.Event;
			}

			if (APlayerController* PC = GetWorld()->GetFirstPlayerController())
			{
				PC->FOV(84.f);
				if (ASapienCharacter* Char = Cast<ASapienCharacter>(PC->GetPawn()))
				{
					Char->SetFlyMode(true);
					// For Golden Hour (Shot 0), stand on the open Temperate overlook facing the rising Sun over rolling sunlit hills!
					const float CamX = (ShotIndex == 0) ? -4000.f : -28000.f;
					const float CamY = (ShotIndex == 0) ? -8000.f : -1500.f;
					float TerrainZ = 1500.f;
					TActorIterator<ASapienBiomeWorld> It(GetWorld());
					if (It) TerrainZ = It->GetTerrainHeightAt(CamX, CamY);

					const FVector CamPos(CamX, CamY, TerrainZ + 5500.f);
					// Compute Sun direction first so aim matches exact sky direction
					UpdateCelestialBodies(0.f);
					FRotator LookRot(S.PitchDeg, S.YawDeg, 0.f);
					if (S.bAimSun)
					{
						LookRot = CurrentSunDir.Rotation();
						LookRot.Pitch = FMath::Clamp(LookRot.Pitch - 11.f, 4.f, 16.f);
					}
					else if (ShotIndex == 9)
					{
						// Aim Panel 10 (New Moon + Milky Way) directly toward the live rotated Sagittarius Galactic Core & Great Rift!
						const FVector GalCenterLocal(-0.055f, 0.873f, -0.485f); // RA 266.4, Dec -29 in dome space
						FVector GalWorld = StarDomeComp->GetRelativeRotation().RotateVector(GalCenterLocal);
						if (GalWorld.Z < 0.15f)
						{
							// If Core is currently low/below horizon at 00:00, aim at the opposite bright Cygnus/Carina Milky Way arm!
							GalWorld = -GalWorld;
						}
						LookRot = GalWorld.Rotation();
						LookRot.Pitch = FMath::Clamp(LookRot.Pitch, 14.f, 24.f);
					}
					Char->SetActorLocationAndRotation(CamPos, FRotator(0.f, LookRot.Yaw, 0.f), false, nullptr, ETeleportType::TeleportPhysics);
					PC->SetControlRotation(LookRot);
				}
			}
			// Re-anchor sky root to the newly teleported camera position (0.000 deg parallax!)
			UpdateCelestialBodies(0.f);
		}
		else
		{
			const FString FilePath = FPaths::Combine(OutDir, FString::Printf(TEXT("%s.png"), S.Name));
			FScreenshotRequest::RequestScreenshot(FilePath, false, false);
		}
		++(*StepIdx);
	}, 0.55f, true, 1.4f);
}
