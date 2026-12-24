#include "Entities/SapienPickupActor.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "UObject/ConstructorHelpers.h"

ASapienPickupActor::ASapienPickupActor()
{
	PrimaryActorTick.bCanEverTick = false;

	SphereMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("SphereMesh"));
	RootComponent = SphereMesh;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> SphereAsset(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	if (SphereAsset.Succeeded())
	{
		SphereMesh->SetStaticMesh(SphereAsset.Object);
	}
	SphereMesh->SetWorldScale3D(FVector(0.35f));
	SphereMesh->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	SphereMesh->SetCollisionResponseToAllChannels(ECR_Overlap);

	if (UMaterialInterface* BaseMat = SphereMesh->GetMaterial(0))
	{
		if (UMaterialInstanceDynamic* DynMat = SphereMesh->CreateAndSetMaterialInstanceDynamicFromMaterial(0, BaseMat))
		{
			const FLinearColor BrownColor(0.45f, 0.28f, 0.12f);
			DynMat->SetVectorParameterValue(TEXT("Color"), BrownColor);
			DynMat->SetVectorParameterValue(TEXT("BaseColor"), BrownColor);
		}
	}

	LabelText = CreateDefaultSubobject<UTextRenderComponent>(TEXT("LabelText"));
	LabelText->SetupAttachment(RootComponent);
	LabelText->SetRelativeLocation(FVector(0.f, 0.f, 45.f));
	LabelText->SetHorizontalAlignment(EHTA_Center);
	LabelText->SetWorldSize(22.f);
	LabelText->SetTextRenderColor(FColor::White);
	LabelText->SetText(FText::FromString(TEXT("Stick [E]")));
}
