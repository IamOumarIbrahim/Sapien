#include "Entities/SapienArrowActor.h"
#include "Entities/SapienEntityActor.h"
#include "Entities/SapienItems.h"
#include "Entities/SapienPickupActor.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"

ASapienArrowActor::ASapienArrowActor()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Mesh"));
	Mesh->SetupAttachment(RootComponent);
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
}

void ASapienArrowActor::Launch(const FString& InItem, const FVector& InVelocity, float InDamage, AActor* InThrower)
{
	Item = InItem;
	Velocity = InVelocity;
	Damage = InDamage;
	Thrower = InThrower;
	if (UStaticMesh* Model = SapienItems::Mesh(Item))
	{
		Mesh->SetStaticMesh(Model);
		const FVector E = Model->GetBounds().BoxExtent;
		const FVector Axis = E.Z >= FMath::Max(E.X, E.Y) ? FVector::UpVector : E.Y > E.X ? FVector::RightVector : FVector::ForwardVector;
		Along = FQuat::FindBetweenNormals(Axis, FVector::ForwardVector);
		Mesh->SetRelativeRotation(Along);
		Mesh->SetRelativeLocation(-Along.RotateVector(Model->GetBounds().Origin));
	}
	SetActorRotation(Velocity.Rotation());
}

void ASapienArrowActor::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Age += DeltaSeconds;
	Velocity.Z -= 981.f * DeltaSeconds;
	const FVector From = GetActorLocation(), To = From + Velocity * DeltaSeconds;
	FCollisionQueryParams Query;
	Query.AddIgnoredActor(this);
	Query.AddIgnoredActor(Thrower.Get());
	FHitResult Hit;
	const bool bHit = GetWorld()->LineTraceSingleByChannel(Hit, From, To, ECC_Visibility, Query);
	if (!bHit && Age < 8.f)
	{
		SetActorLocationAndRotation(To, Velocity.Rotation());
		return;
	}
	if (ASapienEntityActor* Animal = Cast<ASapienEntityActor>(Hit.GetActor()))
	{
		Animal->ApplyHit(Damage, Thrower.Get());
	}
	const FVector At = bHit ? Hit.ImpactPoint - Velocity.GetSafeNormal() * 20.f : To;
	if (ASapienPickupActor* Landed = GetWorld()->SpawnActor<ASapienPickupActor>(At, FRotator(0.f, Velocity.Rotation().Yaw, 0.f)))
	{
		Landed->SetItem(Item);
	}
	Destroy();
}
