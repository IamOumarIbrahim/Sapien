#include "Entities/SapienPhysicsProp.h"
#include "Entities/SapienEntityActor.h"
#include "World/SapienBiomeWorld.h"
#include "World/SapienTerrainGen.h"
#include "ProceduralMeshComponent.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "World/SapienRest.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"

ASapienPhysicsProp::ASapienPhysicsProp()
{
	PrimaryActorTick.bCanEverTick = true;
	Body = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("Body"));
	// no drawn sections: the component only carries the convex hull of the visible mesh
	Body->bUseComplexAsSimpleCollision = false;
	RootComponent = Body;
	Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Mesh"));
	Mesh->SetupAttachment(Body);
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
}

void ASapienPhysicsProp::Init(UStaticMesh* InMesh, const FVector& Scale, float Density)
{
	if (!InMesh) return;
	const FBox Box = InMesh->GetBoundingBox();
	const FVector Extent = (Box.GetExtent() * Scale).ComponentMax(FVector(2.f));
	TArray<FVector> Hull;
	for (const FVector& P : SapienRest::Points(InMesh)) Hull.Add((P - Box.GetCenter()) * Scale);
	Body->AddCollisionConvexMesh(Hull);
	Mesh->SetStaticMesh(InMesh);
	Mesh->SetRelativeScale3D(Scale);
	Mesh->SetRelativeLocation(-Box.GetCenter() * Scale);
	Density_ = Density;
	Height = Extent.Z * 2.f;
	Body->SetCollisionProfileName(TEXT("PhysicsActor"));
	Body->SetSimulatePhysics(true);
	Body->SetUseCCD(true);
	Body->SetNotifyRigidBodyCollision(true);
	Body->OnComponentHit.AddDynamic(this, &ASapienPhysicsProp::OnBodyHit);
	// bounding boxes are mostly air, so take 40 percent of the box volume as solid
	const float Kg = FMath::Max(0.05f, 8.f * Extent.X * Extent.Y * Extent.Z * 1e-6f * 0.4f * Density);
	Body->SetMassOverrideInKg(NAME_None, Kg, true);
	Body->SetAngularDamping(0.4f);
	// stone and wood on soil grip well and barely bounce
	UPhysicalMaterial* Grip = NewObject<UPhysicalMaterial>(this);
	Grip->Friction = 0.8f;
	Grip->StaticFriction = 0.9f;
	Grip->Restitution = 0.1f;
	Body->SetPhysMaterialOverride(Grip);
}

UPrimitiveComponent* ASapienPhysicsProp::GetBody() const { return Body; }

void ASapienPhysicsProp::Launch(const FVector& Velocity, AActor* Thrower)
{
	Owner_ = Thrower;
	bArmed = true;
	Body->IgnoreActorWhenMoving(Thrower, true);
	Body->SetPhysicsLinearVelocity(Velocity);
	Body->SetPhysicsAngularVelocityInDegrees(FMath::VRand() * 360.f);
}

void ASapienPhysicsProp::OnBodyHit(UPrimitiveComponent*, AActor* Other, UPrimitiveComponent*, FVector, const FHitResult&)
{
	const float Speed = Body->GetPhysicsLinearVelocity().Size() * 0.01f;
	ASapienEntityActor* Animal = Cast<ASapienEntityActor>(Other);
	if (bArmed && Animal && Speed > 3.f)
	{
		// damage grows with the energy of the blow
		Animal->ApplyHit(FMath::Min(40.f, 0.5f * Body->GetMass() * Speed * Speed * 0.12f), Owner_.Get());
	}
	bArmed = false;
}

void ASapienPhysicsProp::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	namespace T = SapienTerrain;
	const FVector At = GetActorLocation();
	const int32 I = FMath::Clamp(FMath::RoundToInt((At.X * 0.01f - T::X0) / T::Step), 0, T::NX - 1);
	const int32 J = FMath::Clamp(FMath::RoundToInt((At.Y * 0.01f - T::Y0) / T::Step), 0, T::NY - 1);
	const T::Vertex& V = T::Get().Inner.At(I, J);
	float Under = 0.f;
	if (V.Water > T::NoWater)
	{
		const float Surface = V.Water * 100.f + ASapienBiomeWorld::WaterOffsetCm(V.Water);
		Under = FMath::Clamp((Surface - At.Z) / Height + 0.5f, 0.f, 1.f);
	}
	Body->SetLinearDamping(0.05f + 2.5f * Under);
	if (Under > 0.f)
	{
		// Archimedes: lift equals the weight of the water pushed aside
		const float Gravity = -GetWorld()->GetGravityZ();
		Body->AddForce(FVector(0.f, 0.f, Gravity * Under * 1000.f / Density_), NAME_None, true);
		// rivers carry what floats in them downhill
		const T::Grid& G = T::Get().Inner;
		auto Level = [&](int32 x, int32 y)
		{
			const float L = G.At(FMath::Clamp(x, 0, T::NX - 1), FMath::Clamp(y, 0, T::NY - 1)).Water;
			return L > T::NoWater ? L : V.Water;
		};
		const FVector Down(Level(I - 4, J) - Level(I + 4, J), Level(I, J - 4) - Level(I, J + 4), 0.f);
		Body->AddForce(Down.GetSafeNormal() * FMath::Min(1.f, Down.Size() * 4.f) * 120.f * Under, NAME_None, true);
	}
	// never fall through the world
	if (TActorIterator<ASapienBiomeWorld> It{ GetWorld() })
	{
		const float Floor = SapienRest::GroundZ(At.X, At.Y);
		if (At.Z < Floor - 100.f)
		{
			SetActorLocation(FVector(At.X, At.Y, Floor + Height), false, nullptr, ETeleportType::TeleportPhysics);
			Body->SetPhysicsLinearVelocity(FVector::ZeroVector);
		}
	}
}
