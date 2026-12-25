#include "Entities/SapienEntityActor.h"
#include "World/SapienTerrainGen.h"

namespace
{
	namespace T = SapienTerrain;
	using E = ESapienEntityType;

	enum class EPlace : uint8 { Forest, Meadow, Rocky, Highland, Shore, Lake, River, Sea, SeaShallows, Beach, Desert };

	struct FHerd { E Type; EPlace Place; float MinX, MaxX; int32 Groups, Size; float Spread; };

	// X in metres: highland below -200, temperate between, coast above 200.
	const FHerd Herds[] = {
		// Highland: mountains, cliffs, glacier and volcano slopes
		{ E::Ibex,          EPlace::Rocky,    -560, -230, 3, 5, 9 },
		{ E::Wolf,          EPlace::Highland, -520, -230, 1, 4, 8 },
		{ E::CaveBear,      EPlace::Highland, -480, -240, 2, 1, 1 },
		{ E::SabertoothCat, EPlace::Highland, -450, -240, 1, 2, 7 },
		{ E::Hare,          EPlace::Highland, -450, -220, 3, 2, 6 },
		// Temperate: valleys, forest, fertile land, river, lakes
		{ E::Deer,          EPlace::Meadow,   -180,  190, 4, 5, 10 },
		{ E::Boar,          EPlace::Forest,   -190,  190, 3, 4, 7 },
		{ E::Hare,          EPlace::Meadow,   -180,  190, 6, 2, 6 },
		{ E::Porcupine,     EPlace::Forest,   -180,  180, 3, 1, 1 },
		{ E::Viper,         EPlace::Forest,   -180,  180, 4, 1, 1 },
		{ E::Wolf,          EPlace::Forest,   -190,  -90, 1, 4, 8 },
		{ E::CaveLion,      EPlace::Meadow,     90,  200, 1, 3, 9 },
		{ E::CaveHyena,     EPlace::Meadow,   -190,  -90, 1, 3, 8 },
		{ E::Goose,         EPlace::Lake,     -250,  230, 3, 5, 6 },
		{ E::Catfish,       EPlace::River,    -250,  330, 8, 3, 3 },
		{ E::Crocodile,     EPlace::River,      40,  340, 3, 1, 1 },
		// Coastal: ocean, beach, islands, desert
		{ E::Crab,          EPlace::Beach,     300,  580, 7, 4, 5 },
		{ E::Stingray,      EPlace::SeaShallows, 300, 590, 4, 1, 1 },
		{ E::BullShark,     EPlace::Sea,       400,  590, 2, 1, 1 },
		{ E::Catfish,       EPlace::SeaShallows, 300, 590, 4, 4, 4 },
		{ E::Viper,         EPlace::Desert,    220,  430, 3, 1, 1 },
		{ E::Hare,          EPlace::Desert,    220,  430, 2, 2, 8 },
		// Insects
		{ E::Bees,               EPlace::Meadow, -180, 200, 5, 1, 1 },
		{ E::MosquitoesAndTicks, EPlace::Shore,  -250, 250, 6, 1, 1 },
		{ E::FliesAndMaggots,    EPlace::Beach,   300, 500, 3, 1, 1 },
	};

	const T::Vertex& VertexAt(float Xm, float Ym)
	{
		const int32 I = FMath::Clamp(FMath::RoundToInt((Xm - T::X0) / T::Step), 0, T::NX - 1);
		const int32 J = FMath::Clamp(FMath::RoundToInt((Ym - T::Y0) / T::Step), 0, T::NY - 1);
		return T::Get().Inner.At(I, J);
	}

	float Depth(const T::Vertex& V)
	{
		return V.Water > T::NoWater ? V.Water - V.H : 0.f;
	}

	bool Suits(EPlace Place, float Xm, float Ym)
	{
		const T::Vertex& V = VertexAt(Xm, Ym);
		const float D = Depth(V);
		const float Slope = FMath::RadiansToDegrees(FMath::Atan(FVector2D(
			VertexAt(Xm + 2.f, Ym).H - VertexAt(Xm - 2.f, Ym).H,
			VertexAt(Xm, Ym + 2.f).H - VertexAt(Xm, Ym - 2.f).H).Size() / 4.f));
		auto WaterWithin = [&](float R)
		{
			return Depth(VertexAt(Xm + R, Ym)) > 0.1f || Depth(VertexAt(Xm - R, Ym)) > 0.1f ||
				Depth(VertexAt(Xm, Ym + R)) > 0.1f || Depth(VertexAt(Xm, Ym - R)) > 0.1f;
		};
		const bool bDry = D <= 0.02f && V.Ice < 0.2f;
		switch (Place)
		{
		case EPlace::Forest:      return bDry && Slope < 24.f && V.Forest > 0.55f;
		case EPlace::Meadow:      return bDry && Slope < 18.f && V.Sand < 0.3f && V.Rock < 0.3f && V.Snow < 0.1f && V.Ash < 0.2f && V.Forest < 0.6f;
		case EPlace::Rocky:       return bDry && Slope > 10.f && Slope < 32.f && V.Rock > 0.3f && V.Ash < 0.3f;
		case EPlace::Highland:    return bDry && Slope < 24.f && V.Ash < 0.2f && V.Snow < 0.8f;
		case EPlace::Shore:       return bDry && Slope < 20.f && V.Sand < 0.6f && WaterWithin(6.f);
		case EPlace::Lake:        return D > 0.3f && V.Forest < 0.9f && V.Sand < 0.6f;
		case EPlace::River:       return D > 0.7f && V.Sand < 0.6f;
		case EPlace::Sea:         return D > 2.0f;
		case EPlace::SeaShallows: return D > 0.5f && D < 3.f && V.Sand > 0.2f;
		case EPlace::Beach:       return bDry && Slope < 15.f && V.Sand > 0.5f && V.H < 2.5f && WaterWithin(10.f);
		case EPlace::Desert:      return bDry && Slope < 18.f && V.Sand > 0.7f && V.H > 3.f;
		}
		return false;
	}

