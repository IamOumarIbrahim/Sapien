#include "Audio/SapienAudioSubsystem.h"
#include "Misc/ConfigCacheIni.h"
#include "SapienCharacter.h"
#include "Entities/SapienEntityActor.h"
#include "Entities/SapienCampfireActor.h"
#include "World/SapienClockSubsystem.h"
#include "World/SapienWeatherFX.h"
#include "World/SapienTerrainGen.h"
#include "Lab/SapienModelLab.h"
#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundWave.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/ReverbEffect.h"
#include "EngineUtils.h"

static TAutoConsoleVariable<float> CVarVolume(TEXT("sapien.Audio.Volume"), 1.f, TEXT("Master volume of all Sapien sound."));

namespace
{
	namespace T = SapienTerrain;

	// Every sound the game uses. ArtSource/Audio/sounds.py lists the same names.
	const TCHAR* CueNames[] = {
		TEXT("bed_forest_day"), TEXT("bed_dawn"), TEXT("bed_night"), TEXT("bed_meadow"), TEXT("bed_wind_soft"), TEXT("bed_wind_high"),
		TEXT("bed_wind_trees"), TEXT("bed_coast"), TEXT("bed_rain"), TEXT("bed_rain_heavy"), TEXT("bed_cicadas"), TEXT("bed_underwater"),
		TEXT("river"), TEXT("waterfall"), TEXT("lake"), TEXT("surf"), TEXT("fire"), TEXT("thunder"), TEXT("quake"), TEXT("eruption"),
		TEXT("eruption_boom"), TEXT("flood"), TEXT("sandstorm"), TEXT("rockfall"), TEXT("branch_snap"), TEXT("tree_creak"),
		TEXT("bird_call"), TEXT("crow"), TEXT("raven"), TEXT("owl"), TEXT("eagle"), TEXT("gull"), TEXT("frog"), TEXT("wolf_howl"), TEXT("mammoth_far"),
		TEXT("boar_call"), TEXT("boar_hurt"), TEXT("deer_call"), TEXT("deer_alarm"), TEXT("goat_call"), TEXT("wolf_growl"), TEXT("wolf_yelp"),
		TEXT("dog_call"), TEXT("bear_call"), TEXT("bear_roar"), TEXT("lion_call"), TEXT("lion_roar"), TEXT("tiger_growl"), TEXT("hyena_call"),
		TEXT("goose_call"), TEXT("wings"), TEXT("hare_squeal"), TEXT("porcupine_call"), TEXT("croc_call"), TEXT("snake_hiss"),
		TEXT("crab_click"), TEXT("fish_splash"), TEXT("bees"), TEXT("flies"), TEXT("mosquito"),
		TEXT("step_grass"), TEXT("step_leaves"), TEXT("step_dirt"), TEXT("step_rock"), TEXT("step_sand"), TEXT("step_snow"), TEXT("step_water"),
		TEXT("swim_stroke"), TEXT("splash"), TEXT("surface_gasp"), TEXT("drown"), TEXT("bubbles"), TEXT("breath_hard"), TEXT("breath_tired"),
		TEXT("shiver"), TEXT("heartbeat"), TEXT("stomach"), TEXT("cough"), TEXT("yawn"), TEXT("grunt_jump"), TEXT("grunt_hurt"), TEXT("death"), TEXT("land"),
		TEXT("swing"), TEXT("hit_flesh"), TEXT("pickup"), TEXT("inventory"), TEXT("craft"), TEXT("fire_start"),
		TEXT("breath_calm"), TEXT("breath_jog"), TEXT("breath_cold"), TEXT("breath_thin"), TEXT("breath_hurt"), TEXT("breath_pant"), TEXT("breath_hold"),
		TEXT("chatter"), TEXT("ear_ring"), TEXT("tension"), TEXT("thunder_far"), TEXT("land_hard"), TEXT("land_soft"), TEXT("water_slap"),
		TEXT("eat_tear"), TEXT("eat_chew"), TEXT("swallow"), TEXT("water_scoop"), TEXT("drink_sip"), TEXT("water_drip") };

	/** Voice of one species. Reach in metres, seconds between idle calls. */
	struct FVoice
	{
		ESapienEntityType Type;
		const TCHAR *Idle, *Alarm, *Threat, *Attack, *Hurt, *Death;
		float Volume, Pitch, Reach, MinGap, MaxGap, Stride, StepVolume; // Stride in cm, 0 = silent feet
	};
#define V(T, I, A, H, K, U, D, Vol, Pit, Re, Lo, Hi, St, Sv) { ESapienEntityType::T, TEXT(I), TEXT(A), TEXT(H), TEXT(K), TEXT(U), TEXT(D), Vol, Pit, Re, Lo, Hi, St, Sv }
	const FVoice Voices[] = {
		V(Boar,          "boar_call",  "boar_hurt",  "boar_call",   "boar_hurt",   "boar_hurt",  "boar_hurt",  .8f, 0.85f, 40, 6, 18, 90, .35f),
		V(Deer,          "deer_call",  "deer_alarm", "deer_alarm",  "deer_alarm",  "deer_alarm", "deer_call",  .7f, 1.f,   60, 20, 60, 110, .3f),
		V(Wolf,          "wolf_growl", "wolf_yelp",  "wolf_growl",  "wolf_growl",  "wolf_yelp",  "wolf_yelp",  .8f, 0.95f, 40, 15, 45, 85, .2f),
		V(Dog,           "dog_call",   "dog_call",   "dog_call",    "wolf_growl",  "wolf_yelp",  "wolf_yelp",  .6f, 1.f,   40, 12, 35, 70, .15f),
		V(Ibex,          "goat_call",  "goat_call",  "goat_call",   "goat_call",   "goat_call",  "goat_call",  .7f, 0.85f, 60, 14, 40, 90, .3f),
		V(CaveBear,      "bear_call",  "bear_roar",  "bear_roar",   "bear_roar",   "bear_roar",  "bear_call",  1.f, 0.85f, 80, 9, 25, 120, .9f),
		V(Hare,          "",           "",           "",            "",            "hare_squeal","hare_squeal",.5f, 1.f,   25, 1, 2, 60, .08f),
		V(CaveHyena,     "hyena_call", "hyena_call", "hyena_call",  "hyena_call",  "wolf_yelp",  "hyena_call", .9f, 0.9f, 120, 14, 45, 90, .25f),
		V(CaveLion,      "lion_call",  "lion_roar",  "tiger_growl", "lion_roar",   "lion_roar",  "lion_call",  1.f, 0.92f,150, 18, 60, 110, .4f),
		V(SabertoothCat, "tiger_growl","lion_roar",  "tiger_growl", "lion_roar",   "lion_roar",  "tiger_growl",1.f, 0.85f,100, 14, 45, 110, .4f),
		V(Porcupine,     "porcupine_call","porcupine_call","porcupine_call","porcupine_call","porcupine_call","porcupine_call", .5f, 1.f, 20, 10, 30, 40, .1f),
		V(Goose,         "goose_call", "goose_call", "goose_call",  "goose_call",  "goose_call", "goose_call", .7f, 1.f,   90, 8, 30, 50, .1f),
		V(Crocodile,     "croc_call",  "croc_call",  "croc_call",   "croc_call",   "croc_call",  "croc_call",  .9f, 0.9f,  60, 30, 90, 100, .4f),
		V(Viper,         "snake_hiss", "snake_hiss", "snake_hiss",  "snake_hiss",  "snake_hiss", "snake_hiss", .6f, 1.f,   12, 8, 20, 0, 0),
		V(Crab,          "crab_click", "crab_click", "crab_click",  "crab_click",  "crab_click", "crab_click", .4f, 1.f,   10, 3, 9, 0, 0),
		V(Catfish,       "fish_splash","fish_splash","",            "",            "fish_splash","fish_splash",.6f, 1.f,   30, 20, 70, 0, 0),
		V(BullShark,     "",           "",           "fish_splash", "splash",      "splash",     "splash",     .9f, 0.8f,  50, 20, 60, 0, 0),
		V(Stingray,      "",           "",           "",            "fish_splash", "fish_splash","fish_splash",.5f, 0.8f,  20, 20, 60, 0, 0),
	};
#undef V

