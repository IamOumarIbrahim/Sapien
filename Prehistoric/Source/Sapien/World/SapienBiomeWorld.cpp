#include "World/SapienBiomeWorld.h"
#include "World/SapienClockSubsystem.h"
#include "Entities/SapienPickupActor.h"
#include "Entities/SapienCraftingTableActor.h"
#include "Entities/SapienEntityActor.h"
#include "Entities/SapienEntityTypes.h"
#include "Components/StaticMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Materials/MaterialInterface.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/StaticMesh.h"
#include "StaticMeshResources.h"
#include "EngineUtils.h"
#include "ProceduralMeshComponent.h"
#include "UObject/ConstructorHelpers.h"
#include "UnrealClient.h"
#include "TimerManager.h"
#include "Misc/CommandLine.h"
#include "Misc/Paths.h"
#include "HAL/FileManager.h"
#include "SapienCharacter.h"

namespace
{
	FORCEINLINE uint32 Hash2D(int32 ix, int32 iy, int32 Seed)
	{
		uint32 h = static_cast<uint32>(ix) * 374761393u + static_cast<uint32>(iy) * 668265263u + static_cast<uint32>(Seed) * 1442695041u;
		h = (h ^ (h >> 13)) * 1274126177u;
		return h ^ (h >> 16);
	}

	FORCEINLINE float SmoothStep(float e0, float e1, float x)
	{
		const float t = FMath::Clamp((x - e0) / (e1 - e0), 0.f, 1.f);
		return t * t * (3.f - 2.f * t);
	}

	float GradNoise2D(float x, float y, int32 Seed)
	{
		const int32 ix = FMath::FloorToInt(x);
		const int32 iy = FMath::FloorToInt(y);
		const float fx = x - ix;
		const float fy = y - iy;
		const float u = fx * fx * fx * (fx * (fx * 6.f - 15.f) + 10.f);
		const float v = fy * fy * fy * (fy * (fy * 6.f - 15.f) + 10.f);

		auto DotG = [Seed](int32 gx, int32 gy, float dx, float dy) -> float
		{
			const float Ang = static_cast<float>(Hash2D(gx, gy, Seed) & 7u) * (PI * 0.25f);
			return FMath::Cos(Ang) * dx + FMath::Sin(Ang) * dy;
		};

		const float n00 = DotG(ix,     iy,     fx,       fy);
		const float n10 = DotG(ix + 1, iy,     fx - 1.f, fy);
		const float n01 = DotG(ix,     iy + 1, fx,       fy - 1.f);
		const float n11 = DotG(ix + 1, iy + 1, fx - 1.f, fy - 1.f);

		const float nx0 = n00 + u * (n10 - n00);
		const float nx1 = n01 + u * (n11 - n01);
		return nx0 + v * (nx1 - nx0);
	}

	float FbmRot2D(float x, float y, int32 Octaves, int32 Seed)
	{
		float Amp = 0.5f, Freq = 1.f, Total = 0.f, Norm = 0.f;
		float rx = x, ry = y;
		const float c = FMath::Cos(0.645f);
		const float s = FMath::Sin(0.645f);
		for (int32 k = 0; k < Octaves; ++k)
		{
			Total += Amp * GradNoise2D(rx * Freq, ry * Freq, Seed + k * 97);
			Norm += Amp;
			Freq *= 2.03f;
			Amp *= 0.5f;
			const float nrx = rx * c - ry * s;
			const float nry = rx * s + ry * c;
			rx = nrx;
			ry = nry;
		}
		return Total / FMath::Max(Norm, 1e-6f);
	}

	float RidgedRot2D(float x, float y, int32 Octaves, int32 Seed)
	{
		float Amp = 0.5f, Freq = 1.f, Total = 0.f, Weight = 1.f, Norm = 0.f;
		float rx = x, ry = y;
		const float c = FMath::Cos(0.58f);
		const float s = FMath::Sin(0.58f);
		for (int32 k = 0; k < Octaves; ++k)
		{
			float n = FMath::Clamp(1.f - FMath::Abs(GradNoise2D(rx * Freq, ry * Freq, Seed + k * 131)), 0.f, 1.f);
			n = n * n * Weight;
			Weight = FMath::Clamp(n * 1.85f, 0.f, 1.f);
			Total += n * Amp;
			Norm += Amp;
			Freq *= 2.08f;
			Amp *= 0.52f;
			const float nrx = rx * c - ry * s;
			const float nry = rx * s + ry * c;
			rx = nrx;
			ry = nry;
		}
		return Total / FMath::Max(Norm, 1e-6f);
	}

	void DistSeg2D(float px, float py, float ax, float ay, float bx, float by, float& OutDist, float& OutT)
	{
		const float dx = bx - ax;
		const float dy = by - ay;
		const float l2 = dx * dx + dy * dy;
		OutT = (l2 > 1e-6f) ? FMath::Clamp(((px - ax) * dx + (py - ay) * dy) / l2, 0.f, 1.f) : 0.f;
		const float rx = px - (ax + OutT * dx);
		const float ry = py - (ay + OutT * dy);
		OutDist = FMath::Sqrt(rx * rx + ry * ry);
	}

