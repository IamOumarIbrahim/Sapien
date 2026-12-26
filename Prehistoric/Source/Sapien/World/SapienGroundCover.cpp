#include "World/SapienGroundCover.h"
#include "World/SapienBiomeWorld.h"
#include "World/SapienProps.h"
#include "World/SapienTerrainGen.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	namespace T = SapienTerrain;
	constexpr float CellCm = 1200.f;

	enum class EGround : uint8 { Meadow, Flowers, Forest, Dry, Stones, Turf, Ferns, Moss, Reeds, Coast };

	struct FCover { const TCHAR* Asset; const TCHAR* Mesh; EGround Ground; float Weight, ScaleMin, ScaleMax; };

	const FCover Cover[] = {
		{ TEXT("grass_medium_01"), TEXT("grass_medium_01_mid_a_LOD0"),   EGround::Meadow, 3.2f, 2.00f, 3.25f },
		{ TEXT("grass_medium_01"), TEXT("grass_medium_01_mid_b_LOD0"),   EGround::Meadow, 3.2f, 2.00f, 3.25f },
		{ TEXT("grass_medium_01"), TEXT("grass_medium_01_large_a_LOD0"), EGround::Meadow, 2.8f, 1.75f, 2.90f },
		{ TEXT("grass_medium_01"), TEXT("grass_medium_01_large_c_LOD0"), EGround::Meadow, 2.8f, 1.75f, 2.90f },
		{ TEXT("grass_medium_01"), TEXT("grass_medium_01_tall_b_LOD0"),  EGround::Meadow, 1.3f, 1.85f, 2.95f },
		{ TEXT("grass_medium_02"), TEXT("grass_medium_02_b"),            EGround::Meadow, 2.8f, 1.75f, 2.90f },
		{ TEXT("flower_gazania"),  TEXT("flower_gazania_e_LOD0"),        EGround::Flowers, 1.f, 1.0f, 1.5f },
		{ TEXT("flower_ursinia"),  TEXT("flower_ursinia_c_LOD0"),        EGround::Flowers, 1.f, 1.0f, 1.5f },
		{ TEXT("dandelion_01"),    TEXT("dandelion_01_b_LOD0"),          EGround::Flowers, 1.f, 1.0f, 1.6f },
		{ TEXT("weed_plant_02"),   TEXT("weed_plant_02_a_LOD0"),         EGround::Flowers, 2.f, 1.1f, 1.9f },
		{ TEXT("nettle_plant"),    TEXT("nettle_plant_tall_a_LOD0"),     EGround::Forest, 2.f, 1.6f, 2.8f },
		{ TEXT("nettle_plant"),    TEXT("nettle_plant_medium_a_LOD0"),   EGround::Forest, 2.f, 1.6f, 2.8f },
		{ TEXT("shrub_03"),        TEXT("shrub_03_a"),                   EGround::Forest, 1.2f,0.9f, 1.6f },
		{ TEXT("weed_plant_02"),   TEXT("weed_plant_02_c_LOD0"),         EGround::Forest, 2.f, 1.3f, 2.2f },
		{ TEXT("grass_medium_02"), TEXT("grass_medium_02_a"),            EGround::Dry, 2.5f, 1.55f, 2.75f },
		{ TEXT("grass_medium_01"), TEXT("grass_medium_01_tall_a_LOD0"),  EGround::Dry, 1.5f, 1.50f, 2.50f },
		{ TEXT("namaqualand_stones_01"), TEXT("namaqualand_stones_01_b"), EGround::Stones, 1.f, 0.8f, 2.2f },
		{ TEXT("stone_01"),        TEXT("stone_01_1k"),                  EGround::Stones, 1.f, 0.7f, 1.8f },
		{ TEXT("rock_09"),         TEXT("rock_09_1k"),                   EGround::Stones, 1.f, 0.7f, 2.0f },
		// low turf that closes the soil between the clumps
		{ TEXT("grass_bermuda_01"), TEXT("grass_bermuda_01_medium_a"), EGround::Turf, 2.f, 1.4f, 2.4f },
		{ TEXT("grass_bermuda_01"), TEXT("grass_bermuda_01_medium_d"), EGround::Turf, 2.f, 1.4f, 2.4f },
		{ TEXT("grass_bermuda_01"), TEXT("grass_bermuda_01_small_b"),  EGround::Turf, 1.f, 1.6f, 2.6f },
		{ TEXT("grass_medium_01"),  TEXT("grass_medium_01_small_a_LOD0"), EGround::Turf, 2.f, 1.3f, 2.4f },
		{ TEXT("fern_02"),          TEXT("fern_02_b"),                 EGround::Ferns, 1.f, 0.45f, 1.1f },
		{ TEXT("fern_02"),          TEXT("fern_02_d"),                 EGround::Ferns, 1.f, 0.45f, 1.1f },
		{ TEXT("rock_moss_set_01"), TEXT("rock_moss_set_01_rock02"),   EGround::Moss, 1.f, 0.5f, 1.3f },
		{ TEXT("rock_moss_set_01"), TEXT("rock_moss_set_01_rock05"),   EGround::Moss, 1.f, 0.5f, 1.3f },
		// tall sedge at the water, wiry grass on the sand
		{ TEXT("grass_medium_01"),  TEXT("grass_medium_01_tall_c_LOD0"), EGround::Reeds, 1.f, 2.4f, 4.0f },
		{ TEXT("grass_medium_02"),  TEXT("grass_medium_02_c"),         EGround::Coast, 1.f, 1.6f, 3.0f },
		{ TEXT("grass_medium_02"),  TEXT("grass_medium_02_e"),         EGround::Coast, 1.f, 1.6f, 3.0f },
	};
	constexpr int32 NumCover = UE_ARRAY_COUNT(Cover);
}