	struct FSpot { float Z = 0.f, Water = -BIG_NUMBER; const T::Vertex* V = nullptr; };

	FSpot Spot(const FVector& P)
	{
		const T::Grid& G = T::Get().Inner;
		const float u = FMath::Clamp((P.X * 0.01f - T::X0) / T::Step, 0.f, T::NX - 1.001f);
		const float v = FMath::Clamp((P.Y * 0.01f - T::Y0) / T::Step, 0.f, T::NY - 1.001f);
		FSpot S;
		S.V = &G.At(FMath::RoundToInt(u), FMath::RoundToInt(v));
		S.Z = S.V->H * 100.f;
		if (S.V->Water > T::NoWater) S.Water = S.V->Water * 100.f;
		return S;
	}
}

void USapienAudioSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	if (SapienLab::IsLab(&InWorld)) return; // no ambience in the model lab
	for (const TCHAR* Name : CueNames)
	{
		TArray<USoundWave*>& Variants = Bank.Add(FName(Name));
		for (int32 i = 0; i < 16; ++i)
		{
			const FString Path = FString::Printf(TEXT("/Game/Audio/SFX/S_%s_%d.S_%s_%d"), Name, i, Name, i);
			if (!FPackageName::DoesPackageExist(FPackageName::ObjectPathToPackageName(Path))) break;
			if (USoundWave* Wave = LoadObject<USoundWave>(nullptr, *Path))
			{
				Variants.Add(Wave);
				Waves.Add(Wave);
			}
		}
		if (Variants.IsEmpty()) UE_LOG(LogTemp, Warning, TEXT("Audio: no asset for %s"), Name);
	}
	Reverb = NewObject<UReverbEffect>(this);
	Reverb->Gain = 0.3f;
}

int32 USapienAudioSubsystem::NumMissing() const
{
	int32 N = 0;
	for (const auto& Pair : Bank) N += Pair.Value.IsEmpty();
	return N;
}

USoundWave* USapienAudioSubsystem::Pick(FName Name)
{
	const TArray<USoundWave*>* Variants = Bank.Find(Name);
	if (!Variants || Variants->IsEmpty()) return nullptr;
	int32 i = FMath::RandHelper(Variants->Num());
	int32& Last = LastVariant.FindOrAdd(Name, -1);
	if (i == Last) i = (i + 1) % Variants->Num(); // never the same take twice in a row
	Last = i;
	return (*Variants)[i];
}

USoundAttenuation* USapienAudioSubsystem::Attenuation(float Reach)
{
	TObjectPtr<USoundAttenuation>& A = Attenuations.FindOrAdd(FMath::RoundToInt(Reach));
	if (!A)
	{
		A = NewObject<USoundAttenuation>(this);
		FSoundAttenuationSettings& S = A->Attenuation;
		S.bAttenuate = true;
		S.bSpatialize = true;
		S.DistanceAlgorithm = EAttenuationDistanceModel::NaturalSound;
		S.dBAttenuationAtMax = -48.f;
		S.AttenuationShapeExtents = FVector(Reach * 0.04f);
		S.FalloffDistance = Reach;
		S.bAttenuateWithLPF = true;          // air swallows the highs of far sounds
		S.LPFRadiusMin = Reach * 0.15f;
		S.LPFRadiusMax = Reach;
		S.LPFFrequencyAtMax = 1800.f;
		S.bEnableOcclusion = true;           // hills and rocks muffle
		S.OcclusionLowPassFilterFrequency = 1400.f;
		S.OcclusionVolumeAttenuation = 0.6f;
		S.OcclusionInterpolationTime = 0.3f;
	}
	return A;
}

namespace { const TCHAR* AudioSection = TEXT("Sapien.Audio"); }

FSapienAudioSettings& FSapienAudioSettings::Get()
{
	static FSapienAudioSettings Settings = []()
	{
		FSapienAudioSettings S;
		GConfig->GetFloat(AudioSection, TEXT("Master"), S.Master, GGameUserSettingsIni);
		GConfig->GetFloat(AudioSection, TEXT("Ambience"), S.Ambience, GGameUserSettingsIni);
		GConfig->GetFloat(AudioSection, TEXT("Effects"), S.Effects, GGameUserSettingsIni);
		GConfig->GetBool(AudioSection, TEXT("Muted"), S.bMuted, GGameUserSettingsIni);
		return S;
	}();
	return Settings;
}

void FSapienAudioSettings::Save() const
{
	GConfig->SetFloat(AudioSection, TEXT("Master"), Master, GGameUserSettingsIni);
	GConfig->SetFloat(AudioSection, TEXT("Ambience"), Ambience, GGameUserSettingsIni);
	GConfig->SetFloat(AudioSection, TEXT("Effects"), Effects, GGameUserSettingsIni);
	GConfig->SetBool(AudioSection, TEXT("Muted"), bMuted, GGameUserSettingsIni);
	GConfig->Flush(false, GGameUserSettingsIni);
}