	float EvalTerrainMetersV5(float X, float Y)
	{
		const float wx = X + 42.f * FbmRot2D(X * 0.0038f, Y * 0.0038f, 3, 101);
		const float wy = Y + 42.f * FbmRot2D(X * 0.0038f + 6.1f, Y * 0.0038f - 3.7f, 3, 202);
		const float mx = wx + 18.f * FbmRot2D(X * 0.011f + 2.3f, Y * 0.011f - 1.9f, 2, 711);
		const float my = wy + 18.f * FbmRot2D(X * 0.011f - 4.1f, Y * 0.011f + 3.4f, 2, 712);

		const float wHigh  = 1.f - SmoothStep(-320.f, -135.f, wx);
		const float wFoot  = SmoothStep(-330.f, -175.f, wx) * (1.f - SmoothStep(-60.f, 85.f, wx));
		const float wCoast = SmoothStep(150.f, 340.f, wx);
		const float wTemp  = FMath::Clamp(1.f - wHigh - wCoast, 0.f, 1.f);

		// 1. Highland tectonic mountain ranges + foothills (3 intersecting ridge orientations)
		const float a1 = FMath::DegreesToRadians(26.f);
		const float a2 = FMath::DegreesToRadians(-34.f);
		const float a3 = FMath::DegreesToRadians(74.f);
		const float r1 = RidgedRot2D((mx * FMath::Cos(a1) - my * FMath::Sin(a1)) * 0.0036f, (mx * FMath::Sin(a1) + my * FMath::Cos(a1)) * 0.0068f, 5, 505);
		const float r2 = RidgedRot2D((mx * FMath::Cos(a2) - my * FMath::Sin(a2)) * 0.0046f + 3.2f, (mx * FMath::Sin(a2) + my * FMath::Cos(a2)) * 0.0074f - 1.7f, 4, 606);
		const float r3 = RidgedRot2D((mx * FMath::Cos(a3) - my * FMath::Sin(a3)) * 0.0052f - 2.1f, (mx * FMath::Sin(a3) + my * FMath::Cos(a3)) * 0.0064f + 4.3f, 4, 617);
		const float Ridge = FMath::Max(r1, FMath::Max(r2 * 0.86f, r3 * 0.72f));

		const float Belt = SmoothStep(0.14f, 0.68f, 0.5f + 0.5f * FbmRot2D(wx * 0.0035f + 1.4f, wy * 0.0035f - 2.1f, 3, 303));
		const float MtnW = wHigh * FMath::Clamp(0.32f + 0.68f * Belt, 0.f, 1.f) + wFoot * 0.48f * Belt;
		const float Mountains = MtnW * (65.f * FMath::Pow(Ridge, 1.36f));

		// 2. Multi-scale rolling hills + intermediate foothill crags
		const float HillsMacro = 0.5f + 0.5f * FbmRot2D(wx * 0.0044f, wy * 0.0044f, 4, 808);
		const float HillsMeso  = FbmRot2D(mx * 0.012f, my * 0.012f, 4, 818);
		const float FootCrags  = RidgedRot2D(mx * 0.018f, my * 0.018f, 3, 829);
		const float Rolling = wTemp * (16.5f * HillsMacro + 6.8f * HillsMeso + 3.2f * FootCrags)
		                    + wFoot * (15.f * HillsMacro + 6.2f * HillsMeso + 6.5f * FootCrags)
		                    + wHigh * (10.f * HillsMacro + 4.2f * HillsMeso + 4.8f * FootCrags)
		                    + wCoast * (7.2f * HillsMacro + 2.8f * HillsMeso + 1.6f * FootCrags);

		float h = (wHigh * 14.f + wTemp * 5.8f + wCoast * 2.5f) + Mountains + Rolling;

		// 3. Organic domain-warped coastline + coves + fractured 19m headland
		const float ShoreWarp = 28.f * FbmRot2D(X * 0.008f + 1.2f, Y * 0.008f - 0.7f, 3, 641)
		                      + 11.f * FbmRot2D(X * 0.025f, Y * 0.025f, 2, 642);
		const float ShoreX = 468.f + 40.f * FMath::Sin(Y * 0.015f + 0.5f) + 18.f * FMath::Cos(Y * 0.026f - 0.8f) + ShoreWarp;
		const float SeaBlend = SmoothStep(ShoreX - 135.f, ShoreX + 28.f, X);
		const float BeachZ = 5.2f * (1.f - SmoothStep(ShoreX - 135.f, ShoreX - 28.f, X))
		                   + 1.3f * (1.f - SmoothStep(ShoreX - 28.f, ShoreX, X))
		                   - 4.6f * SmoothStep(ShoreX - 2.f, ShoreX + 78.f, X)
		                   + 0.75f * FbmRot2D(X * 0.032f, Y * 0.032f, 3, 648) * (1.f - SmoothStep(ShoreX - 5.f, ShoreX + 20.f, X));
		h = h * (1.f - SeaBlend) + BeachZ * SeaBlend;

		const float hx = (mx - (ShoreX - 18.f)) / 40.f;
		const float hy = (my - 118.f) / 50.f;
		const float dHead = FMath::Sqrt(hx * hx + hy * hy);
		const float CliffDrop = 1.f - SmoothStep(ShoreX - 7.f, ShoreX + 6.f, X);
		const float HeadCrag = 0.75f + 0.42f * RidgedRot2D(X * 0.032f, Y * 0.032f, 3, 655);
		h += 19.f * (1.f - SmoothStep(0.50f, 1.0f, dHead)) * CliffDrop * HeadCrag;

		// 4. Unbroken meandering trunk river + organically warped tributaries
		const float ux = FMath::Clamp((X + 600.f) / 1080.f, 0.f, 1.f);
		const float RivY = 36.f * FMath::Sin(X * 0.0052f + 0.5f) + 24.f * FMath::Cos(X * 0.0112f - 0.9f);
		const float dRiv = FMath::Abs(Y - RivY);

		const float BedZ = 11.5f * FMath::Pow(1.f - ux, 1.65f) - 1.9f * SmoothStep(0.75f, 0.98f, ux);
		const float ChW  = 9.f + 14.f * FMath::Pow(ux, 0.95f) + 75.f * FMath::Pow(SmoothStep(0.80f, 1.02f, ux), 1.5f);
		const float FpNoise = 1.f + 0.45f * FbmRot2D(X * 0.009f, Y * 0.009f, 2, 922);
		const float FpW  = (22.f + 58.f * SmoothStep(0.20f, 0.65f, ux)) * FpNoise;

		const float InCh = 1.f - SmoothStep(ChW * 0.45f, ChW * 1.05f, dRiv);
		const float FpMask = 1.f - SmoothStep(FpW * 0.55f, FpW * 1.05f, dRiv);
		const float FpZ = BedZ + 3.2f + 2.2f * SmoothStep(FpW * 0.35f, FpW * 0.95f, dRiv);
		h = h * (1.f - 0.85f * FpMask) + FMath::Min(h, FpZ) * (0.85f * FpMask);
		h = h * (1.f - InCh) + FMath::Min(h, BedZ) * InCh;

		const float txw = X + 26.f * FbmRot2D(X * 0.012f, Y * 0.012f, 2, 941);
		const float tyw = Y + 26.f * FbmRot2D(X * 0.012f + 4.3f, Y * 0.012f - 2.7f, 2, 942);
		struct FTrib { float ax, ay, bx, tw; };
		const FTrib Tribs[] = {
			{ -540.f,  168.f, -395.f, 20.f },
			{ -465.f, -170.f, -295.f, 22.f },
			{ -210.f,  172.f,  -85.f, 25.f },
			{  -40.f, -172.f,   75.f, 26.f },
		};
		for (const FTrib& Tr : Tribs)
		{
			const float by = 36.f * FMath::Sin(Tr.bx * 0.0052f + 0.5f) + 24.f * FMath::Cos(Tr.bx * 0.0112f - 0.9f);
			float dt = 0.f, tt = 0.f;
			DistSeg2D(txw, tyw, Tr.ax, Tr.ay, Tr.bx, by, dt, tt);
			const float twe = Tr.tw * (0.45f + 0.65f * tt);
			const float tm = (1.f - SmoothStep(3.f, twe, dt)) * SmoothStep(0.f, 0.08f, tt);
			const float uEnd = FMath::Clamp((Tr.bx + 600.f) / 1080.f, 0.f, 1.f);
			const float EndZ = 11.5f * FMath::Pow(1.f - uEnd, 1.65f);
			const float TribZ = EndZ + 18.f * FMath::Pow(1.f - tt, 1.35f) * (0.45f + 0.55f * wHigh);
			h = h * (1.f - 0.80f * tm) + FMath::Min(h, TribZ) * (0.80f * tm);
		}

		// 5. Crisp mid-to-high frequency micro-relief across hills & plains
		const float Micro = FbmRot2D(X * 0.028f, Y * 0.028f, 3, 909)
		                  + 0.45f * (RidgedRot2D(X * 0.048f, Y * 0.048f, 2, 919) - 0.42f);
		h += (1.f - InCh) * (2.4f * wHigh + 2.0f * wTemp + 0.9f * wCoast) * Micro;
		return h;
	}
}

