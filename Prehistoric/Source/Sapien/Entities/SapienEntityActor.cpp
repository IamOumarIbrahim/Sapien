#include "Entities/SapienEntityActor.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "UObject/ConstructorHelpers.h"

ASapienEntityActor::ASapienEntityActor()
{
	PrimaryActorTick.bCanEverTick = false;

	SphereMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("SphereMesh"));
	RootComponent = SphereMesh;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> SphereAsset(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	if (SphereAsset.Succeeded())
	{
		SphereMesh->SetStaticMesh(SphereAsset.Object);
	}

	HealthText = CreateDefaultSubobject<UTextRenderComponent>(TEXT("HealthText"));
	HealthText->SetupAttachment(SphereMesh);
	HealthText->SetHorizontalAlignment(EHTA_Center);
	HealthText->SetVerticalAlignment(EVRTA_TextCenter);
	HealthText->SetWorldSize(24.f);
	HealthText->SetTextRenderColor(FColor::White);
}

void ASapienEntityActor::InitFromDef(const FSapienEntityDef& Def)
{
	EntityName = Def.Name;
	bHasHealth = Def.bHasHealth;
	MaxHealth = Def.MaxHealth;
	Health = Def.MaxHealth;

	const float Scale = FMath::Max(Def.SphereRadius, 10.f) / 50.f;
	SphereMesh->SetWorldScale3D(FVector(Scale));

	if (UMaterialInterface* BaseMat = SphereMesh->GetMaterial(0))
	{
		UMaterialInstanceDynamic* DynMat = SphereMesh->CreateAndSetMaterialInstanceDynamicFromMaterial(0, BaseMat);
		if (DynMat)
		{
			DynMat->SetVectorParameterValue(TEXT("Color"), Def.Color);
			DynMat->SetVectorParameterValue(TEXT("BaseColor"), Def.Color);
		}
	}

	HealthText->SetRelativeLocation(FVector(0.f, 0.f, Def.SphereRadius + 28.f));
	UpdateHealthText();
}

void ASapienEntityActor::UpdateHealthText()
{
	if (bHasHealth)
	{
		HealthText->SetText(FText::FromString(FString::Printf(TEXT("%s\nHP: %.0f / %.0f"), *EntityName, Health, MaxHealth)));
	}
	else
	{
		HealthText->SetText(FText::FromString(EntityName));
	}
}
