#include "Entities/SapienEntityActor.h"
#include "World/SapienBiomeWorld.h"
#include "ProceduralMeshComponent.h"
#include "World/SapienClockSubsystem.h"
#include "World/SapienTerrainGen.h"
#include "Lab/SapienModelLab.h"
#include "SapienCharacter.h"
#include "Animation/AnimSequence.h"
#include "AnimationRuntime.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"

enum class ELocomotion : uint8 { Land, Water, Amphibious, Swarm };
enum class ETemper : uint8 { Timid, Defensive, Hunter, Companion, Harmless };
enum class EActivity : uint8 { Day, Night, Twilight, Always };
enum { ClipIdle, ClipWalk, ClipRun, ClipEat, ClipAttack, ClipDeath, ClipSleep, NumClips };

/** Static facts about one species. Lengths in cm, speeds in cm/s. */
struct FSapienSpecies
{
	ESapienEntityType Type;
	const TCHAR* Rig;          // folder in /Game/Animals/Rigged, or null for an imported pack
	const TCHAR* Mesh;         // imported pack mesh
	const TCHAR* Prefix;       // imported pack animation prefix
	const TCHAR* Names[NumClips];
	float Scale, YawOffset;
	float Walk, Run;           // ground speed the Walk and Run clips were authored for, at Scale 1
	ELocomotion Move;
	ETemper Temper;
	EActivity Activity;
	float Damage, Sight;
	int32 Insects;
};

namespace
{
	namespace T = SapienTerrain;

	/** True if a creature appearing or vanishing here could be noticed: close, or ahead and not hidden. */
	bool SapienSeenByPlayer(const UWorld* World, const FVector& At)
	{
		const APlayerController* PC = World->GetFirstPlayerController();
		if (!PC) return false;
		FVector Eye;
		FRotator View;
		PC->GetPlayerViewPoint(Eye, View);
		const float Dist = FVector::Dist(Eye, At);
		if (Dist < 8000.f) return true;
		if (Dist > 30000.f || FVector::DotProduct(View.Vector(), (At - Eye) / Dist) < 0.35f) return false; // culled, or outside the view cone
		FHitResult Hit;
		FCollisionQueryParams Query;
		if (PC->GetPawn()) Query.AddIgnoredActor(PC->GetPawn());
		return !World->LineTraceSingleByObjectType(Hit, Eye, At + FVector(0.f, 0.f, 100.f), FCollisionObjectQueryParams(ECC_WorldStatic), Query);
	}

#define RIG(Type, Folder, Scale, Walk, Run, Move, Temper, Activity, Damage, Sight) \
	{ ESapienEntityType::Type, TEXT(Folder), nullptr, nullptr, {}, Scale, 0.f, Walk, Run, ELocomotion::Move, ETemper::Temper, EActivity::Activity, Damage, Sight, 0 }
#define SWARM(Type, Count, Activity, Damage) \
	{ ESapienEntityType::Type, nullptr, nullptr, nullptr, {}, 1.f, 0.f, 60.f, 120.f, ELocomotion::Swarm, ETemper::Harmless, EActivity::Activity, Damage, 0.f, Count }

	const FSapienSpecies SpeciesTable[] = {
		RIG(Boar,          "Boar",       1.0f,  40.f, 249.f, Land, Defensive, Twilight, 12.f, 1600.f),
		RIG(Deer,          "Deer",       1.0f,  54.f, 338.f, Land, Timid,     Twilight,  0.f, 3000.f),
		RIG(Wolf,          "Wolf",       1.0f,  43.f, 250.f, Land, Hunter,    Twilight, 10.f, 3500.f),
		RIG(Dog,           "Wolf",       0.68f, 43.f, 250.f, Land, Companion, Day,       0.f, 2500.f),
		RIG(Ibex,          "Ibex",       1.0f,  50.f, 301.f, Land, Timid,     Day,       0.f, 2800.f),
		RIG(CaveBear,      "Bear",       1.0f,  73.f, 456.f, Land, Hunter,    Day,      22.f, 1800.f),
		RIG(Hare,          "Hare",       1.0f,  70.f, 448.f, Land, Timid,     Twilight,  0.f, 1600.f),
		RIG(CaveHyena,     "Hyena",      1.0f,  45.f, 263.f, Land, Hunter,    Night,    11.f, 3000.f),
		RIG(CaveLion,      "Lioness",    1.0f,  55.f, 341.f, Land, Hunter,    Night,    20.f, 3500.f),
		RIG(SabertoothCat, "Sabertooth", 1.0f,  61.f, 370.f, Land, Hunter,    Twilight, 24.f, 3000.f),
		RIG(Porcupine,     "Porcupine",  1.0f,  25.f, 155.f, Land, Defensive, Night,     6.f,  700.f),
		RIG(Goose,         "Goose",      1.0f,  18.f, 103.f, Amphibious, Timid, Day,     0.f, 1400.f),
		RIG(Crocodile,     "Crocodile",  1.0f,  56.f, 173.f, Amphibious, Hunter, Always, 25.f, 1100.f),

		{ ESapienEntityType::Viper, nullptr, TEXT("/Game/Animals/Raw/Anaconda/source/Anaconda_1_0"),
		  TEXT("/Game/Animals/Raw/Anaconda/source/Anaconda_1_0AnacondaALL_"),
		  { TEXT("Idle"), TEXT("WalkSLow"), TEXT("Run"), TEXT("Twistrattle"), TEXT("Strike"), TEXT("Die"), TEXT("Idle2") },
		  0.24f, 0.f, 70.f, 260.f, ELocomotion::Land, ETemper::Defensive, EActivity::Day, 9.f, 350.f, 0 },
		{ ESapienEntityType::Crab, nullptr, TEXT("/Game/Animals/Raw/Crab/source/Crab_1_0"),
		  TEXT("/Game/Animals/Raw/Crab/source/Crab_1_0CrabAll_"),
		  { TEXT("Eat"), TEXT("Walk"), TEXT("Walk"), TEXT("Eat"), TEXT("Attack1"), TEXT("Die"), TEXT("Eat") },
		  0.18f, -90.f, 120.f, 200.f, ELocomotion::Land, ETemper::Timid, EActivity::Always, 0.f, 400.f, 0 },
		{ ESapienEntityType::Catfish, nullptr, TEXT("/Game/Animals/Raw/BullTrout/source/BullTrout1"),
		  TEXT("/Game/Animals/Raw/BullTrout/source/BullTroutBullTrout_Skeleton_"),
		  { TEXT("Idle"), TEXT("Casual_Swim"), TEXT("Surge_Swim"), TEXT("Idle"), TEXT("Surge_Swim"), TEXT("Idle"), TEXT("Idle") },
		  0.8f, -90.f, 60.f, 220.f, ELocomotion::Water, ETemper::Timid, EActivity::Always, 0.f, 600.f, 0 },
		{ ESapienEntityType::BullShark, nullptr, TEXT("/Game/Animals/Raw/Megalodon/source/meg_recreateion"),
		  TEXT("/Game/Animals/Raw/Megalodon/source/meg_recreateionmetarig_"),
		  { TEXT("Swim"), TEXT("Swim"), TEXT("Swim_Fast"), TEXT("Tear"), TEXT("Bite"), TEXT("Swim"), TEXT("Swim") },
		  0.2f, -90.f, 110.f, 450.f, ELocomotion::Water, ETemper::Hunter, EActivity::Always, 25.f, 2000.f, 0 },
		{ ESapienEntityType::Stingray, nullptr, TEXT("/Game/Animals/Raw/Manta/source/MANTA2"),
		  TEXT("/Game/Animals/Raw/Manta/source/MANTA2_"),
		  { TEXT("Anim"), TEXT("Anim"), TEXT("Anim"), TEXT("Anim"), TEXT("Anim"), TEXT("Anim"), TEXT("Anim") },
		  0.55f, -90.f, 60.f, 180.f, ELocomotion::Water, ETemper::Defensive, EActivity::Always, 8.f, 250.f, 0 },

		SWARM(Bees, 40, Day, 2.f),
		SWARM(FliesAndMaggots, 36, Day, 0.f),
		SWARM(MosquitoesAndTicks, 50, Twilight, 1.f),
	};
#undef RIG
#undef SWARM