ASapienGroundCover::ASapienGroundCover()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));

	for (int32 k = 0; k < NumCover; ++k)
	{
		ConstructorHelpers::FObjectFinder<UStaticMesh> Finder(*SapienScan(Cover[k].Asset, Cover[k].Mesh));
		UInstancedStaticMeshComponent* ISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(*FString::Printf(TEXT("Cover_%d"), k));
		ISM->SetupAttachment(RootComponent);
		ISM->SetStaticMesh(Finder.Object);
		ISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		ISM->SetWorldPositionOffsetDisableDistance(3000);
		ISM->SetCastShadow(false); // thousands of tiny casters would dominate the shadow cost
		if (Cover[k].Ground != EGround::Stones && Cover[k].Ground != EGround::Moss) SapienFoliage(*ISM);
		CoverLayers.Add(ISM);
	}
}

ASapienGroundCover::FCell ASapienGroundCover::BuildCell(const FIntPoint& Id) const
{
	FCell Cell;
	Cell.PerMesh.SetNum(NumCover);
	const T::Grid& G = T::Get().Inner;
	FRandomStream Rng(HashCombine(GetTypeHash(Id.X), GetTypeHash(Id.Y)));

	auto Pick = [&Rng](EGround Ground)
	{
		float Total = 0.f;
		for (const FCover& C : Cover) if (C.Ground == Ground) Total += C.Weight;
		float Roll = Rng.FRand() * Total;
		for (int32 k = 0; k < NumCover; ++k)
		{
			if (Cover[k].Ground == Ground && (Roll -= Cover[k].Weight) <= 0.f) return k;
		}
		return 0;
	};

	// Jittered grid: one candidate per 0.55 m square (wider clumps fill seamlessly at lower overdraw).
	constexpr int32 Side = 24;
	const float Spacing = CellCm / Side;
	for (int32 j = 0; j < Side; ++j)
	{
		for (int32 i = 0; i < Side; ++i)
		{
			const float X = Id.X * CellCm + (i + Rng.FRand()) * Spacing;
			const float Y = Id.Y * CellCm + (j + Rng.FRand()) * Spacing;
			const float Roll = Rng.FRand(), Kind = Rng.FRand(), Yaw = Rng.FRandRange(0.f, 360.f), Size = Rng.FRand();

			const float u = (X * 0.01f - T::X0) / T::Step, v = (Y * 0.01f - T::Y0) / T::Step;
			if (u < 0.f || v < 0.f || u >= T::NX - 1 || v >= T::NY - 1) continue;
			const int32 I = static_cast<int32>(u), J = static_cast<int32>(v);
			const float fx = u - I, fy = v - J;
			const float H00 = G.At(I, J).H, H10 = G.At(I + 1, J).H, H01 = G.At(I, J + 1).H, H11 = G.At(I + 1, J + 1).H;
			const T::Vertex& S = G.At(fx < 0.5f ? I : I + 1, fy < 0.5f ? J : J + 1);
			if (S.Water > T::NoWater || S.Ice > 0.2f || S.Snow > 0.8f || Roll < S.Trail * 1.3f - 0.1f) continue;
			if (Clearings.ContainsByPredicate([X, Y](const FVector& C) { return FMath::Square(X - C.X) + FMath::Square(Y - C.Y) < FMath::Square(C.Z); })) continue;
			const float Slope = FMath::Max(FMath::Abs(H10 - H00), FMath::Abs(H01 - H00)) / T::Step;
			if (Slope > 0.85f) continue;

			// Patches make meadows thick in places and thin in others.
			const float Patch = FMath::PerlinNoise2D(FVector2D(X, Y) / 900.f);
			const float Flower = FMath::PerlinNoise2D(FVector2D(X + 7000.f, Y - 3000.f) / 600.f);

			EGround Ground;
			if (S.Snow > 0.35f) { if (Roll > 0.05f) continue; Ground = EGround::Dry; } // dry tufts poke through the snow
			else if (S.Rock > 0.45f || S.Ash > 0.4f || Slope > 0.6f) { if (Roll > 0.25f) continue; Ground = EGround::Stones; }
			else if (S.Sand > 0.5f)
			{
				// wiry coastal grass gathers on the upper beach, in tussock fields
				const bool bTussock = S.H > 1.3f && Flower > 0.05f;
				if (Roll > (bTussock ? 0.55f : 0.14f + 0.2f * Patch)) continue;
				Ground = bTussock && Kind < 0.85f ? EGround::Coast : (Kind < 0.6f ? EGround::Stones : EGround::Dry);
			}
			else if (S.Wet > 0.3f && Patch > -0.05f) { if (Roll > 0.7f) continue; Ground = Kind < 0.75f ? EGround::Reeds : EGround::Meadow; }
			else if (S.Forest > 0.5f) { if (Roll > 0.6f + 0.3f * Patch) continue; Ground = Kind < 0.3f ? EGround::Forest : Kind < 0.55f ? EGround::Ferns : Kind < 0.9f ? EGround::Meadow : EGround::Moss; }
			else
			{
				if (Roll > 0.9f + 0.45f * Patch) continue;
				Ground = Kind < 0.04f ? EGround::Stones : (Flower > 0.22f && Kind < 0.3f ? EGround::Flowers : EGround::Meadow);
			}

			// Stands of long and short, thick and thin grass, each a few metres across.
			const float Sward = FMath::PerlinNoise2D(FVector2D(X - 4100.f, Y + 8800.f) / 1400.f);
			const float Thick = FMath::PerlinNoise2D(FVector2D(X + 1300.f, Y + 2700.f) / 750.f);
			float Tall = 1.f, Wide = 1.f;
			if (Ground == EGround::Meadow || Ground == EGround::Dry)
			{
				if (Thick < -0.18f && Kind > 0.35f) continue; // thin, nearly bare
				if (Sward > 0.15f) { Tall = 1.35f + Size * 0.5f; Wide = 0.85f; }       // long
				else if (Sward < -0.15f) { Tall = 0.45f + Size * 0.2f; Wide = 1.1f; }  // short turf
			}
			const int32 k = Pick(Ground);
			const float Scale = FMath::Lerp(Cover[k].ScaleMin, Cover[k].ScaleMax, Size);
			const FVector ClumpScale = (Ground == EGround::Meadow || Ground == EGround::Dry)
				? FVector(Scale * 1.22f * Wide, Scale * 1.22f * Wide, Scale * 0.90f * Tall)
				: FVector(Scale);
			// Sit on the same triangle the terrain mesh draws, slightly sunk so roots never float.
			const float Hcm = 100.f * (fy > fx ? H00 + (H11 - H01) * fx + (H01 - H00) * fy : H00 + (H10 - H00) * fx + (H11 - H10) * fy);
			const FQuat Tilt = FQuat::FindBetweenNormals(FVector::UpVector,
				FVector(-(H10 - H00) / T::Step, -(H01 - H00) / T::Step, 1.f).GetSafeNormal());
			// The scanned variants keep their place in the source file, metres from the pivot: centre each clump on its spot.
			const FQuat Turn = Tilt * FQuat(FRotator(0.f, Yaw, 0.f));
			const UStaticMesh* Mesh = CoverLayers[k]->GetStaticMesh();
			const FVector Off = Mesh ? Mesh->GetBoundingBox().GetCenter() * FVector(1.f, 1.f, 0.f) : FVector::ZeroVector;
			Cell.PerMesh[k].Add(FTransform(Turn, FVector(X, Y, Hcm - 2.0f) - Turn.RotateVector(Off * ClumpScale), ClumpScale));

			// an under-storey of low turf beside most meadow and forest clumps, thick in some patches and absent in others
			if ((Ground == EGround::Meadow || Ground == EGround::Forest || Ground == EGround::Ferns) && Kind * 7.f - FMath::FloorToFloat(Kind * 7.f) < 0.55f + Patch)
			{
				const int32 t = Pick(EGround::Turf);
				const float Low = FMath::Lerp(Cover[t].ScaleMin, Cover[t].ScaleMax, Size);
				const float Tx = X + 0.45f * Spacing, Ty = Y - 0.35f * Spacing;
				const UStaticMesh* TurfMesh = CoverLayers[t]->GetStaticMesh();
				const FVector TurfOff = TurfMesh ? TurfMesh->GetBoundingBox().GetCenter() * FVector(1.f, 1.f, 0.f) : FVector::ZeroVector;
				const float Tz = Hcm + ((H10 - H00) * 0.45f - (H01 - H00) * 0.35f) * Spacing / T::Step;
				Cell.PerMesh[t].Add(FTransform(Turn, FVector(Tx, Ty, Tz - 3.f) - Turn.RotateVector(TurfOff * Low), FVector(Low)));
			}
		}
	}
	return Cell;
}