ASapienBiomeWorld::ASapienBiomeWorld()
{
	PrimaryActorTick.bCanEverTick = false;

	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> TerrainMatFinder(TEXT("/Game/Environment/Materials/M_Terrain_BiomeBlend.M_Terrain_BiomeBlend"));
	if (TerrainMatFinder.Succeeded())
	{
		TerrainBiomeMaterial = TerrainMatFinder.Object;
	}

	InitLandmarkSpecs();
	BuildHeightGrid();
	ConformHeightGridToLandmarks();
	BuildProceduralTerrainChunks(Root);
	PlaceBiomeLandmarks(Root);
	BuildBiomeDressingAndTraces(Root);
}

void ASapienBiomeWorld::BuildHeightGrid()
{
	HeightGridM.SetNumUninitialized(GridNX * GridNY);
	const float StepX = (WorldMaxX - WorldMinX) / (GridNX - 1) * 0.01f; // meters (2.5 m)
	const float StepY = (WorldMaxY - WorldMinY) / (GridNY - 1) * 0.01f; // meters (2.5 m)

	for (int32 j = 0; j < GridNY; ++j)
	{
		const float Ym = WorldMinY * 0.01f + j * StepY;
		for (int32 i = 0; i < GridNX; ++i)
		{
			const float Xm = WorldMinX * 0.01f + i * StepX;
			HeightGridM[j * GridNX + i] = EvalTerrainMetersV5(Xm, Ym);
		}
	}

	// Fast deterministic thermal erosion pass (34 deg talus) for natural scree slopes
	const float MaxDh = FMath::Tan(FMath::DegreesToRadians(34.f)) * StepX;
	TArray<float> Delta;
	Delta.SetNumZeroed(GridNX * GridNY);
	for (int32 Iter = 0; Iter < 6; ++Iter)
	{
		FMemory::Memzero(Delta.GetData(), Delta.Num() * sizeof(float));
		for (int32 j = 1; j < GridNY - 1; ++j)
		{
			for (int32 i = 1; i < GridNX - 1; ++i)
			{
				const int32 Idx = j * GridNX + i;
				const float Hc = HeightGridM[Idx];
				const int32 Nbrs[4] = { Idx - 1, Idx + 1, Idx - GridNX, Idx + GridNX };
				for (int32 n = 0; n < 4; ++n)
				{
					const float Diff = Hc - HeightGridM[Nbrs[n]];
					if (Diff > MaxDh)
					{
						const float Move = (Diff - MaxDh) * 0.14f;
						Delta[Idx] -= Move;
						Delta[Nbrs[n]] += Move;
					}
				}
			}
		}
		for (int32 k = 0; k < HeightGridM.Num(); ++k)
		{
			HeightGridM[k] += Delta[k];
		}
	}
}

float ASapienBiomeWorld::GetTerrainHeightAt(float WorldX, float WorldY) const
{
	if (HeightGridM.Num() != GridNX * GridNY)
	{
		return 0.f;
	}
	const float u = FMath::Clamp((WorldX - WorldMinX) / (WorldMaxX - WorldMinX), 0.f, 1.f) * (GridNX - 1);
	const float v = FMath::Clamp((WorldY - WorldMinY) / (WorldMaxY - WorldMinY), 0.f, 1.f) * (GridNY - 1);
	const int32 i0 = FMath::Clamp(FMath::FloorToInt(u), 0, GridNX - 2);
	const int32 j0 = FMath::Clamp(FMath::FloorToInt(v), 0, GridNY - 2);
	const float fx = u - i0;
	const float fy = v - j0;

	const float h00 = HeightGridM[j0 * GridNX + i0];
	const float h10 = HeightGridM[j0 * GridNX + (i0 + 1)];
	const float h01 = HeightGridM[(j0 + 1) * GridNX + i0];
	const float h11 = HeightGridM[(j0 + 1) * GridNX + (i0 + 1)];
	const float Hm = (h00 + fx * (h10 - h00)) + fy * ((h01 + fx * (h11 - h01)) - (h00 + fx * (h10 - h00)));
	return Hm * 100.f; // Convert meters -> Unreal cm
}

