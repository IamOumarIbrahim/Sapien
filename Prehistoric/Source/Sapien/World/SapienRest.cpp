#include "World/SapienRest.h"
#include "World/SapienTerrainGen.h"
#include "Engine/StaticMesh.h"
#include "StaticMeshResources.h"

namespace T = SapienTerrain;

float SapienRest::GroundZ(float X, float Y)
{
	const T::Grid& G = T::Get().Inner;
	const float U = FMath::Clamp((X * 0.01f - T::X0) / T::Step, 0.f, T::NX - 1.001f);
	const float V = FMath::Clamp((Y * 0.01f - T::Y0) / T::Step, 0.f, T::NY - 1.001f);
	const int32 I = FMath::FloorToInt(U), J = FMath::FloorToInt(V);
	const float Fx = U - I, Fy = V - J;
	const float H00 = G.At(I, J).H, H10 = G.At(I + 1, J).H, H01 = G.At(I, J + 1).H, H11 = G.At(I + 1, J + 1).H;
	// Same diagonal as AddTerrainSection: corner 00 to corner 11.
	return 100.f * (Fy > Fx ? H00 + (H01 - H00) * Fy + (H11 - H01) * Fx
	                        : H00 + (H10 - H00) * Fx + (H11 - H10) * Fy);
}

const TArray<FVector>& SapienRest::Points(const UStaticMesh* Mesh)
{
	static TMap<FName, TUniquePtr<TArray<FVector>>> Cache;
	const FName Key(*Mesh->GetPathName());
	if (const TUniquePtr<TArray<FVector>>* Found = Cache.Find(Key)) return **Found;
	TArray<FVector>& Out = *Cache.Add(Key, MakeUnique<TArray<FVector>>());
	const FBox Box = Mesh->GetBoundingBox();
	const FStaticMeshRenderData* Data = Mesh->GetRenderData();
	const int32 Num = Data && Data->LODResources.Num() ? Data->LODResources[0].VertexBuffers.PositionVertexBuffer.GetNumVertices() : 0;
	if (Num == 0)
	{
		UE_LOG(LogTemp, Warning, TEXT("Rest: no readable vertices in %s, using its box"), *Mesh->GetName());
		for (int32 i = 0; i < 8; ++i)
		{
			Out.Add(FVector(i & 1 ? Box.Max.X : Box.Min.X, i & 2 ? Box.Max.Y : Box.Min.Y, i & 4 ? Box.Max.Z : Box.Min.Z));
		}
		return Out;
	}
	// Extreme vertices in 64 directions give the hull; the lowest vertex of each
	// cell of an 8 x 8 grid keeps the underside of long or hollow shapes.
	constexpr int32 Dirs = 64, Cells = 8;
	FVector Dir[Dirs], Extreme[Dirs], Low[Cells * Cells];
	float Reach[Dirs];
	for (int32 d = 0; d < Dirs; ++d)
	{
		const float Z = 1.f - 2.f * (d + 0.5f) / Dirs, R = FMath::Sqrt(1.f - Z * Z), A = d * 2.3999632f;
		Dir[d] = FVector(R * FMath::Cos(A), R * FMath::Sin(A), Z);
		Reach[d] = -MAX_flt;
	}
	for (FVector& P : Low) P = FVector(0.f, 0.f, MAX_flt);
	const FVector Size = Box.GetSize().ComponentMax(FVector(1.f));
	for (int32 v = 0; v < Num; ++v)
	{
		const FVector P(Data->LODResources[0].VertexBuffers.PositionVertexBuffer.VertexPosition(v));
		for (int32 d = 0; d < Dirs; ++d)
		{
			// directions are spread over the shape's own proportions
			const float S = Dir[d] | ((P - Box.GetCenter()) / Size);
			if (S > Reach[d]) { Reach[d] = S; Extreme[d] = P; }
		}
		const int32 Cx = FMath::Clamp(int32((P.X - Box.Min.X) / Size.X * Cells), 0, Cells - 1);
		const int32 Cy = FMath::Clamp(int32((P.Y - Box.Min.Y) / Size.Y * Cells), 0, Cells - 1);
		if (P.Z < Low[Cy * Cells + Cx].Z) Low[Cy * Cells + Cx] = P;
	}
	for (const FVector& P : Extreme) Out.AddUnique(P);
	for (const FVector& P : Low)
	{
		if (P.Z < Box.Min.Z + 0.5f * Box.GetSize().Z) Out.AddUnique(P);
	}
	return Out;
}

FTransform SapienRest::Settle(const UStaticMesh* Mesh, const FTransform& Start)
{
	const FBox Box = Mesh->GetBoundingBox();
	const FVector Scale = Start.GetScale3D(), Com = Box.GetCenter();
	const FVector Size = Box.GetSize() * Scale;
	TArray<FVector, TInlineAllocator<128>> Local;
	for (const FVector& P : Points(Mesh)) Local.Add((P - Com) * Scale);

	FVector At = Start.TransformPosition(Com);
	// Round things start to roll on gentle slopes; flat ones hold until friction gives way.
	const bool bRound = Size.GetMin() > 0.6f * Size.GetMax();
	const float MaxSlope = FMath::Tan(FMath::DegreesToRadians(bRound ? 24.f : 35.f));
	auto Gradient = [](const FVector& P)
	{
		constexpr float D = 50.f;
		return FVector2D(GroundZ(P.X + D, P.Y) - GroundZ(P.X - D, P.Y), GroundZ(P.X, P.Y + D) - GroundZ(P.X, P.Y - D)) / (2.f * D);
	};
	for (int32 Step = 0; Step < 400; ++Step)
	{
		const FVector2D G = Gradient(At);
		if (G.Size() <= MaxSlope) break;
		const FVector2D Down = -G.GetSafeNormal() * 25.f;
		At.X += Down.X;
		At.Y += Down.Y;
	}

	// Height of the centre of mass when the shape, turned by Q, is lowered until it first touches.
	auto Rest = [&Local, &At](const FQuat& Q)
	{
		float Z = -MAX_flt;
		for (const FVector& P : Local)
		{
			const FVector R = Q.RotateVector(P);
			Z = FMath::Max(Z, GroundZ(At.X + R.X, At.Y + R.Y) - float(R.Z));
		}
		return Z;
	};
	const FVector2D G = Gradient(At);
	FQuat Rotation = FQuat::FindBetweenNormals(FVector::UpVector, FVector(-G.X, -G.Y, 1.f).GetSafeNormal()) * Start.GetRotation();
	float Height = Rest(Rotation);
	for (const float Degrees : { 12.f, 6.f, 3.f, 1.5f, 0.7f })
	{
		for (int32 Pass = 0; Pass < 8; ++Pass)
		{
			bool bBetter = false;
			for (const FVector& Axis : { FVector::ForwardVector, FVector::RightVector, -FVector::ForwardVector, -FVector::RightVector })
			{
				const FQuat Tried = FQuat(Axis, FMath::DegreesToRadians(Degrees)) * Rotation;
				const float Z = Rest(Tried);
				if (Z < Height - 0.05f)
				{
					Height = Z;
					Rotation = Tried;
					bBetter = true;
					break;
				}
			}
			if (!bBetter) break;
		}
	}
	// a little goes into the soil, so no light shows under the contact
	At.Z = Height - FMath::Clamp(0.06f * Size.GetMin(), 0.3f, 8.f);
	return FTransform(Rotation, At - Rotation.RotateVector(Com * Scale), Scale);
}
