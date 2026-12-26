// Picking up, equipping and using items: chopping, butchering, shooting, eating and crafting.
#include "SapienCharacter.h"
#include "SapienConsumeComponent.h"
#include "SapienFirstPersonRigComponent.h"
#include "Audio/SapienAudioSubsystem.h"
#include "Camera/CameraComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "EngineUtils.h"
#include "Entities/SapienArrowActor.h"
#include "Entities/SapienCampfireActor.h"
#include "Entities/SapienEntityActor.h"
#include "Entities/SapienItems.h"
#include "Entities/SapienPhysicsProp.h"
#include "Entities/SapienPickupActor.h"

namespace
{
	/** The best actor in reach: what the player looks at, else what is nearest. */
	template <typename T>
	T* Focus(const ASapienCharacter& Me, float Reach, float MinDot, TFunctionRef<bool(const T&)> Accept)
	{
		const FVector Eye = Me.GetFirstPersonCameraComponent()->GetComponentLocation();
		const FVector Look = Me.GetControlRotation().Vector();
		T* Best = nullptr;
		float BestScore = -BIG_NUMBER;
		for (TActorIterator<T> It(Me.GetWorld()); It; ++It)
		{
			if (!Accept(**It)) continue;
			FVector Centre, Extent;
			It->GetActorBounds(true, Centre, Extent);
			if (Centre.IsNearlyZero()) Centre = It->GetActorLocation();
			const float Dist = FVector::Dist2D(Me.GetActorLocation(), It->GetActorLocation());
			if (Dist > Reach) continue;
			const float Dot = FVector::DotProduct(Look, (Centre - Eye).GetSafeNormal());
			if (Dot < MinDot) continue;
			const float Score = Dot * 3.f - Dist / Reach;
			if (Score > BestScore) { BestScore = Score; Best = *It; }
		}
		return Best;
	}
}

ASapienPickupActor* ASapienCharacter::FocusedPickup() const
{
	return Focus<ASapienPickupActor>(*this, 260.f, -1.f, [](const ASapienPickupActor& P) { return P.ItemName != TEXT("Fresh Water"); });
}

ASapienCampfireActor* ASapienCharacter::FocusedFire() const
{
	return Focus<ASapienCampfireActor>(*this, 300.f, 0.7f, [](const ASapienCampfireActor&) { return true; });
}

ASapienEntityActor* ASapienCharacter::FocusedCarcass() const
{
	return Focus<ASapienEntityActor>(*this, 300.f, 0.4f, [](const ASapienEntityActor& A) { return !A.IsAlive() && A.bHasHealth && A.Meat > 0; });
}

FString ASapienCharacter::HeldItemName() const
{
	const int32 Slot = 20 + ActiveHotbarSlot;
	return InventoryItems.IsValidIndex(Slot) ? InventoryItems[Slot] : FString();
}

int32 ASapienCharacter::CountItem(const FString& Item) const
{
	int32 N = 0;
	for (const FString& Held : InventoryItems) N += Held == Item;
	return N;
}

bool ASapienCharacter::AddItem(const FString& Item)
{
	for (int32 i = 0; i < 25 && i < InventoryItems.Num(); ++i)
	{
		const int32 Slot = (i + 20) % 25;   // hotbar first
		if (InventoryItems[Slot].IsEmpty())
		{
			InventoryItems[Slot] = Item;
			InventorySlotsUsed = InventoryItems.Num() - CountItem(FString());
			return true;
		}
	}
	return false;
}

bool ASapienCharacter::RemoveItem(const FString& Item)
{
	// The held one first, so what is in the hand is what gets used.
	int32 Slot = HeldItemName() == Item ? 20 + ActiveHotbarSlot : InventoryItems.IndexOfByKey(Item);
	if (Slot == INDEX_NONE) return false;
	InventoryItems[Slot].Empty();
	InventorySlotsUsed = InventoryItems.Num() - CountItem(FString());
	return true;
}

void ASapienCharacter::GiveItem(const FString& Item)
{
	if (AddItem(Item)) return;
	if (ASapienPickupActor* Drop = GetWorld()->SpawnActor<ASapienPickupActor>(GetActorLocation() + GetActorForwardVector() * 100.f, FRotator::ZeroRotator))
	{
		Drop->SetItem(Item);
	}
}

void ASapienCharacter::EquipSlot(int32 Slot)
{
	const int32 Hand = 20 + ActiveHotbarSlot;
	if (!InventoryItems.IsValidIndex(Slot) || InventoryItems[Slot].IsEmpty()) return;
	if (Slot >= 20) ActiveHotbarSlot = Slot - 20;
	else Swap(InventoryItems[Slot], InventoryItems[Hand]);
}

