// g++ -O2 -std=c++17 -I../../Source/Sapien preview_terrain_v6.cpp ../../Source/Sapien/World/SapienTerrainGen.cpp -o /tmp/terrain_v6
#include "World/SapienTerrainGen.h"
#include <cstdio>
int main(int, char** argv)
{
	const auto& W = SapienTerrain::Get();
	FILE* f = std::fopen(argv[1], "wb");
	std::fwrite(W.Inner.V.data(), sizeof(SapienTerrain::Vertex), W.Inner.V.size(), f);
	std::fclose(f);
}