void USapienAudioSubsystem::Cue(const UObject* Context, FName Name, float Volume)
{
	const UWorld* World = Context ? Context->GetWorld() : nullptr;
	if (USapienAudioSubsystem* Audio = World ? World->GetSubsystem<USapienAudioSubsystem>() : nullptr)
	{
		Audio->Play2D(Name, Volume, FMath::FRandRange(0.95f, 1.05f));
	}
}

UAudioComponent* USapienAudioSubsystem::Play2D(FName Name, float Volume, float Pitch)
{
	USoundWave* Wave = Pick(Name);
	const bool bOwn = Name == TEXT("ear_ring") || Name == TEXT("grunt_hurt") || Name == TEXT("death") || Name.ToString().StartsWith(TEXT("breath"));
	const float Gain = Volume * CVarVolume.GetValueOnGameThread() * FSapienAudioSettings::Get().EffectsGain() * (bOwn ? 1.f : 1.f - 0.6f * FMath::Min(Duck, 1.f));
	if (!Wave || Gain <= 0.f) return nullptr;
	++Played.FindOrAdd(Name);
	UAudioComponent* C = UGameplayStatics::SpawnSound2D(this, Wave, Gain, Pitch);
	if (C && !bOwn && (bUnderwater || Duck > 0.15f))
	{
		C->SetLowPassFilterEnabled(true);
		C->SetLowPassFilterFrequency(900.f);
	}
	return C;
}

void USapienAudioSubsystem::Impact(float Severity)
{
	Duck = FMath::Max(Duck, Severity * 1.6f);
	if (Severity > 0.45f) Play2D(TEXT("ear_ring"), 0.25f + 0.35f * Severity);
}

void USapienAudioSubsystem::Landing(ESapienSurface Surface, float Speed, float Depth)
{
	const float Hard = FMath::Clamp(Speed / 1200.f, 0.25f, 1.f);
	const float Pitch = FMath::FRandRange(0.92f, 1.08f);
	switch (Surface)
	{
	case ESapienSurface::Water:
		Play2D(TEXT("splash"), Hard, Pitch);
		if (Speed > 1300.f) Play2D(TEXT("water_slap"), Hard, Pitch);
		break;
	case ESapienSurface::Snow:
	case ESapienSurface::Mud:
		Play2D(TEXT("land_soft"), Hard, Pitch);
		break;
	case ESapienSurface::Rock:
	case ESapienSurface::Dirt:
		Play2D(TEXT("land"), Hard * 0.8f, Pitch);
		if (Speed > 800.f) Play2D(TEXT("land_hard"), Hard, Pitch);
		break;
	default:
		Play2D(TEXT("land"), Hard * 0.7f, Pitch * 0.92f);
		if (Speed > 1100.f) Play2D(TEXT("land_soft"), Hard * 0.6f, Pitch);
		break;
	}
}

void USapienAudioSubsystem::SuspendBody()
{
	if (BreathVoice) BreathVoice->Stop();
	Stride = Exertion = 0.f;
	BreathIn = 2.f;
	bWasFalling = false;
}

void USapienAudioSubsystem::PlayAt(FName Name, const FVector& Location, float Volume, float Reach, float Pitch)
{
	USoundWave* Wave = Pick(Name);
	const float Gain = Volume * CVarVolume.GetValueOnGameThread() * FSapienAudioSettings::Get().EffectsGain();
	if (!Wave || Gain <= 0.f) return;
	++Played.FindOrAdd(Name);
	UAudioComponent* C = UGameplayStatics::SpawnSoundAtLocation(this, Wave, Location, FRotator::ZeroRotator,
		Gain, Pitch, 0.f, Attenuation(Reach));
	if (C && bUnderwater)
	{
		C->SetLowPassFilterEnabled(true);
		C->SetLowPassFilterFrequency(600.f);
	}
}

void USapienAudioSubsystem::Loop(FName Key, FName Sound, float Volume)
{
	FLoop& L = Loops.FindOrAdd(Key);
	L.Name = Sound;
	L.Target = Volume;
}

void USapienAudioSubsystem::LoopAt(FName Key, FName Sound, const FVector& Location, float Volume, float Reach)
{
	FLoop& L = Loops.FindOrAdd(Key);
	L.Name = Sound;
	L.Target = Volume;
	L.bSpatial = true;
	L.Location = Location;
	L.Reach = Reach;
}

/** Fades every loop towards its target; a loop that reaches silence is stopped and freed. */
void USapienAudioSubsystem::UpdateLoops(float DeltaTime)
{
	const float Master = CVarVolume.GetValueOnGameThread() * FSapienAudioSettings::Get().AmbienceGain();
	for (auto& Pair : Loops)
	{
		FLoop& L = Pair.Value;
		L.Volume = FMath::FInterpTo(L.Volume, L.Target, DeltaTime, 1.5f);
		TObjectPtr<UAudioComponent>& C = LoopComponents.FindOrAdd(Pair.Key);
		if (L.Volume < 0.004f && L.Target <= 0.f)
		{
			if (C) { C->Stop(); C->DestroyComponent(); C = nullptr; }
			continue;
		}
		if (!C)
		{
			USoundWave* Wave = L.Volume * Master >= 0.004f ? Pick(L.Name) : nullptr;
			if (!Wave) continue;
			const float Start = FMath::FRandRange(0.f, FMath::Max(0.f, Wave->Duration - 1.f));
			C = L.bSpatial
				? UGameplayStatics::SpawnSoundAtLocation(this, Wave, L.Location, FRotator::ZeroRotator, 0.001f, 1.f, Start, Attenuation(L.Reach), nullptr, false)
				: UGameplayStatics::SpawnSound2D(this, Wave, 0.001f, 1.f, Start, nullptr, false, false);
			if (!C) continue;
			++Played.FindOrAdd(L.Name);
		}
		const bool bInner = L.Name == TEXT("heartbeat") || L.Name == TEXT("tension");
		C->SetVolumeMultiplier(FMath::Max(0.001f, L.Volume * Master * (bInner ? 1.f : 1.f - 0.7f * FMath::Min(Duck, 1.f))));
		if (L.bSpatial) C->SetWorldLocation(L.Location);
		// Under water everything from above is muffled.
		const bool bMuffle = (bUnderwater && L.Name != TEXT("bed_underwater") && !bInner) || (Duck > 0.15f && !bInner);
		C->SetLowPassFilterEnabled(bMuffle);
		if (bMuffle) C->SetLowPassFilterFrequency(bUnderwater ? 500.f : 700.f);
	}
}

