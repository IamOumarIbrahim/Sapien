#pragma once

#include "CoreMinimal.h"
#include "Components/PrimitiveComponent.h"
#include "GameFramework/Actor.h"

/** Object path of a scanned Poly Haven mesh: asset folder plus mesh name. */
inline FString SapienScan(const TCHAR* Asset, const TCHAR* Mesh)
{
	return FString::Printf(TEXT("/Game/Environment/PropsRealistic/%s/%s_1k/StaticMeshes/%s.%s"), Asset, Asset, Mesh, Mesh);
}

/**
 * Height of the ground that is actually drawn, found on the terrain's mesh chunks.
 * The height function is bilinear over 2 m cells and can sit centimetres above the triangles.
 */
inline bool SapienDrawnGround(const AActor& Terrain, float X, float Y, float NearZ, FHitResult& Out)
{
	TInlineComponentArray<UPrimitiveComponent*> Parts(&Terrain);
	const FVector From(X, Y, NearZ + 300.f), To(X, Y, NearZ - 300.f);
	for (UPrimitiveComponent* Part : Parts)
	{
		if (Part->GetName().StartsWith(TEXT("TerrainChunk_")) && Part->LineTraceComponent(Out, From, To, FCollisionQueryParams()))
		{
			return true;
		}
	}
	return false;
}
