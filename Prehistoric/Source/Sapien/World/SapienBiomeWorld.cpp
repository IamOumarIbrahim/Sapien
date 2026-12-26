#include "World/SapienBiomeWorld.h"
#include "World/SapienCamp.h"
#include "World/SapienTerrainGen.h"
#include "World/SapienClockSubsystem.h"
#include "Entities/SapienPickupActor.h"
#include "Entities/SapienCampfireActor.h"
#include "World/SapienGroundCover.h"
#include "World/SapienProps.h"
#include "Entities/SapienCraftingTableActor.h"
#include "Entities/SapienEntityActor.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "ProceduralMeshComponent.h"
#include "World/SapienRest.h"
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

	BuildBiomeDressingAndTraces(Root);
}

void ASapienBiomeWorld::BuildWorld()
{
	BuildProceduralTerrainChunks(RootComponent);
	BuildWaterSurfaces(RootComponent);
	ScatterProps();
}

float ASapienBiomeWorld::InlandOffsetCm = 0.f;
float ASapienBiomeWorld::SeaOffsetCm = 0.f;

void ASapienBiomeWorld::SetWaterOffset(float Cm, float TideCm)
{
	InlandOffsetCm = Cm;
	SeaOffsetCm = Cm + TideCm;
	if (WaterMesh) WaterMesh->SetRelativeLocation(FVector(0.f, 0.f, InlandOffsetCm));
	if (SeaMesh) SeaMesh->SetRelativeLocation(FVector(0.f, 0.f, SeaOffsetCm));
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
	bool bSkipInner, bool bCollision, int32 Stride = 1)
{
	TArray<FVector> Verts, Normals;
	TArray<int32> Tris;
	TArray<FVector2D> UV0, UV1, UV2, UV3;
	TArray<FLinearColor> Colors;
	TArray<FProcMeshTangent> Tangents;
	const int32 W = (I1 - I0) / Stride + 1;

	for (int32 j = J0; j <= J1; j += Stride)
	{
		for (int32 i = I0; i <= I1; i += Stride)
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
			// how hollow the ground is here: snow drifts and rain pools in dips (0.5 flat, 1 dip, 0 ridge)
			auto Ring = [&](int32 R)
			{
				return 0.25f * (G.At(FMath::Max(0, i - R), j).H + G.At(FMath::Min(G.W - 1, i + R), j).H
					+ G.At(i, FMath::Max(0, j - R)).H + G.At(i, FMath::Min(G.D - 1, j + R)).H) - V.H;
			};
			const float Hollow = G.Cell > 10.f ? 0.f : FMath::Clamp(Ring(2) / 0.25f * 0.5f + Ring(6) / 1.0f * 0.5f, -1.f, 1.f);
			UV0.Add(FVector2D(0.5f + 0.5f * Hollow, 0.f));
			UV1.Add(FVector2D(V.Sand, V.Forest));
			UV2.Add(FVector2D(V.Ice, V.Desert));
		}
	}

	const int32 InnerI0 = FMath::RoundToInt((T::X0 - G.MinX) / G.Cell);
	const int32 InnerI1 = InnerI0 + FMath::RoundToInt((T::NX - 1) * T::Step / G.Cell);
	const int32 InnerJ0 = FMath::RoundToInt((T::Y0 - G.MinY) / G.Cell);
	const int32 InnerJ1 = InnerJ0 + FMath::RoundToInt((T::NY - 1) * T::Step / G.Cell);

	for (int32 j = J0; j < J1; j += Stride)
	{
		for (int32 i = I0; i < I1; i += Stride)
		{
			if (bSkipInner && i >= InnerI0 && i < InnerI1 && j >= InnerJ0 && j < InnerJ1)
			{
				continue;
			}
			const int32 v00 = (j - J0) / Stride * W + (i - I0) / Stride, v10 = v00 + 1, v01 = v00 + W, v11 = v01 + 1;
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
	constexpr int32 Chunks = 20;
	constexpr int32 Cells = (T::NX - 1) / Chunks;
	static_assert((T::NX - 1) % Chunks == 0 && Cells % 5 == 0, "chunk layout");

	for (int32 c = 0; c <= Chunks * Chunks; ++c)
	{
		const bool bFarField = c == Chunks * Chunks;
		UProceduralMeshComponent* Chunk = NewObject<UProceduralMeshComponent>(this, *FString::Printf(TEXT("TerrainChunk_%d"), c));
		Chunk->SetupAttachment(Root);
		Chunk->bUseAsyncCooking = false; // the player must never fall through while collision cooks
		if (bFarField)
		{
			AddTerrainSection(Chunk, Terrain.Outer, 0, T::OX - 1, 0, T::OY - 1, true, false);
			Chunk->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Chunk->SetCastShadow(false);
		}
		else
		{
			const int32 I0 = c % Chunks * Cells, J0 = c / Chunks * Cells;
			// deep sea floor needs no detail
			float Highest = -BIG_NUMBER;
			for (int32 j = J0; j <= J0 + Cells; j += 2)
			{
				for (int32 i = I0; i <= I0 + Cells; i += 2)
				{
					Highest = FMath::Max(Highest, Terrain.Inner.At(i, j).H);
				}
			}
			AddTerrainSection(Chunk, Terrain.Inner, I0, I0 + Cells, J0, J0 + Cells, false, true, Highest < -5.f ? 5 : 1);
			Chunk->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
			Chunk->SetCollisionResponseToAllChannels(ECR_Block);
			Chunk->SetCastShadow(Highest > 0.f);
		}
		if (TerrainBiomeMaterial)
		{
			// one shared instance, so footprints can be painted on every chunk at once
			if (!TerrainMID) TerrainMID = UMaterialInstanceDynamic::Create(TerrainBiomeMaterial, this);
			Chunk->SetMaterial(0, TerrainMID);
		}
		Chunk->RegisterComponent();
	}
}

// River, waterfall, lake, pond, hot spring and sea are one water sheet derived from the carved terrain,
// so water can never float or run uphill. Vertex colour: R = foam (steep water), G = depth.
void ASapienBiomeWorld::BuildWaterSurfaces(USceneComponent* Root)
{
	struct FSheet { TArray<FVector> Verts, Normals; TArray<int32> Tris; TArray<FVector2D> UVs; TArray<FLinearColor> Colors; };
	FSheet Sheets[2]; // 0 inland, 1 sea

	auto AddGrid = [&](const T::Grid& G, bool bSkipInner)
	{
		// Grow the sheet three cells past the wet area. The real shoreline is then where the smooth
		// water plane meets the ground, not the edge of a grid cell (which drew diamonds and stairs).
		TArray<float> Level;
		Level.SetNum(G.W * G.D);
		for (int32 k = 0; k < Level.Num(); ++k) Level[k] = G.V[k].Water;
		for (int32 Pass = 0; Pass < 3; ++Pass)
		{
			const TArray<float> Src = Level;
			for (int32 j = 1; j < G.D - 1; ++j)
			{
				for (int32 i = 1; i < G.W - 1; ++i)
				{
					const int32 k = j * G.W + i;
					if (Src[k] > T::NoWater) continue;
					float Sum = 0.f; int32 N = 0;
					for (int32 n : { k - 1, k + 1, k - G.W, k + G.W, k - G.W - 1, k - G.W + 1, k + G.W - 1, k + G.W + 1 })
					{
						if (Src[n] > T::NoWater) { Sum += Src[n]; ++N; }
					}
					if (N) Level[k] = Sum / N;
				}
			}
		}
		// downhill direction of the surface, for the ripples to drift along
		auto Flow = [&](int32 i, int32 j)
		{
			const float Here = Level[j * G.W + i];
			auto At = [&](int32 x, int32 y)
			{
				const float L = Level[FMath::Clamp(y, 0, G.D - 1) * G.W + FMath::Clamp(x, 0, G.W - 1)];
				return L > T::NoWater ? L : Here;
			};
			const FVector2D F(At(i - 4, j) - At(i + 4, j), At(i, j - 4) - At(i, j + 4));
			return F.GetSafeNormal() * FMath::Min(1.0, F.Size() / (8.0 * G.Cell) * 60.0);
		};
		// A dry corner lower than the water is behind a bank or past a lip: tuck it under the ground.
		auto Height = [&](int32 k)
		{
			return G.V[k].Water > T::NoWater ? Level[k] : FMath::Min(Level[k], G.V[k].H - 0.08f);
		};

		for (int32 j = 0; j < G.D - 1; ++j)
		{
			for (int32 i = 0; i < G.W - 1; ++i)
			{
				const float X = G.MinX + i * G.Cell, Y = G.MinY + j * G.Cell;
				if (bSkipInner && X >= T::X0 && X < T::X0 + (T::NX - 1) * T::Step && Y >= T::Y0 && Y < T::Y0 + (T::NY - 1) * T::Step)
				{
					continue;
				}
				const int32 C[4] = { j * G.W + i, j * G.W + i + 1, (j + 1) * G.W + i, (j + 1) * G.W + i + 1 };
				if (Level[C[0]] <= T::NoWater || Level[C[1]] <= T::NoWater || Level[C[2]] <= T::NoWater || Level[C[3]] <= T::NoWater)
				{
					continue;
				}
				float Lo = BIG_NUMBER, Hi = -BIG_NUMBER;
				for (int32 k : C)
				{
					if (G.V[k].Water > T::NoWater) { Lo = FMath::Min(Lo, Level[k]); Hi = FMath::Max(Hi, Level[k]); }
				}
				const float Foam = Hi > Lo ? FMath::Clamp((Hi - Lo) / G.Cell * 2.5f - 0.05f, 0.f, 1.f) : 0.f;
				FSheet& S = Sheets[FMath::Abs(Level[C[0]]) < 0.05f && FMath::Abs(Level[C[3]]) < 0.05f ? 1 : 0];
				const int32 Base = S.Verts.Num();
				for (int32 c = 0; c < 4; ++c)
				{
					const int32 ci = i + (c & 1), cj = j + (c >> 1);
					const float Px = X + (c & 1) * G.Cell, Py = Y + (c >> 1) * G.Cell;
					const FVector2D F = Flow(ci, cj);
					S.Verts.Add(FVector(Px, Py, Height(C[c])) * 100.f);
					S.Normals.Add(FVector::UpVector);
					S.UVs.Add(FVector2D(Px, Py) / 8.f);
					S.Colors.Add(FLinearColor(Foam, F.X * 0.5f + 0.5f, F.Y * 0.5f + 0.5f, 1.f));
				}
				S.Tris.Append({ Base, Base + 2, Base + 3, Base, Base + 3, Base + 1 });
			}
		}
	};
	AddGrid(T::Get().Inner, false);
	AddGrid(T::Get().Outer, true);

	for (int32 n = 0; n < 2; ++n)
	{
		UProceduralMeshComponent* Water = NewObject<UProceduralMeshComponent>(this, n ? TEXT("SeaSurface") : TEXT("WaterSurfaces"));
		Water->SetupAttachment(Root);
		Water->RegisterComponent();
		(n ? SeaMesh : WaterMesh) = Water;
		Water->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Water->SetCastShadow(false);
		Water->CreateMeshSection_LinearColor(0, Sheets[n].Verts, Sheets[n].Tris, Sheets[n].Normals, Sheets[n].UVs,
			Sheets[n].Colors, TArray<FProcMeshTangent>(), false);
		if (WaterMaterial) Water->SetMaterial(0, WaterMaterial);
	}
}

namespace
{
	enum class EHabitat : uint8 { Talus, Outcrop, Forest, Understory, Meadow, Shore, Desert, Driftwood, Open };
	enum class ERegion : uint8 { Any, Temperate, Woods, Snow, Desert };

	struct FScatterSpec
	{
		const TCHAR* Group;          // one instanced component per mesh, named Group_N
		TArray<FString> Meshes;
		EHabitat Habitat;
		ERegion Region;
		int32 Count;                 // shared between the meshes
		float SizeMin, SizeMax;      // largest mesh dimension in metres, 0 = authored size (trees: a scale factor)
		float SinkFraction;          // share of the mesh height buried
		bool bAlignNormal;
		bool bCollide;
		bool bTree = false;          // authored true scale, non-uniform proportions, lean, grove clustering, spacing
	};

	TArray<FScatterSpec> ScatterSpecs()
	{
		auto Set = [](const TCHAR* Asset, std::initializer_list<const TCHAR*> Names)
		{
			TArray<FString> Out;
			for (const TCHAR* Name : Names) Out.Add(SapienScan(Asset, Name));
			return Out;
		};
		auto One = [](const TCHAR* Path) { return TArray<FString>{ Path }; };

		const TArray<FString> Boulder = Set(TEXT("boulder_01"), { TEXT("boulder_01_1k") });
		TArray<FString> Rocks = Boulder;
		Rocks.Append(Set(TEXT("namaqualand_boulder_02"), { TEXT("namaqualand_boulder_02_1k") }));
		const TArray<FString> Mossy = Set(TEXT("rock_moss_set_02"), { TEXT("rock_moss_set_02_rock07"), TEXT("rock_moss_set_02_rock09"), TEXT("rock_moss_set_02_rock11"), TEXT("rock_moss_set_02_rock13") });
		const TArray<FString> Fir = One(TEXT("/Game/Environment/PropsRealistic/GameReady/SM_Realistic_FirTree.SM_Realistic_FirTree"));
		const TArray<FString> Tree = One(TEXT("/Game/Environment/PropsRealistic/GameReady/SM_Realistic_IslandTree.SM_Realistic_IslandTree"));
		const TArray<FString> Log = Set(TEXT("dead_tree_trunk"), { TEXT("dead_tree_trunk_1k") });
		TArray<FString> Deadwood = Log;
		Deadwood.Append(Set(TEXT("dead_tree_trunk_02"), { TEXT("dead_tree_trunk_02_1k") }));
		TArray<FString> Stumps = Set(TEXT("tree_stump_01"), { TEXT("tree_stump_01_1k") });
		Stumps.Append(Set(TEXT("tree_stump_02"), { TEXT("tree_stump_02_1k") }));
		const TArray<FString> Roots = Set(TEXT("root_cluster_01"), { TEXT("root_cluster_01_1k") });
		const TArray<FString> Ferns = Set(TEXT("fern_02"), { TEXT("fern_02_a"), TEXT("fern_02_b"), TEXT("fern_02_c"), TEXT("fern_02_d") });
		const TArray<FString> Bushes = Set(TEXT("shrub_02"), { TEXT("shrub_02_a"), TEXT("shrub_02_b"), TEXT("shrub_02_c"), TEXT("shrub_02_d") });
		const TArray<FString> ForestBushes = Set(TEXT("shrub_03"), { TEXT("shrub_03_a"), TEXT("shrub_03_b"), TEXT("shrub_03_c"), TEXT("shrub_03_d") });
		const TArray<FString> Rooibos = Set(TEXT("wild_rooibos_bush"), { TEXT("wild_rooibos_bush_a"), TEXT("wild_rooibos_bush_b"), TEXT("wild_rooibos_bush_d") });
		const TArray<FString> Branches = Set(TEXT("dry_branches_medium_01"), { TEXT("dry_branches_medium_01_a"), TEXT("dry_branches_medium_01_b"), TEXT("dry_branches_medium_01_c") });
		const TArray<FString> Stones = Set(TEXT("rock_07"), { TEXT("rock_07_1k") });

		auto Grown = [](const TCHAR* Name)
		{
			return TArray<FString>{ FString::Printf(TEXT("/Game/Environment/Trees/SM_Tree_%s.SM_Tree_%s"), Name, Name) };
		};
		using H = EHabitat;
		using R = ERegion;
		TArray<FScatterSpec> Out = {
			{ TEXT("Outcrop"),  Boulder,      H::Outcrop,    R::Any,       1900, 2.5f, 7.0f, 0.55f, true,  true },
			{ TEXT("Talus"),    Rocks,        H::Talus,      R::Any,       4200, 0.6f, 2.4f, 0.30f, true,  true },
			{ TEXT("Mossy"),    Mossy,        H::Meadow,     R::Temperate,  700, 0.8f, 3.2f, 0.28f, true,  true },
			{ TEXT("MossyW"),   Mossy,        H::Forest,     R::Woods,      900, 0.8f, 3.6f, 0.28f, true,  true },
			// old-growth rainforest (north-east)
			{ TEXT("FirA"),     Grown(TEXT("DouglasFirA")), H::Forest, R::Woods,    3800, 0.75f, 1.18f, 0.012f, false, true, true },
			{ TEXT("FirB"),     Grown(TEXT("DouglasFirB")), H::Forest, R::Woods,    4200, 0.65f, 1.20f, 0.012f, false, true, true },
			{ TEXT("Cedar"),    Grown(TEXT("RedCedar")),    H::Forest, R::Woods,    3600, 0.55f, 1.20f, 0.015f, false, true, true },
			{ TEXT("SpruceW"),  Grown(TEXT("Spruce")),      H::Forest, R::Woods,    2600, 0.60f, 1.30f, 0.022f, false, true, true },
			{ TEXT("YoungW"),   Grown(TEXT("YoungFir")),    H::Forest, R::Woods,    6000, 0.30f, 1.40f, 0.040f, false, false, true },
			{ TEXT("SnagW"),    Grown(TEXT("Snag")),        H::Forest, R::Woods,     450, 0.6f, 1.4f, 0.020f, false, true, true },
			// temperate woods (the first quarter)
			{ TEXT("FirT"),     Grown(TEXT("DouglasFirB")), H::Forest, R::Temperate,  1700, 0.55f, 0.95f, 0.012f, false, true, true },
			{ TEXT("PineT"),    Grown(TEXT("Pine")),        H::Forest, R::Temperate, 2800, 0.55f, 1.20f, 0.020f, false, true, true },
			{ TEXT("SpruceT"),  Grown(TEXT("Spruce")),      H::Forest, R::Temperate, 2500, 0.45f, 1.05f, 0.022f, false, true, true },
			{ TEXT("Alder"),    Grown(TEXT("Alder")),       H::Forest, R::Temperate, 3000, 0.55f, 1.15f, 0.025f, false, true, true },
			{ TEXT("Maple"),    Grown(TEXT("Maple")),       H::Forest, R::Temperate,  1500, 0.60f, 1.15f, 0.030f, false, true, true },
			{ TEXT("YoungT"),   Grown(TEXT("YoungFir")),    H::Forest, R::Temperate, 4500, 0.30f, 1.00f, 0.040f, false, false, true },
			{ TEXT("LoneAlder"),Grown(TEXT("Alder")),       H::Meadow, R::Temperate,  600, 0.50f, 1.05f, 0.025f, false, true, true },
			{ TEXT("LonePine"), Grown(TEXT("Pine")),        H::Meadow, R::Temperate,  550, 0.60f, 1.15f, 0.020f, false, true, true },
			{ TEXT("Coastal"),  Tree,                       H::Meadow, R::Temperate,  260, 4.0f, 9.0f, 0.04f, false, true },
			// snow country (south-west)
			{ TEXT("SpruceS"),  Grown(TEXT("Spruce")),      H::Forest, R::Snow,      5200, 0.45f, 1.15f, 0.025f, false, true, true },
			{ TEXT("PineS"),    Grown(TEXT("Pine")),        H::Forest, R::Snow,      1400, 0.55f, 1.05f, 0.022f, false, true, true },
			{ TEXT("YoungS"),   Grown(TEXT("YoungFir")),    H::Forest, R::Snow,      2200, 0.35f, 1.10f, 0.045f, false, false, true },
			{ TEXT("SnagS"),    Grown(TEXT("Snag")),        H::Meadow, R::Snow,       180, 0.4f, 0.9f, 0.022f, false, true, true },
			// desert (north-west)
			{ TEXT("SnagD"),    Grown(TEXT("Snag")),        H::Desert, R::Desert,      90, 0.25f, 0.55f, 0.025f, false, true, true },
			{ TEXT("QuiverD"),  Set(TEXT("quiver_tree_01"), { TEXT("quiver_tree_01_1k") }), H::Desert, R::Desert, 420, 2.0f, 5.0f, 0.04f, false, true },
			{ TEXT("ScrubD"),   Rooibos,      H::Desert,     R::Desert,    4200, 0.6f, 1.6f, 0.06f, false, false },
			{ TEXT("BoulderD"), Boulder,      H::Desert,     R::Desert,     600, 0.8f, 5.0f, 0.40f, true,  true },
			{ TEXT("BranchD"),  Branches,     H::Desert,     R::Desert,    1400, 0.7f, 1.6f, 0.12f, true,  false },

			{ TEXT("Log"),      Deadwood,     H::Forest,     R::Any,       2000, 2.2f, 7.0f, 0.18f, true,  true },
			{ TEXT("Stump"),    Stumps,       H::Forest,     R::Any,       1600, 0.9f, 2.4f, 0.20f, true,  true },
			{ TEXT("Roots"),    Roots,        H::Forest,     R::Any,       1200, 1.0f, 2.4f, 0.18f, true,  false },
			{ TEXT("Branch"),   Branches,     H::Understory, R::Any,       5000, 0.7f, 1.6f, 0.12f, true,  false },
			{ TEXT("Fern"),     Ferns,        H::Understory, R::Woods,    16000, 0.8f, 2.0f, 0.06f, true,  false },
			{ TEXT("FernT"),    Ferns,        H::Understory, R::Temperate, 8000, 0.6f, 1.4f, 0.06f, true,  false },
			{ TEXT("UnderBush"),ForestBushes, H::Understory, R::Any,       5000, 0.9f, 2.4f, 0.08f, false, false },
			{ TEXT("Shrub"),    Set(TEXT("shrub_04"), { TEXT("shrub_04_1k") }), H::Meadow, R::Temperate, 3200, 0.8f, 2.0f, 0.08f, false, false },
			{ TEXT("Bush"),     Bushes,       H::Meadow,     R::Temperate, 2400, 1.0f, 2.4f, 0.06f, false, false },
			{ TEXT("Scrub"),    Rooibos,      H::Desert,     R::Temperate,  700, 0.6f, 1.4f, 0.06f, false, false },
			{ TEXT("Pebbles"),  Stones,       H::Meadow,     R::Any,       3600, 0.25f,0.8f, 0.20f, true,  false },
			{ TEXT("Shore"),    Set(TEXT("coast_rocks_01"), { TEXT("coast_rocks_01_1k") }), H::Shore, R::Any, 1100, 1.5f, 6.0f, 0.35f, true, true },
			{ TEXT("Driftwood"),Deadwood,     H::Driftwood,  R::Any,        450, 1.2f, 3.0f, 0.15f, true,  true },
			{ TEXT("Ribcage"),  One(TEXT("/Game/Environment/Traces/SM_Trace_MammothRibcage.SM_Trace_MammothRibcage")), H::Open, R::Any,  60, 0, 0, 0.06f, true, true },
			{ TEXT("Fossil"),   One(TEXT("/Game/Environment/Traces/SM_Trace_FossilSlab.SM_Trace_FossilSlab")),         H::Open, R::Any, 120, 0, 0, 0.22f, true, true },
			{ TEXT("Nest"),     One(TEXT("/Game/Environment/Traces/SM_Trace_GroundNest.SM_Trace_GroundNest")),         H::Open, R::Any, 110, 0, 0, 0.14f, true, true },
		};
		return Out;
	}

	bool Accepts(EHabitat H, const T::Vertex& V, float Slope)
	{
		const bool bDry = V.Water <= T::NoWater && V.Ice < 0.2f;
		switch (H)
		{
		case EHabitat::Outcrop:    return bDry && Slope > 34.f && Slope < 60.f && V.Rock > 0.6f && V.Snow < 0.5f;
		case EHabitat::Talus:      return bDry && Slope > 18.f && Slope < 38.f && V.Rock > 0.25f && V.Snow < 0.6f;
		case EHabitat::Forest:     return bDry && Slope < 33.f && V.Forest > 0.38f && V.Ash < 0.2f && V.H > 1.2f && V.H < 62.f && V.Rock < 0.6f && V.Wet < 0.6f;
		case EHabitat::Understory: return bDry && Slope < 30.f && V.Forest > 0.4f && V.Ash < 0.1f && V.Snow < 0.35f && V.H > 0.8f;
		case EHabitat::Meadow:     return bDry && Slope < 28.f && V.Sand < 0.3f && V.Rock < 0.3f && V.Ash < 0.2f && V.H > 1.2f;
		case EHabitat::Shore:      return V.H > -1.2f && V.H < 2.0f && Slope < 45.f;
		case EHabitat::Desert:     return bDry && Slope < 22.f && V.Sand > 0.55f && V.H > 3.f;
		case EHabitat::Driftwood:  return bDry && Slope < 15.f && V.Sand > 0.6f && V.H > 0.2f && V.H < 1.8f;
		default:                   return bDry && Slope < 18.f && V.Snow < 0.3f && V.Wet < 0.5f && V.Forest < 0.5f;
		}
	}
}

void ASapienBiomeWorld::BuildBiomeDressingAndTraces(USceneComponent* Root)
{
	// Components exist from construction; ScatterProps fills them when the game starts.
	for (const FScatterSpec& Sp : ScatterSpecs())
	{
		for (int32 m = 0; m < Sp.Meshes.Num(); ++m)
		{
			ConstructorHelpers::FObjectFinder<UStaticMesh> Finder(*Sp.Meshes[m]);
			if (!Finder.Object)
			{
				continue;
			}
			UHierarchicalInstancedStaticMeshComponent* ISM =
				CreateDefaultSubobject<UHierarchicalInstancedStaticMeshComponent>(*FString::Printf(TEXT("%s_%d"), Sp.Group, m));
			ISM->SetupAttachment(Root);
			ISM->SetStaticMesh(Finder.Object);
			ISM->SetCollisionEnabled(Sp.bCollide ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
			if (Sp.bCollide)
			{
				ISM->SetCollisionResponseToAllChannels(ECR_Block);
			}
			// Wind moves leaves only near the player, and cached shadows ignore it.
			ISM->SetWorldPositionOffsetDisableDistance(4000);
			ISM->ShadowCacheInvalidationBehavior = EShadowCacheInvalidationBehavior::Rigid;
		}
	}
}

void ASapienBiomeWorld::ScatterProps()
{
	TMap<FString, UInstancedStaticMeshComponent*> ByName;
	TInlineComponentArray<UInstancedStaticMeshComponent*> All(this);
	for (UInstancedStaticMeshComponent* ISM : All)
	{
		ByName.Add(ISM->GetName(), ISM);
	}

	auto NormalAt = [this](float X, float Y)
	{
		constexpr float D = 200.f;
		return FVector(-(GetTerrainHeightAt(X + D, Y) - GetTerrainHeightAt(X - D, Y)) / (2.f * D),
		               -(GetTerrainHeightAt(X, Y + D) - GetTerrainHeightAt(X, Y - D)) / (2.f * D), 1.f).GetSafeNormal();
	};

	// One climate sample every 20 m is plenty, the borders are wide.
	constexpr int32 RN = 132;
	TArray<T::Climate> Climates;
	Climates.SetNum(RN * RN);
	for (int32 j = 0; j < RN; ++j)
	{
		for (int32 i = 0; i < RN; ++i)
		{
			Climates[j * RN + i] = T::ClimateAt(T::X0 + i * 20.f, T::Y0 + j * 20.f);
		}
	}

	// Big trunks keep their distance from each other.
	TSet<FIntPoint> Trunks;
	FRandomStream Rng(42026);
	const TArray<FScatterSpec> Specs = ScatterSpecs();
	for (const FScatterSpec& Sp : Specs)
	{
		// sampling box of the region
		float MinX = -1800.f, MaxX = 590.f, MinY = -650.f, MaxY = 1800.f;
		if (Sp.Region == ERegion::Temperate) { MinX = -600.f; MaxY = 700.f; }
		else if (Sp.Region == ERegion::Woods) { MinX = -520.f; MinY = 520.f; }
		else if (Sp.Region == ERegion::Snow) { MaxX = -540.f; MaxY = 720.f; }
		else if (Sp.Region == ERegion::Desert) { MaxX = -500.f; MinY = 520.f; }

		for (int32 m = 0; m < Sp.Meshes.Num(); ++m)
		{
			UInstancedStaticMeshComponent* ISM = ByName.FindRef(FString::Printf(TEXT("%s_%d"), Sp.Group, m));
			if (!ISM)
			{
				continue;
			}
			const FBox Box = ISM->GetStaticMesh()->GetBoundingBox();
			const float MaxDim = FMath::Max(Box.GetSize().GetMax(), 1.0);
			const int32 Want = FMath::DivideAndRoundUp(Sp.Count, Sp.Meshes.Num());
			TArray<FTransform> Placed;
			Placed.Reserve(Want);
			for (int32 Attempt = 0; Attempt < Want * 60 && Placed.Num() < Want; ++Attempt)
			{
				const float X = Rng.FRandRange(MinX, MaxX) * 100.f;
				const float Y = Rng.FRandRange(MinY, MaxY) * 100.f;
				const float ClearR = Sp.bTree ? 1500.f : 900.f;
				if (FMath::Abs(X) < ClearR && FMath::Abs(Y) < ClearR)
				{
					continue;
				}
				const T::Vertex& V = SampleAt(X, Y);
				const T::Climate& C = Climates[
					FMath::Clamp(FMath::RoundToInt((Y * 0.01f - T::Y0) / 20.f), 0, RN - 1) * RN +
					FMath::Clamp(FMath::RoundToInt((X * 0.01f - T::X0) / 20.f), 0, RN - 1)];
				const bool bRegion =
					Sp.Region == ERegion::Any ? true :
					Sp.Region == ERegion::Woods ? C.Rainforest > Rng.FRand() :
					Sp.Region == ERegion::Snow ? C.Snow > Rng.FRand() :
					Sp.Region == ERegion::Desert ? C.Desert > Rng.FRand() :
					C.Snow + C.Desert + C.Rainforest < Rng.FRand();
				if (!bRegion)
				{
					continue;
				}
				const FVector N = NormalAt(X, Y);
				const float Slope = FMath::RadiansToDegrees(FMath::Acos(N.Z));
				if (!Accepts(Sp.Habitat, V, Slope))
				{
					continue;
				}
				// Cluster cliff outcrops into rocky crags instead of isolated pebbles.
				if (Sp.Habitat == EHabitat::Outcrop && FMath::PerlinNoise2D(FVector2D(X, Y) / 2600.f) < 0.08f)
				{
					continue;
				}
				if (Sp.bTree)
				{
					// Groves and glades instead of uniform orchard spacing.
					const float Grove = FMath::PerlinNoise2D(FVector2D(X, Y) / 4800.f) + 0.45f * FMath::PerlinNoise2D(FVector2D(X + 19000.f, Y - 13000.f) / 1900.f);
					if (Rng.FRand() > FMath::Clamp(0.65f + 0.75f * Grove, 0.1f, 1.0f))
					{
						continue;
					}
					if (Sp.bCollide)
					{
						bool bTaken = false;
						Trunks.Add(FIntPoint(FMath::FloorToInt(X / 420.f), FMath::FloorToInt(Y / 420.f)), &bTaken);
						if (bTaken)
						{
							continue;
						}
					}
				}
				float S;
				if (Sp.bTree)
				{
					S = FMath::Lerp(Sp.SizeMin, Sp.SizeMax, FMath::Pow(Rng.FRand(), 1.15f));
				}
				else
				{
					S = Sp.SizeMax > 0.f ? FMath::Lerp(Sp.SizeMin, Sp.SizeMax, Rng.FRand()) * 100.f / MaxDim : Rng.FRandRange(0.9f, 1.3f);
				}
				FVector Scale(S);
				FQuat Rot(FVector::UpVector, Rng.FRandRange(0.f, 2.f * PI));
				if (Sp.bAlignNormal)
				{
					Rot = FQuat::FindBetweenNormals(FVector::UpVector, N) * Rot;
				}
				else if (Sp.bTree)
				{
					const float AspectXY = Rng.FRandRange(0.88f, 1.16f);
					Scale = FVector(S * AspectXY, S * AspectXY * Rng.FRandRange(0.93f, 1.07f), S * Rng.FRandRange(0.9f, 1.14f));
					Rot = FQuat(FRotator(Rng.FRandRange(-2.f, 2.f), 0.f, Rng.FRandRange(-2.f, 2.f))) * Rot;
				}
				// Trees are authored with their pivot at ground level and roots below it.
				float Z = GetTerrainHeightAt(X, Y) - (Box.Min.Z + Box.GetSize().Z * Sp.SinkFraction) * Scale.Z;
				if (Sp.bTree && Box.Min.Z > -200.f && MaxDim > 500.f)
				{
					Z = GetTerrainHeightAt(X, Y) - FMath::Tan(FMath::DegreesToRadians(Slope)) * 60.f * Scale.X;
				}
				// Scanned variants sit metres from their pivot: stand the mesh itself on the sampled spot.
				const FVector Off = Sp.bTree ? FVector::ZeroVector : Box.GetCenter() * FVector(1.f, 1.f, 0.f);
				// Long pieces (logs, driftwood, branches) follow the ground along their whole length:
				// tilt to the two ends, then lower until no sample is left in the air.
				const FVector Size = Box.GetSize() * Scale;
				if (!Sp.bTree && FMath::Max(Size.X, Size.Y) > 2.f * FMath::Min(Size.X, Size.Y))
				{
					const FQuat Turn(FVector::UpVector, Rng.FRandRange(0.f, 2.f * PI));
					const FVector Axis = Turn.RotateVector(Size.X > Size.Y ? FVector::ForwardVector : FVector::RightVector);
					const float Half = 0.45f * FMath::Max(Size.X, Size.Y);
					auto Gz = [&](float t) { return GetTerrainHeightAt(X + Axis.X * Half * t, Y + Axis.Y * Half * t); };
					const float Z0 = Gz(-1.f), Z1 = Gz(1.f);
					const FVector Chord(Axis.X * Half * 2.f, Axis.Y * Half * 2.f, Z1 - Z0);
					Rot = FQuat::FindBetweenNormals(Axis, Chord.GetSafeNormal()) * Turn;
					float Gap = 0.f;
					for (float t = -1.f; t <= 1.f; t += 0.25f)
					{
						Gap = FMath::Max(Gap, FMath::Lerp(Z0, Z1, t * 0.5f + 0.5f) - Gz(t));
					}
					const float Sink = FMath::Max(0.18f, Sp.SinkFraction) * Size.Z;
					const FVector Bottom(Box.GetCenter().X, Box.GetCenter().Y, Box.Min.Z);
					Placed.Emplace(Rot, FVector(X, Y, (Z0 + Z1) * 0.5f - Gap - Sink) - Rot.RotateVector(Bottom * Scale), Scale);
					continue;
				}
				Placed.Emplace(Rot, FVector(X, Y, Z) - Rot.RotateVector(Off * Scale), Scale);
			}
			ISM->AddInstances(Placed, false, true);
		}
	}
	// Settle the trees into the forest floor: roots, mossy stones, rotting wood and ferns gather at their feet.
	{
		struct FFoot { const TCHAR* Name; float Chance, MinCm, MaxCm, Near, Far, Sink; };
		static const FFoot Feet[] = {
			{ TEXT("Roots_0"),     0.16f, 110.f, 220.f,  20.f,  60.f, 0.45f },
			{ TEXT("MossyW_0"),    0.07f,  60.f, 170.f, 110.f, 240.f, 0.42f },
			{ TEXT("MossyW_2"),    0.07f,  60.f, 150.f,  90.f, 220.f, 0.42f },
			{ TEXT("Stump_0"),     0.04f,  90.f, 170.f, 200.f, 380.f, 0.25f },
			{ TEXT("Branch_0"),    0.14f,  70.f, 150.f,  60.f, 260.f, 0.20f },
			{ TEXT("Fern_0"),      0.22f,  60.f, 130.f,  60.f, 220.f, 0.10f },
			{ TEXT("Fern_2"),      0.22f,  60.f, 130.f,  60.f, 220.f, 0.10f },
			{ TEXT("Pebbles_0"),   0.12f,  30.f,  70.f,  60.f, 200.f, 0.35f },
		};
		FRandomStream Foot(77113);
		TArray<FVector> Trees;
		for (const FScatterSpec& Sp : Specs)
		{
			if (!Sp.bTree || !Sp.bCollide) continue;
			if (UInstancedStaticMeshComponent* ISM = ByName.FindRef(FString::Printf(TEXT("%s_0"), Sp.Group)))
			{
				for (int32 i = 0; i < ISM->GetInstanceCount(); ++i)
				{
					FTransform At;
					ISM->GetInstanceTransform(i, At, false);
					Trees.Add(At.GetLocation());
				}
			}
		}
		for (const FFoot& F : Feet)
		{
			UInstancedStaticMeshComponent* ISM = ByName.FindRef(F.Name);
			if (!ISM) continue;
			const FBox Box = ISM->GetStaticMesh()->GetBoundingBox();
			const FVector Bottom(Box.GetCenter().X, Box.GetCenter().Y, Box.Min.Z);
			TArray<FTransform> Placed;
			for (const FVector& Tree : Trees)
			{
				if (Foot.FRand() > F.Chance) continue;
				const float Angle = Foot.FRandRange(0.f, 2.f * PI), Dist = Foot.FRandRange(F.Near, F.Far);
				const float X = Tree.X + FMath::Cos(Angle) * Dist, Y = Tree.Y + FMath::Sin(Angle) * Dist;
				if (SampleAt(X, Y).Water > T::NoWater) continue;
				const float S = Foot.FRandRange(F.MinCm, F.MaxCm) / Box.GetSize().GetMax();
				const FQuat Rot = FQuat::FindBetweenNormals(FVector::UpVector, NormalAt(X, Y)) * FQuat(FVector::UpVector, Foot.FRandRange(0.f, 2.f * PI));
				const float Z = GetTerrainHeightAt(X, Y) - F.Sink * Box.GetSize().Z * S;
				Placed.Emplace(Rot, FVector(X, Y, Z) - Rot.RotateVector(Bottom * S), FVector(S));
			}
			ISM->AddInstances(Placed, false, true);
		}
	}

	// Hand-placed hero rocks: a rock shelter under the waterfall escarpment and sea stacks off the headland.
	auto AddHero = [this, &ByName](float Xm, float Ym, float LiftM, FVector SizeM, FRotator Rot)
	{
		if (UInstancedStaticMeshComponent* ISM = ByName.FindRef(TEXT("Outcrop_0")))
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
	AddCurated(TEXT("Ribcage_0"), 1650.f, -900.f,  35.f, 1.0f, 14.f);
	AddCurated(TEXT("Fossil_0"),  1950.f, -350.f,  70.f, 1.15f, 14.5f);
	AddCurated(TEXT("Nest_0"),    1250.f,-1250.f,  15.f, 1.05f,  9.f);

	// Loose stones and wood lie where gravity leaves them. Outcrops, stumps and roots are part of the land.
	const double Began = FPlatformTime::Seconds();
	int32 Rested = 0;
	for (UInstancedStaticMeshComponent* ISM : All)
	{
		const FString Name = ISM->GetName();
		bool bLoose = false;
		for (const TCHAR* Prefix : { TEXT("Talus_"), TEXT("Mossy"), TEXT("Pebbles_"), TEXT("Branch"), TEXT("Log_"), TEXT("Driftwood_") })
		{
			bLoose |= Name.StartsWith(Prefix);
		}
		if (!bLoose || !ISM->GetStaticMesh() || ISM->GetInstanceCount() == 0) continue;
		TArray<FTransform> Poses;
		Poses.SetNum(ISM->GetInstanceCount());
		for (int32 i = 0; i < Poses.Num(); ++i)
		{
			ISM->GetInstanceTransform(i, Poses[i], true);
			Poses[i] = SapienRest::Settle(ISM->GetStaticMesh(), Poses[i]);
		}
		ISM->BatchUpdateInstancesTransforms(0, Poses, true, true, true);
		Rested += Poses.Num();
	}
	UE_LOG(LogTemp, Display, TEXT("Rest: settled %d loose stones and logs in %.2f s"), Rested, FPlatformTime::Seconds() - Began);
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
	for (TActorIterator<ASapienGroundCover> It(GetWorld()); It; ++It)
	{
		It->Refresh();
	}
}

// Scattered props stop drawing (and casting shadows) past a distance that fits their size.
// Cliff outcrops and terrain are the skyline, so they are never culled.
void ASapienBiomeWorld::ApplyRenderDistance()
{
	struct FCull { const TCHAR* Name; float Metres; };
	static const FCull Culls[] = {
		{ TEXT("FirA"), 900 },
		{ TEXT("FirB"), 900 },
		{ TEXT("Cedar"), 900 },
		{ TEXT("SpruceW"), 900 },
		{ TEXT("SnagW"), 900 },
		{ TEXT("FirT"), 900 },
		{ TEXT("PineT"), 900 },
		{ TEXT("SpruceT"), 900 },
		{ TEXT("SpruceS"), 900 },
		{ TEXT("PineS"), 900 },
		{ TEXT("Alder"), 550 },
		{ TEXT("Maple"), 550 },
		{ TEXT("LoneAlder"), 550 },
		{ TEXT("LonePine"), 550 },
		{ TEXT("SnagS"), 550 },
		{ TEXT("SnagD"), 550 },
		{ TEXT("Coastal"), 550 },
		{ TEXT("QuiverD"), 550 },
		{ TEXT("Shore"), 450 },
		{ TEXT("BoulderD"), 450 },
		{ TEXT("Talus"), 300 },
		{ TEXT("Mossy"), 300 },
		{ TEXT("MossyW"), 300 },
		{ TEXT("YoungW"), 300 },
		{ TEXT("YoungT"), 300 },
		{ TEXT("YoungS"), 300 },
		{ TEXT("Ribcage"), 250 },
		{ TEXT("Log"), 220 },
		{ TEXT("Stump"), 170 },
		{ TEXT("Roots"), 170 },
		{ TEXT("Driftwood"), 170 },
		{ TEXT("UnderBush"), 150 },
		{ TEXT("Bush"), 150 },
		{ TEXT("Shrub"), 130 },
		{ TEXT("Scrub"), 130 },
		{ TEXT("ScrubD"), 130 },
		{ TEXT("Fossil"), 120 },
		{ TEXT("Fern"), 90 },
		{ TEXT("FernT"), 90 },
		{ TEXT("Branch"), 90 },
		{ TEXT("BranchD"), 90 },
		{ TEXT("Nest"), 90 },
		{ TEXT("Pebbles"), 60 },
	};
	static const float Scales[NumRenderDistances] = { 0.45f, 0.7f, 1.0f, 1.8f };

	TInlineComponentArray<UInstancedStaticMeshComponent*> Scatter(this);
	for (UInstancedStaticMeshComponent* ISM : Scatter)
	{
		for (const FCull& Cull : Culls)
		{
			if (ISM->GetName().StartsWith(FString(Cull.Name) + TEXT("_")))
			{
				float End = Cull.Metres * 100.f * Scales[GetRenderDistance()];
				// Staggered: every patch gets its own distance, between 70% and 130%, so no ring shows.
				if (FadeStyle == EFadeStyle::Staggered) End *= 0.7f + 0.6f * (GetTypeHash(ISM->GetFName()) % 101) / 100.f;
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

	BuildWorld();
	int32 Style = 0;
	if (FParse::Value(FCommandLine::Get(), TEXT("SapienFade="), Style)) FadeStyle = EFadeStyle(FMath::Clamp(Style, 0, 2));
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

	SpawnOnTerrain(ASapienPickupActor::StaticClass(), 150.f, 0.f, 0.f);
	SpawnOnTerrain(ASapienPickupActor::StaticClass(), 150.f, 80.f, 0.f);
	SpawnOnTerrain(ASapienPickupActor::StaticClass(), 150.f, -80.f, 0.f);
	// The camp goes on the flattest dry ground near the spawn, so nothing hangs over a bank.
	FVector2D Camp(-350.f, 0.f);
	float Best = MAX_flt;
	for (float Cx = -1800.f; Cx <= 1200.f; Cx += 100.f)
	{
		for (float Cy = -1500.f; Cy <= 1500.f; Cy += 100.f)
		{
			if (FVector2D(Cx, Cy).Size() < 350.f) continue;
			float Lo = MAX_flt, Hi = -MAX_flt;
			for (float Ox = -150.f; Ox <= 150.f; Ox += 75.f)
			{
				for (float Oy = -300.f; Oy <= 150.f; Oy += 75.f)
				{
					const float Z = GetTerrainHeightAt(Cx + Ox, Cy + Oy);
					Lo = FMath::Min(Lo, Z);
					Hi = FMath::Max(Hi, Z);
				}
			}
			const float Score = (Hi - Lo) + 0.01f * FVector2D(Cx, Cy).Size();
			if (Score < Best && SampleAt(Cx, Cy).Water <= T::NoWater)
			{
				Best = Score;
				Camp = FVector2D(Cx, Cy);
			}
		}
	}
	SpawnOnTerrain(ASapienCraftingTableActor::StaticClass(), Camp.X, Camp.Y, 0.f);
	SpawnOnTerrain(ASapienCampfireActor::StaticClass(), Camp.X, Camp.Y - 220.f, 0.f);

	const FVector2D CampFire(Camp.X, Camp.Y - 220.f);
	// Trees, shrubs and rocks give way to the camp.
	TInlineComponentArray<UInstancedStaticMeshComponent*> Growth(this);
	for (UInstancedStaticMeshComponent* ISM : Growth)
	{
		const FVector Centre(CampFire, GetTerrainHeightAt(CampFire.X, CampFire.Y));
		const TArray<int32> Inside = ISM->GetInstancesOverlappingSphere(Centre, SapienCamp::Radius, true);
		if (!Inside.IsEmpty()) ISM->RemoveInstances(Inside);
	}
	SapienCamp::Build(*GetWorld(), *this, CampFire);
	UE_LOG(LogTemp, Display, TEXT("Camp: fire at %s"), *CampFire.ToString());

	ASapienGroundCover* Cover = GetWorld()->SpawnActor<ASapienGroundCover>();
	Cover->Clearings = { FVector(Camp.X, Camp.Y, 130.f), FVector(CampFire.X, CampFire.Y, 650.f) };
	TInlineComponentArray<UInstancedStaticMeshComponent*> Scatter(this);
	for (UInstancedStaticMeshComponent* ISM : Scatter)
	{
		const FString Name = ISM->GetName();
		const float Radius = Name.StartsWith(TEXT("Nest_")) ? 42.f : Name.StartsWith(TEXT("Fossil_")) ? 78.f : Name.StartsWith(TEXT("Ribcage_")) ? 145.f : 0.f;
		for (int32 i = 0; Radius > 0.f && i < ISM->GetInstanceCount(); ++i)
		{
			FTransform At;
			ISM->GetInstanceTransform(i, At, true);
			Cover->Clearings.Add(FVector(At.GetLocation().X, At.GetLocation().Y, Radius));
		}
	}

	SpawnSapienWildlife(*GetWorld());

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
		{ TEXT("17_overview_world"), FVector(-60000.f,-180000.f,110000.f), FVector(-60000.f,40000.f,0.f) },
		{ TEXT("18_topdown"), FVector(-60000.f,59000.f,260000.f), FVector(-60000.f,60000.f,0.f) },
		{ TEXT("19_oregon_floor"), FVector(-6000.f,103000.f,170.f), FVector(2000.f,112000.f,1200.f) },
		{ TEXT("20_oregon_canopy"), FVector(-14000.f,80000.f,9000.f), FVector(8000.f,120000.f,1000.f) },
		{ TEXT("21_snow_floor"), FVector(-105000.f,2000.f,200.f), FVector(-121000.f,23000.f,600.f) },
		{ TEXT("22_snow_peaks"), FVector(-80000.f,30000.f,9000.f), FVector(-140000.f,-10000.f,3000.f) },
		{ TEXT("23_desert_floor"), FVector(-101000.f,93000.f,200.f), FVector(-90000.f,101000.f,900.f) },
		{ TEXT("24_desert_dunes"), FVector(-108000.f,118000.f,4500.f), FVector(-140000.f,145000.f,500.f) },
		{ TEXT("25_island_sea"), FVector(100000.f,-90000.f,45000.f), FVector(-60000.f,60000.f,0.f) },
	};

	const FString OutDir = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("MapAudit"));
	IFileManager::Get().MakeDirectory(*OutDir, true);

	TSharedRef<int32> StepIdx = MakeShared<int32>(0);
	constexpr int32 NumShots = UE_ARRAY_COUNT(Shots);

	auto TimerHandle = MakeShared<FTimerHandle>();
	GetWorldTimerManager().SetTimer(*TimerHandle, [this, StepIdx, TimerHandle, OutDir]()
	{
		const int32 Step = *StepIdx;
		int32 ShotIndex = Step / 2;
		FString Only; // -SapienShot=name,name limits the sweep
		if (FParse::Value(FCommandLine::Get(), TEXT("SapienShot="), Only, false))
		{
			TArray<FString> Wanted;
			Only.ParseIntoArray(Wanted, TEXT(","));
			while (ShotIndex < NumShots && !Wanted.ContainsByPredicate([&](const FString& W) { return FString(Shots[ShotIndex].Name).Contains(W); }))
			{
				*StepIdx += 2;
				ShotIndex = *StepIdx / 2;
			}
		}
		const bool bCapturePhase = (Step % 2) == 1;

		if (ShotIndex >= NumShots)
		{
			GetWorldTimerManager().ClearTimer(*TimerHandle);
			FPlatformMisc::RequestExit(false);
			return;
		}

		FAuditShot S = Shots[ShotIndex];
		FString Cam; // -SapienCam=x,y,height,lookX,lookY,lookHeight (cm) moves the first selected shot
		TArray<FString> N;
		if (FParse::Value(FCommandLine::Get(), TEXT("SapienCam="), Cam, false) && Cam.ParseIntoArray(N, TEXT(",")) == 6)
		{
			S.CamXYOffset = FVector(FCString::Atof(*N[0]), FCString::Atof(*N[1]), FCString::Atof(*N[2]));
			S.LookAtXY = FVector(FCString::Atof(*N[3]), FCString::Atof(*N[4]), FCString::Atof(*N[5]));
		}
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