	ASapienEntityActor* Spawn(UWorld& World, const FSapienEntityDef& Def, const FVector& At)
	{
		ASapienEntityActor* Actor = World.SpawnActor<ASapienEntityActor>(At, FRotator::ZeroRotator);
		return Actor && Actor->InitFromDef(Def) ? Actor : nullptr;
	}

	const FSapienEntityDef* DefOf(E Type)
	{
		return GetSapienEntityDefs().FindByPredicate([Type](const FSapienEntityDef& D) { return D.Type == Type; });
	}
}

void SpawnSapienWildlife(UWorld& World)
{
	FRandomStream Rng(70707);
	int32 Count = 0;
	for (const FHerd& Herd : Herds)
	{
		const FSapienEntityDef* Def = DefOf(Herd.Type);
		if (!Def)
		{
			continue;
		}
		// Group counts are per 400 m strip of the old map; the square world is three strips deep.
		for (int32 Group = 0; Group < FMath::RoundToInt(Herd.Groups * 3.6f); ++Group)
		{
			for (int32 Attempt = 0; Attempt < 4000; ++Attempt)
			{
				// Each herd also roams the matching band of the new quarters west and north of the first one.
				const float West = Rng.FRand() < 0.5f ? -1200.f : 0.f;
				const float X = Rng.FRandRange(Herd.MinX, Herd.MaxX) + West, Y = Rng.FRandRange(-580.f, 1700.f);
				const bool bDangerous = Herd.Type == E::Wolf || Herd.Type == E::CaveBear || Herd.Type == E::CaveLion ||
					Herd.Type == E::CaveHyena || Herd.Type == E::SabertoothCat || Herd.Type == E::Crocodile || Herd.Type == E::Viper;
				if (FVector2D(X, Y).Size() < (bDangerous ? 110.f : 25.f) || !Suits(Herd.Place, X, Y))
				{
					continue;
				}
				int32 Placed = 0;
				for (int32 Member = 0; Member < Herd.Size * 30 && Placed < Herd.Size; ++Member)
				{
					const float Mx = X + Rng.FRandRange(-Herd.Spread, Herd.Spread), My = Y + Rng.FRandRange(-Herd.Spread, Herd.Spread);
					if (Suits(Herd.Place, Mx, My) || Member == 0)
					{
						const float Px = Member ? Mx : X, Py = Member ? My : Y;
						const FVector At(Px * 100.f, Py * 100.f, VertexAt(Px, Py).H * 100.f);
						if (ASapienEntityActor* Actor = Spawn(World, *Def, At))
						{
							Actor->Home = FVector(X * 100.f, Y * 100.f, At.Z);
							++Placed;
							++Count;
						}
					}
				}
				break;
			}
		}
	}

	// Life right around the camp: a grazing herd, hares, a dog, and flies on the old carcass.
	auto Near = [&](E Type, float Xm, float Ym, int32 Size, float Spread)
	{
		const FSapienEntityDef* Def = DefOf(Type);
		for (int32 i = 0; Def && i < Size; ++i)
		{
			const float X = Xm + Rng.FRandRange(-Spread, Spread), Y = Ym + Rng.FRandRange(-Spread, Spread);
			if (ASapienEntityActor* Actor = Spawn(World, *Def, FVector(X * 100.f, Y * 100.f, VertexAt(X, Y).H * 100.f)))
			{
				Actor->Home = FVector(Xm * 100.f, Ym * 100.f, 0.f);
				++Count;
			}
		}
	};
	Near(E::Deer, 45.f, 18.f, 6, 8.f);
	Near(E::Deer, -18.f, 36.f, 4, 8.f);
	Near(E::Hare, 16.f, 14.f, 3, 5.f);
	Near(E::Goose, 56.f, 314.f, 5, 9.f);
	Near(E::Dog, -5.f, 3.f, 1, 0.5f);
	Near(E::FliesAndMaggots, 16.5f, -9.f, 1, 0.f);
	UE_LOG(LogTemp, Display, TEXT("Wildlife: %d creatures spawned"), Count);
}
