#include "Entities/SapienPickupActor.h"
#include "Components/StaticMeshComponent.h"
#include "World/SapienBiomeWorld.h"
#include "World/SapienProps.h"
#include "World/SapienRest.h"
#include "EngineUtils.h"
#include "Components/TextRenderComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "UObject/ConstructorHelpers.h"

ASapienPickupActor::ASapienPickupActor()
{
	PrimaryActorTick.bCanEverTick = false;

	SphereMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("SphereMesh"));
	RootComponent = SphereMesh;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> Stick(TEXT("/Game/Environment/PropsRealistic/dry_branches_medium_01/dry_branches_medium_01_1k/StaticMeshes/dry_branches_medium_01_b.dry_branches_medium_01_b"));
	SphereMesh->SetStaticMesh(Stick.Object);
	SphereMesh->SetWorldScale3D(FVector(0.7f));
	SphereMesh->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	SphereMesh->SetCollisionResponseToAllChannels(ECR_Overlap);
	// The line-of-sight interaction trace must still hit a thin stick.
	SphereMesh->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);

	LabelText = CreateDefaultSubobject<UTextRenderComponent>(TEXT("LabelText"));
	LabelText->SetupAttachment(RootComponent);
	LabelText->SetRelativeLocation(FVector(0.f, 0.f, 42.f));
	LabelText->SetHorizontalAlignment(EHTA_Center);
	LabelText->SetWorldSize(9.f);
	LabelText->SetTextRenderColor(FColor(225, 218, 200));
	LabelText->SetText(FText::FromString(TEXT("Stick [E]")));
	LabelText->LDMaxDrawDistance = 360.f;
}

void ASapienPickupActor::BeginPlay()
{
	Super::BeginPlay();
	Settle();
}

void ASapienPickupActor::Settle()
{
	const UStaticMesh* Mesh = SphereMesh->GetStaticMesh();
	TActorIterator<ASapienBiomeWorld> Terrain{ GetWorld() };
	if (!Mesh || !Terrain) return;
	const FBox Box = Mesh->GetBoundingBox();
	const FRotator Yaw(0.f, GetActorRotation().Yaw, 0.f);
	// Scanned meshes can sit away from their pivot: sample under the middle of the mesh.
	const FVector Middle = GetActorLocation() + Yaw.RotateVector(Box.GetCenter() * GetActorScale3D() * FVector(1.f, 1.f, 0.f));
	const float Height = Terrain->GetTerrainHeightAt(Middle.X, Middle.Y);
	FVector Ground(Middle.X, Middle.Y, Height), Up = FVector::UpVector;
	FHitResult Hit;
	if (SapienDrawnGround(**Terrain, Middle.X, Middle.Y, Height, Hit))
	{
		Ground = Hit.ImpactPoint;
		Up = Hit.ImpactNormal;
		UE_LOG(LogTemp, Display, TEXT("Pickup %s: drawn ground is %.1f cm from the height function"), *ItemName, Ground.Z - Height);
	}
	// Loose items obey gravity; the bush is rooted and the spring is part of the ground.
	if (ItemName != TEXT("Berries") && ItemName != TEXT("Fresh Water"))
	{
		SetActorTransform(SapienRest::Settle(Mesh, FTransform(Yaw.Quaternion(), GetActorLocation(), GetActorScale3D())));
		return;
	}
	// A bush grows upright whatever the slope, with its stem bases under the soil.
	const bool bPlant = ItemName == TEXT("Berries");
	// A pool stays level too: its rim stones reach below the soil to take up the slope.
	const bool bPool = ItemName == TEXT("Fresh Water");
	if (bPlant || bPool) Up = FVector::UpVector;
	const FQuat Lean = FQuat::FindBetweenNormals(FVector::UpVector, Up);
	const FQuat Rotation = Lean * Yaw.Quaternion();
	if (bPool)
	{
		// Water lies on flat ground: take the nearest spot around here that is level under the whole pool.
		const auto HeightAt = [&](const FVector2D& P)
		{
			const float H = (*Terrain)->GetTerrainHeightAt(P.X, P.Y);
			FHitResult Drawn;
			return SapienDrawnGround(**Terrain, P.X, P.Y, H, Drawn) ? float(Drawn.ImpactPoint.Z) : H;
		};
		const FVector2D Wanted(Middle.X, Middle.Y);
		float BestDrop = TNumericLimits<float>::Max();
		for (int32 Ring = 0; Ring <= 10 && BestDrop > 10.f; ++Ring)
		{
			for (int32 Step = 0; Step < (Ring ? 12 : 1) && BestDrop > 10.f; ++Step)
			{
				const float A = Step * UE_PI / 6.f;
				const FVector2D C = Wanted + FVector2D(FMath::Cos(A), FMath::Sin(A)) * (Ring * 120.f);
				float Low = HeightAt(C), High = Low;
				for (int32 i = 0; i < 8; ++i)
				{
					const float H = HeightAt(C + FVector2D(FMath::Cos(i * UE_PI / 4.f), FMath::Sin(i * UE_PI / 4.f)) * 65.f);
					Low = FMath::Min(Low, H);
					High = FMath::Max(High, H);
				}
				if (High - Low < BestDrop)
				{
					BestDrop = High - Low;
					Ground = FVector(C.X, C.Y, High - 1.f);
				}
			}
		}
		UE_LOG(LogTemp, Display, TEXT("Spring: placed %.0f cm away, ground varies %.1f cm under it"), FVector2D::Distance(Wanted, FVector2D(Ground)), BestDrop);
	}
	// The lowest point of the mesh goes into the soil.
	// The pool is modelled with the ground at its origin, so it must not be lifted onto its lowest stone.
	const FVector Base = bPool ? FVector::ZeroVector : FVector(Box.GetCenter().X, Box.GetCenter().Y, Box.Min.Z) * GetActorScale3D();
	SetActorLocationAndRotation(Ground - Rotation.RotateVector(Base) - Up * (bPool ? 0.f : bPlant ? 3.5f : 0.5f), Rotation);
}

