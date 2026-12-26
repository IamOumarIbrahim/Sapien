#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SapienCampfireActor.generated.h"

class UStaticMeshComponent;
class UTextRenderComponent;

/** One piece of meat on the spit. */
struct FSapienRoast
{
	FString Species;
	float Progress = 0.f;   // 1 = cooked through
	TWeakObjectPtr<class UStaticMeshComponent> Mesh;
};

UCLASS()
class SAPIEN_API ASapienCampfireActor : public AActor
{
	GENERATED_BODY()

protected:
	virtual void BeginPlay() override;


public:
	ASapienCampfireActor();
	virtual void Tick(float DeltaSeconds) override;

	static constexpr int32 SpitPlaces = 4;
	TArray<FSapienRoast> Roasts;
	/** Puts a raw or seared piece on the spit. */
	bool PlaceMeat(const FString& Item);
	/** Takes off the most done piece, or returns an empty string. */
	FString TakeMeat();
	/** What is on the spit, for the look-at prompt. */
	FString Describe() const;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Fire")
	TObjectPtr<UStaticMeshComponent> FireMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Fire")
	TObjectPtr<UTextRenderComponent> LabelText;

private:
	double LastElapsed = -1.0;
	void Show(FSapienRoast& Roast) const;
};