void ASapienCharacter::UseSlot(int32 Slot)
{
	if (!InventoryItems.IsValidIndex(Slot) || InventoryItems[Slot].IsEmpty()) return;
	const FString Item = InventoryItems[Slot];
	const FSapienItemInfo Info = SapienItems::Info(Item);
	if (Info.Kind != ESapienItemKind::Food) { EquipSlot(Slot); return; }
	if (FoodBar > MaxFoodBar - 1.f) { Notify(TEXT("You are not hungry")); return; }
	if (bInventoryOpen) ToggleInventory();
	InventoryItems[Slot].Empty();
	InventorySlotsUsed = InventoryItems.Num() - CountItem(FString());
	HealthBar = FMath::Min(MaxHealthBar, HealthBar + Info.Health);
	// Food arrives with each bite; without the arm assets it is granted at once.
	if (!Consume->BeginEat(Info.Food, Info.Gut))
	{
		FoodBar = FMath::Min(MaxFoodBar, FoodBar + Info.Food);
		GutHealthBar = FMath::Clamp(GutHealthBar + Info.Gut, 0.f, 100.f);
	}
	Notify(FString::Printf(TEXT("Eating %s (+%.0f food)"), *Item, Info.Food));
}

bool ASapienCharacter::Butcher(ASapienEntityActor& Carcass)
{
	if (Carcass.Meat <= 0) return false;
	const FString Cut = SapienItems::MeatName(ESapienDoneness::Raw, Carcass.EntityName);
	const int32 Count = Carcass.Meat;
	Carcass.Meat = 0;
	for (int32 i = 0; i < Count; ++i) GiveItem(Cut);
	if (FPRig) FPRig->Attack(false);
	USapienAudioSubsystem::Cue(this, TEXT("eat_tear"), 0.9f);
	Notify(FString::Printf(TEXT("Butchered: %d x %s"), Count, *Cut));
	return true;
}

void ASapienCharacter::Shoot(const FString& Ammo, float Speed, float Damage)
{
	const FVector Dir = GetControlRotation().Vector();
	const FVector From = FirstPersonCameraComponent->GetComponentLocation() + Dir * 60.f;
	if (ASapienArrowActor* Shot = GetWorld()->SpawnActor<ASapienArrowActor>(From, Dir.Rotation()))
	{
		Shot->Launch(Ammo, Dir * Speed + GetVelocity(), Damage, this);
		USapienAudioSubsystem::Cue(this, TEXT("swing"), 0.8f);
	}
}

bool ASapienCharacter::UseHeldItem()
{
	const FString Item = HeldItemName();
	if (Item.IsEmpty()) return false;
	const double Now = GetWorld()->GetTimeSeconds();
	const FSapienItemInfo Info = SapienItems::Info(Item);
	if (Info.Kind == ESapienItemKind::Food)
	{
		UseSlot(20 + ActiveHotbarSlot);
		return true;
	}
	if (Item == TEXT("Self Bow") || Item == TEXT("Sling"))
	{
		if (Now < NextUse || StaminaBar < 5.f) return true;
		FString Ammo;
		if (Item == TEXT("Sling")) Ammo = CountItem(TEXT("Stone")) ? TEXT("Stone") : TEXT("");
		else for (const TCHAR* A : { TEXT("Flint Arrow"), TEXT("Poison Arrow"), TEXT("Fire Arrow") }) if (CountItem(A)) { Ammo = A; break; }
		if (Ammo.IsEmpty()) { Notify(Item == TEXT("Sling") ? TEXT("No stones for the sling") : TEXT("No arrows")); return true; }
		RemoveItem(Ammo);
		const float Damage = Item == TEXT("Sling") ? 30.f : Ammo == TEXT("Flint Arrow") ? 45.f : 60.f;
		Shoot(Ammo, Item == TEXT("Sling") ? 3200.f : 4500.f, Damage);
		ConsumeStamina(8.f);
		NextUse = Now + 0.9;
		return true;
	}
	if (Item == TEXT("Throwing Stone"))
	{
		RemoveItem(Item);
		Shoot(Item, 2400.f, 25.f);
		ConsumeStamina(5.f);
		return true;
	}
	if (Item != TEXT("Stone Axe")) return false;
	if (Now < NextUse || StaminaBar < 6.f) return true;
	NextUse = Now + 0.8;
	if (FPRig) FPRig->Attack(false);
	ConsumeStamina(6.f);
	USapienAudioSubsystem::Cue(this, TEXT("swing"), 0.7f);
	if (ASapienEntityActor* Carcass = FocusedCarcass())
	{
		Butcher(*Carcass);
		return true;
	}
	const FVector Eye = FirstPersonCameraComponent->GetComponentLocation();
	FHitResult Hit;
	FCollisionQueryParams Query;
	Query.AddIgnoredActor(this);
	if (!GetWorld()->SweepSingleByChannel(Hit, Eye, Eye + GetControlRotation().Vector() * 260.f, FQuat::Identity, ECC_Visibility, FCollisionShape::MakeSphere(12.f), Query))
	{
		return true;
	}
	if (ASapienEntityActor* Animal = Cast<ASapienEntityActor>(Hit.GetActor()))
	{
		Animal->ApplyHit(40.f, this);
		return true;
	}
	bool bWood = Cast<ASapienPhysicsProp>(Hit.GetActor()) != nullptr;
	if (const UInstancedStaticMeshComponent* Scenery = Cast<UInstancedStaticMeshComponent>(Hit.GetComponent()))
	{
		const FString Name = Scenery->GetName();
		for (const TCHAR* Group : { TEXT("Fir"), TEXT("Cedar"), TEXT("Spruce"), TEXT("Pine"), TEXT("Snag"), TEXT("Alder"), TEXT("Maple"), TEXT("Lone"),
			TEXT("Coastal"), TEXT("Quiver"), TEXT("Log"), TEXT("Stump"), TEXT("Driftwood"), TEXT("Branch") })
		{
			bWood |= Name.StartsWith(Group);
		}
	}
	if (bWood)
	{
		GiveItem(TEXT("Stick"));
		USapienAudioSubsystem::Cue(this, TEXT("craft"), 0.6f);
		Notify(TEXT("Chopped off a stick"));
	}
	return true;
}