	const FSapienSpecies* FindSpecies(ESapienEntityType Type)
	{
		for (const FSapienSpecies& S : SpeciesTable)
		{
			if (S.Type == Type)
			{
				return &S;
			}
		}
		return nullptr;
	}

	/** Bilinear terrain sample at a world position in cm. Heights come back in cm. */
	struct FGround
	{
		float Z = 0.f, WaterZ = -BIG_NUMBER;
		bool bWet = false;
		const T::Vertex* V = nullptr;
		float Depth() const { return bWet ? WaterZ - Z : 0.f; }
	};

	FGround Ground(const FVector2D& P)
	{
		const T::Grid& G = T::Get().Inner;
		const float u = FMath::Clamp((P.X * 0.01f - T::X0) / T::Step, 0.f, T::NX - 1.001f);
		const float v = FMath::Clamp((P.Y * 0.01f - T::Y0) / T::Step, 0.f, T::NY - 1.001f);
		const int32 I = FMath::FloorToInt(u), J = FMath::FloorToInt(v);
		const float Fx = u - I, Fy = v - J;
		FGround Out;
		if (SapienLab::bActive)
		{
			static const T::Vertex Flat = []() { T::Vertex V{}; V.Water = T::NoWater; return V; }();
			Out.V = &Flat;
			return Out;
		}
		Out.Z = 100.f * FMath::Lerp(FMath::Lerp(G.At(I, J).H, G.At(I + 1, J).H, Fx),
			FMath::Lerp(G.At(I, J + 1).H, G.At(I + 1, J + 1).H, Fx), Fy);
		Out.V = &G.At(FMath::RoundToInt(u), FMath::RoundToInt(v));
		if (Out.V->Water > T::NoWater)
		{
			Out.WaterZ = Out.V->Water * 100.f + ASapienBiomeWorld::WaterOffsetCm(Out.V->Water);
			Out.bWet = Out.WaterZ > Out.Z + 2.f;
		}
		return Out;
	}

	const FSapienClock* ClockOf(const UWorld* World)
	{
		const USapienClockSubsystem* Sub = World ? World->GetSubsystem<USapienClockSubsystem>() : nullptr;
		return Sub ? &Sub->Clock : nullptr;
	}

	bool IsPreyOf(ESapienEntityType Hunter, ESapienEntityType Prey)
	{
		using E = ESapienEntityType;
		const bool bSmall = Prey == E::Hare || Prey == E::Goose;
		const bool bMedium = Prey == E::Deer || Prey == E::Ibex || Prey == E::Boar;
		switch (Hunter)
		{
		case E::Wolf:          return bSmall || bMedium;
		case E::CaveLion:
		case E::SabertoothCat: return bMedium;
		case E::CaveBear:      return Prey == E::Deer || Prey == E::Boar;
		case E::CaveHyena:     return bSmall || Prey == E::Deer || Prey == E::Ibex;
		case E::Crocodile:     return bMedium || Prey == E::Goose;
		case E::BullShark:     return Prey == E::Catfish;
		default:               return false;
		}
	}
}

ASapienEntityActor::ASapienEntityActor()
{
	PrimaryActorTick.bCanEverTick = true;

	HitBox = CreateDefaultSubobject<UBoxComponent>(TEXT("HitBox"));
	HitBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	HitBox->SetCollisionObjectType(ECC_WorldDynamic);
	HitBox->SetCollisionResponseToAllChannels(ECR_Ignore);
	HitBox->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	HitBox->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
	RootComponent = HitBox;

	Body = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Body"));
	Body->SetupAttachment(HitBox);
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	Body->bEnableUpdateRateOptimizations = true;

	Swarm = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Swarm"));
	Swarm->SetupAttachment(HitBox);
	Swarm->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Swarm->SetCastShadow(false);

	Blood = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Blood"));
	Blood->SetupAttachment(HitBox);
	Blood->SetUsingAbsoluteLocation(true);
	Blood->SetUsingAbsoluteRotation(true);
	Blood->SetUsingAbsoluteScale(true);
	Blood->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Blood->SetCastShadow(false);
}

