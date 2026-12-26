#include "Entities/SapienItems.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "World/SapienClock.h"
#include "World/SapienProps.h"

namespace
{
	const TCHAR* DoneNames[] = { TEXT("Raw"), TEXT("Seared"), TEXT("Cooked"), TEXT("Charred") };

	FString Item(const TCHAR* Folder, const TCHAR* Name)
	{
		return FString::Printf(TEXT("/Game/Items/%s/SM_Item_%s.SM_Item_%s"), Folder, Name, Name);
	}
	FString Weapon(const TCHAR* Name)
	{
		return FString::Printf(TEXT("/Game/Weapons/SM_Weapon_%s.SM_Weapon_%s"), Name, Name);
	}
}

const TCHAR* SapienItems::KindName(ESapienItemKind Kind)
{
	const TCHAR* Names[] = { TEXT("Material"), TEXT("Tool"), TEXT("Weapon"), TEXT("Ammo"), TEXT("Food") };
	return Names[static_cast<int32>(Kind)];
}

const TCHAR* SapienItems::DonenessName(ESapienDoneness Done) { return DoneNames[static_cast<int32>(Done)]; }

ESapienDoneness SapienItems::DonenessAt(float Progress)
{
	return Progress < 0.5f ? ESapienDoneness::Raw : Progress < 1.f ? ESapienDoneness::Seared
		: Progress < 1.75f ? ESapienDoneness::Cooked : ESapienDoneness::Charred;
}

bool SapienItems::ParseMeat(const FString& Name, ESapienDoneness& Done, FString& Species)
{
	if (!Name.EndsWith(TEXT(" Meat"))) return false;
	for (int32 i = 0; i < UE_ARRAY_COUNT(DoneNames); ++i)
	{
		const FString Prefix = FString(DoneNames[i]) + TEXT(" ");
		if (Name.StartsWith(Prefix))
		{
			Done = static_cast<ESapienDoneness>(i);
			Species = Name.Mid(Prefix.Len(), Name.Len() - Prefix.Len() - 5);
			return true;
		}
	}
	return false;
}

FString SapienItems::MeatName(ESapienDoneness Done, const FString& Species)
{
	return FString::Printf(TEXT("%s %s Meat"), DonenessName(Done), *Species);
}

ESapienCut SapienItems::CutOf(const FString& Species)
{
	for (const TCHAR* S : { TEXT("Viper"), TEXT("Hare"), TEXT("Goose"), TEXT("Crow"), TEXT("Porcupine"), TEXT("Catfish"), TEXT("Crab"), TEXT("Shellfish"), TEXT("Turtle") })
	{
		if (Species == S) return ESapienCut::Small;
	}
	for (const TCHAR* S : { TEXT("Cave bear"), TEXT("Woolly mammoth"), TEXT("Cave lion"), TEXT("Sabertooth cat"), TEXT("Bull shark") })
	{
		if (Species == S) return ESapienCut::Large;
	}
	return ESapienCut::Medium;
}

float SapienItems::CookSeconds(const FString& Species)
{
	// Open-fire roasting times in hours, turned into game time (24 game hours = one day).
	const float Hours[] = { 0.75f, 1.5f, 3.f };
	return Hours[static_cast<int32>(CutOf(Species))] * static_cast<float>(FSapienClock::DaySeconds) / 24.f;
}

