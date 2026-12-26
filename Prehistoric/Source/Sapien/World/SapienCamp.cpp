#include "World/SapienCamp.h"
#include "World/SapienBiomeWorld.h"
#include "World/SapienRest.h"
#include "World/SapienTerrainGen.h"
#include "Entities/SapienCampfireActor.h"
#include "Entities/SapienPickupActor.h"
#include "Entities/SapienTribesperson.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "EngineUtils.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "PhysicsEngine/BodySetup.h"

namespace
{
	UStaticMesh* Prop(const TCHAR* Name)
	{
		return LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Props/%s/SM_Prop_%s.SM_Prop_%s"), Name, Name, Name));
	}

	/** Stands a mesh on the lowest ground under its footprint, so a slope buries an edge instead of leaving a gap. */
	void Put(UWorld& World, const ASapienBiomeWorld& Terrain, UStaticMesh* Mesh, FVector2D At, float Yaw, float Scale = 1.f, float Lift = 0.f, bool bLoose = false)
	{
		if (!Mesh)
		{
			UE_LOG(LogTemp, Warning, TEXT("Camp: a prop mesh is missing"));
			return;
		}
		const FBox Box = Mesh->GetBoundingBox();
		float Z = Terrain.GetTerrainHeightAt(At.X, At.Y);
		if (Lift == 0.f)
		{
			for (int32 i = 0; i < 4; ++i)
			{
				const FVector Corner((i & 1 ? Box.Max.X : Box.Min.X) * 0.7f, (i & 2 ? Box.Max.Y : Box.Min.Y) * 0.7f, 0.f);
				const FVector P = FRotator(0.f, Yaw, 0.f).RotateVector(Corner * Scale);
				Z = FMath::Min(Z, Terrain.GetTerrainHeightAt(At.X + P.X, At.Y + P.Y));
			}
		}
		// Models with their lowest point above or below the pivot are set down on it.
		Z += Lift - FMath::Max(Box.Min.Z, 0.0) * Scale;
		AStaticMeshActor* Actor = World.SpawnActor<AStaticMeshActor>(FVector(At, Z), FRotator(0.f, Yaw, 0.f));
		Actor->SetMobility(EComponentMobility::Movable);
		Actor->GetStaticMeshComponent()->SetStaticMesh(Mesh);
		Actor->SetActorScale3D(FVector(Scale));
		if (bLoose) Actor->SetActorTransform(SapienRest::Settle(Mesh, Actor->GetActorTransform()));
		// The models carry no collision: anything knee high or more gets a box, so nobody walks through it.
		const bool bSimple = Mesh->GetBodySetup() && (Mesh->GetBodySetup()->AggGeom.GetElementCount() > 0
			|| Mesh->GetBodySetup()->CollisionTraceFlag == CTF_UseComplexAsSimple);
		if (!bSimple && Box.GetSize().Z * Scale > 40.f)
		{
			UBoxComponent* Solid = NewObject<UBoxComponent>(Actor);
			Solid->SetupAttachment(Actor->GetRootComponent());
			Solid->SetRelativeLocation(Box.GetCenter());
			Solid->SetBoxExtent(Box.GetExtent() * 0.85f);
			Solid->SetCollisionProfileName(TEXT("BlockAll"));
			Solid->RegisterComponent();
		}
		UE_LOG(LogTemp, Display, TEXT("Camp: %s size %s collision %d at %s"), *Mesh->GetName(), *Box.GetSize().ToCompactString(),
			Mesh->GetBodySetup() ? Mesh->GetBodySetup()->AggGeom.GetElementCount() : 0, *Actor->GetActorLocation().ToCompactString());
	}
}

namespace
{
	namespace T = SapienTerrain;

	UStaticMesh* Made(const TCHAR* Name)
	{
		return LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Environment/CampProps/%s.%s"), Name, Name));
	}

	/** A camp's own frame: X metres towards its open side, Y metres to the right. */
	struct FPlace
	{
		UWorld& World;
		const ASapienBiomeWorld& Terrain;
		FVector2D At;
		float Yaw;

