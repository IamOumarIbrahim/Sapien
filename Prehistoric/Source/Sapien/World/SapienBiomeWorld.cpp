#include "World/SapienBiomeWorld.h"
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
}
