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
