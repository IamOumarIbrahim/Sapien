#pragma once

#include "CoreMinimal.h"
#include "SapienEntityTypes.generated.h"

UENUM()
enum class ESapienEntityType : uint8
{
	Boar,
	Owl,
	Dog,
	Deer,
	Wolf,
	Crow,
	Porcupine,
	Bees,
	Viper,
	Ibex,
	CaveBear,
	WoollyMammoth,
	SabertoothCat,
	Frogs,
	Hare,
	Goose,
	Catfish,
	Crocodile,
	Turtle,
	Rats,
	FliesAndMaggots,
	MosquitoesAndTicks,
	CaveHyena,
	CaveLion,
	Stingray,
	BullShark,
	Crab,
	Shellfish
};

USTRUCT()
struct SAPIEN_API FSapienEntityDef
{
	GENERATED_BODY()

	UPROPERTY()
	ESapienEntityType Type = ESapienEntityType::Boar;

	UPROPERTY()
	FString Name;

	UPROPERTY()
	bool bHasHealth = true;

	UPROPERTY()
	float MaxHealth = 100.f;

	UPROPERTY()
	float SphereRadius = 50.f;

	UPROPERTY()
	FLinearColor Color = FLinearColor::White;
};

inline const TArray<FSapienEntityDef>& GetSapienEntityDefs()
{
	const FLinearColor PreyColor(0.25f, 0.75f, 0.35f);
	const FLinearColor PredatorColor(0.90f, 0.25f, 0.20f);
	const FLinearColor HazardColor(0.95f, 0.60f, 0.15f);
	const FLinearColor ScavengerColor(0.65f, 0.45f, 0.75f);
	const FLinearColor AtmosphereColor(0.45f, 0.75f, 0.90f);
	const FLinearColor CompanionColor(0.20f, 0.65f, 1.00f);
	const FLinearColor PestColor(0.55f, 0.50f, 0.45f);

	static const TArray<FSapienEntityDef> Defs = {
		{ ESapienEntityType::Boar,               TEXT("Boar"),                 true,  120.f, 45.f, PreyColor },
		{ ESapienEntityType::Owl,                TEXT("Owl"),                  false,   0.f, 30.f, AtmosphereColor },
		{ ESapienEntityType::Dog,                TEXT("Dog"),                  false,   0.f, 40.f, CompanionColor },
		{ ESapienEntityType::Deer,               TEXT("Deer"),                 true,   85.f, 45.f, PreyColor },
		{ ESapienEntityType::Wolf,               TEXT("Wolf"),                 true,   95.f, 45.f, PredatorColor },
		{ ESapienEntityType::Crow,               TEXT("Crow"),                 true,   30.f, 25.f, ScavengerColor },
		{ ESapienEntityType::Porcupine,          TEXT("Porcupine"),            true,   50.f, 35.f, PreyColor },
		{ ESapienEntityType::Bees,               TEXT("Bees"),                 true,   20.f, 25.f, HazardColor },
		{ ESapienEntityType::Viper,              TEXT("Viper"),                true,   50.f, 30.f, HazardColor },
		{ ESapienEntityType::Ibex,               TEXT("Ibex"),                 true,   95.f, 45.f, PreyColor },
		{ ESapienEntityType::CaveBear,           TEXT("Cave bear"),            true,  260.f, 70.f, PredatorColor },
		{ ESapienEntityType::WoollyMammoth,      TEXT("Woolly mammoth"),       true,  450.f, 95.f, PreyColor },
		{ ESapienEntityType::SabertoothCat,      TEXT("Sabertooth cat"),       true,  180.f, 55.f, PredatorColor },
		{ ESapienEntityType::Frogs,              TEXT("Frogs"),                false,   0.f, 20.f, AtmosphereColor },
		{ ESapienEntityType::Hare,               TEXT("Hare"),                 true,   20.f, 25.f, PreyColor },
		{ ESapienEntityType::Goose,              TEXT("Goose"),                true,   35.f, 30.f, PreyColor },
		{ ESapienEntityType::Catfish,            TEXT("Catfish"),              true,   55.f, 35.f, PreyColor },
		{ ESapienEntityType::Crocodile,          TEXT("Crocodile"),            true,  160.f, 60.f, PredatorColor },
		{ ESapienEntityType::Turtle,             TEXT("Turtle"),               true,   70.f, 35.f, PreyColor },
		{ ESapienEntityType::Rats,               TEXT("Rats"),                 false,   0.f, 20.f, PestColor },
		{ ESapienEntityType::FliesAndMaggots,    TEXT("Flies and maggots"),    false,   0.f, 20.f, PestColor },
		{ ESapienEntityType::MosquitoesAndTicks, TEXT("Mosquitoes and ticks"), true,   20.f, 20.f, HazardColor },
		{ ESapienEntityType::CaveHyena,          TEXT("Cave hyena"),           true,  105.f, 50.f, ScavengerColor },
		{ ESapienEntityType::CaveLion,           TEXT("Cave lion"),            true,  195.f, 60.f, PredatorColor },
		{ ESapienEntityType::Stingray,           TEXT("Stingray"),             true,   45.f, 35.f, HazardColor },
		{ ESapienEntityType::BullShark,          TEXT("Bull shark"),           true,  140.f, 55.f, PredatorColor },
		{ ESapienEntityType::Crab,               TEXT("Crab"),                 true,   25.f, 25.f, PreyColor },
		{ ESapienEntityType::Shellfish,          TEXT("Shellfish"),            true,   25.f, 25.f, PreyColor },
	};
	return Defs;
}
