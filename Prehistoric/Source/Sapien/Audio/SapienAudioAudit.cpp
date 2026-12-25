// -SapienAudioAudit: walks through every soundscape, records the real mixer output to Saved/AudioAudit, then quits.
#include "Audio/SapienAudioSubsystem.h"
#include "AudioMixerBlueprintLibrary.h"
#include "Camera/CameraComponent.h"
#include "Containers/Ticker.h"
#include "Entities/SapienEntityActor.h"
#include "Entities/SapienCampfireActor.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/DelayedAutoRegister.h"
#include "Misc/Paths.h"
#include "SapienCharacter.h"
#include "World/SapienClockSubsystem.h"
#include "World/SapienTerrainGen.h"

namespace
{
	struct FScene
	{
		const TCHAR* Name;
		float X, Y;          // metres
		float Hour;
		EWeatherType Weather;
		ESapienEvent Event;
		bool bWalk;
		int32 Special;       // 1 animal, 2 exhausted and hurt, 3 campfire
	};
	const FScene Scenes[] = {
		{ TEXT("01_meadow_dawn"),    0,    0,  6.5f, EWeatherType::Clear, ESapienEvent::None, true, 0 },
		{ TEXT("02_forest_day"),   -60,  110, 11.f,  EWeatherType::Clear, ESapienEvent::None, true, 0 },
		{ TEXT("03_camp_night"),     0,    0, 23.f,  EWeatherType::Clear, ESapienEvent::None, false, 3 },
		{ TEXT("04_waterfall"),   -122,   18, 12.f,  EWeatherType::Clear, ESapienEvent::None, false, 0 },
		{ TEXT("05_coast"),        440,   60, 14.f,  EWeatherType::Clear, ESapienEvent::None, true, 0 },
		{ TEXT("06_highland_snow"),-420, -90, 16.f,  EWeatherType::Snow,  ESapienEvent::None, true, 0 },
		{ TEXT("07_thunderstorm"),  20,  -20, 21.f,  EWeatherType::Rain,  ESapienEvent::None, false, 0 },
		{ TEXT("08_underwater"),  -193,   42, 12.f,  EWeatherType::Clear, ESapienEvent::None, true, 0 },
		{ TEXT("09_animals"),        0,    0, 18.f,  EWeatherType::Clear, ESapienEvent::None, false, 1 },
		{ TEXT("10_exhausted"),     40,   40, 13.f,  EWeatherType::Clear, ESapienEvent::None, true, 2 },
		{ TEXT("11_eruption"),    -340,   80, 13.f,  EWeatherType::Clear, ESapienEvent::VolcanoEruption, false, 0 },
		{ TEXT("12_earthquake"),     0,    0, 13.f,  EWeatherType::Clear, ESapienEvent::Earthquake, false, 0 },
		{ TEXT("13_sandstorm"),  -950, 970, 13.f,  EWeatherType::Clear, ESapienEvent::Sandstorm, false, 0 },
		{ TEXT("14_blizzard"),  -1100,  60, 13.f,  EWeatherType::Snow,  ESapienEvent::Snowstorm, false, 0 },
		{ TEXT("15_flood"),        20, -20, 13.f,  EWeatherType::Rain,  ESapienEvent::Flood, false, 0 },
	};
	constexpr float SceneSeconds = 14.f;