bool ASapienEntityActor::InitFromDef(const FSapienEntityDef& Def)
{
	Species = FindSpecies(Def.Type);
	Type = Def.Type;
	EntityName = Def.Name;
	bHasHealth = Def.bHasHealth;
	MaxHealth = Health = Def.MaxHealth;
	Home = GetActorLocation();
	if (!Species)
	{
		Destroy();
		return false;
	}

	Hunger = FMath::FRandRange(0.f, 0.7f);
	Thirst = FMath::FRandRange(0.f, 0.7f);
	Scale = Species->Scale * (Species->Move == ELocomotion::Swarm ? 1.f : FMath::FRandRange(0.9f, 1.08f));

	if (Species->Move == ELocomotion::Swarm)
	{
		HitBox->SetBoxExtent(FVector(50.f));
		HitBox->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
		Swarm->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere")));
		Swarm->SetMaterial(0, LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Animals/Rigged/Materials/M_Insect.M_Insect")));
		Swarm->SetCullDistances(2000, 2500);
		for (int32 i = 0; i < Species->Insects; ++i)
		{
			Swarm->AddInstance(FTransform::Identity);
		}
		Enter(ESapienCreatureState::Wander, 5.f);
		return true;
	}

	USkeletalMesh* Mesh = nullptr;
	if (Species->Rig)
	{
		static const TCHAR* RigClips[NumClips] = { TEXT("Idle"), TEXT("Walk"), TEXT("Run"), TEXT("Graze"), TEXT("Attack"), TEXT("Death"), TEXT("Sleep") };
		const FString Dir = FString::Printf(TEXT("/Game/Animals/Rigged/%s"), Species->Rig);
		Mesh = LoadObject<USkeletalMesh>(nullptr, *FString::Printf(TEXT("%s/SK_%s.SK_%s"), *Dir, Species->Rig, Species->Rig));
		for (const TCHAR* Clip : RigClips)
		{
			const FString Name = FString::Printf(TEXT("SK_%s_Anim_Armature_%s"), Species->Rig, Clip);
			Clips.Add(LoadObject<UAnimSequence>(nullptr, *FString::Printf(TEXT("%s/%s.%s"), *Dir, *Name, *Name)));
		}
	}
	else
	{
		Mesh = LoadObject<USkeletalMesh>(nullptr, Species->Mesh);
		for (const TCHAR* Clip : Species->Names)
		{
			Clips.Add(LoadObject<UAnimSequence>(nullptr, *FString::Printf(TEXT("%s%s.%s"), Species->Prefix, Clip,
				*FPackageName::GetShortName(FString(Species->Prefix) + Clip))));
		}
	}
	if (!Mesh)
	{
		UE_LOG(LogTemp, Warning, TEXT("Wildlife: missing mesh for %s"), *EntityName);
		Destroy();
		return false;
	}

	Body->SetSkeletalMesh(Mesh);
	Body->SetCullDistance(30000.f);
	Body->SetRelativeScale3D(FVector(Scale));

	// The hit box wraps the model: its bottom is the ground, so centring the mesh bounds on it puts the feet on the ground.
	const FBoxSphereBounds Bounds = Mesh->GetBounds();
	const FRotator Facing(0.f, Species->YawOffset, 0.f);
	const FVector Extent = Facing.RotateVector(Bounds.BoxExtent * Scale).GetAbs();
	const FVector Centre = Facing.RotateVector(Bounds.Origin * Scale);
	HitBox->SetBoxExtent(FVector(Extent.X * 0.8f, FMath::Max(Extent.Y * 0.7f, 8.f), Extent.Z));
	Body->SetRelativeLocationAndRotation(-Centre, Facing);
	BodyRest = -Centre;
	BodyFacing = Facing;

	SteerYaw = FMath::FRandRange(0.f, 360.f);
	Place(FVector2D(GetActorLocation()), SteerYaw, 0.f);
	Enter(ESapienCreatureState::Idle, FMath::FRandRange(0.5f, 6.f));
	return true;
}

bool ASapienEntityActor::IsDangerous() const
{
	return Species && (Species->Temper == ETemper::Hunter || Species->Temper == ETemper::Defensive);
}

void ASapienEntityActor::Play(int32 Clip, bool bLoop, float Rate)
{
	if (!Clips.IsValidIndex(Clip) || !Clips[Clip])
	{
		return;
	}
	if (ClipIndex != Clip)
	{
		ClipIndex = Clip;
		Body->PlayAnimation(Clips[Clip], bLoop);
		if (bLoop)
		{
			// Herd members must not move in lockstep.
			Body->SetPosition(FMath::FRandRange(0.f, Clips[Clip]->GetPlayLength()), false);
		}
	}
	Body->SetPlayRate(Rate);
}

bool ASapienEntityActor::IsActiveNow() const
{
	const FSapienClock* Clock = ClockOf(GetWorld());
	if (!Clock || !Species)
	{
		return true;
	}
	if (Type == ESapienEntityType::CaveBear && Clock->GetSeason() == ESapienSeason::Winter)
	{
		return false; // hibernating
	}
	const double Hour = Clock->GetGameHour();
	switch (Species->Activity)
	{
	case EActivity::Day:      return Hour >= 5.5 && Hour < 19.5;
	case EActivity::Night:    return Hour >= 17.5 || Hour < 7.5;
	case EActivity::Twilight: return !(Hour >= 11.5 && Hour < 14.0) && !(Hour >= 0.0 && Hour < 4.5);
	default:                  return true;
	}
}

void ASapienEntityActor::Enter(ESapienCreatureState NewState, float Seconds)
{
	const bool bWasResting = State == ESapienCreatureState::Rest;
	State = NewState;
	StateTime = Seconds;
	if (!Species || Species->Move == ELocomotion::Swarm)
	{
		return;
	}
	switch (NewState)
	{
	case ESapienCreatureState::Idle:   Play(ClipIdle, true); break;
	case ESapienCreatureState::Graze:
	case ESapienCreatureState::Drink:  Play(ClipEat, true); break;
	case ESapienCreatureState::Attack: ClipIndex = -1; Play(ClipAttack, false); break;
	case ESapienCreatureState::Rest:
		if (!bWasResting)
		{
			ClipIndex = -1;
			// Rigged animals lie down by playing the roll once, then breathe in the sleep loop.
			// Crocodiles and geese do not roll over: they settle on their bellies.
			const bool bRolls = Species->Rig && Type != ESapienEntityType::Crocodile && Type != ESapienEntityType::Goose;
			Play(bRolls ? ClipDeath : ClipSleep, !bRolls, 0.6f);
		}
		break;
	case ESapienCreatureState::Dead:   ClipIndex = -1; Play(ClipDeath, false); break;
	default: break; // movement states pick Walk or Run from their speed
	}
}

bool ASapienEntityActor::CanStandAt(const FVector2D& Position) const
{
	const T::Grid& G = T::Get().Inner;
	if (Position.X < G.MinX * 100.f + 500.f || Position.X > -G.MinX * 100.f - 500.f ||
		Position.Y < G.MinY * 100.f + 500.f || Position.Y > -G.MinY * 100.f - 500.f)
	{
		return false;
	}
	const FGround Here = Ground(Position);
	switch (Species->Move)
	{
	case ELocomotion::Water:      return Here.Depth() > HitBox->GetUnscaledBoxExtent().Z * 2.f + 15.f;
	case ELocomotion::Amphibious: return true;
	default:                      return Here.Depth() < HitBox->GetUnscaledBoxExtent().Z * 0.5f;
	}
}

bool ASapienEntityActor::FindGoal(float Radius, bool bNearWater)
{
	const FVector2D Centre(bNearWater ? GetActorLocation() : Home);
	for (int32 Try = 0; Try < (bNearWater ? 60 : 12); ++Try)
	{
		const FVector2D P = Centre + FMath::RandPointInCircle(Radius);
		if (!CanStandAt(P))
		{
			continue;
		}
		if (bNearWater)
		{
			bool bShore = false;
			for (int32 k = 0; k < 4 && !bShore; ++k)
			{
				bShore = Ground(P + FVector2D(k < 2 ? (k ? -200.f : 200.f) : 0.f, k >= 2 ? (k == 2 ? 200.f : -200.f) : 0.f)).bWet;
			}
			if (!bShore || Ground(P).Depth() > 20.f)
			{
				continue;
			}
		}
		Goal = FVector(P, 0.f);
		return true;
	}
	return false;
}

/** Stands the animal on the ground (or floats it, or keeps it under water) and tilts it with the slope. */
void ASapienEntityActor::Place(const FVector2D& Position, float Yaw, float DeltaSeconds)
{
	const FGround Here = Ground(Position);
	const float HalfHeight = HitBox->GetUnscaledBoxExtent().Z;
	float BaseZ = Here.Z;
	float Pitch = 0.f, Roll = 0.f;
	if (Species->Move == ELocomotion::Water)
	{
		const float Low = Here.Z + 10.f;
		const float High = FMath::Max(Low, Here.WaterZ - HalfHeight * 2.f - 5.f);
		const float Swell = 0.5f + 0.35f * FMath::Sin(GetWorld()->GetTimeSeconds() * 0.13f + GetUniqueID());
		BaseZ = FMath::Lerp(Low, High, Type == ESapienEntityType::Stingray ? 0.05f : Swell);
	}
	else if (Species->Move == ELocomotion::Amphibious && Here.Depth() > HalfHeight * 0.9f)
	{
		BaseZ = Here.WaterZ - HalfHeight * (Type == ESapienEntityType::Goose ? 0.75f : 1.45f); // back and head above water
	}
	else
	{
		const float Reach = FMath::Max(HitBox->GetUnscaledBoxExtent().X * 0.8f, 30.f);
		const FVector2D Fwd = FVector2D(FMath::Cos(FMath::DegreesToRadians(Yaw)), FMath::Sin(FMath::DegreesToRadians(Yaw)));
		const FVector2D Side(-Fwd.Y, Fwd.X);
		Pitch = FMath::RadiansToDegrees(FMath::Atan2(Ground(Position + Fwd * Reach).Z - Ground(Position - Fwd * Reach).Z, 2.f * Reach));
		Roll = FMath::RadiansToDegrees(FMath::Atan2(Ground(Position - Side * 40.f).Z - Ground(Position + Side * 40.f).Z, 80.f));
		Pitch = FMath::Clamp(Pitch, -30.f, 30.f);
		Roll = FMath::Clamp(Roll, -20.f, 20.f);
	}
	FRotator Rotation(Pitch, Yaw, Roll);
	if (DeltaSeconds > 0.f)
	{
		Rotation = FMath::RInterpTo(GetActorRotation(), Rotation, DeltaSeconds, 6.f);
		Rotation.Yaw = Yaw;
	}
	SetActorLocationAndRotation(FVector(Position, BaseZ + HalfHeight), Rotation);
}

bool ASapienEntityActor::HitsSolid(const FVector& Step, FVector& OutNormal) const
{
	if (Step.IsNearlyZero()) return false;
	const FVector Extent = HitBox->GetUnscaledBoxExtent();
	const float Radius = FMath::Clamp(Extent.Y, 8.f, 70.f);
	const FVector Forward = Step.GetSafeNormal2D();
	// Sweep continuously from the body centre through the chest/head so thin tree trunks never slip behind the sweep start.
	FVector From = GetActorLocation();
	From.Z += FMath::Max(0.f, Radius - Extent.Z) + 12.f;
	const float Lead = FMath::Max(0.f, Extent.X - Radius);
	const FVector To = From + Forward * Lead + Step;
	TArray<FHitResult> Hits;
	FCollisionQueryParams Query;
	Query.AddIgnoredActor(this);
	FCollisionObjectQueryParams Objects;
	Objects.AddObjectTypesToQuery(ECC_WorldStatic);
	Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
	GetWorld()->SweepMultiByObjectType(Hits, From, To, FQuat::Identity, Objects, FCollisionShape::MakeSphere(Radius), Query);
	for (const FHitResult& Hit : Hits)
	{
		// Ignore terrain chunks (handled by CanStandAt) and other creatures/pawns.
		if (!Hit.GetComponent() || Hit.GetComponent()->IsA<UProceduralMeshComponent>()) continue;
		if (Hit.GetActor() && (Hit.GetActor()->IsA<APawn>() || Hit.GetActor()->IsA<ASapienEntityActor>())) continue;
		const FVector Normal = Hit.bStartPenetrating ? Hit.Normal : Hit.ImpactNormal;
		if (Normal.Z > 0.7f) continue; // walkable slope
		if (!Hit.bStartPenetrating && FVector::DotProduct(Step, Normal) >= 0.f) continue; // already moving away
		OutNormal = Normal;
		return true;
	}
	return false;
}

void ASapienEntityActor::Move(float DeltaSeconds, float Speed)
{
	const bool bRun = State == ESapienCreatureState::Flee || State == ESapienCreatureState::Chase;
	LastSpeed = Speed;
	const float Authored = (bRun ? Species->Run : Species->Walk) * Scale / (Species->Rig ? Species->Scale : 1.f);
	Play(bRun ? ClipRun : ClipWalk, true, FMath::Clamp(Speed / FMath::Max(Authored, 1.f), 0.6f, 2.2f));

	const FVector Location = GetActorLocation();
	const FVector2D Here(Location);
	float Desired = FMath::RadiansToDegrees(FMath::Atan2(Goal.Y - Location.Y, Goal.X - Location.X));

	// Look ahead for trunks and rocks and water that this animal cannot enter.
	ProbeTimer -= DeltaSeconds;
	if (ProbeTimer <= 0.f)
	{
		ProbeTimer = bRun ? 0.08f : 0.2f;
		const float Look = HitBox->GetUnscaledBoxExtent().X + FMath::Max(Speed * 0.6f, 80.f);
		auto Clear = [&](float Yaw)
		{
			const FVector Dir = FRotator(0.f, Yaw, 0.f).Vector();
			const FVector2D Ahead = Here + FVector2D(Dir) * Look;
			if (!CanStandAt(Ahead))
			{
				return false;
			}
			FVector Normal;
			return !HitsSolid(Dir * Look, Normal);
		};
		SteerYaw = Desired;
		bool bFound = false;
		for (float Offset : { 0.f, 35.f, -35.f, 75.f, -75.f, 130.f, -130.f })
		{
			if (Clear(Desired + Offset))
			{
				SteerYaw = Desired + Offset;
				bFound = true;
				break;
			}
		}
		if (!bFound)
		{
			SteerYaw = Desired + 180.f;
		}
	}

	const float Yaw = FMath::FixedTurn(GetActorRotation().Yaw, SteerYaw, (bRun ? 260.f : 110.f) * DeltaSeconds);
	FVector Step = FRotator(0.f, Yaw, 0.f).Vector() * Speed * DeltaSeconds;
	// never pass through solid things: slide along the surface, or stand still and pick a new way
	FVector Normal;
	if (HitsSolid(Step, Normal))
	{
		const FVector Slide = FVector::VectorPlaneProject(Step, Normal.GetSafeNormal2D());
		Step = FVector(Slide.X, Slide.Y, 0.f);
		if (!Step.IsNearlyZero()) SteerYaw = Step.Rotation().Yaw;
		if (HitsSolid(Step, Normal)) Step = FVector::ZeroVector;
		ProbeTimer = 0.f;
	}
	const FVector2D Next = Here + FVector2D(Step);
	Place(CanStandAt(Next) ? Next : Here, Yaw, DeltaSeconds);
}

/** A threat spooks this animal and every herd mate close to it. */
void ASapienEntityActor::Alarm(const AActor* Threat)
{
	for (TActorIterator<ASapienEntityActor> It(GetWorld()); It; ++It)
	{
		ASapienEntityActor* Other = *It;
		if (Other->Type == Type && Other->IsAlive() && FVector::DistSquared2D(Other->GetActorLocation(), GetActorLocation()) < FMath::Square(1500.f))
		{
			Other->Target = const_cast<AActor*>(Threat);
			Other->Enter(ESapienCreatureState::Flee, FMath::FRandRange(5.f, 8.f));
			Other->SenseTimer = 1.f;
		}
	}
}

float ASapienEntityActor::EatReach() const
{
	return FMath::Max(450.f, HitBox->GetUnscaledBoxExtent().X + 320.f);
}

/** Blood, flinch and, for a killing spear blow, the point left in the flank. */
void ASapienEntityActor::Impact(float Damage, const AActor* Attacker)
{
	FVector From = Attacker ? Attacker->GetActorLocation() : GetActorLocation() + FVector(0.f, 0.f, 100.f);
	FVector Aim = (GetActorLocation() - From).GetSafeNormal();
	const APawn* Pawn = Cast<APawn>(Attacker);
	const ASapienCharacter* Human = Cast<ASapienCharacter>(Attacker);
	if (Pawn && Pawn->GetController())
	{
		FRotator View;
		Pawn->GetController()->GetPlayerViewPoint(From, View);
		Aim = View.Vector();
	}
	FVector Point = GetActorLocation();
	FHitResult Hit;
	if (HitBox->LineTraceComponent(Hit, From, From + Aim * 1000.f, FCollisionQueryParams::DefaultQueryParam))
	{
		Point = Hit.ImpactPoint;
	}
	FName Bone = NAME_None;
	FClosestPointOnPhysicsAsset Closest;
	if (Body->GetClosestPointOnPhysicsAsset(Point, Closest, true))
	{
		Point = Closest.ClosestWorldPosition;
		Bone = Closest.BoneName;
	}
	HitDirection = Aim;
	Recoil = 0.45f; // seconds

	if (!Blood->GetStaticMesh())
	{
		Blood->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere")));
		UMaterialInstanceDynamic* Red = UMaterialInstanceDynamic::Create(
			LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial")), this);
		Red->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.09f, 0.002f, 0.001f));
		Blood->SetMaterial(0, Red);
	}
	for (int32 i = 0, Count = FMath::Clamp(int32(Damage), 12, 60); i < Count; ++i)
	{
		const FVector Velocity = -Aim * FMath::FRandRange(40.f, 220.f) + FMath::VRand() * FMath::FRandRange(20.f, 160.f) + FVector(0.f, 0.f, 90.f);
		Drops.Add({ Point, Velocity, FMath::FRandRange(0.35f, 0.9f) });
	}

	if (!Lodged && Damage >= Health && Human && Human->IsHolding(TEXT("Flint Spear")))
	{
		if (UStaticMesh* Spear = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Weapons/SM_Weapon_FlintSpear.SM_Weapon_FlintSpear")))
		{
			const FBox Box = Spear->GetBoundingBox();
			const FVector Size = Box.GetSize();
			const int32 Long = Size.X > Size.Y ? (Size.X > Size.Z ? 0 : 2) : (Size.Y > Size.Z ? 1 : 2);
			FVector Axis = FVector::ZeroVector;
			Axis[Long] = 1.f; // the point is at the positive end
			const FQuat Rotation = FQuat::FindBetweenNormals(Axis, Aim);
			FVector Tip = Box.GetCenter();
			Tip[Long] = Box.Max[Long];
			Lodged = NewObject<UStaticMeshComponent>(this);
			Lodged->SetStaticMesh(Spear);
			Lodged->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Lodged->RegisterComponent();
			Lodged->SetWorldLocationAndRotation(Point + Aim * 28.f - Rotation.RotateVector(Tip), Rotation);
			Lodged->AttachToComponent(Body, FAttachmentTransformRules::KeepWorldTransform, Bone);
		}
	}
}

void ASapienEntityActor::Die()
{
	const bool bWasRunning = State == ESapienCreatureState::Flee || State == ESapienCreatureState::Chase;
	Momentum = bWasRunning ? LastSpeed : 0.f;
	DeadTime = 0.f;
	DeathStart = GetActorTransform();
	Carrion = nullptr;
	Enter(ESapienCreatureState::Dead, 240.f);
	HitBox->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);

	// Scavengers smell a fresh kill and come to it.
	for (TActorIterator<ASapienEntityActor> It(GetWorld()); It; ++It)
	{
		ASapienEntityActor* Other = *It;
		if ((Other->Type == ESapienEntityType::CaveHyena || Other->Type == ESapienEntityType::Wolf) && Other->IsAlive()
			&& (Other->State == ESapienCreatureState::Idle || Other->State == ESapienCreatureState::Wander || Other->State == ESapienCreatureState::Rest)
			&& FVector::DistSquared2D(Other->GetActorLocation(), GetActorLocation()) < FMath::Square(9000.f))
		{
			Other->Carrion = this;
			Other->Goal = GetActorLocation();
			Other->Enter(ESapienCreatureState::Wander, 90.f);
		}
	}
}