/** True once every random interval of Min to Max seconds. */
bool USapienAudioSubsystem::Due(FName Key, float DeltaTime, float Min, float Max)
{
	float* Left = Timers.Find(Key);
	if (!Left)
	{
		Timers.Add(Key, FMath::FRandRange(Min, Max) * 0.5f);
		return false;
	}
	*Left -= DeltaTime;
	if (*Left > 0.f) return false;
	*Left = FMath::FRandRange(Min, Max);
	return true;
}

void USapienAudioSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	const ASapienCharacter* Player = Cast<ASapienCharacter>(UGameplayStatics::GetPlayerPawn(this, 0));
	const USapienClockSubsystem* ClockSub = GetWorld()->GetSubsystem<USapienClockSubsystem>();
	if (!Player || !ClockSub || Bank.IsEmpty()) return;

	for (int32 i = Delayed.Num() - 1; i >= 0; --i)
	{
		if ((Delayed[i].Key -= DeltaTime) <= 0.f)
		{
			Delayed[i].Value();
			Delayed.RemoveAt(i);
		}
	}
	Duck = FMath::Max(0.f, Duck - 0.45f * DeltaTime);
	TickWater(DeltaTime, *Player);
	TickAmbience(DeltaTime, *Player, ClockSub->Clock);
	TickBody(DeltaTime, *Player, ClockSub->Clock);
	TickCreatures(DeltaTime, *Player);
	UpdateLoops(DeltaTime);
}

/** River, waterfall, lake and surf follow the nearest water of each kind; also wading, swimming and diving. */
void USapienAudioSubsystem::TickWater(float DeltaTime, const ASapienCharacter& Player)
{
	const FVector Here = Player.GetActorLocation();
	const float Feet = Here.Z - Player.GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	const UCameraComponent* Camera = Player.GetFirstPersonCameraComponent();
	const FVector Eye = Camera ? Camera->GetComponentLocation() : Here;
	const FSpot Under = Spot(Here);
	const float Depth = Under.Water - Feet;

	const bool bNowUnder = Spot(Eye).Water > Eye.Z;
	const bool bNowIn = Depth > 15.f;
	if (bNowIn && !bInWater && (bWasFalling || Player.GetVelocity().Size() > 450.f)) Play2D(TEXT("splash"), 0.8f);
	bInWater = bNowIn;
	if (bNowUnder != bUnderwater)
	{
		bUnderwater = bNowUnder;
		if (bNowUnder) Play2D(TEXT("splash"), 0.5f, 0.8f);
		else if (SubmergedFor > 3.f) Play2D(TEXT("surface_gasp"), FMath::Clamp(SubmergedFor / 10.f, 0.4f, 1.f));
	}
	SubmergedFor = bUnderwater ? SubmergedFor + DeltaTime : 0.f;
	Loop(TEXT("Underwater"), TEXT("bed_underwater"), bUnderwater ? 0.7f : 0.f);
	if (bUnderwater && Due(TEXT("Bubbles"), DeltaTime, 2.f, 5.f)) Play2D(TEXT("bubbles"), 0.45f);
	if (bUnderwater && (SubmergedFor > 25.f || Player.OxygenBar < 25.f) && Due(TEXT("Drown"), DeltaTime, 4.f, 6.f)) Play2D(TEXT("drown"), 0.8f);
	// Deep water is swum: strokes instead of steps.
	if (Depth > 130.f && !Player.IsFlyModeEnabled() && Player.GetVelocity().Size2D() > 30.f && Due(TEXT("Stroke"), DeltaTime, 0.8f, 1.2f))
	{
		Play2D(TEXT("swim_stroke"), bUnderwater ? 0.4f : 0.7f, FMath::FRandRange(0.92f, 1.08f));
	}

	if ((ScanIn -= DeltaTime) > 0.f) return;
	ScanIn = 0.4f;
	const T::Grid& G = T::Get().Inner;
	const int32 Ci = FMath::RoundToInt((Here.X * 0.01f - T::X0) / T::Step), Cj = FMath::RoundToInt((Here.Y * 0.01f - T::Y0) / T::Step);
	enum { River, Lake, Surf, Kinds };
	float Best[Kinds] = { MAX_flt, MAX_flt, MAX_flt };
	FVector At[Kinds];
	int32 Wet = 0;
	constexpr int32 R = 56, Skip = 4; // 70 m every 5 m
	for (int32 j = FMath::Max(1, Cj - R); j <= FMath::Min(G.D - 2, Cj + R); j += Skip)
	{
		for (int32 i = FMath::Max(1, Ci - R); i <= FMath::Min(G.W - 2, Ci + R); i += Skip)
		{
			const T::Vertex& Cell = G.At(i, j);
			if (Cell.Water <= T::NoWater || Cell.Water <= Cell.H + 0.05f || Cell.Ice > 0.5f) continue;
			const FVector P((G.MinX + i * G.Cell) * 100.f, (G.MinY + j * G.Cell) * 100.f, Cell.Water * 100.f);
			float Slope = 0.f;
			for (const T::Vertex* N : { &G.At(i - 1, j), &G.At(i + 1, j), &G.At(i, j - 1), &G.At(i, j + 1) })
			{
				if (N->Water > T::NoWater) Slope = FMath::Max(Slope, FMath::Abs(N->Water - Cell.Water));
			}
			const int32 Kind = Cell.Water < 0.15f ? Surf : Slope > 0.004f ? River : Lake;
			const float D = FVector::DistSquared(P, Here);
			Wet += D < FMath::Square(2000.f);
			if (D < Best[Kind]) { Best[Kind] = D; At[Kind] = P; }
		}
	}
	WetAround = FMath::Clamp(Wet / 12.f, 0.f, 1.f);
	auto Emit = [&](int32 Kind, const TCHAR* Key, float Volume, float Reach)
	{
		if (Best[Kind] < MAX_flt) LoopAt(Key, Key, At[Kind], Volume, Reach);
		else if (FLoop* L = Loops.Find(Key)) L->Target = 0.f;
	};
	Emit(River, TEXT("river"), 0.8f, 4500.f);
	Emit(Lake, TEXT("lake"), 0.45f, 2500.f);
	Emit(Surf, TEXT("surf"), 1.f, 9000.f);

	// The one waterfall, at the foot of the escarpment.
	const FVector Fall(-14250.f, 2500.f, 800.f);
	if (FVector::Dist(Here, Fall) < 20000.f) LoopAt(TEXT("waterfall"), TEXT("waterfall"), Fall, 1.f, 16000.f);
	else if (FLoop* L = Loops.Find(TEXT("waterfall"))) L->Target = 0.f;
}