void ASapienPickupActor::SetItem(const FString& Name)
{
	ItemName = Name;
	LabelText->SetText(FText::FromString(Name + TEXT(" [E]")));
	if (Name == TEXT("Stick"))
	{
		return;
	}
	// Modelled items are true scale with their origin on the ground.
	if (Name == TEXT("Flint"))
	{
		SphereMesh->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Items/Flint/SM_Item_Flint.SM_Item_Flint")));
		SphereMesh->SetWorldScale3D(FVector::OneVector);
		LabelText->SetRelativeLocation(FVector(0.f, 0.f, 25.f));
		Settle();
		return;
	}
	if (Name == TEXT("Berries"))
	{
		SphereMesh->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Items/BerryBush/SM_Item_BerryBush.SM_Item_BerryBush")));
		SphereMesh->SetWorldScale3D(FVector::OneVector);
		LabelText->SetRelativeLocation(FVector(0.f, 0.f, 55.f));
		Settle();
		return;
	}
	if (Name == TEXT("Fresh Water"))
	{
		SphereMesh->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Items/Spring/SM_Item_Spring.SM_Item_Spring")));
		SphereMesh->SetWorldScale3D(FVector::OneVector);
		LabelText->SetRelativeLocation(FVector(0.f, 0.f, 70.f));
		Settle();
		return;
	}
	const TCHAR* Model = Name == TEXT("Stone") ? TEXT("Stone") : Name == TEXT("Plant Fibre") ? TEXT("Fibre") : Name == TEXT("Cord") ? TEXT("Cord") : nullptr;
	if (Model)
	{
		SphereMesh->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Items/%s/SM_Item_%s.SM_Item_%s"), Model, Model, Model)));
		SphereMesh->SetWorldScale3D(FVector::OneVector);
		LabelText->SetRelativeLocation(FVector(0.f, 0.f, 25.f));
		Settle();
		return;
	}
	SphereMesh->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere")));
	SphereMesh->SetWorldScale3D(FVector(0.22f));
	Settle();
	if (UMaterialInstanceDynamic* Colour = SphereMesh->CreateDynamicMaterialInstance(0))
	{
		Colour->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.4f, 0.4f, 0.4f));
	}
	// Labels must not be squashed with the mesh.
	LabelText->SetUsingAbsoluteScale(true);
	LabelText->SetRelativeLocation(FVector(0.f, 0.f, 25.f / 0.22f));
}