		FVector2D To(float X, float Y) const { return At + FVector2D(X * 100.f, Y * 100.f).GetRotated(Yaw); }
		void Set(UStaticMesh* Mesh, float X, float Y, float Turn, float Scale = 1.f, float Lift = 0.f) const
		{
			Put(World, Terrain, Mesh, To(X, Y), Yaw + Turn, Scale, Lift);
		}
		/** A person at (X, Y) looking at (LookX, LookY). */
		void Person(const TCHAR* Name, ESapienRoutine Routine, float X, float Y, float LookX, float LookY) const
		{
			const FVector2D P = To(X, Y), L = To(LookX, LookY) - P;
			const FVector Spot(P, Terrain.GetTerrainHeightAt(P.X, P.Y));
			// the mesh looks along +Y
			const FRotator Face(0.f, FMath::RadiansToDegrees(FMath::Atan2(L.Y, L.X)) - 90.f, 0.f);
			ASapienTribesperson* Who = World.SpawnActor<ASapienTribesperson>(Spot, Face);
			if (Who && !Who->Setup(Name, Routine)) { UE_LOG(LogTemp, Warning, TEXT("Camp: no tribe member %s"), Name); Who->Destroy(); }
		}
		void Fire(float X, float Y) const
		{
			const FVector2D P = To(X, Y);
			Set(Made(TEXT("SM_Camp_Hearth")), X, Y, 0.f);
			World.SpawnActor<ASapienCampfireActor>(FVector(P, Terrain.GetTerrainHeightAt(P.X, P.Y)), FRotator::ZeroRotator);
		}
		void Flint(float X, float Y) const
		{
			const FVector2D P = To(X, Y);
			if (ASapienPickupActor* Item = World.SpawnActor<ASapienPickupActor>(FVector(P, Terrain.GetTerrainHeightAt(P.X, P.Y)), FRotator::ZeroRotator))
			{
				Item->SetItem(TEXT("Flint"));
			}
		}
	};

	/** The things every lived-in camp has around its fire. */
	void Household(const FPlace& C, const TCHAR* Midden)
	{
		C.Fire(0.f, 0.f);
		C.Set(Made(TEXT("SM_Camp_KnapStation")), 1.2f, 3.4f, 30.f);
		C.Set(Made(TEXT("SM_Camp_Woodpile")), -2.2f, -4.2f, 75.f);
		C.Set(Made(TEXT("SM_Camp_Bedding")), -3.4f, 2.4f, 65.f);
		C.Set(Made(TEXT("SM_Camp_Bedding")), -3.9f, 0.6f, 95.f);
		C.Set(Made(Midden), 3.0f, -5.8f, 15.f);
		C.Set(Prop(TEXT("HideFrame")), 2.4f, 5.6f, -70.f);
		C.Set(Prop(TEXT("DryingRack")), -0.6f, -6.4f, 90.f);
		C.Set(Prop(TEXT("LampAndOchre")), -1.3f, 1.4f, 20.f);
	}

	/** Loose things repeated many times, drawn as instances and dropped at a distance. */
	struct FStrew
	{
		AActor* Holder;
		TMap<FName, UHierarchicalInstancedStaticMeshComponent*> Kinds;

		void Add(const ASapienBiomeWorld& Terrain, const TCHAR* Name, const FVector2D& At, float Yaw, float Scale, float CullM, float Sink = 3.f)
		{
			UHierarchicalInstancedStaticMeshComponent*& Set = Kinds.FindOrAdd(Name);
			if (!Set)
			{
				UStaticMesh* Mesh = Made(Name);
				if (!Mesh) return;
				Set = NewObject<UHierarchicalInstancedStaticMeshComponent>(Holder);
				Set->SetupAttachment(Holder->GetRootComponent());
				Set->SetStaticMesh(Mesh);
				Set->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				Set->SetCullDistances(int32(CullM * 80.f), int32(CullM * 100.f));
				Set->RegisterComponent();
			}
			const float D = 100.f;
			const FVector N = FVector(-(Terrain.GetTerrainHeightAt(At.X + D, At.Y) - Terrain.GetTerrainHeightAt(At.X - D, At.Y)) / (2.f * D),
				-(Terrain.GetTerrainHeightAt(At.X, At.Y + D) - Terrain.GetTerrainHeightAt(At.X, At.Y - D)) / (2.f * D), 1.f).GetSafeNormal();
			const FQuat Rot = FQuat::FindBetweenNormals(FVector::UpVector, N) * FQuat(FVector::UpVector, FMath::DegreesToRadians(Yaw));
			Set->AddInstance(FTransform(Rot, FVector(At, Terrain.GetTerrainHeightAt(At.X, At.Y) - Sink), FVector(Scale)), true);
		}
	};

