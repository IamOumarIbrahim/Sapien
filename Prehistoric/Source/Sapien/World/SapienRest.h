#pragma once

#include "CoreMinimal.h"

class UStaticMesh;

/** Resting loose things on the ground by their real shape. */
namespace SapienRest
{
	/** Height in cm of the drawn terrain triangle under a point. */
	float GroundZ(float X, float Y);

	/** Outer and underside vertices of a mesh, in mesh space. Cached per mesh. */
	const TArray<FVector>& Points(const UStaticMesh* Mesh);

	/**
	 * Returns the pose in which the mesh lies still: it slides or rolls off ground that is too steep
	 * for its shape, then tips until its centre of mass is as low as the surface allows.
	 */
	FTransform Settle(const UStaticMesh* Mesh, const FTransform& Start);
}