void ASapienBiomeWorld::BuildProceduralTerrainChunks(USceneComponent* Root)
{
	constexpr int32 NumChunksX = 6; // 6 chunks of 200m x 400m each (81 x 161 verts per chunk)
	constexpr int32 CellsPerChunkX = (GridNX - 1) / NumChunksX; // 80
	const float StepXCm = (WorldMaxX - WorldMinX) / (GridNX - 1);
	const float StepYCm = (WorldMaxY - WorldMinY) / (GridNY - 1);

	for (int32 c = 0; c < NumChunksX; ++c)
	{
		UProceduralMeshComponent* Chunk = CreateDefaultSubobject<UProceduralMeshComponent>(*FString::Printf(TEXT("TerrainChunk_%d"), c));
		Chunk->SetupAttachment(Root);
		Chunk->bUseAsyncCooking = true;

		const int32 StartI = c * CellsPerChunkX;
		const int32 EndI   = (c == NumChunksX - 1) ? (GridNX - 1) : (StartI + CellsPerChunkX);
		const int32 LocalNX = EndI - StartI + 1;

		TArray<FVector> Vertices;
		TArray<int32> Triangles;
		TArray<FVector> Normals;
		TArray<FVector2D> UVs;
		Vertices.Reserve(LocalNX * GridNY);
		Normals.Reserve(LocalNX * GridNY);
		UVs.Reserve(LocalNX * GridNY);
		Triangles.Reserve((LocalNX - 1) * (GridNY - 1) * 6);

		for (int32 j = 0; j < GridNY; ++j)
		{
			const float Y = WorldMinY + j * StepYCm;
			const int32 jm = FMath::Max(0, j - 1);
			const int32 jp = FMath::Min(GridNY - 1, j + 1);
			for (int32 i = StartI; i <= EndI; ++i)
			{
				const float X = WorldMinX + i * StepXCm;
				const float Z = HeightGridM[j * GridNX + i] * 100.f;
				Vertices.Add(FVector(X, Y, Z));

				const int32 im = FMath::Max(0, i - 1);
				const int32 ip = FMath::Min(GridNX - 1, i + 1);
				const float dHx = (HeightGridM[j * GridNX + ip] - HeightGridM[j * GridNX + im]) * 100.f / ((ip - im) * StepXCm);
				const float dHy = (HeightGridM[jp * GridNX + i] - HeightGridM[jm * GridNX + i]) * 100.f / ((jp - jm) * StepYCm);
				Normals.Add(FVector(-dHx, -dHy, 1.f).GetSafeNormal());
				UVs.Add(FVector2D(static_cast<float>(i) / (GridNX - 1) * 24.f, static_cast<float>(j) / (GridNY - 1) * 8.f));
			}
		}

		for (int32 j = 0; j < GridNY - 1; ++j)
		{
			for (int32 i = 0; i < LocalNX - 1; ++i)
			{
				const int32 v00 = j * LocalNX + i;
				const int32 v10 = v00 + 1;
				const int32 v01 = (j + 1) * LocalNX + i;
				const int32 v11 = v01 + 1;
				Triangles.Add(v00); Triangles.Add(v01); Triangles.Add(v11);
				Triangles.Add(v00); Triangles.Add(v11); Triangles.Add(v10);
			}
		}

		TArray<FLinearColor> EmptyColors;
		TArray<FProcMeshTangent> EmptyTangents;
		Chunk->CreateMeshSection_LinearColor(0, Vertices, Triangles, Normals, UVs, EmptyColors, EmptyTangents, true);
		if (TerrainBiomeMaterial)
		{
			Chunk->SetMaterial(0, TerrainBiomeMaterial);
		}
		Chunk->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
		Chunk->SetCollisionResponseToAllChannels(ECR_Block);
	}
}

void ASapienBiomeWorld::InitLandmarkSpecs()
{
	Landmarks.Reset();

	auto AddSpec = [this](const TCHAR* CompName, const TCHAR* AssetPath,
		float WorldX, float WorldY, float PerimEmbedM, float YawDeg, float UniformScale)
	{
		FLandmarkPlacement Spec;
		Spec.CompName = CompName;
		Spec.AssetPath = AssetPath;
		Spec.WorldX = WorldX;
		Spec.WorldY = WorldY;
		Spec.PerimEmbedM = PerimEmbedM;
		Spec.YawDeg = YawDeg;
		Spec.UniformScale = UniformScale;

		ConstructorHelpers::FObjectFinder<UStaticMesh> MeshFinder(AssetPath);
		if (MeshFinder.Succeeded() && MeshFinder.Object)
		{
			Spec.LoadedMesh = MeshFinder.Object;
			Spec.LocalBounds = MeshFinder.Object->GetBoundingBox();
		}
		Landmarks.Add(Spec);
	};

	// Non-overlapping layout well inside [-60000, +60000] x [-20000, +20000], clear of player spawn & animals.
	// HIGHLAND BIOME (X in [-60000, -20000])
	AddSpec(TEXT("HL_Mountains"), TEXT("/Game/Environment/Highland/SM_Highland_Mountains.SM_Highland_Mountains"),
		-45500.f, -9500.f,  1.2f,  10.f, 0.90f);
	AddSpec(TEXT("HL_Volcano"),   TEXT("/Game/Environment/Highland/SM_Highland_Volcano.SM_Highland_Volcano"),
		-48000.f,  9800.f,  1.2f, -20.f, 0.85f);
	AddSpec(TEXT("HL_Glacier"),   TEXT("/Game/Environment/Highland/SM_Highland_Glacier.SM_Highland_Glacier"),
		-29500.f, 12500.f,  1.0f, 165.f, 0.95f);
	AddSpec(TEXT("HL_Cliffs"),    TEXT("/Game/Environment/Highland/SM_Highland_Cliffs.SM_Highland_Cliffs"),
		-27500.f,-11500.f,  1.0f, -15.f, 0.95f);
	AddSpec(TEXT("HL_Geyser"),    TEXT("/Game/Environment/Highland/SM_Highland_Geyser.SM_Highland_Geyser"),
		-34000.f,   500.f,  0.35f, 20.f, 1.00f);

	// TEMPERATE / INLAND BIOME (X in [-20000, +20000], clear of (0,0) spawn & animals at Y in [600, 2600])
	AddSpec(TEXT("TM_Valleys"),     TEXT("/Game/Environment/Temperate/SM_Temperate_Valleys.SM_Temperate_Valleys"),
		-10500.f,-10500.f,  1.0f,  10.f, 0.72f);
	AddSpec(TEXT("TM_Waterfall"),   TEXT("/Game/Environment/Temperate/SM_Temperate_Waterfall.SM_Temperate_Waterfall"),
		-14800.f,  3500.f,  1.0f, -15.f, 0.90f);
	AddSpec(TEXT("TM_LakePond"),    TEXT("/Game/Environment/Temperate/SM_Temperate_LakePond.SM_Temperate_LakePond"),
		-12500.f, 13500.f,  0.75f, 18.f, 0.88f);
	AddSpec(TEXT("TM_Forest"),      TEXT("/Game/Environment/Temperate/SM_Temperate_Forest.SM_Temperate_Forest"),
		 -1800.f, 11800.f,  0.75f,-18.f, 0.95f);
	AddSpec(TEXT("TM_River"),       TEXT("/Game/Environment/Temperate/SM_Temperate_River.SM_Temperate_River"),
		  9500.f, 12500.f,  0.80f,-10.f, 0.90f);
	AddSpec(TEXT("TM_Caves"),       TEXT("/Game/Environment/Temperate/SM_Temperate_Caves.SM_Temperate_Caves"),
		 13800.f,  1200.f,  1.0f, 160.f, 0.95f);
	AddSpec(TEXT("TM_FertileLand"), TEXT("/Game/Environment/Temperate/SM_Temperate_FertileLand.SM_Temperate_FertileLand"),
		  9500.f,-11000.f,  0.75f, 12.f, 0.92f);

	// COASTAL BIOME (X in [+20000, +60000], grounded Coastal v5 landmarks!)
	AddSpec(TEXT("CS_Desert"),      TEXT("/Game/Environment/Coastal/SM_Coastal_Desert.SM_Coastal_Desert"),
		 28500.f,-10500.f,  0.85f, 15.f, 0.85f);
	AddSpec(TEXT("CS_Beach"),       TEXT("/Game/Environment/Coastal/SM_Coastal_Beach.SM_Coastal_Beach"),
		 39500.f,  8500.f,  0.75f,-12.f, 0.88f);
	AddSpec(TEXT("CS_Islands"),     TEXT("/Game/Environment/Coastal/SM_Coastal_Islands.SM_Coastal_Islands"),
		 49500.f, -9000.f,  0.85f, 22.f, 0.85f);
	AddSpec(TEXT("CS_Ocean"),       TEXT("/Game/Environment/Coastal/SM_Coastal_Ocean.SM_Coastal_Ocean"),
		 51500.f,  9500.f,  0.75f, -8.f, 0.85f);
}