/** Beds by biome, hour, season and weather; distant life; weather and world events; campfires. */
void USapienAudioSubsystem::TickAmbience(float DeltaTime, const ASapienCharacter& Player, const FSapienClock& Clock)
{
	const FVector Here = Player.GetActorLocation();
	const float Metres = Here.X * 0.01f;
	const T::Climate Climate = T::ClimateAt(Metres, Here.Y * 0.01f);
	const float Highland = FMath::Max((1.f - FMath::SmoothStep(-260.f, -140.f, Metres)) * (1.f - Climate.Desert), Climate.Snow);
	const float Coast = (1.f - FMath::SmoothStep(40.f, 230.f, T::LandDistance(Metres, Here.Y * 0.01f))) * (1.f - 0.5f * Highland);
	const float Temperate = FMath::Clamp(1.f - Highland - Coast, 0.f, 1.f);
	const float Altitude = FMath::Clamp((Here.Z - 1500.f) / 4000.f, 0.f, 1.f);

	float Forest = 0.f;
	for (int32 k = 0; k < 9; ++k)
	{
		Forest += Spot(Here + FVector((k % 3 - 1) * 1500.f, (k / 3 - 1) * 1500.f, 0.f)).V->Forest;
	}
	ForestAround = Forest / 9.f;

	const double Hour = Clock.GetGameHour();
	const float Dawn = FMath::Max(0.f, 1.f - FMath::Abs(Hour - 6.5) / 1.8);
	const float Day = FMath::SmoothStep(6.5, 8.5, Hour) * (1.f - FMath::SmoothStep(16.5, 19.0, Hour));
	const float Night = FMath::Max(FMath::SmoothStep(18.0, 20.0, Hour), 1.f - FMath::SmoothStep(4.5, 6.0, Hour));
	const bool bWinter = Clock.GetSeason() == ESapienSeason::Winter;
	const bool bRain = Clock.Weather == EWeatherType::Rain;
	const bool bSnow = Clock.Weather == EWeatherType::Snow || Clock.CurrentEvent == ESapienEvent::Snowstorm;
	const ESapienEvent Event = Clock.CurrentEvent;
	const bool bEclipse = Event == ESapienEvent::SolarEclipse;
	const bool bViolent = Event == ESapienEvent::VolcanoEruption || Event == ESapienEvent::Earthquake || Event == ESapienEvent::Sandstorm;
	// Animals hush in rain, snow, fog and during disasters.
	const float Life = (bViolent ? 0.f : 1.f) * (bRain ? 0.25f : bSnow ? 0.15f : Clock.Weather == EWeatherType::Foggy ? 0.6f : 1.f) * (bWinter ? 0.4f : 1.f);
	const float Hush = (1.f - 0.8f * Tension) * (Player.HealthBar < 30.f ? 0.35f : 1.f);
	const float Birds = Life * Hush * (bEclipse ? 0.f : 1.f);
	const float Dark = bEclipse ? 1.f : Night; // a solar eclipse fools the crickets

	Loop(TEXT("Dawn"), TEXT("bed_dawn"), Dawn * Birds * (0.35f + 0.5f * ForestAround) * (1.f - 0.6f * Coast));
	Loop(TEXT("ForestDay"), TEXT("bed_forest_day"), Day * Birds * FMath::Clamp(ForestAround * 1.4f, 0.f, 1.f) * 0.7f);
	Loop(TEXT("Meadow"), TEXT("bed_meadow"), Day * Birds * (1.f - ForestAround) * (Temperate + 0.3f * Highland) * 0.45f * (bWinter ? 0.f : 1.f));
	Loop(TEXT("Night"), TEXT("bed_night"), Dark * Life * Hush * (1.f - 0.8f * Highland) * (bWinter ? 0.1f : 0.65f));
	Loop(TEXT("Cicadas"), TEXT("bed_cicadas"), Day * Birds * (Event == ESapienEvent::Drought ? 0.8f : FMath::Max(Coast * 0.3f, Climate.Desert * 0.55f)));

	const float Storm = bSnow && Event == ESapienEvent::Snowstorm ? 1.f : bSnow ? 0.6f : bRain ? 0.35f : Clock.Weather == EWeatherType::Cloudy ? 0.2f : 0.f;
	const float Gust = 0.85f + 0.15f * FMath::Sin(GetWorld()->GetTimeSeconds() * 0.31f) * FMath::Sin(GetWorld()->GetTimeSeconds() * 0.13f);
	Loop(TEXT("WindSoft"), TEXT("bed_wind_soft"), (0.25f + 0.2f * Temperate + 0.2f * Coast + Storm * 0.3f) * Gust);
	Loop(TEXT("WindHigh"), TEXT("bed_wind_high"), FMath::Clamp(Highland * 0.35f + Altitude * 0.6f + Storm * Highland + 0.35f * Climate.Desert + (bSnow ? Storm * 0.7f : 0.f), 0.f, 1.f) * Gust);
	Loop(TEXT("WindTrees"), TEXT("bed_wind_trees"), ForestAround * (0.3f + Storm * 0.6f) * Gust);
	Loop(TEXT("Coast"), TEXT("bed_coast"), Coast * (Clock.GetTideLevel() > 10.f ? 0.6f : 0.45f));
	Loop(TEXT("Rain"), TEXT("bed_rain"), bRain ? 0.8f * (1.f - 0.8f * Climate.Snow) : 0.f);
	Loop(TEXT("RainHeavy"), TEXT("bed_rain_heavy"), bRain && !Clock.IsDay() ? 0.45f : Event == ESapienEvent::Flood ? 0.6f : 0.f);
	Loop(TEXT("Quake"), TEXT("quake"), Event == ESapienEvent::Earthquake ? 1.f : 0.f);
	Loop(TEXT("Flood"), TEXT("flood"), Event == ESapienEvent::Flood ? 0.8f * (0.3f + 0.7f * WetAround) : 0.f);
	Loop(TEXT("Sandstorm"), TEXT("sandstorm"), Event == ESapienEvent::Sandstorm ? 0.6f + 0.4f * Climate.Desert : 0.f);
	const FVector Volcano(-46800.f, 11200.f, 5000.f);
	const float NearVolcano = FMath::Clamp(1.f - FVector::Dist(Here, Volcano) / 100000.f, 0.25f, 1.f);
	Loop(TEXT("Eruption"), TEXT("eruption"), Event == ESapienEvent::VolcanoEruption ? NearVolcano : 0.f);

	if (Event == ESapienEvent::VolcanoEruption && Due(TEXT("Boom"), DeltaTime, 6.f, 16.f)) {
		Play2D(TEXT("eruption_boom"), NearVolcano, FMath::FRandRange(0.8f, 1.f));
		Play2D(TEXT("eruption_boom"), NearVolcano, 0.45f); // the same blast an octave down: felt more than heard
	}
	if ((Event == ESapienEvent::Earthquake && Due(TEXT("Slide"), DeltaTime, 3.f, 7.f)) ||
		(Highland > 0.5f && Due(TEXT("Rockfall"), DeltaTime, 70.f, 180.f)))
	{
		PlayAt(TEXT("rockfall"), Here + FVector(FMath::VRand().GetSafeNormal2D()) * FMath::FRandRange(1500.f, 5000.f), 0.8f, 12000.f);
	}
	// Lightning first, thunder later: the delay grows with distance.
	if (bRain && Due(TEXT("Thunder"), DeltaTime, 18.f, 60.f))
	{
		const float Far = FMath::FRand();
		const float Distance = 25000.f + Far * 135000.f;
		ASapienWeatherFX::Flash(GetWorld(), 1.f - 0.6f * Far, Distance);
		Delayed.Emplace(Distance / 34300.f, /* speed of sound */ [this, Far] { Play2D(Far < 0.45f ? TEXT("thunder") : TEXT("thunder_far"), 1.f - 0.45f * Far, FMath::FRandRange(0.88f, 1.06f)); });
	}

	// Single calls from somewhere out there. Each has a place, a direction and a distance.
	auto Distant = [&](const TCHAR* Sound, float Chance, float Min, float Max, float Near, float Far, float Height, float Volume)
	{
		if (Chance > 0.05f && Due(Sound, DeltaTime, Min / Chance, Max / Chance))
		{
			const float Angle = FMath::FRandRange(0.f, 2.f * PI);
			const FVector Off(FMath::Cos(Angle), FMath::Sin(Angle), 0.f);
			PlayAt(Sound, Here + Off * FMath::FRandRange(Near, Far) + FVector(0, 0, Height), Volume, Far * 1.6f, FMath::FRandRange(0.93f, 1.07f));
		}
	};
	const float Daylight = FMath::Max(Day, Dawn);
	Distant(TEXT("bird_call"), Birds * Daylight * (0.3f + ForestAround), 3.f, 9.f, 800.f, 3000.f, 600.f, 0.6f);
	Distant(TEXT("crow"), Birds * Daylight, 25.f, 70.f, 1500.f, 6000.f, 900.f, 0.6f);
	Distant(TEXT("raven"), Birds * Daylight * Highland, 20.f, 50.f, 1500.f, 6000.f, 1200.f, 0.7f);
	Distant(TEXT("eagle"), Birds * Day * (Highland + 0.3f * Coast), 45.f, 120.f, 3000.f, 9000.f, 4000.f, 0.8f);
	Distant(TEXT("gull"), Birds * Daylight * Coast, 4.f, 14.f, 1000.f, 5000.f, 900.f, 0.6f);
	Distant(TEXT("owl"), Life * Night * (0.3f + ForestAround), 14.f, 40.f, 1500.f, 5000.f, 600.f, 0.8f);
	Distant(TEXT("frog"), Life * (Night + (bRain ? 1.f : 0.f)) * WetAround, 1.5f, 5.f, 500.f, 2500.f, 0.f, 0.55f);
	Distant(TEXT("wolf_howl"), Dark * (1.f - 0.5f * Coast) * (Clock.GetMoonPhase() == ESapienMoonPhase::FullMoon ? 2.f : 1.f), 40.f, 110.f, 8000.f, 25000.f, 300.f, 1.f);
	Distant(TEXT("mammoth_far"), Life * (Highland + 0.4f * Temperate), 120.f, 300.f, 10000.f, 25000.f, 300.f, 0.9f);
	Distant(TEXT("branch_snap"), ForestAround * (0.5f + Night), 30.f, 90.f, 700.f, 2000.f, 0.f, 0.7f);
	Distant(TEXT("tree_creak"), ForestAround * (0.3f + Storm), 18.f, 50.f, 500.f, 2000.f, 500.f, 0.5f);

	// Campfires, the two nearest.
	int32 Fires = 0;
	for (TActorIterator<ASapienCampfireActor> It(GetWorld()); It && Fires < 2; ++It)
	{
		if (FVector::Dist(Here, It->GetActorLocation()) < 4000.f)
		{
			LoopAt(Fires ? TEXT("Fire1") : TEXT("Fire0"), TEXT("fire"), It->GetActorLocation() + FVector(0, 0, 40), 0.9f, 1800.f);
			++Fires;
		}
	}

	if (Due(TEXT("Reverb"), DeltaTime, 1.f, 1.f))
	{
		Reverb->DecayTime = 0.8f + 2.4f * Highland + 0.5f * ForestAround;
		Reverb->LateGain = 0.2f + 0.5f * Highland + 0.3f * ForestAround;
		Reverb->ReflectionsGain = 0.02f + 0.1f * Highland;
		Reverb->LateDelay = 0.011f + 0.06f * Highland; // rock walls answer late
		UGameplayStatics::ActivateReverbEffect(this, Reverb, TEXT("Land"), 0.f, 0.12f + 0.3f * Highland + 0.1f * ForestAround, 1.f);
	}
}

