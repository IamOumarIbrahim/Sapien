#include "Entities/SapienCampfireActor.h"
#include "Entities/SapienItems.h"
#include "World/SapienClockSubsystem.h"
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
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickInterval = 0.1f;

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

	// Two forked posts and a spit pole over the flames.
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Rack(TEXT("/Game/Items/CookRack/SM_Item_CookRack.SM_Item_CookRack"));
	UStaticMeshComponent* Spit = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Spit"));
	Spit->SetupAttachment(FireMesh);
	Spit->SetStaticMesh(Rack.Object);
	Spit->SetCollisionEnabled(ECollisionEnabled::NoCollision);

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
	LabelText->SetVisibility(false);   // the look-at prompt names the fire; world text reads mirrored from behind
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

void ASapienCampfireActor::Show(FSapienRoast& Roast) const
{
	const FString Name = SapienItems::MeatName(SapienItems::DonenessAt(Roast.Progress), Roast.Species);
	SapienItems::Dress(Roast.Mesh.Get(), Name);
}

bool ASapienCampfireActor::PlaceMeat(const FString& Item)
{
	ESapienDoneness Done;
	FString Species;
	if (Roasts.Num() >= SpitPlaces || !SapienItems::ParseMeat(Item, Done, Species) || Done > ESapienDoneness::Seared) return false;
	UStaticMeshComponent* Piece = NewObject<UStaticMeshComponent>(this);
	Piece->SetupAttachment(RootComponent);
	Piece->SetStaticMesh(SapienItems::Mesh(Item));
	Piece->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Piece->RegisterComponent();
	// Free places along the pole, which runs along Y at SpitHeight.
	const float Places[] = { -30.f, -10.f, 10.f, 30.f };
	for (const float Y : Places)
	{
		if (!Roasts.ContainsByPredicate([Y](const FSapienRoast& R) { return R.Mesh.IsValid() && FMath::IsNearlyEqual(R.Mesh->GetRelativeLocation().Y, Y); }))
		{
			Piece->SetRelativeLocation(FVector(0.f, Y, 72.f));
			break;
		}
	}
	FSapienRoast& Roast = Roasts.Add_GetRef({ Species, Done == ESapienDoneness::Seared ? 0.5f : 0.f, Piece });
	Show(Roast);
	return true;
}

FString ASapienCampfireActor::TakeMeat()
{
	int32 Best = INDEX_NONE;
	for (int32 i = 0; i < Roasts.Num(); ++i)
	{
		// Cooked pieces first, before they burn; otherwise the one furthest along.
		auto Score = [this](int32 n) { return Roasts[n].Progress + (SapienItems::DonenessAt(Roasts[n].Progress) == ESapienDoneness::Cooked ? 100.f : 0.f); };
		if (Best == INDEX_NONE || Score(i) > Score(Best)) Best = i;
	}
	if (Best == INDEX_NONE) return FString();
	const FString Name = SapienItems::MeatName(SapienItems::DonenessAt(Roasts[Best].Progress), Roasts[Best].Species);
	if (Roasts[Best].Mesh.IsValid()) Roasts[Best].Mesh->DestroyComponent();
	Roasts.RemoveAt(Best);
	return Name;
}

FString ASapienCampfireActor::Describe() const
{
	FString Out;
	for (const FSapienRoast& R : Roasts)
	{
		const ESapienDoneness Done = SapienItems::DonenessAt(R.Progress);
		Out += FString::Printf(TEXT("%s: %s"), *R.Species, SapienItems::DonenessName(Done));
		if (R.Progress < 1.f) Out += FString::Printf(TEXT(", %d%% cooked"), FMath::FloorToInt(R.Progress * 100.f));
		else if (Done == ESapienDoneness::Cooked) Out += FString::Printf(TEXT(", burns in %d s"), FMath::CeilToInt((1.75f - R.Progress) * SapienItems::CookSeconds(R.Species)));
		Out += TEXT("\n");
	}
	return Out.TrimEnd();
}

void ASapienCampfireActor::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	// Cooking follows the world clock, so it keeps pace with the day and with skipped time.
	const USapienClockSubsystem* Sub = GetWorld()->GetSubsystem<USapienClockSubsystem>();
	const double Now = Sub ? Sub->Clock.Elapsed : GetWorld()->GetTimeSeconds();
	const float Passed = LastElapsed < 0.0 ? 0.f : FMath::Max(0.f, static_cast<float>(Now - LastElapsed));
	LastElapsed = Now;
	for (FSapienRoast& R : Roasts)
	{
		const ESapienDoneness Was = SapienItems::DonenessAt(R.Progress);
		R.Progress += Passed / SapienItems::CookSeconds(R.Species);
		if (SapienItems::DonenessAt(R.Progress) != Was) Show(R);
	}
}
