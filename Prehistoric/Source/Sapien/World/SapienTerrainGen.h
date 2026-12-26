#pragma once

// Engine-independent terrain generator (metres). Used by ASapienBiomeWorld and by
// ArtSource/Terrain/preview_terrain_v6.cpp, so it must not include Unreal headers.
#include <vector>

namespace SapienTerrain
{
	// The island spans 2.4 km; the first 1.2 km world is its south-eastern quarter.
	constexpr int NX = 1301, NY = 1301;               // inner playable grid
	constexpr float X0 = -1900.f, Y0 = -700.f, Step = 2.f;
	constexpr int OX = 213, OY = 213;                 // coarse open-sea grid around it
	constexpr float OX0 = -5900.f, OY0 = -4700.f, OStep = 50.f;
	constexpr float NoWater = -1000.f;

	struct Vertex
	{
		float H = 0.f;
		float Water = NoWater; // water surface height, NoWater if dry
		float Rock = 0.f, Snow = 0.f, Ash = 0.f, Wet = 0.f, Sand = 0.f, Forest = 0.f, Ice = 0.f, Desert = 0.f;
		float Trail = 0.f;       // beaten earth of camps and paths
		float Level = NoWater;   // nearby water surface, also just past the wet area (for caustics)
	};

	struct Grid
	{
		int W = 0, D = 0;
		float MinX = 0.f, MinY = 0.f, Cell = 1.f;
		std::vector<Vertex> V;
		const Vertex& At(int i, int j) const { return V[j * W + i]; }
		Vertex& At(int i, int j) { return V[j * W + i]; }
	};

	enum class ECamp { Home, Forest, Cave, Beach, Highland };
	/** An inhabited place: centre in metres, and the yaw in degrees its open side faces. */
	struct Camp { ECamp Kind; float X = 0.f, Y = 0.f, Yaw = 0.f; };

	struct World { Grid Inner, Outer; std::vector<Camp> Camps; };

	/** Regional climate weights in [0, 1] at a point in metres. */
	struct Climate { float Snow = 0.f, Desert = 0.f, Rainforest = 0.f; };
	Climate ClimateAt(float x, float y);
	/** Approximate metres to the sea: positive on the island, negative offshore. */
	float LandDistance(float x, float y);

	/** Built once and cached. Deterministic. */
	const World& Get();
}
