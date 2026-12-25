#include "World/SapienBiomeWorld.h"
#include "World/SapienTerrainGen.h"
#include "World/SapienClockSubsystem.h"
#include "Entities/SapienPickupActor.h"
#include "Entities/SapienCraftingTableActor.h"
#include "Entities/SapienEntityActor.h"
#include "Entities/SapienEntityTypes.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Materials/MaterialInterface.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "ProceduralMeshComponent.h"
#include "UObject/ConstructorHelpers.h"
#include "UnrealClient.h"
#include "TimerManager.h"
#include "Misc/CommandLine.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Paths.h"
#include "HAL/FileManager.h"
#include "SapienCharacter.h"

namespace
{
	namespace T = SapienTerrain;

	// Nearest inner-grid sample for a world position given in cm.
	const T::Vertex& SampleAt(float Xcm, float Ycm)
	{
		const int32 I = FMath::Clamp(FMath::RoundToInt((Xcm * 0.01f - T::X0) / T::Step), 0, T::NX - 1);
		const int32 J = FMath::Clamp(FMath::RoundToInt((Ycm * 0.01f - T::Y0) / T::Step), 0, T::NY - 1);
		return T::Get().Inner.At(I, J);
	}
}

ASapienBiomeWorld::ASapienBiomeWorld()
{
	PrimaryActorTick.bCanEverTick = false;

	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> TerrainMatFinder(TEXT("/Game/Environment/Materials/M_Terrain_BiomeBlend.M_Terrain_BiomeBlend"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> WaterMatFinder(TEXT("/Game/Environment/Materials/M_Terrain_Water.M_Terrain_Water"));
	TerrainBiomeMaterial = TerrainMatFinder.Object;
	WaterMaterial = WaterMatFinder.Object;

	BuildProceduralTerrainChunks(Root);
	BuildWaterSurfaces(Root);
	BuildBiomeDressingAndTraces(Root);
}

float ASapienBiomeWorld::GetTerrainHeightAt(float WorldX, float WorldY) const
{
	const T::Grid& G = T::Get().Inner;
	const float u = FMath::Clamp((WorldX * 0.01f - T::X0) / T::Step, 0.f, T::NX - 1.001f);
	const float v = FMath::Clamp((WorldY * 0.01f - T::Y0) / T::Step, 0.f, T::NY - 1.001f);
	const int32 I = FMath::FloorToInt(u), J = FMath::FloorToInt(v);
	const float fx = u - I, fy = v - J;
	return 100.f * FMath::Lerp(
		FMath::Lerp(G.At(I, J).H, G.At(I + 1, J).H, fx),
		FMath::Lerp(G.At(I, J + 1).H, G.At(I + 1, J + 1).H, fx), fy);
}

// One mesh section for the cell range [I0, I1] x [J0, J1] of a terrain grid.
static void AddTerrainSection(UProceduralMeshComponent* Mesh, const T::Grid& G, int32 I0, int32 I1, int32 J0, int32 J1,
	bool bSkipInner, bool bCollision)
{
	TArray<FVector> Verts, Normals;
	TArray<int32> Tris;
	TArray<FVector2D> UV0, UV1, UV2, UV3;
	TArray<FLinearColor> Colors;
	TArray<FProcMeshTangent> Tangents;
	const int32 W = I1 - I0 + 1;

	for (int32 j = J0; j <= J1; ++j)
	{
		for (int32 i = I0; i <= I1; ++i)
		{
			const T::Vertex& V = G.At(i, j);
			const float X = G.MinX + i * G.Cell, Y = G.MinY + j * G.Cell;
			const int32 im = FMath::Max(0, i - 1), ip = FMath::Min(G.W - 1, i + 1);
			const int32 jm = FMath::Max(0, j - 1), jp = FMath::Min(G.D - 1, j + 1);
			const float dHx = (G.At(ip, j).H - G.At(im, j).H) / ((ip - im) * G.Cell);
			const float dHy = (G.At(i, jp).H - G.At(i, jm).H) / ((jp - jm) * G.Cell);
			Verts.Add(FVector(X, Y, V.H) * 100.f);
			Normals.Add(FVector(-dHx, -dHy, 1.f).GetSafeNormal());
			Tangents.Add(FProcMeshTangent(FVector(1.f, 0.f, dHx).GetSafeNormal(), false));
			Colors.Add(FLinearColor(V.Rock, V.Snow, V.Ash, V.Wet));
			UV0.Add(FVector2D(X, Y) / 8.f);
			UV1.Add(FVector2D(V.Sand, V.Forest));
			UV2.Add(FVector2D(V.Ice, 0.f));
		}
	}

	const int32 InnerI0 = FMath::RoundToInt((T::X0 - G.MinX) / G.Cell);
	const int32 InnerI1 = InnerI0 + FMath::RoundToInt((T::NX - 1) * T::Step / G.Cell);
	const int32 InnerJ0 = FMath::RoundToInt((T::Y0 - G.MinY) / G.Cell);
	const int32 InnerJ1 = InnerJ0 + FMath::RoundToInt((T::NY - 1) * T::Step / G.Cell);

	for (int32 j = J0; j < J1; ++j)
	{
		for (int32 i = I0; i < I1; ++i)
		{
			if (bSkipInner && i >= InnerI0 && i < InnerI1 && j >= InnerJ0 && j < InnerJ1)
			{
				continue;
			}
			const int32 v00 = (j - J0) * W + (i - I0), v10 = v00 + 1, v01 = v00 + W, v11 = v01 + 1;
			Tris.Append({ v00, v01, v11, v00, v11, v10 });
		}
	}
	const int32 Section = Mesh->GetNumSections();
	Mesh->CreateMeshSection_LinearColor(Section, Verts, Tris, Normals, UV0, UV1, UV2, UV3, Colors, Tangents, bCollision);
}

void ASapienBiomeWorld::BuildProceduralTerrainChunks(USceneComponent* Root)
{
	const T::World& Terrain = T::Get();
	// Small chunks let the renderer skip what is off screen, both for the camera and for shadow pages.
	constexpr int32 ChunksX = 12, ChunksY = 4;
	constexpr int32 CellsX = (T::NX - 1) / ChunksX, CellsY = (T::NY - 1) / ChunksY;

	for (int32 c = 0; c <= ChunksX * ChunksY; ++c)
	{
		const bool bFarField = c == ChunksX * ChunksY;
		UProceduralMeshComponent* Chunk = CreateDefaultSubobject<UProceduralMeshComponent>(
			*FString::Printf(TEXT("TerrainChunk_%d"), c));
		Chunk->SetupAttachment(Root);
		Chunk->bUseAsyncCooking = true;
		if (bFarField)
		{
			AddTerrainSection(Chunk, Terrain.Outer, 0, T::OX - 1, 0, T::OY - 1, true, false);
			Chunk->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		}
		else
		{
			const int32 Cx = c % ChunksX, Cy = c / ChunksX;
			AddTerrainSection(Chunk, Terrain.Inner, Cx * CellsX, (Cx + 1) * CellsX, Cy * CellsY, (Cy + 1) * CellsY, false, true);
			Chunk->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
			Chunk->SetCollisionResponseToAllChannels(ECR_Block);
		}
		if (TerrainBiomeMaterial)
		{
			Chunk->SetMaterial(0, TerrainBiomeMaterial);
		}
	}
}

// River, waterfall, lake, pond, hot spring and sea are one water sheet derived from the carved terrain,
// so water can never float or run uphill. Vertex colour: R = foam (steep water), G = depth.
void ASapienBiomeWorld::BuildWaterSurfaces(USceneComponent* Root)
{
	UProceduralMeshComponent* Water = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("WaterSurfaces"));
	Water->SetupAttachment(Root);
	Water->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Water->SetCastShadow(false);

	TArray<FVector> Verts, Normals;
	TArray<int32> Tris;
	TArray<FVector2D> UVs;
	TArray<FLinearColor> Colors;

	auto AddGrid = [&](const T::Grid& G, bool bSkipInner)
	{
		for (int32 j = 0; j < G.D - 1; ++j)
		{
			for (int32 i = 0; i < G.W - 1; ++i)
			{
				const float X = G.MinX + i * G.Cell, Y = G.MinY + j * G.Cell;
				if (bSkipInner && X >= T::X0 && X < -T::X0 && Y >= T::Y0 && Y < -T::Y0)
				{
					continue;
				}
				const T::Vertex* C[4] = { &G.At(i, j), &G.At(i + 1, j), &G.At(i, j + 1), &G.At(i + 1, j + 1) };
				float Sum = 0.f, Lo = BIG_NUMBER, Hi = -BIG_NUMBER;
				int32 Wet = 0;
				for (const T::Vertex* V : C)
				{
					if (V->Water > T::NoWater)
					{
						Sum += V->Water; Lo = FMath::Min(Lo, V->Water); Hi = FMath::Max(Hi, V->Water); ++Wet;
					}
				}
				if (!Wet)
				{
					continue;
				}
				const float Mean = Sum / Wet;
				const float Foam = FMath::Clamp((Hi - Lo) / G.Cell * 2.5f - 0.05f, 0.f, 1.f);
				const int32 Base = Verts.Num();
				for (int32 k = 0; k < 4; ++k)
				{
					const float Level = C[k]->Water > T::NoWater ? C[k]->Water : Mean;
					const float Px = X + (k & 1) * G.Cell, Py = Y + (k >> 1) * G.Cell;
					Verts.Add(FVector(Px, Py, Level) * 100.f);
					Normals.Add(FVector::UpVector);
					UVs.Add(FVector2D(Px, Py) / 8.f);
					Colors.Add(FLinearColor(Foam, FMath::Clamp((Level - C[k]->H) / 2.5f, 0.f, 1.f), 0.f, 1.f));
				}
				Tris.Append({ Base, Base + 2, Base + 3, Base, Base + 3, Base + 1 });
			}
		}
	};
	AddGrid(T::Get().Inner, false);
	AddGrid(T::Get().Outer, true);

	Water->CreateMeshSection_LinearColor(0, Verts, Tris, Normals, UVs, Colors, TArray<FProcMeshTangent>(), false);
	if (WaterMaterial)
	{
		Water->SetMaterial(0, WaterMaterial);
	}
}

void ASapienBiomeWorld::BuildBiomeDressingAndTraces(USceneComponent* Root)
{
	enum class EHabitat : uint8 { Talus, Outcrop, Conifer, Woodland, Understory, Meadow, Shore, Desert, Driftwood, Open };

	struct FScatterSpec
	{
		const TCHAR* CompName;
		const TCHAR* MeshPath;
		EHabitat Habitat;
		int32 Count;
		float MinX, MaxX;            // metres
		float SizeMin, SizeMax;      // largest mesh dimension in metres
		float SinkFraction;          // share of the mesh height buried
		bool bAlignNormal;
		bool bCollide;
	};

#define PR TEXT("/Game/Environment/PropsRealistic/")
	static const TCHAR* Boulder = TEXT("/Game/Environment/PropsRealistic/boulder_01/boulder_01_1k/StaticMeshes/boulder_01_1k.boulder_01_1k");
	static const TCHAR* CoastRock = TEXT("/Game/Environment/PropsRealistic/coast_rocks_01/coast_rocks_01_1k/StaticMeshes/coast_rocks_01_1k.coast_rocks_01_1k");
	static const TCHAR* Fir = TEXT("/Game/Environment/PropsRealistic/GameReady/SM_Realistic_FirTree.SM_Realistic_FirTree");
	static const TCHAR* Tree = TEXT("/Game/Environment/PropsRealistic/GameReady/SM_Realistic_IslandTree.SM_Realistic_IslandTree");
	static const TCHAR* Log = TEXT("/Game/Environment/PropsRealistic/dead_tree_trunk/dead_tree_trunk_1k/StaticMeshes/dead_tree_trunk_1k.dead_tree_trunk_1k");
	static const TCHAR* Fern = TEXT("/Game/Environment/PropsRealistic/fern_02/fern_02_1k/StaticMeshes/fern_02_b.fern_02_b");
	static const TCHAR* Shrub = TEXT("/Game/Environment/PropsRealistic/shrub_04/shrub_04_1k/StaticMeshes/shrub_04_1k.shrub_04_1k");
	static const TCHAR* Quiver = TEXT("/Game/Environment/PropsRealistic/quiver_tree_01/quiver_tree_01_1k/StaticMeshes/quiver_tree_01_1k.quiver_tree_01_1k");
#undef PR

	const FScatterSpec Specs[] = {
		{ TEXT("ISM_CliffOutcrop"),  Boulder,   EHabitat::Outcrop,    260, -590, 590, 2.5f, 7.0f, 0.55f, true,  true },
		{ TEXT("ISM_TalusBoulder"),  Boulder,   EHabitat::Talus,      420, -590, 100, 0.6f, 2.2f, 0.30f, true,  true },
		{ TEXT("ISM_AlpineConifer"), Fir,       EHabitat::Conifer,    380, -480, -90, 5.0f,10.0f, 0.03f, false, true },
		{ TEXT("ISM_TemperateTree"), Tree,      EHabitat::Woodland,   330, -200, 250, 6.0f,10.0f, 0.03f, false, true },
		{ TEXT("ISM_ForestConifer"), Fir,       EHabitat::Woodland,   220, -200, 180, 6.0f,11.0f, 0.03f, false, true },
		{ TEXT("ISM_FallenLog"),     Log,       EHabitat::Woodland,    70, -200, 220, 2.0f, 4.5f, 0.18f, true,  true },
		{ TEXT("ISM_FernCluster"),   Fern,      EHabitat::Understory,1400, -200, 220, 0.6f, 1.3f, 0.06f, true,  false },
		{ TEXT("ISM_WoodlandShrub"), Shrub,     EHabitat::Meadow,     900, -330, 300, 0.8f, 2.0f, 0.08f, false, false },
		{ TEXT("ISM_ShoreRocks"),    CoastRock, EHabitat::Shore,       70,  360, 590, 1.5f, 5.0f, 0.35f, true,  true },
		{ TEXT("ISM_CoastalTree"),   Tree,      EHabitat::Meadow,      55,  200, 590, 4.0f, 7.0f, 0.03f, false, true },
		{ TEXT("ISM_DesertQuiver"),  Quiver,    EHabitat::Desert,      45,  220, 420, 2.5f, 5.5f, 0.04f, false, true },
		{ TEXT("ISM_Driftwood"),     Log,       EHabitat::Driftwood,   30,  390, 480, 1.2f, 3.0f, 0.15f, true,  true },
		{ TEXT("ISM_MammothRibcage"),TEXT("/Game/Environment/Traces/SM_Trace_MammothRibcage.SM_Trace_MammothRibcage"), EHabitat::Open, 16, -450, 350, 0, 0, 0.08f, true, true },
		{ TEXT("ISM_FossilSlab"),    TEXT("/Game/Environment/Traces/SM_Trace_FossilSlab.SM_Trace_FossilSlab"),         EHabitat::Open, 26, -520, 520, 0, 0, 0.20f, true, true },
		{ TEXT("ISM_Trackway"),      TEXT("/Game/Environment/Traces/SM_Trace_Trackway.SM_Trace_Trackway"),             EHabitat::Open, 30, -350, 420, 0, 0, 0.20f, true, true },
		{ TEXT("ISM_GroundNest"),    TEXT("/Game/Environment/Traces/SM_Trace_GroundNest.SM_Trace_GroundNest"),         EHabitat::Open, 24, -220, 420, 0, 0, 0.15f, true, true },
	};

	auto Accepts = [](EHabitat H, const T::Vertex& V, float Slope)
	{
		const bool bDry = V.Water <= T::NoWater && V.Ice < 0.2f;
		switch (H)
		{
		case EHabitat::Outcrop:    return bDry && Slope > 36.f && Slope < 62.f && V.Rock > 0.6f && V.Snow < 0.5f;
		case EHabitat::Talus:      return bDry && Slope > 18.f && Slope < 38.f && V.Rock > 0.25f && V.Snow < 0.6f;
		case EHabitat::Conifer:    return bDry && Slope < 32.f && V.H < 40.f && V.Snow < 0.15f && V.Ash < 0.2f && V.Forest > 0.35f;
		case EHabitat::Woodland:   return bDry && Slope < 26.f && V.Forest > 0.6f && V.Wet < 0.5f;
		case EHabitat::Understory: return bDry && Slope < 30.f && V.Forest > 0.4f && V.Ash < 0.1f;
		case EHabitat::Meadow:     return bDry && Slope < 28.f && V.Sand < 0.3f && V.Rock < 0.3f && V.Snow < 0.1f && V.Ash < 0.2f;
		case EHabitat::Shore:      return V.H > -1.2f && V.H < 2.5f && Slope < 40.f;
		case EHabitat::Desert:     return bDry && Slope < 20.f && V.Sand > 0.7f && V.H > 3.f;
		case EHabitat::Driftwood:  return bDry && Slope < 15.f && V.Sand > 0.6f && V.H > 0.2f && V.H < 1.8f;
		default:                   return bDry && Slope < 18.f && V.Snow < 0.3f && V.Wet < 0.5f && V.Forest < 0.5f;
		}
	};

	auto NormalAt = [this](float X, float Y)
	{
		constexpr float D = 200.f;
		return FVector(-(GetTerrainHeightAt(X + D, Y) - GetTerrainHeightAt(X - D, Y)) / (2.f * D),
		               -(GetTerrainHeightAt(X, Y + D) - GetTerrainHeightAt(X, Y - D)) / (2.f * D), 1.f).GetSafeNormal();
	};

	FRandomStream Rng(42026);
	TMap<FName, UInstancedStaticMeshComponent*> ByName;

	for (const FScatterSpec& Sp : Specs)
	{
		ConstructorHelpers::FObjectFinder<UStaticMesh> Finder(Sp.MeshPath);
		if (!Finder.Object)
		{
			continue;
		}
		UInstancedStaticMeshComponent* ISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(Sp.CompName);
		ISM->SetupAttachment(Root);
		ISM->SetStaticMesh(Finder.Object);
		ISM->SetCollisionEnabled(Sp.bCollide ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
		if (Sp.bCollide)
		{
			ISM->SetCollisionResponseToAllChannels(ECR_Block);
		}
		ByName.Add(Sp.CompName, ISM);

		const FBox Box = Finder.Object->GetBoundingBox();
		const float MaxDim = FMath::Max(Box.GetSize().GetMax(), 1.0);
		int32 Placed = 0;
		for (int32 Attempt = 0; Attempt < Sp.Count * 80 && Placed < Sp.Count; ++Attempt)
		{
			const float X = Rng.FRandRange(Sp.MinX, Sp.MaxX) * 100.f;
			const float Y = Rng.FRandRange(-197.f, 197.f) * 100.f;
			if (FMath::Abs(X) < 900.f && FMath::Abs(Y) < 900.f)
			{
				continue;
			}
			const FVector N = NormalAt(X, Y);
			const float Slope = FMath::RadiansToDegrees(FMath::Acos(N.Z));
			if (!Accepts(Sp.Habitat, SampleAt(X, Y), Slope))
			{
				continue;
			}
			const float S = Sp.SizeMax > 0.f ? Rng.FRandRange(Sp.SizeMin, Sp.SizeMax) * 100.f / MaxDim : Rng.FRandRange(0.9f, 1.3f);
			FQuat Rot(FVector::UpVector, Rng.FRandRange(0.f, 2.f * PI));
			if (Sp.bAlignNormal)
			{
				Rot = FQuat::FindBetweenNormals(FVector::UpVector, N) * Rot;
			}
			const float Z = GetTerrainHeightAt(X, Y) - (Box.Min.Z + Box.GetSize().Z * Sp.SinkFraction) * S;
			ISM->AddInstance(FTransform(Rot, FVector(X, Y, Z), FVector(S)));
			++Placed;
		}
	}

	// Hand-placed hero rocks: a rock shelter under the waterfall escarpment and sea stacks off the headland.
	auto AddHero = [this, &ByName](float Xm, float Ym, float LiftM, FVector SizeM, FRotator Rot)
	{
		if (UInstancedStaticMeshComponent* ISM = ByName.FindRef(TEXT("ISM_CliffOutcrop")))
		{
			const FBox Box = ISM->GetStaticMesh()->GetBoundingBox();
			const FVector S = SizeM * 100.f / Box.GetSize();
			const float Z = GetTerrainHeightAt(Xm * 100.f, Ym * 100.f) + LiftM * 100.f;
			const FVector Centre(Xm * 100.f, Ym * 100.f, Z);
			ISM->AddInstance(FTransform(Rot, Centre - Rot.RotateVector(Box.GetCenter() * S), S));
		}
	};
	AddHero(-139.f, -31.f, 1.0f, FVector(6, 5, 6),    FRotator(0, 20, 0));
	AddHero(-139.f, -19.f, 1.0f, FVector(6, 5, 5.5f), FRotator(0, 140, 0));
	AddHero(-140.f, -25.f, 4.6f, FVector(9, 15, 3.5f),FRotator(-6, 0, 4));
	AddHero( 494.f, 150.f, 7.0f, FVector(9, 8, 20),   FRotator(0, 35, 3));
	AddHero( 503.f, 131.f, 4.0f, FVector(6, 6, 12),   FRotator(2, 100, -4));
	AddHero( 486.f, 166.f, 3.0f, FVector(7, 5, 9),    FRotator(0, 210, 0));

	// Curated showcase trace cluster near player spawn.
	auto AddCurated = [this, &ByName, &NormalAt](const TCHAR* CompName, float X, float Y, float Yaw, float Scale, float Sink)
	{
		if (UInstancedStaticMeshComponent* ISM = ByName.FindRef(CompName))
		{
			const FQuat Rot = FQuat::FindBetweenNormals(FVector::UpVector, NormalAt(X, Y)) * FQuat(FVector::UpVector, FMath::DegreesToRadians(Yaw));
			ISM->AddInstance(FTransform(Rot, FVector(X, Y, GetTerrainHeightAt(X, Y) - Sink), FVector(Scale)));
		}
	};
	AddCurated(TEXT("ISM_MammothRibcage"), 1650.f, -900.f,  35.f, 1.15f, 22.f);
	AddCurated(TEXT("ISM_Trackway"),       1100.f, -550.f, -20.f, 1.10f, 10.f);
	AddCurated(TEXT("ISM_FossilSlab"),     1950.f, -350.f,  70.f, 1.15f, 20.f);
	AddCurated(TEXT("ISM_GroundNest"),     1250.f,-1250.f,  15.f, 1.05f, 16.f);
}

namespace
{
	const TCHAR* GraphicsSection = TEXT("Sapien.Graphics");
	int32 RenderDistanceLevel = INDEX_NONE;
}

int32 ASapienBiomeWorld::GetRenderDistance()
{
	if (RenderDistanceLevel == INDEX_NONE)
	{
		int32 Level = 2;
		GConfig->GetInt(GraphicsSection, TEXT("RenderDistance"), Level, GGameUserSettingsIni);
		FParse::Value(FCommandLine::Get(), TEXT("RenderDistance="), Level);
		RenderDistanceLevel = FMath::Clamp(Level, 0, NumRenderDistances - 1);
	}
	return RenderDistanceLevel;
}

const TCHAR* ASapienBiomeWorld::GetRenderDistanceName()
{
	static const TCHAR* Names[NumRenderDistances] = { TEXT("Low"), TEXT("Medium"), TEXT("High"), TEXT("Epic") };
	return Names[GetRenderDistance()];
}

void ASapienBiomeWorld::SetRenderDistance(int32 Level)
{
	RenderDistanceLevel = FMath::Clamp(Level, 0, NumRenderDistances - 1);
	GConfig->SetInt(GraphicsSection, TEXT("RenderDistance"), RenderDistanceLevel, GGameUserSettingsIni);
	GConfig->Flush(false, GGameUserSettingsIni);
	ApplyRenderDistance();
}

// Scattered props stop drawing (and casting shadows) past a distance that fits their size.
// Cliff outcrops and terrain are the skyline, so they are never culled.
void ASapienBiomeWorld::ApplyRenderDistance()
{
	struct FCull { const TCHAR* Name; float Metres; };
	static const FCull Culls[] = {
		{ TEXT("ISM_AlpineConifer"), 550 }, { TEXT("ISM_TemperateTree"), 550 }, { TEXT("ISM_ForestConifer"), 550 },
		{ TEXT("ISM_CoastalTree"), 550 },   { TEXT("ISM_DesertQuiver"), 450 },  { TEXT("ISM_ShoreRocks"), 450 },
		{ TEXT("ISM_TalusBoulder"), 300 },  { TEXT("ISM_FallenLog"), 220 },     { TEXT("ISM_Driftwood"), 180 },
		{ TEXT("ISM_WoodlandShrub"), 140 }, { TEXT("ISM_FernCluster"), 80 },    { TEXT("ISM_MammothRibcage"), 200 },
		{ TEXT("ISM_FossilSlab"), 120 },    { TEXT("ISM_Trackway"), 100 },      { TEXT("ISM_GroundNest"), 90 },
	};
	static const float Scales[NumRenderDistances] = { 0.45f, 0.7f, 1.0f, 1.8f };

	TInlineComponentArray<UInstancedStaticMeshComponent*> Scatter(this);
	for (UInstancedStaticMeshComponent* ISM : Scatter)
	{
		for (const FCull& Cull : Culls)
		{
			if (ISM->GetFName() == Cull.Name)
			{
				const float End = Cull.Metres * 100.f * Scales[GetRenderDistance()];
				ISM->SetCullDistances(FMath::RoundToInt(End * 0.9f), FMath::RoundToInt(End));
			}
		}
	}
}

ESapienBiome ASapienBiomeWorld::GetBiomeAtLocation(const FVector& Location) const
{
	if (Location.X < -PortionSize * 0.5f)
	{
		return ESapienBiome::Highland;
	}
	if (Location.X > PortionSize * 0.5f)
	{
		return ESapienBiome::Coastal;
	}
	return ESapienBiome::Inland;
}

void ASapienBiomeWorld::BeginPlay()
{
	Super::BeginPlay();

	ApplyRenderDistance();

	for (TActorIterator<AStaticMeshActor> It(GetWorld()); It; ++It)
	{
		AStaticMeshActor* MeshActor = *It;
		if (MeshActor)
		{
			MeshActor->SetActorHiddenInGame(true);
			MeshActor->SetActorEnableCollision(false);
		}
	}

	if (APlayerController* PC = GetWorld()->GetFirstPlayerController())
	{
		if (APawn* Pawn = PC->GetPawn())
		{
			const float SpawnZ = GetTerrainHeightAt(0.f, 0.f) + 120.f;
			Pawn->SetActorLocation(FVector(0.f, 0.f, SpawnZ));
		}
	}

	auto SpawnOnTerrain = [this](UClass* Cls, float X, float Y, float ZOffset)
	{
		const float Z = GetTerrainHeightAt(X, Y) + ZOffset;
		GetWorld()->SpawnActor<AActor>(Cls, FVector(X, Y, Z), FRotator::ZeroRotator);
	};

	SpawnOnTerrain(ASapienPickupActor::StaticClass(), 150.f, 0.f, 25.f);
	SpawnOnTerrain(ASapienPickupActor::StaticClass(), 150.f, 80.f, 25.f);
	SpawnOnTerrain(ASapienPickupActor::StaticClass(), 150.f, -80.f, 25.f);
	SpawnOnTerrain(ASapienCraftingTableActor::StaticClass(), -350.f, 0.f, 40.f);

	int32 HighlandIdx = 0;
	int32 InlandIdx = 0;
	int32 CoastalIdx = 0;
	const float Spacing = 500.f;

	for (const FSapienEntityDef& Def : GetSapienEntityDefs())
	{
		float BaseX = 0.f;
		int32 LocalIdx = 0;
		switch (Def.Type)
		{
		case ESapienEntityType::Ibex:
		case ESapienEntityType::CaveBear:
		case ESapienEntityType::WoollyMammoth:
		case ESapienEntityType::SabertoothCat:
		case ESapienEntityType::Wolf:
		case ESapienEntityType::Owl:
		case ESapienEntityType::Crow:
			BaseX = -PortionSize;
			LocalIdx = HighlandIdx++;
			break;
		case ESapienEntityType::Frogs:
		case ESapienEntityType::Catfish:
		case ESapienEntityType::Crocodile:
		case ESapienEntityType::Turtle:
		case ESapienEntityType::Stingray:
		case ESapienEntityType::BullShark:
		case ESapienEntityType::Crab:
		case ESapienEntityType::Shellfish:
			BaseX = +PortionSize;
			LocalIdx = CoastalIdx++;
			break;
		default:
			BaseX = 0.f;
			LocalIdx = InlandIdx++;
			break;
		}

		const int32 Col = LocalIdx % 4;
		const int32 Row = LocalIdx / 4;
		const float X = BaseX - 750.f + Col * Spacing;
		const float Y = 600.f + Row * Spacing;
		const float Z = GetTerrainHeightAt(X, Y) + (Def.MeshAssetName.IsEmpty() ? Def.SphereRadius : 10.f);

		if (ASapienEntityActor* Entity = GetWorld()->SpawnActor<ASapienEntityActor>(ASapienEntityActor::StaticClass(), FVector(X, Y, Z), FRotator::ZeroRotator))
		{
			Entity->InitFromDef(Def);
		}
	}

	if (FParse::Param(FCommandLine::Get(), TEXT("SapienMapAudit")))
	{
		StartMapAuditSweep();
	}
	else if (FParse::Param(FCommandLine::Get(), TEXT("SapienBiomeAudit")))
	{
		StartBiomeDressingAuditSweep();
	}
}

void ASapienBiomeWorld::StartBiomeDressingAuditSweep()
{
	// Set bright mid-morning daylight (~10:30 AM) so PBR textures, props, and traces are clearly inspectable
	if (USapienClockSubsystem* ClockSub = GetWorld()->GetSubsystem<USapienClockSubsystem>())
	{
		ClockSub->Clock.Elapsed = FSapienClock::DaySeconds * 0.1875;
	}

	struct FShot { const TCHAR* Name; FVector CamXYOff; FVector LookXYOff; };
	static const FShot Shots[] = {
		{ TEXT("01_traces_near_spawn"),    FVector(   850.f,  -150.f,  460.f), FVector( 1550.f,  -850.f,   20.f) },
		{ TEXT("02_highland_volcano_snow"),FVector(-32000.f,  2000.f, 1800.f), FVector(-48000.f,  9800.f,  700.f) },
		{ TEXT("03_temperate_valley_props"),FVector( -6000.f,  2000.f,  950.f), FVector(  2500.f,  9000.f,  150.f) },
		{ TEXT("04_coastal_beach_dunes"),  FVector( 24000.f,  1500.f, 1200.f), FVector( 41000.f,  6500.f,  150.f) },
		{ TEXT("05_coastal_desert_islands"),FVector(20000.f, -3500.f, 1400.f), FVector( 35000.f,-10000.f,  150.f) },
		{ TEXT("06_world_3biome_overview"),FVector( -2000.f,-19500.f,14500.f), FVector(  2000.f,  2000.f,  200.f) },
	};

	const FString OutDir = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("BiomeAudit"));
	IFileManager::Get().MakeDirectory(*OutDir, true);
	TSharedRef<int32> StepIdx = MakeShared<int32>(0);
	constexpr int32 NumShots = UE_ARRAY_COUNT(Shots);
	auto TimerHandle = MakeShared<FTimerHandle>();
	GetWorldTimerManager().SetTimer(*TimerHandle, [this, StepIdx, TimerHandle, OutDir]()
	{
		const int32 Step = *StepIdx;
		const int32 ShotIndex = Step / 2;
		const bool bCap = (Step % 2) == 1;
		if (ShotIndex >= NumShots)
		{
			GetWorldTimerManager().ClearTimer(*TimerHandle);
			FPlatformMisc::RequestExit(false);
			return;
		}
		const FShot& S = Shots[ShotIndex];
		if (!bCap)
		{
			if (APlayerController* PC = GetWorld()->GetFirstPlayerController())
			{
				if (ASapienCharacter* Char = Cast<ASapienCharacter>(PC->GetPawn()))
				{
					Char->SetFlyMode(true);
					const FVector CamPos(S.CamXYOff.X, S.CamXYOff.Y, GetTerrainHeightAt(S.CamXYOff.X, S.CamXYOff.Y) + S.CamXYOff.Z);
					const FVector TargetPos(S.LookXYOff.X, S.LookXYOff.Y, GetTerrainHeightAt(S.LookXYOff.X, S.LookXYOff.Y) + S.LookXYOff.Z);
					const FRotator LookRot = (TargetPos - CamPos).Rotation();
					Char->SetActorLocationAndRotation(CamPos, FRotator(0.f, LookRot.Yaw, 0.f), false, nullptr, ETeleportType::TeleportPhysics);
					PC->SetControlRotation(LookRot);
				}
			}
		}
		else
		{
			FScreenshotRequest::RequestScreenshot(FPaths::Combine(OutDir, FString::Printf(TEXT("%s.png"), S.Name)), false, false);
		}
		++(*StepIdx);
	}, 1.0f, true, 8.0f);
}

void ASapienBiomeWorld::StartMapAuditSweep()
{
	if (USapienClockSubsystem* ClockSub = GetWorld()->GetSubsystem<USapienClockSubsystem>())
	{
		ClockSub->Clock.Elapsed = FSapienClock::DaySeconds * 0.1875;
	}

	struct FAuditShot
	{
		const TCHAR* Name;
		FVector CamXYOffset; // X, Y in cm, Z = height above local terrain in cm
		FVector LookAtXY;    // X, Y in cm, Z = height above target terrain in cm
	};

	static const FAuditShot Shots[] = {
		{ TEXT("01_spawn_temperate_low"), FVector(0.f,0.f,200.f), FVector(-7500.f,-4500.f,200.f) },
		{ TEXT("02_temperate_forest_base"), FVector(2000.f,7000.f,300.f), FVector(-4000.f,11000.f,300.f) },
		{ TEXT("03_temperate_lakepond"), FVector(-22200.f,9200.f,1400.f), FVector(-18500.f,3500.f,0.f) },
		{ TEXT("04_temperate_river_valley"), FVector(4000.f,-3000.f,700.f), FVector(15000.f,3000.f,0.f) },
		{ TEXT("05_temperate_waterfall"), FVector(-10800.f,-800.f,500.f), FVector(-14500.f,2700.f,500.f) },
		{ TEXT("06_rock_shelter"), FVector(-11800.f,-1200.f,300.f), FVector(-14000.f,-2700.f,300.f) },
		{ TEXT("07_temperate_pond"), FVector(-2000.f,6600.f,600.f), FVector(-5600.f,9400.f,0.f) },
		{ TEXT("08_highland_mountains"), FVector(-29000.f,-4000.f,600.f), FVector(-45000.f,-13000.f,3500.f) },
		{ TEXT("09_highland_volcano"), FVector(-34000.f,2000.f,1200.f), FVector(-46800.f,11200.f,4000.f) },
		{ TEXT("10_highland_glacier"), FVector(-43200.f,600.f,2000.f), FVector(-52500.f,-5200.f,800.f) },
		{ TEXT("11_coastal_beach"), FVector(42500.f,4500.f,400.f), FVector(46500.f,13000.f,600.f) },
		{ TEXT("12_coastal_dunes"), FVector(23500.f,-5500.f,900.f), FVector(33000.f,-13000.f,0.f) },
		{ TEXT("13_highland_geyser"), FVector(-31000.f,6200.f,1000.f), FVector(-33700.f,8300.f,0.f) },
		{ TEXT("14_overview_highland"), FVector(-24000.f,-2000.f,12000.f), FVector(-48000.f,2000.f,1000.f) },
		{ TEXT("15_overview_temperate"), FVector(6000.f,-19000.f,14000.f), FVector(-12000.f,3000.f,500.f) },
		{ TEXT("16_overview_coastal"), FVector(23000.f,-6000.f,12000.f), FVector(49000.f,3000.f,0.f) },
		{ TEXT("17_overview_world"), FVector(-4000.f,-52000.f,38000.f), FVector(0.f,0.f,0.f) },
		{ TEXT("18_topdown"), FVector(0.f,-500.f,80000.f), FVector(0.f,0.f,0.f) },
	};

	const FString OutDir = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("MapAudit"));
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
			GetWorldTimerManager().ClearTimer(*TimerHandle);
			FPlatformMisc::RequestExit(false);
			return;
		}

		const FAuditShot& S = Shots[ShotIndex];
		if (!bCapturePhase)
		{
			if (APlayerController* PC = GetWorld()->GetFirstPlayerController())
			{
				if (ASapienCharacter* Char = Cast<ASapienCharacter>(PC->GetPawn()))
				{
					Char->SetFlyMode(true);
					const FVector CamPos(S.CamXYOffset.X, S.CamXYOffset.Y, GetTerrainHeightAt(S.CamXYOffset.X, S.CamXYOffset.Y) + S.CamXYOffset.Z);
					const FVector TargetPos(S.LookAtXY.X, S.LookAtXY.Y, GetTerrainHeightAt(S.LookAtXY.X, S.LookAtXY.Y) + S.LookAtXY.Z);
					const FRotator LookRot = (TargetPos - CamPos).Rotation();
					Char->SetActorLocationAndRotation(CamPos, FRotator(0.f, LookRot.Yaw, 0.f), false, nullptr, ETeleportType::TeleportPhysics);
					PC->SetControlRotation(LookRot);
				}
			}
		}
		else
		{
			const FString FilePath = FPaths::Combine(OutDir, FString::Printf(TEXT("%s.png"), S.Name));
			FScreenshotRequest::RequestScreenshot(FilePath, false, false);
		}
		++(*StepIdx);
	}, 1.0f, true, 8.0f);
}
