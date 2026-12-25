#pragma once

#include "CoreMinimal.h"

/** Object path of a scanned Poly Haven mesh: asset folder plus mesh name. */
inline FString SapienScan(const TCHAR* Asset, const TCHAR* Mesh)
{
	return FString::Printf(TEXT("/Game/Environment/PropsRealistic/%s/%s_1k/StaticMeshes/%s.%s"), Asset, Asset, Mesh, Mesh);
}
