#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Entities/SapienEntityTypes.h"
#include "SapienEntityActor.generated.h"

class UBoxComponent;
class USkeletalMeshComponent;
class UInstancedStaticMeshComponent;
class UAnimSequence;
class UStaticMeshComponent;
struct FSapienSpecies;

UENUM()
enum class ESapienCreatureState : uint8 { Idle, Wander, Graze, Drink, Rest, Flee, Chase, Attack, Dead };

/** A living creature: needs, daily rhythm, herding, fleeing, hunting and death. Insects run as a small swarm. */
UCLASS()
class SAPIEN_API ASapienEntityActor : public AActor
{
	GENERATED_BODY()

public:
	ASapienEntityActor();

	/** Returns false, and destroys the actor, for species that have no model yet. */
	bool InitFromDef(const FSapienEntityDef& Def);
	void ApplyHit(float Damage, const AActor* Attacker);
	virtual void Tick(float DeltaSeconds) override;

	bool IsAlive() const { return State != ESapienCreatureState::Dead; }
	ESapienEntityType GetType() const { return Type; }
	ESapienCreatureState GetState() const { return State; }
	/** Hunts or lashes out at people. */
	bool IsDangerous() const;
	bool IsSwarmOut() const { return IsActiveNow(); }

	/** Meals left on the carcass. */
	int32 Meat = 3;

	/** How close to this carcass a person can stand and still eat, in cm (2D, from the actor). */
	float EatReach() const;

	/** Centre of the herd's home range; wandering stays around it. */
	FVector Home = FVector::ZeroVector;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Entity")
	FString EntityName;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Entity")
	bool bHasHealth = false;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Entity")
	float Health = 0.f;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Entity")
	float MaxHealth = 0.f;

private:
	UPROPERTY()
	TObjectPtr<UBoxComponent> HitBox;

	UPROPERTY()
	TObjectPtr<USkeletalMeshComponent> Body;

	UPROPERTY()
	TObjectPtr<UInstancedStaticMeshComponent> Swarm;

	UPROPERTY()
	TArray<TObjectPtr<UAnimSequence>> Clips;

	UPROPERTY()
	TObjectPtr<UInstancedStaticMeshComponent> Blood;

	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> Lodged;

	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> Wound;

	struct FDrop { FVector Position, Velocity; float Life; };
	TArray<FDrop> Drops;
	TWeakObjectPtr<ASapienEntityActor> Carrion;   // a fresh kill this scavenger is walking to
	FVector BodyRest = FVector::ZeroVector;
	FRotator BodyFacing = FRotator::ZeroRotator;
	FVector HitDirection = FVector::ForwardVector;
	FTransform DeathStart;
	float Recoil = 0.f, DeadTime = 0.f, Momentum = 0.f, LastSpeed = 0.f;
	int32 WoundMeat = -1;

	const FSapienSpecies* Species = nullptr;
	ESapienEntityType Type = ESapienEntityType::Boar;
	ESapienCreatureState State = ESapienCreatureState::Idle;
	TWeakObjectPtr<AActor> Target;   // prey being chased, or whatever is being fled from
	FVector Goal = FVector::ZeroVector;
	float StateTime = 0.f;           // seconds left in the current state
	float Hunger = 0.f, Thirst = 0.f;
	float SenseTimer = 0.f, AttackCooldown = 0.f, SteerYaw = 0.f, ProbeTimer = 0.f;
	float Scale = 1.f;
	int32 ClipIndex = -1;

	void Think();
	void Die();
	void TickDead(float DeltaSeconds);
	void TickBody(float DeltaSeconds);
	void Impact(float Damage, const AActor* Attacker);
	void CallPack(AActor* Victim);
	void Enter(ESapienCreatureState NewState, float Seconds);
	void Play(int32 Clip, bool bLoop, float Rate = 1.f);
	void Move(float DeltaSeconds, float Speed);
	/** True if the body would run into something solid going from here along Step; OutNormal is that surface. */
	bool HitsSolid(const FVector& Step, FVector& OutNormal) const;
	void Place(const FVector2D& Position, float Yaw, float DeltaSeconds);
	void TickSwarm(float DeltaSeconds);
	bool IsActiveNow() const;
	bool FindGoal(float Radius, bool bNearWater);
	bool CanStandAt(const FVector2D& Position) const;
	void Alarm(const AActor* Threat);
};

/** Fills the world with herds and packs in the habitats that suit them. */
void SpawnSapienWildlife(UWorld& World);
