#include "Entities/SapienCampfireActor.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "UObject/ConstructorHelpers.h"

ASapienCampfireActor::ASapienCampfireActor()
{
	PrimaryActorTick.bCanEverTick = false;

	FireMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("FireMesh"));
	RootComponent = FireMesh;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> SphereAsset(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	if (SphereAsset.Succeeded())
	{
		FireMesh->SetStaticMesh(SphereAsset.Object);
	}
	FireMesh->SetWorldScale3D(FVector(0.6f));

	if (UMaterialInterface* BaseMat = FireMesh->GetMaterial(0))
	{
		if (UMaterialInstanceDynamic* DynMat = FireMesh->CreateAndSetMaterialInstanceDynamicFromMaterial(0, BaseMat))
		{
			const FLinearColor FireColor(1.0f, 0.35f, 0.05f);
			DynMat->SetVectorParameterValue(TEXT("Color"), FireColor);
			DynMat->SetVectorParameterValue(TEXT("BaseColor"), FireColor);
		}
	}

	LabelText = CreateDefaultSubobject<UTextRenderComponent>(TEXT("LabelText"));
	LabelText->SetupAttachment(RootComponent);
	LabelText->SetRelativeLocation(FVector(0.f, 0.f, 65.f));
	LabelText->SetHorizontalAlignment(EHTA_Center);
	LabelText->SetWorldSize(24.f);
	LabelText->SetTextRenderColor(FColor::Orange);
	LabelText->SetText(FText::FromString(TEXT("Fire")));
}
