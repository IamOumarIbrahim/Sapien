#pragma once

#include "CoreMinimal.h"

class ASapienBiomeWorld;

/** Dresses the first camp around its fire: shelters, work racks, seats and a defensive fence. */
namespace SapienCamp
{
	constexpr float Radius = 1400.f;
	void Build(UWorld& World, const ASapienBiomeWorld& Terrain, const FVector2D& Fire);
}
