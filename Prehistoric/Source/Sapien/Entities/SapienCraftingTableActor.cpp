#include "Entities/SapienCraftingTableActor.h"
#include "Components/StaticMeshComponent.h"
#include "World/SapienBiomeWorld.h"
#include "EngineUtils.h"
#include "Components/TextRenderComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "UObject/ConstructorHelpers.h"

ASapienCraftingTableActor::ASapienCraftingTableActor()
{
	PrimaryActorTick.bCanEverTick = false;

	CubeMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("CubeMesh"));
	RootComponent = CubeMesh;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> Table(TEXT("/Game/Environment/Crafted/SM_Prop_CraftingTable.SM_Prop_CraftingTable"));
	CubeMesh->SetStaticMesh(Table.Object);

	LabelText = CreateDefaultSubobject<UTextRenderComponent>(TEXT("LabelText"));
	LabelText->SetupAttachment(RootComponent);
	LabelText->SetRelativeLocation(FVector(0.f, 0.f, 96.f));
	LabelText->SetHorizontalAlignment(EHTA_Center);
	LabelText->SetWorldSize(11.f);
	LabelText->SetTextRenderColor(FColor(225, 218, 200));
	LabelText->SetText(FText::FromString(TEXT("Crafting Table [E]")));
	LabelText->LDMaxDrawDistance = 420.f;
}

void ASapienCraftingTableActor::BeginPlay()
{
	Super::BeginPlay();
	if (TActorIterator<ASapienBiomeWorld> Terrain{ GetWorld() })
	{
		FVector At = GetActorLocation();
		At.Z = Terrain->GetTerrainHeightAt(At.X, At.Y);
		SetActorLocation(At);
	}
}
