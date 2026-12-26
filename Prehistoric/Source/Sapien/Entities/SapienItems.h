// Every carried item in one place: what it is, what it looks like, what it does.
#pragma once

#include "CoreMinimal.h"

class UStaticMesh;
class UStaticMeshComponent;

enum class ESapienItemKind : uint8 { Material, Tool, Weapon, Ammo, Food };
enum class ESapienCut : uint8 { Small, Medium, Large };
enum class ESapienDoneness : uint8 { Raw, Seared, Cooked, Charred };

struct FSapienItemInfo
{
	ESapienItemKind Kind = ESapienItemKind::Material;
	FString MeshPath;
	FString Description;
	FString Use;           // what the player can do with it
	float Food = 0.f;      // hunger restored by eating
	float Gut = 0.f;       // gut health change from eating
	float Health = 0.f;
};

namespace SapienItems
{
	FSapienItemInfo Info(const FString& Name);
	const TCHAR* KindName(ESapienItemKind Kind);
	/** Every item the debug spawner offers. */
	const TArray<FString>& All();
	UStaticMesh* Mesh(const FString& Name);
	/** Tints a meat mesh for its doneness. Does nothing for other items. */
	void Dress(UStaticMeshComponent* Component, const FString& Name);

	bool ParseMeat(const FString& Name, ESapienDoneness& Done, FString& Species);
	FString MeatName(ESapienDoneness Done, const FString& Species);
	ESapienCut CutOf(const FString& Species);
	/** Seconds over the fire to be fully cooked, from the length of a game day. */
	float CookSeconds(const FString& Species);
	const TCHAR* DonenessName(ESapienDoneness Done);
	ESapienDoneness DonenessAt(float Progress);
}