TArray<TPair<FString, int32>> ASapienCharacter::Recipe(const FString& Result)
{
	if (Result == TEXT("Stone Axe")) return { { TEXT("Stone"), 1 }, { TEXT("Stick"), 1 } };
	if (Result == TEXT("Flint Spear")) return { { TEXT("Flint"), 1 }, { TEXT("Stick"), 1 } };
	if (Result == TEXT("Wooden Spear")) return { { TEXT("Stick"), 1 } };
	if (Result == TEXT("Flint Arrow")) return { { TEXT("Flint"), 1 }, { TEXT("Stick"), 1 }, { TEXT("Plant Fibre"), 1 } };
	if (Result == TEXT("Self Bow")) return { { TEXT("Stick"), 2 }, { TEXT("Cord"), 1 } };
	if (Result == TEXT("Campfire")) return { { TEXT("Stick"), 2 } };
	return {};
}

bool ASapienCharacter::Craft(const FString& Result)
{
	const TArray<TPair<FString, int32>> Needs = Recipe(Result);
	if (Needs.IsEmpty()) return false;
	for (const TPair<FString, int32>& N : Needs) if (CountItem(N.Key) < N.Value) return false;
	for (const TPair<FString, int32>& N : Needs) for (int32 i = 0; i < N.Value; ++i) RemoveItem(N.Key);
	if (Result == TEXT("Campfire"))
	{
		const FVector At = GetActorLocation() + GetActorForwardVector() * 180.f;
		GetWorld()->SpawnActor<ASapienCampfireActor>(At, FRotator(0.f, GetActorRotation().Yaw, 0.f));
		USapienAudioSubsystem::Cue(this, TEXT("fire_start"), 0.9f);
	}
	else
	{
		GiveItem(Result);
		USapienAudioSubsystem::Cue(this, TEXT("craft"), 0.8f);
	}
	Notify(FString::Printf(TEXT("Crafted %s"), *Result));
	return true;
}

void ASapienCharacter::Notify(const FString& Text)
{
	Notice = Text;
	NoticeUntil = GetWorld()->GetTimeSeconds() + 3.0;
}

FString ASapienCharacter::FocusPrompt() const
{
	if (bInventoryOpen || Consume->IsBusy()) return FString();
	const FString Held = HeldItemName();
	if (ASapienCampfireActor* Fire = FocusedFire())
	{
		ESapienDoneness Done;
		FString Species;
		const bool bRaw = InventoryItems.ContainsByPredicate([&](const FString& N) { return SapienItems::ParseMeat(N, Done, Species) && Done <= ESapienDoneness::Seared; });
		const FString Action = bRaw && Fire->Roasts.Num() < ASapienCampfireActor::SpitPlaces ? TEXT("E  Put meat on the spit")
			: Fire->Roasts.Num() ? TEXT("E  Take meat off the spit") : TEXT("Roasting spit: bring raw meat");
		const FString State = Fire->Describe();
		return State.IsEmpty() ? Action : State + TEXT("\n") + Action;
	}
	if (ASapienEntityActor* Carcass = FocusedCarcass())
	{
		return Held == TEXT("Stone Axe") ? FString::Printf(TEXT("E  Butcher %s"), *Carcass->EntityName)
			: FString::Printf(TEXT("E  Eat raw %s\nHold a stone axe to butcher it"), *Carcass->EntityName);
	}
	if (const ASapienPickupActor* Pickup = FocusedPickup())
	{
		return FString::Printf(TEXT("E  Pick up %s"), *Pickup->ItemName);
	}
	return FString();
}
