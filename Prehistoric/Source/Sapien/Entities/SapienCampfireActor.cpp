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
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Smoke(TEXT("/Game/Environment/Crafted/Materials/M_CampfireSmoke.M_CampfireSmoke"));
	FireMesh->SetStaticMesh(Fire.Object);

	// Three crossed upright cards carry the outer animated flame, plus two fuller inner core tongues.
	for (int32 i = 0; i < 3; ++i)
	{
		UStaticMeshComponent* Card = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("Flame%d"), i));
		Card->SetupAttachment(FireMesh);
		Card->SetStaticMesh(Plane.Object);
		Card->SetMaterial(0, Flame.Object);
		Card->SetRelativeLocationAndRotation(FVector(0.f, 0.f, 46.f), FRotator(0.f, i * 60.f, 90.f));
		Card->SetRelativeScale3D(FVector(0.72f, 0.96f, 1.f));
		Card->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Card->SetCastShadow(false);
	}
	for (int32 i = 0; i < 2; ++i)
	{
		UStaticMeshComponent* Core = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("FlameCore%d"), i));
		Core->SetupAttachment(FireMesh);
		Core->SetStaticMesh(Plane.Object);
		Core->SetMaterial(0, Flame.Object);
		Core->SetRelativeLocationAndRotation(FVector(0.f, 0.f, 34.f), FRotator(0.f, 30.f + i * 90.f, 90.f));
		Core->SetRelativeScale3D(FVector(0.48f, 0.62f, 1.f));
		Core->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Core->SetCastShadow(false);
	}

	// Rising translucent woodsmoke plume cards above the fire.
	if (Smoke.Object)
	{
		for (int32 i = 0; i < 3; ++i)
		{
			UStaticMeshComponent* Plume = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("Smoke%d"), i));
			Plume->SetupAttachment(FireMesh);
			Plume->SetStaticMesh(Plane.Object);
			Plume->SetMaterial(0, Smoke.Object);
			Plume->SetRelativeLocationAndRotation(FVector(0.f, 0.f, 195.f), FRotator(0.f, 20.f + i * 60.f, 90.f));
			Plume->SetRelativeScale3D(FVector(1.45f, 3.0f, 1.f));
			Plume->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Plume->SetCastShadow(false);
		}
	}

	UPointLightComponent* Glow = CreateDefaultSubobject<UPointLightComponent>(TEXT("Glow"));
	Glow->SetupAttachment(FireMesh);
	Glow->SetRelativeLocation(FVector(0.f, 0.f, 62.f));
	Glow->SetLightColor(FLinearColor(1.f, 0.45f, 0.12f));
	Glow->SetIntensityUnits(ELightUnits::Candelas);
	Glow->SetIntensity(9.f);
	Glow->SetSourceRadius(22.f);     // a fire is a wide source: soft edged shadows
	Glow->SetSoftSourceRadius(35.f);
	Glow->SetAttenuationRadius(1100.f);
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