/** The collapse: run-out of momentum, then the whole frame settles onto the plane of the ground under it. */
void ASapienEntityActor::TickDead(float DeltaSeconds)
{
	DeadTime += DeltaSeconds;
	if (!Species || Species->Move == ELocomotion::Water)
	{
		return;
	}
	const FVector Extent = HitBox->GetUnscaledBoxExtent();
	FVector2D At(GetActorLocation());
	if (Momentum > 5.f)
	{
		const FVector Step = DeathStart.GetRotation().GetForwardVector().GetSafeNormal2D() * Momentum * DeltaSeconds;
		FVector Normal;
		if (!HitsSolid(Step, Normal) && CanStandAt(At + FVector2D(Step))) At += FVector2D(Step);
		else Momentum = 0.f;
		Momentum *= FMath::Exp(-4.f * DeltaSeconds);
	}
	else if (DeadTime > 1.5f)
	{
		return; // at rest
	}
	const FGround Here = Ground(At);
	if (Here.Depth() > Extent.Z * 0.9f)
	{
		return; // afloat
	}
	const float Reach = FMath::Max(Extent.X * 0.8f, 30.f);
	const FVector Normal = FVector(Ground(At - FVector2D(Reach, 0.f)).Z - Ground(At + FVector2D(Reach, 0.f)).Z,
		Ground(At - FVector2D(0.f, Reach)).Z - Ground(At + FVector2D(0.f, Reach)).Z, 2.f * Reach).GetSafeNormal();
	const FQuat Heading = FRotator(0.f, DeathStart.Rotator().Yaw, 0.f).Quaternion();
	const FQuat Settled = FQuat::FindBetweenNormals(FVector::UpVector, Normal) * Heading;
	const float T = FMath::Clamp(DeadTime / 0.9f, 0.f, 1.f);
	const float Fall = T * T * (3.f - 2.f * T);
	// pivot on the ground contact, not on the middle of the box, so nothing floats on a slope
	const FVector Rest = FVector(At, Here.Z) + Normal * Extent.Z;
	const FVector Start(At, DeathStart.GetLocation().Z);
	SetActorLocationAndRotation(FMath::Lerp(Start, Rest, Fall), FQuat::Slerp(DeathStart.GetRotation(), Settled, Fall));
}