	const T::Vertex& GroundAt(const FVector2D& At)
	{
		const T::Grid& G = T::Get().Inner;
		return G.At(FMath::Clamp(FMath::RoundToInt((At.X * 0.01f - T::X0) / T::Step), 0, T::NX - 1),
		            FMath::Clamp(FMath::RoundToInt((At.Y * 0.01f - T::Y0) / T::Step), 0, T::NY - 1));
	}

	/** Trees, shrubs and boulders give way. */
	void Clear(const ASapienBiomeWorld& Terrain, const FVector2D& At, float RadiusCm)
	{
		TInlineComponentArray<UInstancedStaticMeshComponent*> Growth(&Terrain);
		for (UInstancedStaticMeshComponent* ISM : Growth)
		{
			const TArray<int32> Inside = ISM->GetInstancesOverlappingSphere(FVector(At, Terrain.GetTerrainHeightAt(At.X, At.Y)), RadiusCm, true);
			if (!Inside.IsEmpty()) ISM->RemoveInstances(Inside);
		}
	}
}

void SapienCamp::Populate(UWorld& World, const ASapienBiomeWorld& Terrain, TArray<FVector>& Bare)
{
	using R = ESapienRoutine;
	AActor* Holder = World.SpawnActor<AActor>();
	USceneComponent* Root = NewObject<USceneComponent>(Holder);
	Holder->SetRootComponent(Root);
	Root->RegisterComponent();
	FStrew Strew{ Holder };
	FRandomStream Rng(5150);

	for (const T::Camp& Site : T::Get().Camps)
	{
		const FVector2D Centre(Site.X * 100.f, Site.Y * 100.f);
		const FPlace C{ World, Terrain, Centre, Site.Yaw };
		if (Site.Kind != T::ECamp::Home)
		{
			Clear(Terrain, Centre, 1300.f);
			Bare.Add(FVector(Centre, 560.f));
			UE_LOG(LogTemp, Display, TEXT("Camp: kind %d at %s yaw %.0f"), int32(Site.Kind), *Centre.ToString(), Site.Yaw);
		}
		switch (Site.Kind)
		{
		case T::ECamp::Home:
			C.Person(TEXT("Temperate_Man_A"), R::Knap, 2.4f, 1.9f, 3.4f, 2.6f);
			C.Person(TEXT("Temperate_Woman_A"), R::Tend, -0.4f, -1.25f, 0.f, 0.f);
			C.Person(TEXT("Temperate_Man_B"), R::Watch, 7.5f, -2.4f, 20.f, -3.f);
			break;
		case T::ECamp::Forest:
			Household(C, TEXT("SM_Camp_BoneMidden"));
			C.Set(Prop(TEXT("HideTent")), -6.2f, -2.2f, 10.f);
			C.Set(Prop(TEXT("HideTent")), -5.4f, 4.4f, -35.f);
			C.Set(Prop(TEXT("FoodRack")), 0.5f, 6.8f, 90.f);
			C.Person(TEXT("Temperate_Woman_B"), R::Tend, -1.2f, -0.5f, 0.f, 0.f);
			C.Person(TEXT("Temperate_Man_B"), R::Knap, 0.55f, 3.3f, 1.2f, 3.4f);
			C.Person(TEXT("Temperate_Woman_A"), R::Scrape, 2.2f, 4.5f, 2.4f, 5.6f);
			C.Person(TEXT("Temperate_Man_A"), R::Sit, 0.4f, -2.1f, 0.f, 0.f);
			break;
		case T::ECamp::Cave:
			Put(World, Terrain, Made(TEXT("SM_High_Overhang")), C.To(-7.5f, 0.f), Site.Yaw, 1.f, -10.f);
			Clear(Terrain, C.To(-7.5f, 0.f), 800.f);
			Household(C, TEXT("SM_Camp_BoneMidden"));
			C.Set(Made(TEXT("SM_Camp_Bedding")), -7.6f, -1.4f, 100.f);
			C.Set(Made(TEXT("SM_Camp_Bedding")), -7.4f, 1.6f, 75.f);
			C.Person(TEXT("Highland_Woman_B"), R::Scrape, 2.2f, 4.5f, 2.4f, 5.6f);
			C.Person(TEXT("Temperate_Man_B"), R::Knap, 0.55f, 3.3f, 1.2f, 3.4f);
			C.Person(TEXT("Temperate_Woman_B"), R::Sit, -1.7f, -0.3f, 0.f, 0.f);
			C.Person(TEXT("Highland_Man_B"), R::Watch, 5.f, 1.f, 30.f, 0.f);
			break;
		case T::ECamp::Beach:
			Household(C, TEXT("SM_Camp_ShellMidden"));
			C.Set(Prop(TEXT("HideTent")), -5.8f, -3.0f, 15.f);
			C.Set(Made(TEXT("SM_Camp_FishRack")), 1.8f, -3.6f, 70.f);
			C.Set(Made(TEXT("SM_Camp_FishRack")), 4.2f, -2.6f, 100.f);
			C.Set(Made(TEXT("SM_Camp_ShellMidden")), 5.4f, 4.0f, 140.f, 0.7f);
			C.Set(Made(TEXT("SM_Coast_Driftwood")), -3.8f, 6.0f, 20.f);
			C.Person(TEXT("Coastal_Woman_A"), R::Tend, -1.2f, -0.5f, 0.f, 0.f);
			C.Person(TEXT("Coastal_Man_A"), R::Knap, 0.55f, 3.3f, 1.2f, 3.4f);
			C.Person(TEXT("Coastal_Woman_B"), R::Scrape, 2.2f, 4.5f, 2.4f, 5.6f);
			C.Person(TEXT("Coastal_Man_B"), R::Watch, 7.f, 1.5f, 40.f, 4.f);
			break;
		case T::ECamp::Highland:
			Household(C, TEXT("SM_Camp_BoneMidden"));
			C.Set(Prop(TEXT("HideTent")), -5.8f, -2.6f, 15.f);
			C.Set(Prop(TEXT("HideTent")), -5.2f, 4.2f, -30.f);
			C.Person(TEXT("Highland_Man_A"), R::Knap, 0.55f, 3.3f, 1.2f, 3.4f);
			C.Person(TEXT("Highland_Woman_A"), R::Tend, -1.2f, -0.5f, 0.f, 0.f);
			C.Person(TEXT("Highland_Woman_B"), R::Sit, 0.4f, -2.1f, 0.f, 0.f);
			C.Person(TEXT("Highland_Man_B"), R::Watch, 6.5f, -1.5f, 30.f, -6.f);
			break;
		}

		// cairns mark the path home, one every few strides
		if (Site.Kind == T::ECamp::Highland || Site.Kind == T::ECamp::Cave)
		{
			for (float X = 24.f; X <= 64.f; X += 20.f) C.Set(Made(TEXT("SM_High_Cairn")), X, 3.f, X * 7.f);
		}
		// the highland's reward: a fang of obsidian seen from far off, with flint and healing herbs at its foot
		if (Site.Kind == T::ECamp::Highland)
		{
			const FVector2D Spire = C.To(-10.f, 26.f);
			Clear(Terrain, Spire, 900.f);
			Put(World, Terrain, Made(TEXT("SM_High_ObsidianSpire")), Spire, 40.f, 1.8f);
			Bare.Add(FVector(Spire, 600.f));
			const FPlace S{ World, Terrain, Spire, 0.f };
			for (int32 i = 0; i < 9; ++i)
			{
				const float A = i * 0.7f, D = 8.f + Rng.FRandRange(0.f, 4.f);
				S.Set(Made(TEXT("SM_High_FlintNodules")), D * FMath::Cos(A), D * FMath::Sin(A), Rng.FRandRange(0.f, 360.f));
				S.Flint((D - 1.3f) * FMath::Cos(A + 0.12f), (D - 1.3f) * FMath::Sin(A + 0.12f));
			}
			for (int32 i = 0; i < 90; ++i)
			{
				const float A = Rng.FRandRange(0.f, 6.28f), D = Rng.FRandRange(7.f, 22.f);
				Strew.Add(Terrain, TEXT("SM_High_Herb"), S.To(D * FMath::Cos(A), D * FMath::Sin(A)), Rng.FRandRange(0.f, 360.f), Rng.FRandRange(0.7f, 1.4f), 60.f);
			}
		}
		// the coast's landmark: whale bones up the beach from the camp
		if (Site.Kind == T::ECamp::Beach)
		{
			for (float Along : { 48.f, 62.f, -55.f, 80.f })
			{
				const FVector2D P = Centre + FVector2D(600.f, Along * 100.f);
				const T::Vertex& V = GroundAt(P);
				if (V.Water > T::NoWater || V.H < 0.3f) continue;
				Clear(Terrain, P, 900.f);
				Put(World, Terrain, Made(TEXT("SM_Coast_WhaleBones")), P, 100.f, 1.25f);
				Bare.Add(FVector(P, 500.f));
				UE_LOG(LogTemp, Display, TEXT("Camp: whale bones at %s"), *P.ToString());
				break;
			}
		}
	}

	// The living shore, the whole east coast: wrack line, shells, driftwood, grasses and tide pools.
	const T::Grid& G = T::Get().Inner;
	int32 Placed = 0;
	for (float Ym = -420.f; Ym <= 620.f; Ym += 2.5f)
	{
		// walk in from the sea to the first dry sand
		float Edge = -1.f;
		for (float Xm = G.MinX + (T::NX - 2) * T::Step; Xm > 250.f; Xm -= 1.f)
		{
			const T::Vertex& V = GroundAt(FVector2D(Xm * 100.f, Ym * 100.f));
			if (V.Water <= T::NoWater && V.H > 0.15f && T::LandDistance(Xm, Ym) > 4.f) { Edge = Xm; break; }
		}
		if (Edge < 0.f) continue;
		auto Drop = [&](const TCHAR* Name, float Inland, float Spread, float MinScale, float MaxScale, float CullM)
		{
			const FVector2D P((Edge - Inland + Rng.FRandRange(-Spread, Spread)) * 100.f, (Ym + Rng.FRandRange(-1.2f, 1.2f)) * 100.f);
			const T::Vertex& V = GroundAt(P);
			if (V.Water > T::NoWater || V.H > 6.f || V.Rock > 0.5f || V.Trail > 0.3f) return;
			Strew.Add(Terrain, Name, P, Rng.FRandRange(0.f, 360.f), Rng.FRandRange(MinScale, MaxScale), CullM);
			++Placed;
		};
		// patches along the shore differ, so no stretch looks like the next
		const float Patch = FMath::PerlinNoise1D(Ym / 23.f);
		if (Rng.FRand() < 0.35f + Patch) Drop(TEXT("SM_Coast_ShellBed"), 2.0f, 1.0f, 0.6f, 1.2f, 45.f);
		if (Rng.FRand() < 0.30f - Patch) Drop(TEXT("SM_Coast_Kelp"), 0.8f, 0.6f, 0.6f, 1.3f, 70.f);
		if (Rng.FRand() < 0.09f) Drop(TEXT("SM_Coast_Driftwood"), 5.0f, 2.5f, 0.6f, 1.5f, 160.f);
		if (Rng.FRand() < 0.05f) Drop(TEXT("SM_Coast_TidePool"), 1.6f, 0.6f, 0.8f, 1.6f, 160.f);
		if (Patch > 0.05f) for (int32 i = 0; i < 4; ++i) Drop(TEXT("SM_Coast_Marram"), 13.f, 6.f, 0.7f, 1.5f, 90.f);
	}
	// reed beds on the marsh lake, the pond and the forest tarn
	for (const FVector& Lake : { FVector(62.f, 321.f, 60.f), FVector(-52.f, 92.f, 24.f), FVector(-193.f, 42.f, 42.f) })
	{
		for (int32 i = 0, Beds = 0; i < 2500 && Beds < 130; ++i)
		{
			const float A = Rng.FRandRange(0.f, 6.28f), D = Lake.Z * Rng.FRandRange(0.5f, 1.3f);
			const FVector2D P((Lake.X + D * FMath::Cos(A)) * 100.f, (Lake.Y + D * FMath::Sin(A)) * 100.f);
			const T::Vertex& V = GroundAt(P);
			// ankle deep water or the wet rim
			const bool bRim = V.Water > T::NoWater ? V.Water - V.H < 0.45f : V.Wet > 0.35f;
			if (!bRim || FMath::PerlinNoise2D(P / 700.f) < -0.05f) continue;
			Strew.Add(Terrain, TEXT("SM_Coast_Reeds"), P, Rng.FRandRange(0.f, 360.f), Rng.FRandRange(0.7f, 1.2f), 120.f);
			++Beds;
		}
	}
	UE_LOG(LogTemp, Display, TEXT("Camp: %d pieces strewn along the shore"), Placed);
}