/** Footsteps, jumps, breathing and everything the body says about hunger, cold, pain and fear. */
void USapienAudioSubsystem::TickBody(float DeltaTime, const ASapienCharacter& Player, const FSapienClock& Clock)
{
	const UCharacterMovementComponent* Move = Player.GetCharacterMovement();
	const bool bFly = Player.IsFlyModeEnabled();
	const bool bFalling = !bFly && Move->IsFalling();
	const float Speed = bFly ? 0.f : Player.GetVelocity().Size2D();
	const float Feet = Player.GetActorLocation().Z - Player.GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	const FSpot Under = Spot(Player.GetActorLocation());
	const float Depth = Under.Water - Feet;

	// Surface underfoot.
	static const TCHAR* StepNames[] = { TEXT("step_rock"), TEXT("step_dirt"), TEXT("step_grass"), TEXT("step_leaves"), TEXT("step_sand"), TEXT("step_snow"), TEXT("step_dirt"), TEXT("step_water") };
	const FName Step = Depth > 8.f ? FName(TEXT("step_water")) : FName(StepNames[static_cast<int32>(Player.SurfaceBelow())]);

	if (bFalling)
	{
		bWasFalling = true;
		FallSpeed = -Player.GetVelocity().Z;
		if (FallSpeed > 1300.f && Due(TEXT("FallYell"), DeltaTime, 2.f, 2.f)) Play2D(TEXT("grunt_hurt"), 0.7f);
	}
	else if (bWasFalling)
	{
		bWasFalling = false; // the landing itself is sounded by the character's impact
	}
	else if (Speed > 20.f && Depth <= 130.f && !Player.bDead && Move->IsMovingOnGround())
	{
		const bool bCrouch = Player.bIsCrouched;
		Stride += Speed * DeltaTime;
		if (Stride > (bCrouch ? 90.f : Speed > 350.f ? 210.f : 150.f))
		{
			Stride = 0.f;
			const float Loud = bCrouch ? 0.18f : Speed > 350.f ? 0.75f : 0.45f;
			Play2D(Step, Loud, FMath::FRandRange(0.9f, 1.1f));
			// Forest floor now and then gives a dry crack.
			if (Step == TEXT("step_leaves") && !bCrouch && FMath::FRand() < 0.06f) Play2D(TEXT("branch_snap"), 0.35f);
		}
	}

	const float Health = Player.HealthBar / FMath::Max(1.f, Player.MaxHealthBar);
	if (Player.bDead)
	{
		Loop(TEXT("Heart"), TEXT("heartbeat"), 0.f);
		Loop(TEXT("Tension"), TEXT("tension"), 0.f);
		if (!bSaidDeath)
		{
			bSaidDeath = true;
			SuspendBody();
			Play2D(TEXT("death"), 1.f);
		}
		return;
	}
	const float Fear = Player.SanityBar <= 15.f ? 0.5f : 0.f;
	const float Choke = bUnderwater && (SubmergedFor > 15.f || Player.OxygenBar < 40.f) ? 0.9f : 0.f;
	Loop(TEXT("Heart"), TEXT("heartbeat"), FMath::Max(FMath::Max3(Health < 0.35f ? 0.95f * (1.f - Health) : 0.f, Fear, Choke), 0.55f * Tension));
	Loop(TEXT("Tension"), TEXT("tension"), 0.6f * Tension);
	TickBreath(DeltaTime, Player);

	if (LastHealth >= 0.f)
	{
		const float Lost = LastHealth - Player.HealthBar;
		if (Lost > 2.f) Play2D(TEXT("grunt_hurt"), FMath::Clamp(0.5f + Lost / 40.f, 0.5f, 1.f), FMath::FRandRange(0.92f, 1.08f));
		else if (Lost > 0.03f && Due(TEXT("Ache"), DeltaTime, 1.f, 3.f)) Play2D(TEXT("grunt_hurt"), 0.3f);
	}
	LastHealth = Player.HealthBar;

	if (Player.FoodBar < 30.f && Due(TEXT("Stomach"), DeltaTime, 18.f, 45.f)) Play2D(TEXT("stomach"), 0.6f);
	if ((Player.ThirstBar < 25.f || Player.GutHealthBar <= 40.f) && !bUnderwater && Due(TEXT("Cough"), DeltaTime, 14.f, 35.f)) Play2D(TEXT("cough"), 0.55f);
	if (Player.FatigueBar <= 25.f && !bUnderwater && Exertion < 0.3f && Due(TEXT("Yawn"), DeltaTime, 30.f, 70.f)) Play2D(TEXT("yawn"), 0.6f);
	if (!bUnderwater && Player.ShiverAmount > 0.1f)
	{
		const float Gap = FMath::Lerp(9.f, 3.f, Player.ShiverAmount);
		if (Due(TEXT("Shiver"), DeltaTime, Gap, Gap * 1.6f)) Play2D(TEXT("shiver"), 0.4f + 0.4f * Player.ShiverAmount, FMath::FRandRange(0.93f, 1.07f));
		if (Player.ShiverAmount > 0.3f && Due(TEXT("Chatter"), DeltaTime, Gap * 0.8f, Gap * 1.4f)) Play2D(TEXT("chatter"), 0.3f + 0.4f * Player.ShiverAmount, FMath::FRandRange(0.92f, 1.1f));
	}
	// A mind near breaking hears things that are not there.
	if (Player.SanityBar <= 25.f && Due(TEXT("Phantom"), DeltaTime, 12.f, 30.f))
	{
		const FName Phantom = FMath::RandBool() ? TEXT("branch_snap") : TEXT("wolf_growl");
		const FVector Behind = -Player.GetActorForwardVector().RotateAngleAxis(FMath::FRandRange(-60.f, 60.f), FVector::UpVector);
		PlayAt(Phantom, Player.GetActorLocation() + Behind * 400.f, 0.5f, 1500.f);
	}
}

