#pragma once

// Engine-independent terrain generator (metres). Used by ASapienBiomeWorld and by
// ArtSource/Terrain/preview_terrain_v6.cpp, so it must not include Unreal headers.
#include <vector>

namespace SapienTerrain
{
	constexpr int NX = 961, NY = 961;                 // inner playable grid
	constexpr float X0 = -600.f, Y0 = -600.f, Step = 1.25f;
	constexpr int OX = 281, OY = 281;                 // coarse far-field grid around it
	constexpr float OX0 = -1400.f, OY0 = -1400.f, OStep = 10.f;
	constexpr float NoWater = -1000.f;

	struct Vertex
	{
		float H = 0.f;
		float Water = NoWater; // water surface height, NoWater if dry
		float Rock = 0.f, Snow = 0.f, Ash = 0.f, Wet = 0.f, Sand = 0.f, Forest = 0.f, Ice = 0.f;
	};

	struct Grid
	{
		int W = 0, D = 0;
		float MinX = 0.f, MinY = 0.f, Cell = 1.f;
		std::vector<Vertex> V;
		const Vertex& At(int i, int j) const { return V[j * W + i]; }
		Vertex& At(int i, int j) { return V[j * W + i]; }
	};

	struct World { Grid Inner, Outer; };

	/** Built once and cached. Deterministic. */
	const World& Get();
}
