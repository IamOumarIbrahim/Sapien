#pragma once

#include "CoreMinimal.h"

class ASapienBiomeWorld;

/** Inhabited camps, their people, and the landmarks and shore life around them. */
namespace SapienCamp
{
	constexpr float Radius = 1400.f;
	/** Dresses the first camp around its fire: shelters, work racks, seats and a defensive fence. */
	void Build(UWorld& World, const ASapienBiomeWorld& Terrain, const FVector2D& Fire);
	/** Builds the other camps, landmarks and the living shoreline. Adds circles (x, y, radius) to keep free of grass. */
	void Populate(UWorld& World, const ASapienBiomeWorld& Terrain, TArray<FVector>& Bare);
}