/** One breath at a time, its kind and pace set by the state of the body. */
void USapienAudioSubsystem::TickBreath(float DeltaTime, const ASapienCharacter& Player)
{
	const float Speed = Player.IsFlyModeEnabled() ? 0.f : Player.GetVelocity().Size2D();
	// Stamina lost to attacks is not running: it must not start the running breath.
	const float Winded = 1.f - (Player.StaminaBar + Player.AttackStaminaDebt) / FMath::Max(1.f, Player.MaxStaminaBar);
	const float Want = FMath::Clamp(FMath::Max(Winded, Speed > 350.f ? 0.6f : 0.f), 0.f, 1.f);
	Exertion = FMath::FInterpTo(Exertion, Want, DeltaTime, Want > Exertion ? 0.8f : 0.25f);
	if (bUnderwater || (BreathIn -= DeltaTime) > 0.f) return;

	const float Health = Player.HealthBar / FMath::Max(1.f, Player.MaxHealthBar);
	const TCHAR* Sound = TEXT("breath_calm");
	float Gap = 4.2f, Volume = 0.1f;
	if (Player.bIsCrouched && Tension > 0.45f) { Sound = TEXT("breath_hold"); Gap = 6.5f; Volume = 0.18f; }
	else if (Exertion > 0.65f) { Sound = TEXT("breath_hard"); Gap = 1.35f; Volume = 0.55f; }
	else if (Player.ShiverAmount > 0.25f) { Sound = TEXT("breath_cold"); Gap = 2.6f; Volume = 0.45f; }
	else if (Health < 0.35f) { Sound = TEXT("breath_hurt"); Gap = 2.1f; Volume = 0.5f; }
	else if (Player.Altitude > 0.45f) { Sound = TEXT("breath_thin"); Gap = 2.3f; Volume = 0.45f; }
	else if (Player.HeatAmount > 0.25f) { Sound = TEXT("breath_pant"); Gap = 1.5f; Volume = 0.45f; }
	else if (Player.FatigueBar <= 25.f) { Sound = TEXT("breath_tired"); Gap = 3.f; Volume = 0.35f; }
	else if (Exertion > 0.25f) { Sound = TEXT("breath_jog"); Gap = 2.1f; Volume = 0.3f; }
	BreathVoice = Play2D(Sound, Volume * FMath::FRandRange(0.85f, 1.15f), FMath::FRandRange(0.93f, 1.08f));
	BreathIn = Gap * FMath::FRandRange(0.85f, 1.2f);
}