void SapienCamp::Build(UWorld& World, const ASapienBiomeWorld& Terrain, const FVector2D& Fire)
{
	auto Facing = [&Fire](const FVector2D& At, float Offset)
	{
		return float(FMath::RadiansToDegrees(FMath::Atan2(Fire.Y - At.Y, Fire.X - At.X))) + Offset;
	};
	auto Ring = [&](const TCHAR* Name, float X, float Y, float Offset)
	{
		const FVector2D At = Fire + FVector2D(X, Y);
		Put(World, Terrain, Prop(Name), At, Facing(At, Offset));
	};

	// Shelters at the back, work places on both sides; the north stays open as the way in.
	Ring(TEXT("HideTent"), -520.f, -170.f, -90.f);
	Ring(TEXT("HideTent"), -150.f, -580.f, -90.f);
	Ring(TEXT("HideTent"), 390.f, -450.f, -90.f);
	Ring(TEXT("FoodRack"), 540.f, -20.f, 90.f);
	Ring(TEXT("DryingRack"), 480.f, 320.f, 90.f);
	Ring(TEXT("HideFrame"), -470.f, 300.f, 90.f);
	Put(World, Terrain, Prop(TEXT("LampAndOchre")), Fire + FVector2D(120.f, -120.f), 25.f, 1.f, 0.f, true);
	// The knife lies on the work bench.
	Put(World, Terrain, Prop(TEXT("FlintKnife")), Fire + FVector2D(25.f, 220.f), 70.f, 1.f, 79.f);

	// Two fallen trunks to sit on.
	if (UStaticMesh* Log = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Environment/PropsRealistic/dead_tree_trunk_02/dead_tree_trunk_02_1k/StaticMeshes/dead_tree_trunk_02_1k.dead_tree_trunk_02_1k")))
	{
		const FVector Size = Log->GetBoundingBox().GetSize();
		const float Scale = 170.f / FMath::Max(Size.X, Size.Y);
		for (const FVector2D& Seat : { FVector2D(-200.f, -60.f), FVector2D(70.f, -230.f) })
		{
			const FVector2D At = Fire + Seat;
			Put(World, Terrain, Log, At, Facing(At, Size.X > Size.Y ? 90.f : 0.f), Scale, 0.f, true);
		}
	}

	// Palisade round the back, one section after the next.
	if (UStaticMesh* Fence = Prop(TEXT("Palisade")))
	{
		const FVector Size = Fence->GetBoundingBox().GetSize();
		const bool bAlongX = Size.X >= Size.Y;
		const float Section = FMath::Max(Size.X, Size.Y), Distance = 950.f;
		const float Step = FMath::RadiansToDegrees(Section * 0.96f / Distance);
		for (float Angle = 165.f; Angle <= 375.f; Angle += Step)
		{
			const FVector2D At = Fire + FVector2D(FMath::Cos(FMath::DegreesToRadians(Angle)), FMath::Sin(FMath::DegreesToRadians(Angle))) * Distance;
			Put(World, Terrain, Fence, At, Angle + (bAlongX ? 90.f : 0.f));
		}
	}
	Ring(TEXT("StakeTrap"), -470.f, 870.f, 90.f);
	Ring(TEXT("StakeTrap"), 470.f, 870.f, 90.f);
}
