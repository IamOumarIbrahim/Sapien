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

	FString MeshAssetName;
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
		{ ESapienEntityType::Boar,               TEXT("Boar"),                 true,  120.f, 45.f, PreyColor,       TEXT("Boar_Lower_001_applied_clean_M_Boar_0") },
		{ ESapienEntityType::Owl,                TEXT("Owl"),                  false,   0.f, 30.f, AtmosphereColor, TEXT("") },
		{ ESapienEntityType::Dog,                TEXT("Dog"),                  false,   0.f, 40.f, CompanionColor,  TEXT("") },
		{ ESapienEntityType::Deer,               TEXT("Deer"),                 true,   85.f, 45.f, PreyColor,       TEXT("Deer_M_001_M_Deer_001_0") },
		{ ESapienEntityType::Wolf,               TEXT("Wolf"),                 true,   95.f, 45.f, PredatorColor,   TEXT("Wolf_001_applied_clean_M_Wolf_0") },
		{ ESapienEntityType::Crow,               TEXT("Crow"),                 true,   30.f, 25.f, ScavengerColor,  TEXT("") },
		{ ESapienEntityType::Porcupine,          TEXT("Porcupine"),            true,   50.f, 35.f, PreyColor,       TEXT("") },
		{ ESapienEntityType::Bees,               TEXT("Bees"),                 true,   20.f, 25.f, HazardColor,     TEXT("") },
		{ ESapienEntityType::Viper,              TEXT("Viper"),                true,   50.f, 30.f, HazardColor,     TEXT("/Game/Animals/Raw/Anaconda/source/Anaconda_1_0.Anaconda_1_0") },
		{ ESapienEntityType::Ibex,               TEXT("Ibex"),                 true,   95.f, 45.f, PreyColor,       TEXT("MountainGoat_Antler_applied_clean_M_MountainGoat_0") },
		{ ESapienEntityType::CaveBear,           TEXT("Cave bear"),            true,  260.f, 70.f, PredatorColor,   TEXT("Bear_001_applied_clean_M_Bear_0") },
		{ ESapienEntityType::WoollyMammoth,      TEXT("Woolly mammoth"),       true,  450.f, 95.f, PreyColor,       TEXT("") },
		{ ESapienEntityType::SabertoothCat,      TEXT("Sabertooth cat"),       true,  180.f, 55.f, PredatorColor,   TEXT("") },
		{ ESapienEntityType::Frogs,              TEXT("Frogs"),                false,   0.f, 20.f, AtmosphereColor, TEXT("") },
		{ ESapienEntityType::Hare,               TEXT("Hare"),                 true,   20.f, 25.f, PreyColor,       TEXT("Rabbit_001_applied_clean_M_Rabbit_0") },
		{ ESapienEntityType::Goose,              TEXT("Goose"),                true,   35.f, 30.f, PreyColor,       TEXT("Goose_001_applied_clean_M_Goose_0") },
		{ ESapienEntityType::Catfish,            TEXT("Catfish"),              true,   55.f, 35.f, PreyColor,       TEXT("/Game/Animals/Raw/BullTrout/source/BullTrout.BullTrout") },
		{ ESapienEntityType::Crocodile,          TEXT("Crocodile"),            true,  160.f, 60.f, PredatorColor,   TEXT("American_Alligator_applied_clean_M_American_Alligator_0") },
		{ ESapienEntityType::Turtle,             TEXT("Turtle"),               true,   70.f, 35.f, PreyColor,       TEXT("") },
		{ ESapienEntityType::Rats,               TEXT("Rats"),                 false,   0.f, 20.f, PestColor,       TEXT("") },
		{ ESapienEntityType::FliesAndMaggots,    TEXT("Flies and maggots"),    false,   0.f, 20.f, PestColor,       TEXT("") },
		{ ESapienEntityType::MosquitoesAndTicks, TEXT("Mosquitoes and ticks"), true,   20.f, 20.f, HazardColor,     TEXT("") },
		{ ESapienEntityType::CaveHyena,          TEXT("Cave hyena"),           true,  105.f, 50.f, ScavengerColor,  TEXT("Hyena_001_applied_clean_M_Hyena_0") },
		{ ESapienEntityType::CaveLion,           TEXT("Cave lion"),            true,  195.f, 60.f, PredatorColor,   TEXT("Lioness_001_applied_clean_M_Lioness_0") },
		{ ESapienEntityType::Stingray,           TEXT("Stingray"),             true,   45.f, 35.f, HazardColor,     TEXT("/Game/Animals/Raw/Manta/source/MANTA2.MANTA2") },
		{ ESapienEntityType::BullShark,          TEXT("Bull shark"),           true,  140.f, 55.f, PredatorColor,   TEXT("/Game/Animals/Raw/Megalodon/source/meg_recreateion.meg_recreateion") },
		{ ESapienEntityType::Crab,               TEXT("Crab"),                 true,   25.f, 25.f, PreyColor,       TEXT("/Game/Animals/Raw/Crab/source/Crab_1_0.Crab_1_0") },
		{ ESapienEntityType::Shellfish,          TEXT("Shellfish"),            true,   25.f, 25.f, PreyColor,       TEXT("") },
	};
	return Defs;
}