FSapienItemInfo SapienItems::Info(const FString& Name)
{
	using K = ESapienItemKind;
	ESapienDoneness Done;
	FString Species;
	if (ParseMeat(Name, Done, Species))
	{
		const int32 Cut = static_cast<int32>(CutOf(Species));
		const float Food[4][3] = { { 10, 15, 22 }, { 18, 27, 40 }, { 30, 45, 65 }, { 8, 12, 18 } };
		const float Gut[] = { -12.f, -5.f, 4.f, -1.f };
		const float Health[] = { 0.f, 0.f, 6.f, 0.f };
		const TCHAR* Sizes[] = { TEXT("Small"), TEXT("Medium"), TEXT("Large") };
		const int32 D = static_cast<int32>(Done);
		const TCHAR* Text[] = { TEXT("Fresh and bloody. Eating it raw upsets the gut."), TEXT("Browned outside, still raw inside."),
			TEXT("Cooked through. Filling and safe."), TEXT("Burnt. Little food is left in it.") };
		return { K::Food, Item(*FString::Printf(TEXT("Meat%s"), Sizes[Cut]), *FString::Printf(TEXT("Meat%s"), Sizes[Cut])),
			Text[D], TEXT("Left click to eat. E at a campfire to roast."), Food[D][Cut], Gut[D], Health[D] };
	}
	if (Name == TEXT("Stick")) return { K::Material, SapienScan(TEXT("dry_branches_medium_01"), TEXT("dry_branches_medium_01_b")), TEXT("A dry branch."), TEXT("Craft with it. Q throws it.") };
	if (Name == TEXT("Flint")) return { K::Material, Item(TEXT("Flint"), TEXT("Flint")), TEXT("Sharp stone that strikes sparks."), TEXT("G with a stick makes a spear. Q throws it.") };
	if (Name == TEXT("Stone")) return { K::Material, Item(TEXT("Stone"), TEXT("Stone")), TEXT("A water-worn cobble."), TEXT("G with a stick makes an axe. Sling ammunition.") };
	if (Name == TEXT("Plant Fibre")) return { K::Material, Item(TEXT("Fibre"), TEXT("Fibre")), TEXT("Tough plant strands."), TEXT("Crafting material.") };
	if (Name == TEXT("Cord")) return { K::Material, Item(TEXT("Cord"), TEXT("Cord")), TEXT("Twisted fibre cord."), TEXT("Crafting material.") };
	if (Name == TEXT("Berries")) return { K::Food, Item(TEXT("BerryBush"), TEXT("BerryBush")), TEXT("Ripe berries."), TEXT("Left click to eat."), 20.f };
	if (Name == TEXT("Stone Axe")) return { K::Tool, Item(TEXT("StoneAxe"), TEXT("StoneAxe")), TEXT("A knapped head lashed to a wooden haft."), TEXT("Left click chops wood and butchers carcasses.") };
	if (Name == TEXT("Self Bow")) return { K::Weapon, Weapon(TEXT("SelfBow")), TEXT("A single-stave bow."), TEXT("Left click shoots an arrow from your pack.") };
	if (Name == TEXT("Sling")) return { K::Weapon, Weapon(TEXT("Sling")), TEXT("A leather sling."), TEXT("Left click hurls a stone from your pack.") };
	if (Name == TEXT("Throwing Stone")) return { K::Weapon, Weapon(TEXT("ThrowingStone")), TEXT("A stone shaped to throw."), TEXT("Left click throws it.") };
	if (Name.EndsWith(TEXT("Arrow")))
	{
		const TCHAR* Model = Name == TEXT("Poison Arrow") ? TEXT("PoisonArrow") : Name == TEXT("Fire Arrow") ? TEXT("FireArrow") : TEXT("FlintArrow");
		return { K::Ammo, Weapon(Model), TEXT("A fletched arrow."), TEXT("Equip a bow to shoot it.") };
	}
	if (Name.EndsWith(TEXT("Spear")))
	{
		const TCHAR* Model = Name == TEXT("Bone Spear") ? TEXT("BoneSpear") : Name == TEXT("Flint Spear") ? TEXT("FlintSpear") : TEXT("FireHardenedSpear");
		return { K::Weapon, Weapon(Model), TEXT("A long hunting spear."), TEXT("Left click thrusts. Q throws.") };
	}
	return { K::Material, TEXT("/Engine/BasicShapes/Sphere.Sphere"), TEXT(""), TEXT("") };
}

const TArray<FString>& SapienItems::All()
{
	static const TArray<FString> Names = [] {
		TArray<FString> Out = { TEXT("Stick"), TEXT("Stone"), TEXT("Flint"), TEXT("Plant Fibre"), TEXT("Cord"), TEXT("Berries"),
			TEXT("Stone Axe"), TEXT("Wooden Spear"), TEXT("Fire-Hardened Spear"), TEXT("Flint Spear"), TEXT("Bone Spear"),
			TEXT("Self Bow"), TEXT("Flint Arrow"), TEXT("Poison Arrow"), TEXT("Fire Arrow"), TEXT("Sling"), TEXT("Throwing Stone") };
		for (const TCHAR* Species : { TEXT("Viper"), TEXT("Deer"), TEXT("Cave bear") })
		{
			for (int32 D = 0; D < 4; ++D) Out.Add(MeatName(static_cast<ESapienDoneness>(D), Species));
		}
		return Out;
	}();
	return Names;
}

UStaticMesh* SapienItems::Mesh(const FString& Name)
{
	return LoadObject<UStaticMesh>(nullptr, *Info(Name).MeshPath);
}

void SapienItems::Dress(UStaticMeshComponent* Component, const FString& Name)
{
	ESapienDoneness Done;
	FString Species;
	if (!Component || !ParseMeat(Name, Done, Species)) return;
	const FLinearColor Tint[] = { { 1.f, 1.f, 1.f }, { 0.75f, 0.55f, 0.4f }, { 0.55f, 0.36f, 0.2f }, { 0.07f, 0.055f, 0.045f } };
	const float Desat[] = { 0.f, 0.45f, 0.6f, 0.85f };
	const float Rough[] = { 0.35f, 0.45f, 0.55f, 0.95f };
	UMaterialInstanceDynamic* M = Cast<UMaterialInstanceDynamic>(Component->GetMaterial(0));
	if (!M) M = Component->CreateDynamicMaterialInstance(0);
	if (!M) return;
	const int32 D = static_cast<int32>(Done);
	M->SetVectorParameterValue(TEXT("Tint"), Tint[D]);
	M->SetScalarParameterValue(TEXT("Desat"), Desat[D]);
	M->SetScalarParameterValue(TEXT("Rough"), Rough[D]);
}