	void Start()
	{
		if (!FParse::Param(FCommandLine::Get(), TEXT("SapienAudioAudit"))) return;
		static float Time = -10.f; // let the world settle
		static int32 Index = -1;
		static TWeakObjectPtr<ASapienEntityActor> Victim;
		FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([](float Delta)
		{
			UWorld* World = nullptr;
			for (const FWorldContext& Context : GEngine->GetWorldContexts())
			{
				if (Context.WorldType == EWorldType::Game) World = Context.World();
			}
			ASapienCharacter* Player = World ? Cast<ASapienCharacter>(UGameplayStatics::GetPlayerPawn(World, 0)) : nullptr;
			USapienClockSubsystem* Clock = World ? World->GetSubsystem<USapienClockSubsystem>() : nullptr;
			USapienAudioSubsystem* Audio = World ? World->GetSubsystem<USapienAudioSubsystem>() : nullptr;
			if (!Player || !Clock || !Audio) return true;

			const float Before = Time;
			Time += FMath::Min(Delta, 0.1f);
			const FString Dir = TEXT("AudioAudit"); // relative to Saved/BouncedWavFiles
			const int32 Want = Time < 0.f ? -1 : FMath::FloorToInt(Time / SceneSeconds);
			if (Want != Index)
			{
				if (Index >= 0)
				{
					UAudioMixerBlueprintLibrary::StopRecordingOutput(World, EAudioRecordingExportType::WavFile, Scenes[Index].Name, Dir);
				}
				Index = Want;
				if (Index >= UE_ARRAY_COUNT(Scenes))
				{
					for (const auto& Pair : Audio->Played) UE_LOG(LogTemp, Display, TEXT("AudioAudit: %s x%d"), *Pair.Key.ToString(), Pair.Value);
					UE_LOG(LogTemp, Display, TEXT("AudioAudit: DONE, %d sounds without assets"), Audio->NumMissing());
					FPlatformMisc::RequestExit(false);
					return false;
				}
				const FScene& S = Scenes[Index];
				Clock->Clock.Elapsed = FSapienClock::DaySeconds * FMath::Fmod(S.Hour + 18.f, 24.f) / 24.f;
				Clock->Clock.Weather = S.Weather;
				Clock->Clock.CurrentEvent = S.Event;
				const SapienTerrain::Grid& G = SapienTerrain::Get().Inner;
				const SapienTerrain::Vertex& V = G.At(FMath::RoundToInt((S.X - G.MinX) / G.Cell), FMath::RoundToInt((S.Y - G.MinY) / G.Cell));
				FVector At(S.X * 100.f, S.Y * 100.f, V.H * 100.f + 130.f);
				if (S.Special == 3)
				{
					if (TActorIterator<ASapienCampfireActor> Fire{ World }) At = Fire->GetActorLocation() + FVector(250.f, 0.f, 130.f);
				}
				if (S.Special == 1)
				{
					for (TActorIterator<ASapienEntityActor> It(World); It; ++It)
					{
						if (It->GetType() == ESapienEntityType::CaveBear || (It->GetType() == ESapienEntityType::Wolf && !Victim.IsValid())) Victim = *It;
					}
					if (Victim.IsValid()) At = Victim->GetActorLocation() + FVector(600.f, 0.f, 200.f);
				}
				Player->SetActorLocation(At, false, nullptr, ETeleportType::TeleportPhysics);
				Player->HealthBar = 100.f;
				Player->FatigueBar = 100.f;
				UAudioMixerBlueprintLibrary::StartRecordingOutput(World, SceneSeconds);
			}
			if (Index < 0 || Index >= UE_ARRAY_COUNT(Scenes)) return true;

			const FScene& S = Scenes[Index];
			const float In = Time - Index * SceneSeconds, Was = Before - Index * SceneSeconds;
			auto At = [In, Was](float Mark) { return Was < Mark && In >= Mark; };
			if (S.bWalk) Player->AddMovementInput(FRotator(0.f, In < SceneSeconds / 2 ? 0.f : 180.f, 0.f).Vector(), 1.f);
			if (S.Special == 2)
			{
				Player->StaminaBar = 0.f;
				Player->FatigueBar = 20.f;
				Player->FoodBar = 20.f;
				Player->ThirstBar = 20.f;
				if (At(4.f) || At(8.f)) Player->HealthBar = FMath::Max(10.f, Player->HealthBar - 40.f);
			}
			if (S.Special == 1 && Victim.IsValid() && (At(3.f) || At(7.f))) Victim->ApplyHit(30.f, Player);
			if (At(5.f)) Player->PerformAttack();
			if (At(9.f)) Player->Jump();
			if (At(9.3f)) Player->StopJumping();
			return true;
		}));
	}
	FDelayedAutoRegisterHelper Register(EDelayedRegisterRunPhase::EndOfEngineInit, Start);
}