/** Flinch, strike lunge, snake weave, blood and the carcass wound. */
void ASapienEntityActor::TickBody(float DeltaSeconds)
{
	FVector Offset = FVector::ZeroVector;
	float Weave = 0.f;
	if (Recoil > 0.f)
	{
		Recoil = FMath::Max(0.f, Recoil - DeltaSeconds);
		const float T = 1.f - Recoil / 0.45f;
		Offset += GetActorTransform().InverseTransformVectorNoScale(HitDirection) * 14.f * FMath::Sin(PI * FMath::Sqrt(T)) * (1.f - T);
	}
	if (Type == ESapienEntityType::Viper && State != ESapienCreatureState::Dead)
	{
		const float HalfLen = HitBox->GetUnscaledBoxExtent().X;
		if (State == ESapienCreatureState::Attack)
		{
			// draw back, strike with rising speed, recover slowly
			const float T = FMath::Clamp(1.f - StateTime, 0.f, 1.f);
			const float Reach = T < 0.3f ? -0.3f * FMath::Sin(T / 0.3f * HALF_PI)
				: T < 0.45f ? -0.3f + 1.2f * FMath::Cube((T - 0.3f) / 0.15f)
				: 0.9f * FMath::Square(1.f - (T - 0.45f) / 0.55f);
			Offset.X += Reach * HalfLen;
		}
		else if (State == ESapienCreatureState::Wander || State == ESapienCreatureState::Chase || State == ESapienCreatureState::Flee)
		{
			const float Phase = GetWorld()->GetTimeSeconds() * (State == ESapienCreatureState::Wander ? 4.f : 9.f) + GetUniqueID() % 7;
			Weave = 14.f * FMath::Sin(Phase);
			Offset.Y += 0.12f * HalfLen * FMath::Cos(Phase);
		}
	}
	Body->SetRelativeLocationAndRotation(BodyRest + Offset, BodyFacing + FRotator(0.f, Weave, 0.f));

	if (Drops.Num() || Blood->GetInstanceCount())
	{
		Blood->ClearInstances();
		for (int32 i = Drops.Num() - 1; i >= 0; --i)
		{
			FDrop& D = Drops[i];
			D.Life -= DeltaSeconds;
			D.Velocity.Z -= 980.f * DeltaSeconds;
			D.Position += D.Velocity * DeltaSeconds;
			if (D.Life <= 0.f || D.Position.Z < Ground(FVector2D(D.Position)).Z)
			{
				Drops.RemoveAtSwap(i);
				continue;
			}
			const FVector Size(0.022f, 0.008f, 0.008f);
			Blood->AddInstance(FTransform(D.Velocity.Rotation(), D.Position, Size), true);
		}
	}

	// The deer carcass: belly opened with the gut in it, then hollow once someone has eaten.
	if (Type == ESapienEntityType::Deer && State == ESapienCreatureState::Dead && DeadTime > 0.3f && WoundMeat != Meat)
	{
		const TCHAR* Name = Meat >= 3 ? TEXT("SM_DeerWound_Full") : TEXT("SM_DeerWound_Empty");
		const FReferenceSkeleton& Ref = Body->GetSkeletalMeshAsset()->GetRefSkeleton();
		const int32 Spine = Ref.FindBoneIndex(TEXT("spine"));
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Animals/Carcass/%s.%s"), Name, Name));
		WoundMeat = Meat;
		if (Mesh && Spine != INDEX_NONE)
		{
			if (!Wound)
			{
				Wound = NewObject<UStaticMeshComponent>(this);
				Wound->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				Wound->RegisterComponent();
				// the mesh is authored in the creature's own frame (feet at the origin)
				const FTransform Bone = FAnimationRuntime::GetComponentSpaceTransformRefPose(Ref, Spine);
				Wound->AttachToComponent(Body, FAttachmentTransformRules::KeepRelativeTransform, TEXT("spine"));
				Wound->SetRelativeTransform(Bone.Inverse());
			}
			Wound->SetStaticMesh(Mesh);
		}
	}
}