void ASapienBiomeWorld::ConformHeightGridToLandmarks()
{
	if (HeightGridM.Num() != GridNX * GridNY)
	{
		return;
	}

	const float StepXm = (WorldMaxX - WorldMinX) / (GridNX - 1) * 0.01f;
	const float StepYm = (WorldMaxY - WorldMinY) / (GridNY - 1) * 0.01f;

	// First pass: compute each landmark's grounded pad elevation from the raw terrain around its perimeter.
	for (FLandmarkPlacement& Lm : Landmarks)
	{
		if (!Lm.LoadedMesh || !Lm.LocalBounds.IsValid)
		{
			continue;
		}
		const float S = Lm.UniformScale * 0.01f; // cm -> meters
		const float MinLx = Lm.LocalBounds.Min.X * S;
		const float MaxLx = Lm.LocalBounds.Max.X * S;
		const float MinLy = Lm.LocalBounds.Min.Y * S;
		const float MaxLy = Lm.LocalBounds.Max.Y * S;
		const float YawRad = FMath::DegreesToRadians(Lm.YawDeg);
		const float CosY = FMath::Cos(YawRad);
		const float SinY = FMath::Sin(YawRad);
		const float CxM = Lm.WorldX * 0.01f;
		const float CyM = Lm.WorldY * 0.01f;

		// Sample 32 perimeter points + center to find a natural grounded pad height
		float SumH = 0.f;
		float MinH = BIG_NUMBER;
		int32 Count = 0;
		auto SampleLocal = [&](float lx, float ly)
		{
			const float wx = (CxM + lx * CosY - ly * SinY) * 100.f;
			const float wy = (CyM + lx * SinY + ly * CosY) * 100.f;
			const float hm = GetTerrainHeightAt(wx, wy) * 0.01f;
			SumH += hm;
			MinH = FMath::Min(MinH, hm);
			++Count;
		};
		for (int32 k = 0; k < 8; ++k)
		{
			const float t = (k + 0.5f) / 8.f;
			SampleLocal(FMath::Lerp(MinLx, MaxLx, t), MinLy);
			SampleLocal(FMath::Lerp(MinLx, MaxLx, t), MaxLy);
			SampleLocal(MinLx, FMath::Lerp(MinLy, MaxLy, t));
			SampleLocal(MaxLx, FMath::Lerp(MinLy, MaxLy, t));
		}
		SampleLocal(0.f, 0.f);

		const float AvgH = (Count > 0) ? (SumH / Count) : 0.f;
		// Anchor slightly toward the lower side of the perimeter so the landmark sits nestled into hills rather than on stilts
		const float PadZM = FMath::Lerp(MinH, AvgH, 0.45f);
		Lm.ComputedBaseZCm = (PadZM - Lm.PerimEmbedM) * 100.f;
	}

	// Second pass: simultaneously grade the terrain grid smoothly up to every landmark's perimeter rim.
	// Every Highland and Temperate landmark has a feathered outer edge tapering below local Z = 0 and a solid bedrock skirt,
	// so sealing the terrain collar at RimTargetZM (= BaseZM + PerimEmbedM) guarantees ZERO floating edges or undersides anywhere.
	constexpr float RimMarginM = 3.5f;   // Solid terrain collar overlapping the landmark's outer rim
	constexpr float ApronBlendM = 34.0f; // Smooth natural slope transitioning back to procedural terrain

	const int32 TotalPts = GridNX * GridNY;
	TArray<float> SumW;
	TArray<float> SumWH;
	TArray<float> MaxMask;
	SumW.SetNumZeroed(TotalPts);
	SumWH.SetNumZeroed(TotalPts);
	MaxMask.SetNumZeroed(TotalPts);

	for (const FLandmarkPlacement& Lm : Landmarks)
	{
		if (!Lm.LoadedMesh || !Lm.LocalBounds.IsValid)
		{
			continue;
		}
		const float S = Lm.UniformScale * 0.01f;
		const float MinLx = Lm.LocalBounds.Min.X * S;
		const float MaxLx = Lm.LocalBounds.Max.X * S;
		const float MinLy = Lm.LocalBounds.Min.Y * S;
		const float MaxLy = Lm.LocalBounds.Max.Y * S;

		const float BaseZM = Lm.ComputedBaseZCm * 0.01f;
		const float RimTargetZM = BaseZM + FMath::Max(Lm.PerimEmbedM, 0.55f);
		const float CoreTargetZM = BaseZM - 2.5f;

		const float YawRad = FMath::DegreesToRadians(Lm.YawDeg);
		const float CosY = FMath::Cos(YawRad);
		const float SinY = FMath::Sin(YawRad);
		const float CxM = Lm.WorldX * 0.01f;
		const float CyM = Lm.WorldY * 0.01f;

		const float MaxRadiusM = FMath::Sqrt(
			FMath::Max(FMath::Abs(MinLx), FMath::Abs(MaxLx)) * FMath::Max(FMath::Abs(MinLx), FMath::Abs(MaxLx)) +
			FMath::Max(FMath::Abs(MinLy), FMath::Abs(MaxLy)) * FMath::Max(FMath::Abs(MinLy), FMath::Abs(MaxLy)))
			+ RimMarginM + ApronBlendM;

		const int32 iMin = FMath::Clamp(FMath::FloorToInt((CxM - MaxRadiusM - WorldMinX * 0.01f) / StepXm), 0, GridNX - 1);
		const int32 iMax = FMath::Clamp(FMath::CeilToInt ((CxM + MaxRadiusM - WorldMinX * 0.01f) / StepXm), 0, GridNX - 1);
		const int32 jMin = FMath::Clamp(FMath::FloorToInt((CyM - MaxRadiusM - WorldMinY * 0.01f) / StepYm), 0, GridNY - 1);
		const int32 jMax = FMath::Clamp(FMath::CeilToInt ((CyM + MaxRadiusM - WorldMinY * 0.01f) / StepYm), 0, GridNY - 1);

		for (int32 j = jMin; j <= jMax; ++j)
		{
			const float Ym = WorldMinY * 0.01f + j * StepYm;
			const float dy = Ym - CyM;
			for (int32 i = iMin; i <= iMax; ++i)
			{
				const float Xm = WorldMinX * 0.01f + i * StepXm;
				const float dx = Xm - CxM;

				const float lx =  dx * CosY + dy * SinY;
				const float ly = -dx * SinY + dy * CosY;

				const float ox = FMath::Max(MinLx - lx, FMath::Max(0.f, lx - MaxLx));
				const float oy = FMath::Max(MinLy - ly, FMath::Max(0.f, ly - MaxLy));
				const float DistOut = FMath::Sqrt(ox * ox + oy * oy);

				if (DistOut >= RimMarginM + ApronBlendM)
				{
					continue;
				}

				const int32 Idx = j * GridNX + i;
				if (DistOut == 0.f)
				{
					const float DistIn = FMath::Min(FMath::Min(lx - MinLx, MaxLx - lx), FMath::Min(ly - MinLy, MaxLy - ly));
					const float CoreAlpha = SmoothStep(4.0f, 12.0f, DistIn);
					const float TargetH = FMath::Lerp(RimTargetZM, CoreTargetZM, CoreAlpha);
					SumW[Idx] += 100.f;
					SumWH[Idx] += 100.f * TargetH;
					MaxMask[Idx] = 1.f;
				}
				else if (DistOut <= RimMarginM)
				{
					SumW[Idx] += 100.f;
					SumWH[Idx] += 100.f * RimTargetZM;
					MaxMask[Idx] = 1.f;
				}
				else
				{
					const float Alpha = 1.f - SmoothStep(RimMarginM, RimMarginM + ApronBlendM, DistOut);
					SumW[Idx] += Alpha;
					SumWH[Idx] += Alpha * RimTargetZM;
					MaxMask[Idx] = FMath::Max(MaxMask[Idx], Alpha);
				}
			}
		}
	}

	for (int32 k = 0; k < TotalPts; ++k)
	{
		if (SumW[k] > 1e-5f)
		{
			const float TargetH = SumWH[k] / SumW[k];
			HeightGridM[k] = FMath::Lerp(HeightGridM[k], TargetH, MaxMask[k]);
		}
	}
}