/** Voices and feet of the animals near the player, driven by what each one is doing. */
void USapienAudioSubsystem::TickCreatures(float DeltaTime, const ASapienCharacter& Player)
{
	const FVector Ear = Player.GetActorLocation();
	int32 Swarms = 0;
	float Stalk = 0.f;
	for (TActorIterator<ASapienEntityActor> It(GetWorld()); It; ++It)
	{
		ASapienEntityActor* A = *It;
		if (A->IsAlive() && A->IsDangerous() && A->bHasHealth)
		{
			// A hunter closing in counts fully; one merely nearby only unsettles.
			const float Near = 1.f - FMath::Clamp((FVector::Dist(A->GetActorLocation(), Ear) - 600.f) / 2400.f, 0.f, 1.f);
			const bool bHunting = A->GetState() == ESapienCreatureState::Chase || A->GetState() == ESapienCreatureState::Attack;
			Stalk = FMath::Max(Stalk, Near * (bHunting ? 1.f : 0.5f));
		}
		const FVector At = A->GetActorLocation();
		const float Dist = FVector::Dist(At, Ear);
		const ESapienEntityType Type = A->GetType();

		if (Type == ESapienEntityType::Bees || Type == ESapienEntityType::FliesAndMaggots || Type == ESapienEntityType::MosquitoesAndTicks)
		{
			// The swarm hides itself when it is not its hour.
			if (Dist < 2500.f && Swarms < 3 && A->IsSwarmOut())
			{
				const FName Sound = Type == ESapienEntityType::Bees ? TEXT("bees") : Type == ESapienEntityType::FliesAndMaggots ? TEXT("flies") : TEXT("mosquito");
				LoopAt(*FString::Printf(TEXT("Swarm%d"), Swarms++), Sound, At, 0.7f, Type == ESapienEntityType::Bees ? 1500.f : 600.f);
			}
			continue;
		}

		const FVoice* Voice = nullptr;
		for (const FVoice& V : Voices) if (V.Type == Type) { Voice = &V; break; }
		if (!Voice) continue;

		FCreature* C = Creatures.Find(A);
		if (!C)
		{
			FCreature New;
			New.State = static_cast<uint8>(A->GetState());
			New.Health = A->Health;
			New.Last = At;
			New.CallIn = FMath::FRandRange(0.f, Voice->MaxGap);
			Creatures.Add(A, New);
			continue;
		}
		const float Reach = Voice->Reach * 100.f;
		const bool bHear = Dist < Reach;
		auto Say = [&](const TCHAR* Sound, float Volume)
		{
			if (bHear && *Sound) PlayAt(Sound, At, Voice->Volume * Volume, Reach, Voice->Pitch * FMath::FRandRange(0.93f, 1.07f));
		};

		const ESapienCreatureState State = A->GetState();
		const ESapienCreatureState Before = static_cast<ESapienCreatureState>(C->State);
		if (State == ESapienCreatureState::Dead && Before != State) Say(Voice->Death, 1.f);
		else if (A->Health < C->Health)
		{
			Say(Voice->Hurt, 1.f);
			if (bHear) PlayAt(TEXT("hit_flesh"), At, 0.9f, 2000.f);
		}
		else if (State != Before)
		{
			// A herd flees together; only some of them cry out.
			if (State == ESapienCreatureState::Flee && FMath::FRand() < 0.4f)
			{
				Say(Voice->Alarm, 1.f);
				if (Type == ESapienEntityType::Goose && bHear) PlayAt(TEXT("wings"), At, 0.8f, 3000.f);
			}
			else if (State == ESapienCreatureState::Chase && Type != ESapienEntityType::Dog) Say(Voice->Threat, 0.9f);
			else if (State == ESapienCreatureState::Attack) Say(Voice->Attack, 1.f);
		}
		C->State = static_cast<uint8>(State);
		C->Health = A->Health;

		if (State != ESapienCreatureState::Dead && State != ESapienCreatureState::Rest && (C->CallIn -= DeltaTime) <= 0.f)
		{
			C->CallIn = FMath::FRandRange(Voice->MinGap, Voice->MaxGap);
			Say(Voice->Idle, 0.6f);
		}

		const float Moved = FVector::Dist2D(At, C->Last);
		C->Last = At;
		if (Voice->Stride > 0.f && Dist < 2500.f && Moved < 300.f)
		{
			C->Stride += Moved;
			if (C->Stride > Voice->Stride)
			{
				C->Stride = 0.f;
				const bool bWet = Spot(At).Water > Spot(At).Z + 5.f;
				PlayAt(bWet ? TEXT("step_water") : TEXT("step_dirt"), At, Voice->StepVolume, 2500.f, FMath::Clamp(Voice->Pitch - Voice->StepVolume * 0.35f, 0.55f, 1.2f));
			}
		}
	}
	Tension = FMath::FInterpTo(Tension, Stalk, DeltaTime, 0.8f);
	for (; Swarms < 3; ++Swarms)
	{
		if (FLoop* L = Loops.Find(*FString::Printf(TEXT("Swarm%d"), Swarms))) L->Target = 0.f;
	}
}
