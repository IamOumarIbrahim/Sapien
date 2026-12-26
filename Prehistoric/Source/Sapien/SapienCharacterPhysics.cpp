// Throwing, and taking hold of loose things to push or pull them.
#include "SapienCharacter.h"
#include "Entities/SapienPhysicsProp.h"
#include "Camera/CameraComponent.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "PhysicsEngine/PhysicsHandleComponent.h"

void ASapienCharacter::ThrowPressed()
{
	const int32 Slot = 20 + ActiveHotbarSlot;
	if (bInventoryOpen || !InventoryItems.IsValidIndex(Slot)) return;
	const FString Item = InventoryItems[Slot];
	const bool bStick = Item == TEXT("Stick"), bFlint = Item == TEXT("Flint");
	const bool bSpear = Item.EndsWith(TEXT("Spear"));
	if (bSpear || Item == TEXT("Stone") || Item == TEXT("Throwing Stone"))
	{
		InventoryItems[Slot].Empty();
		Shoot(Item, bSpear ? 2000.f : 2200.f, bSpear ? 65.f : 25.f);
		ConsumeStamina(bSpear ? 15.f : 5.f);
		return;
	}
	if (!bStick && !bFlint) return;
	UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, bStick
		? TEXT("/Game/Environment/PropsRealistic/dry_branches_medium_01/dry_branches_medium_01_1k/StaticMeshes/dry_branches_medium_01_b.dry_branches_medium_01_b")
		: TEXT("/Game/Items/Flint/SM_Item_Flint.SM_Item_Flint"));
	if (!Mesh) return;
	const FVector Dir = FirstPersonCameraComponent->GetForwardVector();
	const FVector From = FirstPersonCameraComponent->GetComponentLocation() + Dir * 70.f;
	const FVector Scale(bStick ? 60.f / Mesh->GetBoundingBox().GetSize().GetMax() : 1.f);
	if (ASapienPhysicsProp* Prop = GetWorld()->SpawnActor<ASapienPhysicsProp>(From, GetControlRotation()))
	{
		Prop->Init(Mesh, Scale, bStick ? 600.f : 2500.f);
		Prop->Launch(Dir * (bStick ? 1300.f : 1800.f) + GetVelocity(), this);
		InventoryItems[Slot].Empty();
		ConsumeStamina(5.f);
		UpdateHeldItem();
	}
}

void ASapienCharacter::GrabPressed()
{
	const FVector Eye = FirstPersonCameraComponent->GetComponentLocation();
	FHitResult Hit;
	FCollisionQueryParams Query;
	Query.AddIgnoredActor(this);
	if (!GetWorld()->SweepSingleByChannel(Hit, Eye, Eye + FirstPersonCameraComponent->GetForwardVector() * 300.f,
		FQuat::Identity, ECC_Visibility, FCollisionShape::MakeSphere(8.f), Query))
	{
		return;
	}
	ASapienPhysicsProp* Prop = Cast<ASapienPhysicsProp>(Hit.GetActor());
	if (!Prop)
	{
		// Scenery logs, stumps and small stones become real bodies the first time they are handled.
		UInstancedStaticMeshComponent* ISM = Cast<UInstancedStaticMeshComponent>(Hit.GetComponent());
		if (!ISM || Hit.Item < 0) return;
		const FString Name = ISM->GetName();
		const bool bWood = Name.StartsWith(TEXT("Log")) || Name.StartsWith(TEXT("Driftwood")) || Name.StartsWith(TEXT("Stump"));
		const bool bStone = Name.StartsWith(TEXT("Talus")) || Name.StartsWith(TEXT("Mossy"));
		FTransform At;
		if ((!bWood && !bStone) || !ISM->GetInstanceTransform(Hit.Item, At, true)) return;
		const FBox Box = ISM->GetStaticMesh()->GetBoundingBox();
		if (bStone && (Box.GetSize() * At.GetScale3D()).GetMax() > 120.f) return; // too big to shift
		Prop = GetWorld()->SpawnActor<ASapienPhysicsProp>(At.TransformPosition(Box.GetCenter()) + FVector(0.f, 0.f, 5.f), At.Rotator());
		if (!Prop) return;
		ISM->RemoveInstance(Hit.Item);
		Prop->Init(ISM->GetStaticMesh(), At.GetScale3D(), bWood ? 600.f : 2500.f);
	}
	GrabDistance = FMath::Clamp(Hit.Distance, 90.f, 300.f);
	Handle->SetLinearStiffness(400.f);
	Handle->SetInterpolationSpeed(8.f);
	Handle->GrabComponentAtLocation(Prop->GetBody(), NAME_None, Hit.ImpactPoint);
}

void ASapienCharacter::GrabReleased()
{
	Handle->ReleaseComponent();
}

void ASapienCharacter::TickGrab()
{
	UPrimitiveComponent* Held = Handle->GetGrabbedComponent();
	if (!Held) return;
	// Muscle has a limit: heavy things drag along the ground instead of lifting.
	const float Strength = FMath::Clamp(60.f / FMath::Max(Held->GetMass(), 1.f), 0.05f, 1.f);
	Handle->SetLinearStiffness(750.f * Strength + 40.f);
	Handle->SetTargetLocation(FirstPersonCameraComponent->GetComponentLocation()
		+ FirstPersonCameraComponent->GetForwardVector() * GrabDistance);
	ConsumeStamina((1.f - Strength) * 6.f * GetWorld()->GetDeltaSeconds());
}