void ASapienBiomeWorld::PlaceBiomeLandmarks(USceneComponent* Root)
{
	for (const FLandmarkPlacement& Lm : Landmarks)
	{
		if (!Lm.LoadedMesh)
		{
			continue;
		}
		UStaticMeshComponent* Comp = CreateDefaultSubobject<UStaticMeshComponent>(Lm.CompName);
		Comp->SetupAttachment(Root);
		Comp->SetStaticMesh(Lm.LoadedMesh);
		Comp->SetRelativeLocation(FVector(Lm.WorldX, Lm.WorldY, Lm.ComputedBaseZCm));
		Comp->SetRelativeRotation(FRotator(0.f, Lm.YawDeg, 0.f));
		Comp->SetRelativeScale3D(FVector(Lm.UniformScale));
		if (TerrainBiomeMaterial)
		{
			const int32 NumMats = Comp->GetNumMaterials();
			for (int32 m = 0; m < NumMats; ++m)
			{
				Comp->SetMaterial(m, TerrainBiomeMaterial);
			}
		}
		Comp->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
		Comp->SetCollisionResponseToAllChannels(ECR_Block);
	}
}

void ASapienBiomeWorld::BuildBiomeDressingAndTraces(USceneComponent* Root)
{
	struct FScatterSpec
	{
		const TCHAR* CompName;
		const TCHAR* MeshPath;
		int32 Count;
		float MinX, MaxX;
		float MinY, MaxY;
		float MinZCm, MaxZCm;
		float MaxSlopeDeg;
		float ScaleMin, ScaleMax;
		float SinkCm;
		bool bAlignNormal;
		bool bNearVolcano;
	};

	static const FScatterSpec Specs[] = {
		// HIGHLAND BIOME ELEMENTS (Poly Haven CC0 Photogrammetry)
		{ TEXT("ISM_TalusBoulder"),   TEXT("/Game/Environment/PropsRealistic/boulder_01/boulder_01_1k/StaticMeshes/boulder_01_1k.boulder_01_1k"),                         85, -57000.f, -18000.f, -18000.f,  18000.f, -500.f, 9000.f, 44.f, 1.10f, 2.35f, 28.f, true,  false },
		{ TEXT("ISM_AlpineConifer"),  TEXT("/Game/Environment/PropsRealistic/GameReady/SM_Realistic_FirTree.SM_Realistic_FirTree"),                                       55, -45000.f, -17000.f, -18000.f,  18000.f,  400.f, 3400.f, 28.f, 0.85f, 1.35f, 22.f, false, false },

		// TEMPERATE BIOME ELEMENTS (Poly Haven CC0 Photogrammetry)
		{ TEXT("ISM_TemperateTree"),  TEXT("/Game/Environment/PropsRealistic/GameReady/SM_Realistic_IslandTree.SM_Realistic_IslandTree"),                                 38, -18500.f,  18500.f, -17500.f,  17500.f,    0.f, 3200.f, 25.f, 1.10f, 1.60f, 20.f, false, false },
		{ TEXT("ISM_FallenLog"),      TEXT("/Game/Environment/PropsRealistic/dead_tree_trunk/dead_tree_trunk_1k/StaticMeshes/dead_tree_trunk_1k.dead_tree_trunk_1k"),     52, -18500.f,  18500.f, -17500.f,  17500.f, -200.f, 3500.f, 24.f, 1.00f, 1.65f, 14.f, true,  false },
		{ TEXT("ISM_FernCluster"),    TEXT("/Game/Environment/PropsRealistic/fern_02/fern_02_1k/StaticMeshes/fern_02_b.fern_02_b"),                                      150, -18500.f,  18500.f, -17500.f,  17500.f, -200.f, 3200.f, 30.f, 1.30f, 2.20f,  6.f, true,  false },
		{ TEXT("ISM_WoodlandShrub"),  TEXT("/Game/Environment/PropsRealistic/shrub_04/shrub_04_1k/StaticMeshes/shrub_04_1k.shrub_04_1k"),                                 90, -18500.f,  18500.f, -17500.f,  17500.f, -100.f, 3200.f, 28.f, 2.80f, 4.50f,  8.f, false, false },

		// COASTAL BIOME ELEMENTS (Poly Haven CC0 Photogrammetry)
		{ TEXT("ISM_ShoreRocks"),     TEXT("/Game/Environment/PropsRealistic/coast_rocks_01/coast_rocks_01_1k/StaticMeshes/coast_rocks_01_1k.coast_rocks_01_1k"),         28,  34000.f,  57000.f, -18000.f,  18000.f, -800.f, 3200.f, 40.f, 0.18f, 0.32f, 35.f, true,  false },
		{ TEXT("ISM_CoastalTree"),    TEXT("/Game/Environment/PropsRealistic/GameReady/SM_Realistic_IslandTree.SM_Realistic_IslandTree"),                                 45,  19000.f,  46000.f, -18000.f,  18000.f,  100.f, 2800.f, 26.f, 1.15f, 1.65f, 20.f, false, false },
		{ TEXT("ISM_DesertQuiver"),   TEXT("/Game/Environment/PropsRealistic/quiver_tree_01/quiver_tree_01_1k/StaticMeshes/quiver_tree_01_1k.quiver_tree_01_1k"),         48,  20000.f,  52000.f, -18000.f,   4000.f, -150.f, 2600.f, 30.f, 1.10f, 1.70f, 16.f, false, false },
		{ TEXT("ISM_Driftwood"),      TEXT("/Game/Environment/PropsRealistic/dead_tree_trunk/dead_tree_trunk_1k/StaticMeshes/dead_tree_trunk_1k.dead_tree_trunk_1k"),     38,  28000.f,  56000.f, -18000.f,  18000.f, -400.f, 1800.f, 25.f, 0.75f, 1.25f, 12.f, true,  false },

		// PREHISTORIC TRACES (CROSS-BIOME PLEISTOCENE ECOSYSTEM)
		{ TEXT("ISM_MammothRibcage"), TEXT("/Game/Environment/Traces/SM_Trace_MammothRibcage.SM_Trace_MammothRibcage"),                                                   16, -45000.f,  35000.f, -15000.f,  15000.f, -100.f, 3500.f, 22.f, 0.90f, 1.35f, 18.f, true,  false },
		{ TEXT("ISM_FossilSlab"),     TEXT("/Game/Environment/Traces/SM_Trace_FossilSlab.SM_Trace_FossilSlab"),                                                           26, -52000.f,  52000.f, -17000.f,  17000.f, -300.f, 5500.f, 32.f, 0.85f, 1.45f, 18.f, true,  false },
		{ TEXT("ISM_Trackway"),       TEXT("/Game/Environment/Traces/SM_Trace_Trackway.SM_Trace_Trackway"),                                                               30, -35000.f,  42000.f, -14000.f,  14000.f, -100.f, 2800.f, 18.f, 0.95f, 1.30f,  8.f, true,  false },
		{ TEXT("ISM_GroundNest"),     TEXT("/Game/Environment/Traces/SM_Trace_GroundNest.SM_Trace_GroundNest"),                                                           24, -22000.f,  42000.f, -16000.f,  16000.f,    0.f, 2800.f, 20.f, 0.85f, 1.25f, 12.f, true,  false },
	};

	FRandomStream Rng(42026);
	for (const FScatterSpec& Sp : Specs)
	{
		ConstructorHelpers::FObjectFinder<UStaticMesh> MeshFinder(Sp.MeshPath);
		if (!MeshFinder.Succeeded() || !MeshFinder.Object)
		{
			continue;
		}
		UInstancedStaticMeshComponent* ISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(Sp.CompName);
		ISM->SetupAttachment(Root);
		ISM->SetStaticMesh(MeshFinder.Object);
		ISM->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
		ISM->SetCollisionResponseToAllChannels(ECR_Block);

		int32 Placed = 0;
		for (int32 Attempt = 0; Attempt < Sp.Count * 10 && Placed < Sp.Count; ++Attempt)
		{
			const float X = Rng.FRandRange(Sp.MinX, Sp.MaxX);
			const float Y = Rng.FRandRange(Sp.MinY, Sp.MaxY);

			// Keep immediate player spawn (0, 0) clear
			if (FMath::Abs(X) < 750.f && FMath::Abs(Y) < 750.f)
			{
				continue;
			}
			// Volcanic props cluster nearer to HL_Volcano (-48000, +9800)
			if (Sp.bNearVolcano)
			{
				const float DVolc = FVector2D::Distance(FVector2D(X, Y), FVector2D(-48000.f, 9800.f));
				if (DVolc > 22000.f && Rng.FRand() < 0.70f)
				{
					continue;
				}
			}

			const float Z = GetTerrainHeightAt(X, Y);
			if (Z < Sp.MinZCm || Z > Sp.MaxZCm)
			{
				continue;
			}

			// Estimate local surface normal via finite difference
			const float Step = 250.f;
			const float dHx = (GetTerrainHeightAt(X + Step, Y) - GetTerrainHeightAt(X - Step, Y)) / (2.f * Step);
			const float dHy = (GetTerrainHeightAt(X, Y + Step) - GetTerrainHeightAt(X, Y - Step)) / (2.f * Step);
			const FVector SurfN = FVector(-dHx, -dHy, 1.f).GetSafeNormal();
			const float SlopeDeg = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(static_cast<float>(SurfN.Z), -1.f, 1.f)));
			if (SlopeDeg > Sp.MaxSlopeDeg)
			{
				continue;
			}

			const float Yaw = Rng.FRandRange(0.f, 360.f);
			FQuat Rot = FQuat(FVector::UpVector, FMath::DegreesToRadians(Yaw));
			if (Sp.bAlignNormal)
			{
				const FQuat Tilt = FQuat::FindBetweenNormals(FVector::UpVector, SurfN);
				Rot = Tilt * Rot;
			}
			const float S = Rng.FRandRange(Sp.ScaleMin, Sp.ScaleMax);
			const float MeshMinZ = MeshFinder.Object->GetBoundingBox().Min.Z * S;
			ISM->AddInstance(FTransform(Rot, FVector(X, Y, Z - MeshMinZ - Sp.SinkCm), FVector(S)));
			++Placed;
		}
	}

	// Curated showcase prehistoric trace cluster near player spawn (+12m..+24m), aligned to exact surface normal!
	auto AddCurated = [this](const TCHAR* CompName, float X, float Y, float Yaw, float Scale, float Sink)
	{
		if (UInstancedStaticMeshComponent* ISM = Cast<UInstancedStaticMeshComponent>(GetDefaultSubobjectByName(CompName)))
		{
			const float Z = GetTerrainHeightAt(X, Y);
			const float Step = 150.f;
			const float dHx = (GetTerrainHeightAt(X + Step, Y) - GetTerrainHeightAt(X - Step, Y)) / (2.f * Step);
			const float dHy = (GetTerrainHeightAt(X, Y + Step) - GetTerrainHeightAt(X, Y - Step)) / (2.f * Step);
			const FVector SurfN = FVector(-dHx, -dHy, 1.f).GetSafeNormal();
			const FQuat YawQ(FVector::UpVector, FMath::DegreesToRadians(Yaw));
			const FQuat TiltQ = FQuat::FindBetweenNormals(FVector::UpVector, SurfN);
			ISM->AddInstance(FTransform(TiltQ * YawQ, FVector(X, Y, Z - Sink), FVector(Scale)));
		}
	};
	AddCurated(TEXT("ISM_MammothRibcage"), 1650.f, -900.f,  35.f, 1.15f, 22.f);
	AddCurated(TEXT("ISM_Trackway"),       1100.f, -550.f, -20.f, 1.10f, 10.f);
	AddCurated(TEXT("ISM_FossilSlab"),     1950.f, -350.f,  70.f, 1.15f, 20.f);
	AddCurated(TEXT("ISM_GroundNest"),     1250.f,-1250.f,  15.f, 1.05f, 16.f);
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
	}, 0.60f, true, 1.8f);
}