void ASapienEntityActor::ApplyHit(float Damage, const AActor* Attacker)
{
	if (!IsAlive() || !bHasHealth || !Species || Species->Move == ELocomotion::Swarm)
	{
		return;
	}
	Impact(Damage, Attacker);
	Health = FMath::Max(0.f, Health - Damage);
	if (Health <= 0.f)
	{
		Die();
		return;
	}
	const bool bFightsBack = Species->Temper == ETemper::Hunter || Species->Temper == ETemper::Defensive;
	if (bFightsBack && Health > MaxHealth * 0.3f)
	{
		Target = const_cast<AActor*>(Attacker);
		Enter(ESapienCreatureState::Chase, 10.f);
	}
	else
	{
		Alarm(Attacker);
	}
}

/** Decides what to do, a few times a second: danger first, then hunting, then needs. */
void ASapienEntityActor::Think()
{
	const ASapienCharacter* Player = Cast<ASapienCharacter>(UGameplayStatics::GetPlayerPawn(this, 0));
	const FVector Location = GetActorLocation();
	const float PlayerDist = Player ? FVector::Dist(Player->GetActorLocation(), Location) : BIG_NUMBER;
	const bool bActive = IsActiveNow();

	if (Species->Temper == ETemper::Companion)
	{
		// The camp dog stays near a person it can see, and settles when they stop.
		if (Player && PlayerDist < Species->Sight)
		{
			if (PlayerDist > 450.f)
			{
				Goal = Player->GetActorLocation();
				Enter(PlayerDist > 1200.f ? ESapienCreatureState::Chase : ESapienCreatureState::Wander, 1.f);
				return;
			}
			if (State == ESapienCreatureState::Wander || State == ESapienCreatureState::Chase)
			{
				Enter(ESapienCreatureState::Idle, 4.f);
				return;
			}
		}
	}

	if (State == ESapienCreatureState::Flee || State == ESapienCreatureState::Chase || State == ESapienCreatureState::Attack)
	{
		return;
	}

	// Sleepers only notice what comes very close; crouching shrinks detection, especially from behind.
	const float Alertness = State == ESapienCreatureState::Rest ? 0.3f : 1.f;
	if (Player && PlayerDist < Species->Sight * Alertness)
	{
		if (Species->Temper == ETemper::Timid)
		{
			float SpookDist = Species->Sight * 0.6f * Alertness;
			if (Player->bIsCrouched)
			{
				const FVector ToPlayer = (Player->GetActorLocation() - Location).GetSafeNormal2D();
				const float Facing = FVector::DotProduct(GetActorForwardVector().GetSafeNormal2D(), ToPlayer);
				SpookDist = Facing > 0.35f ? 500.f : 160.f;
			}
			if (PlayerDist < SpookDist)
			{
				Alarm(Player);
				return;
			}
		}
		if (Species->Temper == ETemper::Defensive && PlayerDist < FMath::Min(Species->Sight * 0.5f, 450.f))
		{
			Target = const_cast<ASapienCharacter*>(Player);
			Enter(ESapienCreatureState::Chase, 6.f);
			return;
		}
		if (Species->Temper == ETemper::Hunter && (PlayerDist < 700.f || (Hunger > 0.55f && bActive && PlayerDist < Species->Sight * 0.5f)))
		{
			Target = const_cast<ASapienCharacter*>(Player);
			Enter(ESapienCreatureState::Chase, 12.f);
			return;
		}
	}

	if (Species->Temper == ETemper::Timid || Species->Temper == ETemper::Defensive || (Species->Temper == ETemper::Hunter && Hunger > 0.5f && bActive))
	{
		for (TActorIterator<ASapienEntityActor> It(GetWorld()); It; ++It)
		{
			ASapienEntityActor* Other = *It;
			const float Dist = FVector::Dist2D(Other->GetActorLocation(), Location);
			if (Other == this || !Other->IsAlive() || Dist > Species->Sight)
			{
				continue;
			}
			if (Species->Temper == ETemper::Hunter && IsPreyOf(Type, Other->Type))
			{
				Target = Other;
				Enter(ESapienCreatureState::Chase, 14.f);
				CallPack(Other);
				return;
			}
			if (Species->Temper != ETemper::Hunter && IsPreyOf(Other->Type, Type) && Dist < Species->Sight * 0.5f)
			{
				Alarm(Other);
				return;
			}
		}
	}

	if (StateTime > 0.f && (State != ESapienCreatureState::Rest || !bActive))
	{
		return;
	}

	if (!bActive)
	{
		Enter(ESapienCreatureState::Rest, 8.f);
		return;
	}
	if (Species->Move == ELocomotion::Water)
	{
		if (FindGoal(1800.f, false))
		{
			Enter(ESapienCreatureState::Wander, 12.f);
		}
		return;
	}
	if (State == ESapienCreatureState::Rest)
	{
		Enter(ESapienCreatureState::Idle, 3.f); // wake up
		return;
	}
	const float Roll = FMath::FRand();
	if (Thirst > 0.8f && FindGoal(4500.f, true))
	{
		Enter(ESapienCreatureState::Drink, 60.f);
		ClipIndex = -1;
	}
	else if (Hunger > 0.4f && Species->Temper != ETemper::Hunter && Roll < 0.65f)
	{
		Enter(ESapienCreatureState::Graze, FMath::FRandRange(8.f, 20.f));
	}
	else if (Roll < 0.55f && FindGoal(Species->Temper == ETemper::Hunter ? 3000.f : 1200.f, false))
	{
		Enter(ESapienCreatureState::Wander, 25.f);
	}
	else
	{
		Enter(ESapienCreatureState::Idle, FMath::FRandRange(3.f, 9.f));
	}
}

