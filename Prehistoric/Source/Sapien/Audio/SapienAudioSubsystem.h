#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "SapienAudioSubsystem.generated.h"

class UAudioComponent;
class USoundWave;

/** Player volume settings, saved in GameUserSettings.ini. Levels are 0..1. */
struct SAPIEN_API FSapienAudioSettings
{
	float Master = 1.f, Ambience = 1.f, Effects = 1.f;
	bool bMuted = false;

	static FSapienAudioSettings& Get();
	void Save() const;
	float AmbienceGain() const { return bMuted ? 0.f : Master * Ambience; }
	float EffectsGain() const { return bMuted ? 0.f : Master * Effects; }
};
class USoundAttenuation;
class UReverbEffect;
class ASapienCharacter;
class ASapienEntityActor;
struct FSapienClock;
class UAudioComponent;
enum class ESapienSurface : uint8;

/**
 * All sound in the game. It watches the character, creatures, clock and terrain, so gameplay code
 * only calls Cue() for one-off actions it alone knows about (a swing, a pickup, a craft).
 * Assets are /Game/Audio/SFX/S_<name>_<index>, built by ArtSource/Audio.
 */
UCLASS()
class SAPIEN_API USapienAudioSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual void OnWorldBeginPlay(UWorld& InWorld) override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(USapienAudioSubsystem, STATGROUP_Tickables); }

	/** Plays a random variant at the player (2D). Safe to call from any gameplay code. */
	static void Cue(const UObject* Context, FName Name, float Volume = 1.f);
	/** Plays a random variant at a place in the world. Reach is the distance in cm at which it fades out. */
	void PlayAt(FName Name, const FVector& Location, float Volume, float Reach, float Pitch = 1.f);
	UAudioComponent* Play2D(FName Name, float Volume, float Pitch = 1.f);
	/** A blow to the player: ducks and muffles the world; a severe one leaves the ears ringing. */
	void Impact(float Severity);
	void Landing(ESapienSurface Surface, float SpeedCms, float WaterDepthCm);
	/** Stops breathing and forgets strides and exertion, so nothing carries across a pause. */
	void SuspendBody();

	/** How often each cue has played, for the audio audit. */
	TMap<FName, int32> Played;
	int32 NumMissing() const;

protected:
	virtual bool DoesSupportWorldType(const EWorldType::Type Type) const override
	{
		return Type == EWorldType::Game || Type == EWorldType::PIE;
	}

private:
	struct FLoop
	{
		FName Name;
		float Volume = 0.f, Target = 0.f;
		bool bSpatial = false;
		float Reach = 0.f;
		FVector Location = FVector::ZeroVector;
	};
	struct FCreature
	{
		uint8 State = 0;
		float Health = 0.f, CallIn = 0.f, Stride = 0.f;
		FVector Last = FVector::ZeroVector;
	};

	UPROPERTY() TMap<FName, TObjectPtr<UAudioComponent>> LoopComponents;
	UPROPERTY() TArray<TObjectPtr<USoundWave>> Waves;   // keeps everything below alive
	UPROPERTY() TMap<int32, TObjectPtr<USoundAttenuation>> Attenuations;
	UPROPERTY() TObjectPtr<UReverbEffect> Reverb;

	TMap<FName, TArray<USoundWave*>> Bank;
	TMap<FName, int32> LastVariant;
	TMap<FName, FLoop> Loops;
	TMap<TWeakObjectPtr<ASapienEntityActor>, FCreature> Creatures;
	TMap<FName, float> Timers;
	TArray<TPair<float, TFunction<void()>>> Delayed;

	bool bUnderwater = false, bWasFalling = false;
	float SubmergedFor = 0.f, Stride = 0.f, FallSpeed = 0.f, ScanIn = 0.f, WetAround = 0.f;
	float ForestAround = 0.f, Exertion = 0.f, LastHealth = -1.f;
	bool bInWater = false;
	bool bSaidDeath = false;
	float Duck = 0.f, Tension = 0.f, BreathIn = 2.f;
	UPROPERTY() TObjectPtr<UAudioComponent> BreathVoice;
	void TickBreath(float DeltaTime, const ASapienCharacter& Player);

	USoundWave* Pick(FName Name);
	USoundAttenuation* Attenuation(float Reach);
	void Loop(FName Key, FName Sound, float Volume);
	void LoopAt(FName Key, FName Sound, const FVector& Location, float Volume, float Reach);
	bool Due(FName Key, float DeltaTime, float Min, float Max);
	void UpdateLoops(float DeltaTime);
	void TickAmbience(float DeltaTime, const ASapienCharacter& Player, const FSapienClock& Clock);
	void TickWater(float DeltaTime, const ASapienCharacter& Player);
	void TickBody(float DeltaTime, const ASapienCharacter& Player, const FSapienClock& Clock);
	void TickCreatures(float DeltaTime, const ASapienCharacter& Player);
};
