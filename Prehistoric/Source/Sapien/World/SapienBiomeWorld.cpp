#include "World/SapienBiomeWorld.h"
#include "Entities/SapienPickupActor.h"
#include "Entities/SapienCraftingTableActor.h"
#include "Entities/SapienEntityActor.h"
#include "Entities/SapienEntityTypes.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Engine/StaticMeshActor.h"
#include "EngineUtils.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "UObject/ConstructorHelpers.h"

ASapienBiomeWorld::ASapienBiomeWorld()
{
	PrimaryActorTick.bCanEverTick = false;

	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeAsset(TEXT("/Engine/BasicShapes/Cube.Cube"));

	struct FBiomeZone
	{
		const TCHAR* Name;
		float CenterX;
		FLinearColor Color;
	};

	const FBiomeZone Zones[] = {
		{ TEXT("HIGHLAND"), -PortionSize, FLinearColor(0.38f, 0.36f, 0.34f) },
		{ TEXT("INLAND"),    0.f,         FLinearColor(0.22f, 0.52f, 0.22f) },
		{ TEXT("COASTAL"),  +PortionSize, FLinearColor(0.76f, 0.68f, 0.44f) },
	};

	for (int32 i = 0; i < 3; ++i)
	{
		const FBiomeZone& Zone = Zones[i];

		UStaticMeshComponent* Plane = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("BiomeFloor_%d"), i));
		Plane->SetupAttachment(Root);
		if (CubeAsset.Succeeded())
		{
			Plane->SetStaticMesh(CubeAsset.Object);
		}
		// Cube is 100x100x100 cm; scale to PortionSize x PortionSize x 20 cm, top at Z=0
		Plane->SetRelativeLocation(FVector(Zone.CenterX, 0.f, -10.f));
		Plane->SetRelativeScale3D(FVector(PortionSize / 100.f, PortionSize / 100.f, 0.2f));

		if (UMaterialInterface* BaseMat = Plane->GetMaterial(0))
		{
			if (UMaterialInstanceDynamic* DynMat = Plane->CreateAndSetMaterialInstanceDynamicFromMaterial(0, BaseMat))
			{
				DynMat->SetVectorParameterValue(TEXT("Color"), Zone.Color);
				DynMat->SetVectorParameterValue(TEXT("BaseColor"), Zone.Color);
			}
		}

		UTextRenderComponent* Label = CreateDefaultSubobject<UTextRenderComponent>(*FString::Printf(TEXT("BiomeLabel_%d"), i));
		Label->SetupAttachment(Root);
		Label->SetRelativeLocation(FVector(Zone.CenterX, 0.f, 250.f));
		Label->SetHorizontalAlignment(EHTA_Center);
		Label->SetVerticalAlignment(EVRTA_TextCenter);
		Label->SetWorldSize(180.f);
		Label->SetTextRenderColor(FColor::White);
		Label->SetText(FText::FromString(Zone.Name));
	}
}

ESapienBiome ASapienBiomeWorld::GetBiomeAtLocation(const FVector& Location) const
{
	if (Location.X < -PortionSize * 0.5f)
	{
		return ESapienBiome::Highland;
	}
	if (Location.X > PortionSize * 0.5f)
	{
		return ESapienBiome::Coastal;
	}
	return ESapienBiome::Inland;
}

void ASapienBiomeWorld::BeginPlay()
{
	Super::BeginPlay();

	for (TActorIterator<AStaticMeshActor> It(GetWorld()); It; ++It)
	{
		AStaticMeshActor* MeshActor = *It;
		if (MeshActor)
		{
			MeshActor->SetActorHiddenInGame(true);
			MeshActor->SetActorEnableCollision(false);
		}
	}

	if (APlayerController* PC = GetWorld()->GetFirstPlayerController())
	{
		if (APawn* Pawn = PC->GetPawn())
		{
			Pawn->SetActorLocation(FVector(0.f, 0.f, 120.f));
		}
	}

	GetWorld()->SpawnActor<ASapienPickupActor>(ASapienPickupActor::StaticClass(), FVector(150.f, 0.f, 25.f), FRotator::ZeroRotator);
	GetWorld()->SpawnActor<ASapienPickupActor>(ASapienPickupActor::StaticClass(), FVector(150.f, 80.f, 25.f), FRotator::ZeroRotator);
	GetWorld()->SpawnActor<ASapienPickupActor>(ASapienPickupActor::StaticClass(), FVector(150.f, -80.f, 25.f), FRotator::ZeroRotator);
	GetWorld()->SpawnActor<ASapienCraftingTableActor>(ASapienCraftingTableActor::StaticClass(), FVector(-350.f, 0.f, 40.f), FRotator::ZeroRotator);

	int32 HighlandIdx = 0;
	int32 InlandIdx = 0;
	int32 CoastalIdx = 0;
	const float Spacing = 500.f;

	for (const FSapienEntityDef& Def : GetSapienEntityDefs())
	{
		float BaseX = 0.f;
		int32 LocalIdx = 0;
		switch (Def.Type)
		{
		case ESapienEntityType::Ibex:
		case ESapienEntityType::CaveBear:
		case ESapienEntityType::WoollyMammoth:
		case ESapienEntityType::SabertoothCat:
		case ESapienEntityType::Wolf:
		case ESapienEntityType::Owl:
		case ESapienEntityType::Crow:
			BaseX = -PortionSize;
			LocalIdx = HighlandIdx++;
			break;
		case ESapienEntityType::Frogs:
		case ESapienEntityType::Catfish:
		case ESapienEntityType::Crocodile:
		case ESapienEntityType::Turtle:
		case ESapienEntityType::Stingray:
		case ESapienEntityType::BullShark:
		case ESapienEntityType::Crab:
		case ESapienEntityType::Shellfish:
			BaseX = +PortionSize;
			LocalIdx = CoastalIdx++;
			break;
		default:
			BaseX = 0.f;
			LocalIdx = InlandIdx++;
			break;
		}

		const int32 Col = LocalIdx % 4;
		const int32 Row = LocalIdx / 4;
		const float X = BaseX - 750.f + Col * Spacing;
		const float Y = 600.f + Row * Spacing;
		const float Z = Def.MeshAssetName.IsEmpty() ? Def.SphereRadius : 0.f;

		if (ASapienEntityActor* Entity = GetWorld()->SpawnActor<ASapienEntityActor>(ASapienEntityActor::StaticClass(), FVector(X, Y, Z), FRotator::ZeroRotator))
		{
			Entity->InitFromDef(Def);
		}
	}
}