void ASapienEntityActor::CallPack(AActor* Victim)
{
	if (Type != ESapienEntityType::Wolf && Type != ESapienEntityType::CaveLion && Type != ESapienEntityType::CaveHyena)
	{
		return;
	}
	for (TActorIterator<ASapienEntityActor> It(GetWorld()); It; ++It)
	{
		ASapienEntityActor* Other = *It;
		if (Other != this && Other->Type == Type && Other->IsAlive() && Other->State != ESapienCreatureState::Flee
			&& FVector::DistSquared2D(Other->GetActorLocation(), GetActorLocation()) < FMath::Square(2500.f))
		{
			Other->Target = Victim;
			Other->Enter(ESapienCreatureState::Chase, 14.f);
		}
	}
}

void ASapienEntityActor::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!Species)
	{
		return;
	}

	APawn* Player = UGameplayStatics::GetPlayerPawn(this, 0);
	const float PlayerDist = Player ? FVector::Dist(Player->GetActorLocation(), GetActorLocation()) : 0.f;
	// Distant animals live on a coarser clock.
	// The random factor spreads them over frames; equal intervals would update hundreds in the same frame.
	SetActorTickInterval(PlayerDist < 5000.f ? 0.f : (PlayerDist < 14000.f ? 0.1f : 0.5f) * FMath::FRandRange(0.6f, 1.4f));
	DeltaSeconds = FMath::Min(DeltaSeconds, 0.6f);

	if (Species->Move == ELocomotion::Swarm)
	{
		TickSwarm(DeltaSeconds);
		return;
	}

	StateTime -= DeltaSeconds;
	if (State == ESapienCreatureState::Dead)
	{
		TickDead(DeltaSeconds);
		TickBody(DeltaSeconds);
		// A carcass lies for a while; later a young animal takes its place at the herd's home.
		if (StateTime <= 0.f && !SapienSeenByPlayer(GetWorld(), GetActorLocation()) && !SapienSeenByPlayer(GetWorld(), FVector(Home.X, Home.Y, Ground(FVector2D(Home)).Z)))
		{
			Meat = 3;
			WoundMeat = -1;
			Drops.Reset();
			Blood->ClearInstances();
			if (Wound) { Wound->DestroyComponent(); Wound = nullptr; }
			if (Lodged) { Lodged->DestroyComponent(); Lodged = nullptr; }
			Health = MaxHealth;
			Meat = 3;
			HitBox->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
			Place(FVector2D(Home), FMath::FRandRange(0.f, 360.f), 0.f);
			Enter(ESapienCreatureState::Idle, 4.f);
		}
		return;
	}

	Hunger = FMath::Min(1.f, Hunger + DeltaSeconds / 240.f);
	const FSapienClock* Now = ClockOf(GetWorld());
	const bool bDrought = Now && Now->CurrentEvent == ESapienEvent::Drought;
	Thirst = FMath::Min(1.f, Thirst + DeltaSeconds / (bDrought ? 100.f : 300.f));
	AttackCooldown -= DeltaSeconds;
	SenseTimer -= DeltaSeconds;
	TickBody(DeltaSeconds);
	if (SenseTimer <= 0.f)
	{
		SenseTimer = FMath::FRandRange(0.3f, 0.5f);
		Think();
	}

	// Rising water: land animals wade, then flee uphill, and drown if they stay under.
	if (Species->Move == ELocomotion::Land)
	{
		const FVector At = GetActorLocation();
		const float Half = HitBox->GetUnscaledBoxExtent().Z;
		const float Depth = Ground(FVector2D(At)).Depth();
		if (Depth > Half)
		{
			FVector2D Best(At);
			float BestZ = Ground(Best).Z;
			for (int32 k = 0; k < 8; ++k)
			{
				const FVector2D P = FVector2D(At) + FVector2D(FMath::Cos(k * PI / 4.f), FMath::Sin(k * PI / 4.f)) * 800.f;
				if (Ground(P).Z > BestZ) { BestZ = Ground(P).Z; Best = P; }
			}
			Goal = FVector(Best, BestZ);
			if (State != ESapienCreatureState::Flee) Enter(ESapienCreatureState::Flee, 3.f);
			if (Depth > Half * 2.2f)
			{
				// drowning: no attacker, so no alarm call
				Health = FMath::Max(0.f, Health - MaxHealth * DeltaSeconds / 20.f);
				if (bHasHealth && Health <= 0.f)
				{
					Die();
					return;
				}
			}
		}
	}

	switch (State)
	{
	case ESapienCreatureState::Wander:
		if (Carrion.IsValid() && !Carrion->IsAlive() && FVector::Dist2D(GetActorLocation(), Goal) < HitBox->GetUnscaledBoxExtent().X + 100.f)
		{
			Carrion = nullptr;
			Hunger = 0.f;
			Enter(ESapienCreatureState::Graze, 25.f);
			break;
		}
		if (FVector::Dist2D(GetActorLocation(), Goal) < 80.f || StateTime <= 0.f)
		{
			Enter(ESapienCreatureState::Idle, FMath::FRandRange(2.f, 7.f));
		}
		else
		{
			Move(DeltaSeconds, Species->Walk * Scale / (Species->Rig ? Species->Scale : 1.f));
		}
		break;

	case ESapienCreatureState::Drink:
		if (FVector::Dist2D(GetActorLocation(), Goal) > 90.f && StateTime > 8.f)
		{
			Move(DeltaSeconds, Species->Walk * Scale * 1.3f / (Species->Rig ? Species->Scale : 1.f));
		}
		else
		{
			if (ClipIndex != ClipEat)
			{
				StateTime = 8.f;
				Play(ClipEat, true, 0.7f);
			}
			Thirst = FMath::Max(0.f, Thirst - DeltaSeconds / 6.f);
		}
		break;

	case ESapienCreatureState::Graze:
		Hunger = FMath::Max(0.f, Hunger - DeltaSeconds / 30.f);
		break;

	case ESapienCreatureState::Rest:
		if (Species->Rig && ClipIndex == ClipDeath && !Body->IsPlaying())
		{
			Play(ClipSleep, true);
		}
		break;

	case ESapienCreatureState::Flee:
	{
		const AActor* Threat = Target.Get();
		if (!Threat || StateTime <= 0.f)
		{
			Enter(ESapienCreatureState::Idle, 3.f);
			break;
		}
		const FVector Away = (GetActorLocation() - Threat->GetActorLocation()).GetSafeNormal2D();
		Goal = GetActorLocation() + Away * 1500.f;
		Move(DeltaSeconds, Species->Run * Scale / (Species->Rig ? Species->Scale : 1.f));
		break;
	}

	case ESapienCreatureState::Chase:
	{
		AActor* Victim = Target.Get();
		if (Species->Temper == ETemper::Companion)
		{
			if (StateTime <= 0.f)
			{
				Enter(ESapienCreatureState::Idle, 4.f); // the person got out of sight
				break;
			}
			Move(DeltaSeconds, Species->Run * 0.8f);
			break;
		}
		if (!Victim || StateTime <= 0.f)
		{
			Hunger = FMath::Max(0.f, Hunger - 0.2f); // gives up for a while
			Enter(ESapienCreatureState::Idle, 5.f);
			break;
		}
		ASapienEntityActor* Prey = Cast<ASapienEntityActor>(Victim);
		const float Reach = HitBox->GetUnscaledBoxExtent().X + (Prey ? Prey->HitBox->GetUnscaledBoxExtent().Y : 40.f) + 40.f;
		Goal = Victim->GetActorLocation();
		if (FVector::Dist2D(GetActorLocation(), Goal) > Reach)
		{
			Move(DeltaSeconds, Species->Run * Scale / (Species->Rig ? Species->Scale : 1.f));
		}
		else if (AttackCooldown <= 0.f)
		{
			AttackCooldown = 1.8f;
			const float Time = StateTime;
			Enter(ESapienCreatureState::Attack, 1.f);
			if (Prey)
			{
				Prey->ApplyHit(Species->Damage * 2.5f, this);
				if (!Prey->IsAlive())
				{
					// Feed at the carcass.
					Hunger = 0.f;
					Target = nullptr;
					Enter(ESapienCreatureState::Graze, 25.f);
				}
			}
			else if (ASapienCharacter* Human = Cast<ASapienCharacter>(Victim))
			{
				const FSapienClock* Clock = ClockOf(GetWorld());
				const float Multiplier = Clock ? Clock->GetDifficultyMultiplier() : 1.f;
				Human->HealthBar = FMath::Max(0.f, Human->HealthBar - Species->Damage * Multiplier);
			}
		}
		else
		{
			Play(ClipIdle, true);
		}
		break;
	}

	case ESapienCreatureState::Attack:
		if (StateTime <= 0.f)
		{
			Enter(Target.IsValid() ? ESapienCreatureState::Chase : ESapienCreatureState::Idle, 8.f);
		}
		break;

	default:
		break;
	}

	// Keep herd mates from standing inside one another.
	if (State != ESapienCreatureState::Rest && PlayerDist < 8000.f)
	{
		for (TActorIterator<ASapienEntityActor> It(GetWorld()); It; ++It)
		{
			ASapienEntityActor* Other = *It;
			if (Other == this || Other->Type != Type)
			{
				continue;
			}
			const FVector Apart = GetActorLocation() - Other->GetActorLocation();
			const float Need = HitBox->GetUnscaledBoxExtent().X * 1.2f;
			const float Dist = Apart.Size2D();
			if (Dist < Need && Dist > 1.f)
			{
				const FVector2D Pushed = FVector2D(GetActorLocation()) + FVector2D(Apart) / Dist * FMath::Min(Need - Dist, 60.f * DeltaSeconds);
				FVector Normal;
				if (CanStandAt(Pushed) && !HitsSolid(FVector(Pushed - FVector2D(GetActorLocation()), 0.f), Normal))
				{
					Place(Pushed, GetActorRotation().Yaw, DeltaSeconds);
				}
			}
		}
	}
}

