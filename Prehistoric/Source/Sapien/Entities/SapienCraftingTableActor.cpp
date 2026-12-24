#include "Entities/SapienCraftingTableActor.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "UObject/ConstructorHelpers.h"

ASapienCraftingTableActor::ASapienCraftingTableActor()
{
	PrimaryActorTick.bCanEverTick = false;

	CubeMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("CubeMesh"));
	RootComponent = CubeMesh;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeAsset(TEXT("/Engine/BasicShapes/Cube.Cube"));
	if (CubeAsset.Succeeded())
	{
		CubeMesh->SetStaticMesh(CubeAsset.Object);
	}
	CubeMesh->SetWorldScale3D(FVector(0.9f, 0.9f, 0.8f));

	if (UMaterialInterface* BaseMat = CubeMesh->GetMaterial(0))
	{
		if (UMaterialInstanceDynamic* DynMat = CubeMesh->CreateAndSetMaterialInstanceDynamicFromMaterial(0, BaseMat))
		{
			const FLinearColor WoodColor(0.35f, 0.22f, 0.10f);
			DynMat->SetVectorParameterValue(TEXT("Color"), WoodColor);
			DynMat->SetVectorParameterValue(TEXT("BaseColor"), WoodColor);
		}
	}

	LabelText = CreateDefaultSubobject<UTextRenderComponent>(TEXT("LabelText"));
	LabelText->SetupAttachment(RootComponent);
	LabelText->SetRelativeLocation(FVector(0.f, 0.f, 80.f));
	LabelText->SetHorizontalAlignment(EHTA_Center);
	LabelText->SetWorldSize(24.f);
	LabelText->SetTextRenderColor(FColor::White);
	LabelText->SetText(FText::FromString(TEXT("Crafting Table [E]")));
}
