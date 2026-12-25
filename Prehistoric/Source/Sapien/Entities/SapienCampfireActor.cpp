#include "Entities/SapienCampfireActor.h"
#include "Components/StaticMeshComponent.h"
#include "World/SapienBiomeWorld.h"
#include "EngineUtils.h"
#include "Components/TextRenderComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "UObject/ConstructorHelpers.h"

ASapienCampfireActor::ASapienCampfireActor()
{
	PrimaryActorTick.bCanEverTick = false;

	FireMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("FireMesh"));
	RootComponent = FireMesh;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> Fire(TEXT("/Game/Environment/Crafted/SM_Prop_Campfire.SM_Prop_Campfire"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Plane(TEXT("/Engine/BasicShapes/Plane.Plane"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Flame(TEXT("/Game/Environment/Crafted/Materials/M_Flame.M_Flame"));
	FireMesh->SetStaticMesh(Fire.Object);

	// Three crossed upright cards carry the animated flame.
	for (int32 i = 0; i < 3; ++i)
	{
		UStaticMeshComponent* Card = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("Flame%d"), i));
		Card->SetupAttachment(FireMesh);
		Card->SetStaticMesh(Plane.Object);
		Card->SetMaterial(0, Flame.Object);
		Card->SetRelativeLocationAndRotation(FVector(0.f, 0.f, 38.f), FRotator(0.f, i * 60.f, 90.f));
		Card->SetRelativeScale3D(FVector(0.5f, 0.68f, 1.f));
		Card->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Card->SetCastShadow(false);
	}

	UPointLightComponent* Glow = CreateDefaultSubobject<UPointLightComponent>(TEXT("Glow"));
	Glow->SetupAttachment(FireMesh);
	Glow->SetRelativeLocation(FVector(0.f, 0.f, 55.f));
	Glow->SetLightColor(FLinearColor(1.f, 0.45f, 0.12f));
	Glow->SetIntensityUnits(ELightUnits::Candelas);
	Glow->SetIntensity(18.f);
	Glow->SetAttenuationRadius(900.f);
	Glow->SetCastShadows(false);

	LabelText = CreateDefaultSubobject<UTextRenderComponent>(TEXT("LabelText"));
	LabelText->SetupAttachment(RootComponent);
	LabelText->SetRelativeLocation(FVector(0.f, 0.f, 82.f));
	LabelText->SetHorizontalAlignment(EHTA_Center);
	LabelText->SetWorldSize(10.f);
	LabelText->SetTextRenderColor(FColor(230, 175, 110));
	LabelText->SetText(FText::FromString(TEXT("Campfire")));
	LabelText->LDMaxDrawDistance = 420.f;
}

void ASapienCampfireActor::BeginPlay()
{
	Super::BeginPlay();
	if (TActorIterator<ASapienBiomeWorld> Terrain{ GetWorld() })
	{
		FVector At = GetActorLocation();
		At.Z = Terrain->GetTerrainHeightAt(At.X, At.Y);
		SetActorLocation(At);
	}
}