/** Insects orbit their centre on independent looping paths; the whole cloud drifts around home. */
void ASapienEntityActor::TickSwarm(float DeltaSeconds)
{
	const bool bOut = IsActiveNow();
	Swarm->SetVisibility(bOut);
	if (!bOut)
	{
		return;
	}
	const float Time = GetWorld()->GetTimeSeconds() + GetUniqueID() % 97;
	const bool bFlies = Type == ESapienEntityType::FliesAndMaggots;
	const bool bBees = Type == ESapienEntityType::Bees;
	const float Height = bFlies ? 45.f : bBees ? 150.f : 120.f;
	const float Spread = bFlies ? 55.f : bBees ? 80.f : 90.f;
	const FVector2D Drift = FVector2D(Home) + FVector2D(FMath::Sin(Time * 0.07f), FMath::Cos(Time * 0.05f)) * (bFlies ? 20.f : 250.f);
	const FGround Here = Ground(Drift);
	SetActorLocation(FVector(Drift, FMath::Max(Here.Z, Here.bWet ? Here.WaterZ : Here.Z) + Height));

	const FVector Size = bBees ? FVector(0.016f, 0.009f, 0.009f) : bFlies ? FVector(0.009f, 0.006f, 0.005f) : FVector(0.008f, 0.003f, 0.003f);
	TArray<FTransform> Insects;
	Insects.Reserve(Species->Insects);
	for (int32 i = 0; i < Species->Insects; ++i)
	{
		const float P = i * 2.399f;
		const float S = 1.3f + (i % 7) * 0.31f;
		const FVector Offset(FMath::Sin(Time * S + P) * Spread * (0.4f + (i % 5) * 0.15f),
			FMath::Cos(Time * S * 1.21f + P * 1.7f) * Spread * (0.4f + (i % 3) * 0.3f),
			FMath::Sin(Time * S * 1.63f + P * 2.3f) * Spread * 0.4f);
		const FVector Heading(FMath::Cos(Time * S + P), -FMath::Sin(Time * S * 1.21f + P * 1.7f), 0.f);
		Insects.Add(FTransform(Heading.Rotation(), Offset, Size));
	}
	Swarm->BatchUpdateInstancesTransforms(0, Insects, false, true, true);

	ASapienCharacter* Player = Cast<ASapienCharacter>(UGameplayStatics::GetPlayerPawn(this, 0));
	if (Species->Damage > 0.f && Player && FVector::Dist(Player->GetActorLocation(), GetActorLocation()) < Spread + 60.f)
	{
		Player->HealthBar = FMath::Max(0.f, Player->HealthBar - Species->Damage * 0.25f * DeltaSeconds);
	}
}
