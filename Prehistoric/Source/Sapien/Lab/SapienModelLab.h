#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SapienModelLab.generated.h"

/**
 * Model lab: an empty engine map outside the game world, for judging models and animations.
 * No terrain, sky, weather or lens code of ours runs there; lighting is stock engine lighting
 * with fixed exposure. The debug panel (Insert) still works. Home hides the lab panel to look around.
 *
 *   UnrealEditor Sapien.uproject "/Engine/Maps/Entry?SapienLab?SapienPlay" -game
 *
 * Picture checks: -LabShot=name [-LabAsset=SK_Deer] [-LabClip=Walk] [-LabAt=0..1]
 * [-LabView=front|side|back|top|quarter] [-LabClay] [-LabBones] [-LabSky] [-LabUI] saves Saved/Views/name.png and quits.
 */
namespace SapienLab
{
	extern const TCHAR* Map;
	bool IsLab(const UWorld* World);
	/** Set while a lab world runs, for code that has no world at hand (creature ground sampling). */
	extern bool bActive;
}

UCLASS()
class SAPIEN_API ASapienModelLab : public AActor
{
	GENERATED_BODY()

public:
	ASapienModelLab();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	enum class EView : uint8 { Walk, PosX, PosY, NegX, Top, Quarter };

	TArray<FAssetData> Meshes;
	TArray<FAssetData> Clips;   // animations that fit the shown skeleton
	int32 ClipIndex = INDEX_NONE;

	void Show(const FAssetData& Asset);
	void PlayClip(int32 Index);
	void SetView(EView View);
	void ApplyViewMode();
	void SetSky(bool bOn);
	void SetSun(float Yaw, float Pitch);
	void TogglePlay();
	void Seek(float Seconds);
	void StepFrame(int32 Frames);
	float ClipLength() const;
	float ClipTime() const;
	FString Describe() const;
	void TogglePanel();

	bool bPlaying = true;
	bool bSpin = false;
	bool bBones = false;
	bool bClay = false;
	bool bSky = false;
	bool bWire = false;
	float Rate = 1.f;
	float TurnYaw = 0.f;
	float Zoom = 1.f;
	float SunYaw = -125.f, SunPitch = -40.f;
	EView CurrentView = EView::Walk;

private:
	UPROPERTY() TObjectPtr<class USceneComponent> Turntable;
	UPROPERTY() TObjectPtr<class USkeletalMeshComponent> Skeletal;
	UPROPERTY() TObjectPtr<class UStaticMeshComponent> Static;
	UPROPERTY() TObjectPtr<class UDirectionalLightComponent> Sun;
	UPROPERTY() TObjectPtr<class USkyLightComponent> Ambient;
	UPROPERTY() TObjectPtr<class USkyAtmosphereComponent> Atmosphere;
	UPROPERTY() TObjectPtr<class UPostProcessComponent> Exposure;
	UPROPERTY() TObjectPtr<class ACameraActor> Camera;
	UPROPERTY() TObjectPtr<class UAnimSequence> Clip;
	UPROPERTY() TArray<TObjectPtr<class UStaticMeshComponent>> Backdrop;

	TSharedPtr<class SWidget> Panel;
	bool bPanelShown = false;
	FDelegateHandle SpawnHandle;
	TArray<TWeakObjectPtr<AActor>> ToGround;

	void BuildStage();
	class UStaticMeshComponent* AddBox(const FVector& Centre, const FVector& SizeCm, const FLinearColor& Color);
	FBox SubjectBox() const;
	void GroundSpawned();
	void RunShotRequest();
};