void ASapienBiomeWorld::StartMapAuditSweep()
{
	struct FAuditShot
	{
		const TCHAR* Name;
		FVector CamXYOffset; // X, Y in cm, Z = height above local terrain in cm
		FVector LookAtXY;    // X, Y in cm, Z = height above target terrain in cm
	};

	static const FAuditShot Shots[] = {
		{ TEXT("01_spawn_temperate_low"),     FVector(   0.f,    0.f,  180.f), FVector( -7500.f,  9500.f,  350.f) },
		{ TEXT("02_temperate_forest_base"),   FVector( 3500.f,  7500.f,  200.f), FVector( -1800.f, 11800.f,  200.f) },
		{ TEXT("03_temperate_lakepond_base"), FVector(-6000.f,  8000.f,  220.f), FVector(-12500.f, 13500.f,  150.f) },
		{ TEXT("04_temperate_valleys_base"),  FVector( 1500.f, -3500.f, 1200.f), FVector(-10500.f,-10500.f,  300.f) },
		{ TEXT("05_temperate_waterfall_base"),FVector(-8500.f,  2500.f,  220.f), FVector(-14800.f,  3500.f,  350.f) },
		{ TEXT("06_temperate_river_caves"),   FVector( 4500.f,  4500.f,  250.f), FVector( 11500.f,  8000.f,  200.f) },
		{ TEXT("07_temperate_fertile_base"),  FVector( 2000.f, -6500.f,  220.f), FVector(  9500.f,-11000.f,  150.f) },
		{ TEXT("08_highland_mountains_base"), FVector(-31000.f, -6000.f, 250.f), FVector(-45500.f, -9500.f,  600.f) },
		{ TEXT("09_highland_volcano_base"),   FVector(-36500.f,  6500.f, 250.f), FVector(-48000.f,  9800.f,  600.f) },
		{ TEXT("10_highland_glacier_cliffs"), FVector(-22000.f,  3500.f, 300.f), FVector(-29500.f, 12500.f,  300.f) },
		{ TEXT("11_overview_highland"),       FVector(-22000.f, -1500.f, 9500.f), FVector(-42000.f,    0.f,  500.f) },
		{ TEXT("12_overview_temperate"),      FVector( 16000.f, -16000.f, 9500.f), FVector(-4000.f,  3000.f,  200.f) },
		{ TEXT("13_overview_coastal"),        FVector( 22000.f, -14000.f, 8000.f), FVector( 46000.f,  2000.f,  100.f) },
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
	}, 0.55f, true, 1.5f);
}
