#include "World/SapienCamp.h"
#include "World/SapienBiomeWorld.h"
#include "World/SapienRest.h"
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
		const bool bSimple = Mesh->GetBodySetup() && Mesh->GetBodySetup()->AggGeom.GetElementCount() > 0;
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
