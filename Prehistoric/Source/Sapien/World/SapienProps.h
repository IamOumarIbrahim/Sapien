#pragma once

#include "CoreMinimal.h"
#include "Components/PrimitiveComponent.h"
#include "GameFramework/Actor.h"
#include "Components/MeshComponent.h"
#include "Materials/MaterialInstanceDynamic.h"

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

/** Swaps a scanned plant's material for one that lets sunlight through the leaves, keeping its own texture. */
inline void SapienFoliage(UMeshComponent& Plant)
{
	UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Environment/Materials/M_Foliage_SSS.M_Foliage_SSS"));
	UMaterialInterface* Own = Plant.GetMaterial(0);
	UTexture* Colour = nullptr;
	if (!Base || !Own || !Own->GetTextureParameterValue(FName(TEXT("BaseColorTexture")), Colour) || !Colour) return;
	UMaterialInstanceDynamic* Lit = UMaterialInstanceDynamic::Create(Base, &Plant);
	Lit->SetTextureParameterValue(TEXT("Diff"), Colour);
	Plant.SetMaterial(0, Lit);
}