void ASapienGroundCover::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (!PC || !PC->PlayerCameraManager) return;

	const FVector Cam = PC->PlayerCameraManager->GetCameraLocation();
	const FIntPoint Here(FMath::FloorToInt(Cam.X / CellCm), FMath::FloorToInt(Cam.Y / CellCm));
	if (Here == Centre) return;
	Centre = Here;

	static const float RadiusM[] = { 28.f, 40.f, 55.f, 75.f };
	const float Radius = RadiusM[ASapienBiomeWorld::GetRenderDistance()] * 100.f;
	const int32 R = FMath::CeilToInt(Radius / CellCm);

	TMap<FIntPoint, FCell> Next;
	for (int32 j = -R; j <= R; ++j)
	{
		for (int32 i = -R; i <= R; ++i)
		{
			if (FMath::Square(i) + FMath::Square(j) > FMath::Square(Radius / CellCm + 0.5f)) continue;
			const FIntPoint Id(Here.X + i, Here.Y + j);
			FCell* Old = Cells.Find(Id);
			Next.Add(Id, Old ? MoveTemp(*Old) : BuildCell(Id));
		}
	}
	Cells = MoveTemp(Next);

	for (int32 k = 0; k < NumCover; ++k)
	{
		TArray<FTransform> All;
		for (const TPair<FIntPoint, FCell>& Pair : Cells) All.Append(Pair.Value.PerMesh[k]);
		CoverLayers[k]->ClearInstances();
		// the low layer is only worth drawing close by
		const float End = Cover[k].Ground == EGround::Turf || Cover[k].Ground == EGround::Moss ? Radius * 0.55f : Radius;
		CoverLayers[k]->SetCullDistances(FMath::RoundToInt(End * 0.65f), FMath::RoundToInt(End));
		CoverLayers[k]->AddInstances(All, false, true);
	}
}
