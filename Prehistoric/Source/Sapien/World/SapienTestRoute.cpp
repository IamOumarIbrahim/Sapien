#include "World/SapienTestRoute.h"
#include "World/SapienBiomeWorld.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "UObject/ConstructorHelpers.h"

ASapienTestRoute::ASapienTestRoute()
{
	Stones = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("CairnStones"));
	RootComponent = Stones;
	Stones->SetCollisionProfileName(TEXT("BlockAll"));

	static ConstructorHelpers::FObjectFinder<UStaticMesh> Rock(TEXT("/Game/Environment/PropsRealistic/boulder_01/boulder_01_1k/StaticMeshes/boulder_01_1k.boulder_01_1k"));
	if (Rock.Succeeded())
	{
		Stones->SetStaticMesh(Rock.Object);
	}

	Waypoints = { {0, 0}, {800, -300}, {1900, -400}, {3000, -1000}, {4200, -900}, {5200, 0} };
}

void ASapienTestRoute::BeginPlay()
{
	Super::BeginPlay();


	TActorIterator<ASapienBiomeWorld> Terrain(GetWorld());
	if (!Terrain || !Stones->GetStaticMesh())
	{
		return;
	}
	Stones->ClearInstances();
	const FBox Box = Stones->GetStaticMesh()->GetBoundingBox();
	const FVector MeshSize = Box.GetSize();
	FRandomStream Rng(1207);

	for (int32 i = 1; i < Waypoints.Num(); ++i)
	{
		// Stand the cairn beside the path so it never blocks it.
		const FVector2D Dir = (Waypoints[i] - Waypoints[i - 1]).GetSafeNormal();
		const FVector2D P = Waypoints[i] + FVector2D(-Dir.Y, Dir.X) * 170.f;

		// The last cairn is taller to mark the end of the route.
		const bool bLast = i == Waypoints.Num() - 1;
		const int32 Count = bLast ? 6 : 4;
		float Width = bLast ? 120.f : 85.f;

		// Base stone is sunk below the lowest ground under its footprint.
		float Ground = Terrain->GetTerrainHeightAt(P.X, P.Y);
		for (const FVector2D& Off : { FVector2D(1, 0), FVector2D(-1, 0), FVector2D(0, 1), FVector2D(0, -1) })
		{
			Ground = FMath::Min(Ground, Terrain->GetTerrainHeightAt(P.X + Off.X * Width * 0.5f, P.Y + Off.Y * Width * 0.5f));
		}

		float Z = Ground;
		for (int32 s = 0; s < Count; ++s)
		{
			const float Height = Width * 0.6f;
			const FVector Scale(Width / MeshSize.X, Width / MeshSize.Y, Height / MeshSize.Z);
			const FRotator Rot(0.f, Rng.FRandRange(0.f, 360.f), 0.f);
			// Each stone beds into the one below, so the rounded rock shapes touch.
			const FVector Centre(P.X, P.Y, Z + Height * 0.2f);
			Stones->AddInstance(FTransform(Rot, Centre - Rot.RotateVector(Box.GetCenter() * Scale), Scale), true);
			Z = Centre.Z + Height * 0.45f;
			Width *= 0.76f;
		}
	}
}
