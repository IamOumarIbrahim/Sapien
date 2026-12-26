#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "World/SapienClock.h"
#include "SapienImmersion.generated.h"

class UProceduralMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UStaticMeshComponent;
class UStaticMesh;
class UPostProcessComponent;
class UTexture2D;
class UPointLightComponent;
class ASapienBiomeWorld;
class SSapienCaption;

/**
 * What the weather, season and disasters do around the player's own body: the storm sky and lightning bolts,
 * rainbows, splashes, water and frost on the eyes, breath in the cold, drifting leaves, petals and fireflies,
 * footprints in snow and mud, falling rocks in an earthquake, and the warning signs before a disaster.
 */
UCLASS()
class SAPIEN_API ASapienImmersion : public AActor
{
	GENERATED_BODY()

public:
	ASapienImmersion();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
	enum class EShape : uint8 { Vapour, Leaf, Petal, Glow };
	struct FBit
	{
		FVector P, V;
		FLinearColor Color;
		float Age = 0.f, Life = 1.f, Size = 5.f, Grow = 0.f, Gravity = 0.f, Flutter = 0.f, Seed = 0.f;
		EShape Shape = EShape::Vapour;
		bool bLands = false, bDown = false;
	};
	enum class EPrint : uint8 { Human, Hoof, Paw, Claw, Bird, Round };
	struct FPrint { FVector2D P; float Yaw, Len, Width, Strength; EPrint Shape; };
	struct FRock { int32 Index; FVector P, V; FRotator R, Spin; float Rest = 0.f, Half = 20.f; bool bHit = false; };

	UPROPERTY() TObjectPtr<UStaticMeshComponent> Dome;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> DomeMID;
	UPROPERTY() TObjectPtr<UProceduralMeshComponent> Soft;
	UPROPERTY() TObjectPtr<UProceduralMeshComponent> Glow;
	UPROPERTY() TObjectPtr<UProceduralMeshComponent> Bolt;
	UPROPERTY() TObjectPtr<UProceduralMeshComponent> Splash;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> SplashMID;
	UPROPERTY() TObjectPtr<UPostProcessComponent> Lens;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> LensMID;
	UPROPERTY() TObjectPtr<UMaterialInterface> SoftMaterial;
	UPROPERTY() TObjectPtr<UMaterialInterface> GlowMaterial;
	UPROPERTY() TObjectPtr<UMaterialInterface> SplashMaterial;
	UPROPERTY() TObjectPtr<UMaterialInterface> LensMaterial;
	UPROPERTY() TObjectPtr<UMaterialInterface> DomeMaterial;
	UPROPERTY() TObjectPtr<UStaticMesh> RockMesh;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> RockParts;
	UPROPERTY() TObjectPtr<UTexture2D> TrackTexture;

	UPROPERTY() TObjectPtr<UProceduralMeshComponent> Birds;
	UPROPERTY() TArray<TObjectPtr<UPointLightComponent>> FlyLights;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Debris;
	UPROPERTY() TObjectPtr<UStaticMesh> LogMesh;
	TArray<FPrint> Prints;
	float Mist = 0.f, Flock = 0.f;
	TSharedPtr<SSapienCaption> Caption;
	TArray<FBit> Bits;
	TArray<FRock> Rocks;
	TArray<uint8> Tracks;
	TMap<TWeakObjectPtr<AActor>, TPair<FVector, bool>> Walkers;
	FVector2D TrackOrigin = FVector2D::ZeroVector;
	FIntPoint SplashCell = FIntPoint(MAX_int32, 0);
	float BreathIn = 0.f, DriftIn = 0.f, RockIn = 0.f, TrackFade = 0.f, CaptionLeft = 0.f, Rainbow = 0.f, Frost = 0.f, FlashWas = 0.f;
	FVector BoltDir = FVector(1.f, 0.f, 0.3f);
	ESapienSeason LastSeason = ESapienSeason::Spring;
	ESapienEvent LastEvent = ESapienEvent::None, LastOmen = ESapienEvent::None;
	bool bFirstTick = true, bTracksDirty = false;

	void Say(const TCHAR* Text);
	void Announce(const FSapienClock& Clock);
	void Strike(const FVector& Eye, ASapienBiomeWorld& Land);
	void MakeSplashes(const FVector& Eye, ASapienBiomeWorld& Land);
	void Emit(float DeltaSeconds, const FSapienClock& Clock, ASapienBiomeWorld& Land, const FVector& Eye, const FRotator& Look);
	void DrawBits(float DeltaSeconds, ASapienBiomeWorld& Land, const FRotator& Look, float Light);
	void Quake(float DeltaSeconds, bool bShaking, ASapienBiomeWorld& Land, const FVector& Eye);
	void Walk(float DeltaSeconds, float SnowNow, ASapienBiomeWorld& Land, class ASapienCharacter* Player);
	void Stamp(const FVector& At, float Yaw, float PrintLen, float Width, EPrint Shape = EPrint::Human);
	void Press(const FPrint& Print);
	void Redraw();
	void FlyBirds(float DeltaSeconds, const FSapienClock& Clock, const FVector& Eye, float Day);
	void LightFireflies(const FVector& Eye);
	void Float(const FSapienClock& Clock, ASapienBiomeWorld& Land, const FVector& Eye);
	void Recentre(const FVector& Eye);
};
