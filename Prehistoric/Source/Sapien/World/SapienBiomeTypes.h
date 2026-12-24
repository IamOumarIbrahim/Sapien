#pragma once
#include "CoreMinimal.h"

// Forward declarations. The tag structs are only used as template parameters
// for the stable id type, so a declaration is enough; they are never defined
// here. New biomes/creatures never need a code change because we key by FName.
struct FSapienBiomeTag;
struct FSapienEntityTag;

// A stable, copyable handle into the loaded data. The real value is the Index;
// the Tag is a named type so the intent is obvious. Save games and network
// messages should store the FName, not the index (the index is only stable for
// one loaded file).
template <typename TTag>
struct TSapienId
{
	int32 Index = INDEX_NONE;
	bool IsValid() const { return Index != INDEX_NONE; }
	bool operator==(const TSapienId& O) const { return Index == O.Index; }
	friend uint32 GetTypeHash(const TSapienId& Id) { return ::GetTypeHash(Id.Index); }
};
using FSapienBiomeId = TSapienId<struct FSapienBiomeTag>;
using FSapienEntityId = TSapienId<struct FSapienEntityTag>;

// Roles are a fixed small set, so an enum class is the right call here (adding a
// new role is a code change, which is expected). The same values were the "role"
// field in the original data.
enum class ESapienRole : uint8
{
	Unknown,
	Prey,
	Predator,
	Companion,
	Scavenger,
	Atmosphere,
	Hazard,
	Pest
};

// One creature across every biome it appears in. Role and Health live once here
// (they match across biomes). Biomes is a pointer into SapienData::Biomes, one
// entry per biome the creature spawns in.
struct FSapienEntity
{
	const TCHAR* Name;
	ESapienRole Role = ESapienRole::Unknown;
	int32 Health = 0; // 0 means "no health value" (atmosphere/pest/companion)
	const FSapienBiome* Biomes = nullptr;
	int32 BiomeCount = 0;
};

// One biome: its name plus the creatures that spawn in it. Entities is a
// pointer into SapienData::Entities.
struct FSapienBiome
{
	const TCHAR* Name;
	const FSapienEntity* Entities = nullptr;
	int32 EntityCount = 0;
};
