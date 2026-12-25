#include "Entities/SapienPickupActor.h"
#include "Components/StaticMeshComponent.h"
#include "World/SapienBiomeWorld.h"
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
	if (TActorIterator<ASapienBiomeWorld> Terrain{ GetWorld() })
	{
		FVector At = GetActorLocation();
		At.Z = Terrain->GetTerrainHeightAt(At.X, At.Y);
		SetActorLocation(At);
	}
}

void ASapienPickupActor::SetItem(const FString& Name)
{
	ItemName = Name;
	LabelText->SetText(FText::FromString(Name + TEXT(" [E]")));
	if (Name == TEXT("Stick"))
	{
		return;
	}
	SphereMesh->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere")));
	const bool bFlint = Name == TEXT("Flint");
	const bool bWater = Name == TEXT("Fresh Water");
	const FVector Size = bFlint ? FVector(0.16f, 0.12f, 0.07f) : bWater ? FVector(0.55f, 0.55f, 0.08f) : FVector(0.22f);
	SphereMesh->SetWorldScale3D(Size);
	// The sphere is 100 cm across and centred: rest it on the ground.
	AddActorWorldOffset(FVector(0.f, 0.f, 50.f * Size.Z * 0.85f));
	if (bFlint)
	{
		SphereMesh->SetMaterial(0, LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Environment/Crafted/Materials/MI_Flint_SM_Prop_CraftingTable.MI_Flint_SM_Prop_CraftingTable")));
	}
	else if (UMaterialInstanceDynamic* Colour = SphereMesh->CreateDynamicMaterialInstance(0))
	{
		Colour->SetVectorParameterValue(TEXT("Color"), bWater ? FLinearColor(0.08f, 0.28f, 0.45f) : FLinearColor(0.16f, 0.01f, 0.02f));
	}
	// Labels must not be squashed with the mesh.
	LabelText->SetUsingAbsoluteScale(true);
	LabelText->SetRelativeLocation(FVector(0.f, 0.f, 25.f / Size.Z));
}
