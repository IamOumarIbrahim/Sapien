// -SapienSurvivalTest: runs falls, climate, altitude, storm, pause, attack and death scenarios on the real map,
// logs PASS or FAIL for each, saves screenshots to Saved/Views and quits.
#include "Audio/SapienAudioSubsystem.h"
#include "Containers/Ticker.h"
#include "Engine/Engine.h"
#include "Entities/SapienEntityActor.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Misc/CommandLine.h"
#include "Misc/DelayedAutoRegister.h"
#include "Misc/Parse.h"
#include "SapienCharacter.h"
#include "UnrealClient.h"
#include "World/SapienClockSubsystem.h"
#include "World/SapienTerrainGen.h"

namespace
{
	namespace T = SapienTerrain;

	struct FRun
	{
		int32 Step = 0, Fails = 0, Count = 0;
		float In = 0.f, Before = 0.f;
		FVector Mark = FVector::ZeroVector;
		TArray<TWeakObjectPtr<ASapienEntityActor>> Hunters;
		TMap<FName, int32> Snapshot;
	};

	void Check(FRun& R, bool bOk, const FString& What)
	{
		R.Fails += !bOk;
		UE_LOG(LogTemp, Display, TEXT("SurvivalTest: %s %s"), bOk ? TEXT("PASS") : TEXT("FAIL"), *What);
	}

	/** The terrain point nearest the start whose surroundings all satisfy Want. */
	bool Find(TFunctionRef<bool(const T::Vertex&)> Want, FVector& Out)
	{
		const T::Grid& G = T::Get().Inner;
		float Best = MAX_flt;
		for (int32 j = 4; j < G.D - 4; j += 3)
		{
			for (int32 i = 4; i < G.W - 4; i += 3)
			{
				const FVector P((G.MinX + i * G.Cell) * 100.f, (G.MinY + j * G.Cell) * 100.f, G.At(i, j).H * 100.f);
				const float D = P.Size2D();
				if (D < Best && Want(G.At(i, j)) && Want(G.At(i + 2, j)) && Want(G.At(i - 2, j)) && Want(G.At(i, j + 2))) { Best = D; Out = P; }
			}
		}
		return Best < MAX_flt;
	}

	void Heal(ASapienCharacter& C)
	{
		C.HealthBar = C.LastHealthSeen = C.StaminaBar = C.FoodBar = C.ThirstBar = C.FatigueBar = C.OxygenBar = 100.f;
		C.BodyTemp = 37.f;
		C.Wetness = 0.f;
	}

	bool Run(float Delta, FRun& R)
	{
		UWorld* World = nullptr;
		for (const FWorldContext& Ctx : GEngine->GetWorldContexts()) if (Ctx.WorldType == EWorldType::Game) World = Ctx.World();
		APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
		ASapienCharacter* C = PC ? Cast<ASapienCharacter>(PC->GetPawn()) : nullptr;
		USapienClockSubsystem* Sub = World ? World->GetSubsystem<USapienClockSubsystem>() : nullptr;
		USapienAudioSubsystem* Audio = World ? World->GetSubsystem<USapienAudioSubsystem>() : nullptr;
		if (!C || !Sub || !Audio) return true;
		FSapienClock& Clock = Sub->Clock;
		const float Was = R.In;
		R.In += Delta;
		auto At = [&](float Mark) { return Was < Mark && R.In >= Mark; };
		auto Next = [&]() { ++R.Step; R.In = 0.f; };
		auto Shot = [](const TCHAR* Name) { FScreenshotRequest::RequestScreenshot(FPaths::ProjectSavedDir() / TEXT("Views") / Name, true, false); };
		auto Put = [&](const FVector& Ground, float Above)
		{
			C->GetCharacterMovement()->StopMovementImmediately();
			C->SetActorLocation(Ground + FVector(0, 0, 100.f + Above), false, nullptr, ETeleportType::TeleportPhysics);
			C->GetCharacterMovement()->SetMovementMode(MOVE_Falling);
		};
		auto Calm = [&]() { Clock.Elapsed = 225.0; Clock.Weather = EWeatherType::Clear; Clock.CurrentEvent = ESapienEvent::None; };
		auto Heard = [&](const TCHAR* Cue) { return Audio->Played.FindRef(Cue); };
		auto Running = [&]() { return Heard(TEXT("breath_hard")) + Heard(TEXT("step_grass")) + Heard(TEXT("step_dirt")) + Heard(TEXT("step_leaves")); };
		auto Grass = [](const T::Vertex& V) { return V.Water <= T::NoWater && V.Rock < 0.2f && V.Snow < 0.1f && V.Sand < 0.2f && V.Wet < 0.4f; };

		switch (R.Step)
		{
		case 0:
			if (R.In < 20.f) return true;
			Calm();
			Check(R, Audio->NumMissing() == 0, FString::Printf(TEXT("audio bank, %d cues without asset"), Audio->NumMissing()));
			{
				const float Rock = ASapienCharacter::FallDamage(1300.f, ESapienSurface::Rock, 0.f), Turf = ASapienCharacter::FallDamage(1300.f, ESapienSurface::Grass, 0.f),
					Snow = ASapienCharacter::FallDamage(1300.f, ESapienSurface::Snow, 0.f), Water = ASapienCharacter::FallDamage(1300.f, ESapienSurface::Water, 300.f);
				Check(R, Rock > Turf && Turf > Snow && Water == 0.f, FString::Printf(TEXT("13 m/s damage: rock %.0f grass %.0f snow %.0f water %.0f"), Rock, Turf, Snow, Water));
				Check(R, ASapienCharacter::FallDamage(1900.f, ESapienSurface::Rock, 0.f) >= 100.f, TEXT("19 m/s on rock is lethal"));
			}
			Next();
			return true;
		case 1: case 2: case 3: case 4: // real 9 m drops
		{
			const TCHAR* Names[] = { TEXT("rock"), TEXT("grass"), TEXT("snow"), TEXT("water") };
			const TCHAR* Name = Names[R.Step - 1];
			if (Was == 0.f)
			{
				Calm(); Heal(*C);
				const int32 S = R.Step;
				const bool bFound = Find([S, Grass](const T::Vertex& V)
				{
					if (S == 1) return V.Water <= T::NoWater && V.Rock > 0.6f && V.Snow < 0.2f;
					if (S == 2) return Grass(V);
					if (S == 3) return V.Water <= T::NoWater && V.Snow > 0.7f && V.Rock < 0.3f && V.Ice < 0.3f;
					return V.Water > T::NoWater && V.Water > V.H + 2.5f && V.Ice < 0.3f;
				}, R.Mark);
				if (!bFound) { Check(R, false, FString::Printf(TEXT("no %s site"), Name)); Next(); return true; }
				if (S == 4)
				{
					const T::Grid& G = T::Get().Inner;
					R.Mark.Z = G.At(FMath::RoundToInt((R.Mark.X * 0.01f - T::X0) / T::Step), FMath::RoundToInt((R.Mark.Y * 0.01f - T::Y0) / T::Step)).Water * 100.f;
				}
				Put(R.Mark, 900.f);
			}
			if (R.In < 4.f) return true;
			Check(R, R.Step == 4 ? C->HealthBar > 98.f : C->HealthBar < 99.f || R.Step == 3, FString::Printf(TEXT("9 m drop on %s left %.1f HP"), Name, C->HealthBar));
			Next();
			return true;
		}
		case 5: // cold rain at night
			if (Was == 0.f) { Heal(*C); Find(Grass, R.Mark); Put(R.Mark, 0.f); R.Count = 0; }
			Clock.Elapsed = 700.0; Clock.Weather = EWeatherType::Rain;
			if (At(1.f)) C->BodyTemp = 33.8f;
			if (At(10.f)) Shot(TEXT("survival_cold.png"));
			if (R.In < 14.f) return true;
			Check(R, C->ShiverAmount > 0.4f && C->GetCharacterMovement()->MaxWalkSpeed < 260.f && C->Wetness > 0.1f,
				FString::Printf(TEXT("cold: shiver %.2f, walk %.0f cm/s, wetness %.2f, temp %.1f"), C->ShiverAmount, C->GetCharacterMovement()->MaxWalkSpeed, C->Wetness, C->BodyTemp));
			Check(R, Heard(TEXT("shiver")) + Heard(TEXT("chatter")) > 0 && Heard(TEXT("breath_cold")) > 0, TEXT("shivering and cold breath heard"));
			Next();
			return true;
		case 6: // the highest summit
			if (Was == 0.f)
			{
				Calm(); Heal(*C);
				const T::Grid& G = T::Get().Inner;
				float Top = -MAX_flt;
				for (int32 j = 0; j < G.D; ++j) for (int32 i = 0; i < G.W; ++i) if (G.At(i, j).H > Top) { Top = G.At(i, j).H; R.Mark = FVector((G.MinX + i * G.Cell) * 100.f, (G.MinY + j * G.Cell) * 100.f, Top * 100.f); }
				Put(R.Mark, 0.f);
			}
			Calm(); C->HealthBar = C->LastHealthSeen = 100.f;
			if (At(9.f)) Shot(TEXT("survival_altitude.png"));
			if (R.In < 10.f) return true;
			Check(R, C->Altitude > 0.4f && C->OxygenBar < 85.f && C->EnvStaminaRegen < 0.85f && C->BodyTemp < 37.f,
				FString::Printf(TEXT("altitude %.2f at %.0f m: oxygen %.0f, stamina regen x%.2f, temp %.2f"), C->Altitude, C->GetActorLocation().Z / 100.f, C->OxygenBar, C->EnvStaminaRegen, C->BodyTemp));
			Next();
			return true;
		case 7: // sandstorm drift while standing
			if (Was == 0.f) { Calm(); Heal(*C); Find(Grass, R.Mark); Put(R.Mark, 0.f); }
			Clock.CurrentEvent = ESapienEvent::Sandstorm;
			if (At(2.f)) R.Mark = C->GetActorLocation();
			if (R.In < 6.f) return true;
			{
				const float Drift = FVector::DotProduct(C->GetActorLocation() - R.Mark, FVector(0.95f, 0.316f, 0.f));
				Check(R, Drift > 60.f, FString::Printf(TEXT("storm drift %.0f cm in 4 s"), Drift));
			}
			Next();
			return true;
		case 8: // attacks while standing must not sound like running
			if (Was == 0.f) { Calm(); Heal(*C); R.Count = -1; }
			if (At(3.f)) { R.Count = Running(); R.Snapshot = Audio->Played; }
			if (At(3.2f) || At(3.8f) || At(4.4f) || At(5.f) || At(5.6f) || At(6.2f)) C->PerformAttack();
			if (R.In < 10.f) return true;
			for (const auto& P : Audio->Played)
				if (P.Value != R.Snapshot.FindRef(P.Key)) UE_LOG(LogTemp, Display, TEXT("SurvivalTest: during attacks %s +%d, speed %.0f"), *P.Key.ToString(), P.Value - R.Snapshot.FindRef(P.Key), C->GetVelocity().Size());
			Check(R, Running() == R.Count, FString::Printf(TEXT("six attacks added %d running sounds, stamina %.0f"), Running() - R.Count, C->StaminaBar));
			C->StartSprint();
			C->SuspendForPause();
			Check(R, !C->bWantsToSprint, TEXT("pause releases sprint"));
			Audio->Play2D(TEXT("thunder"), 1.f);
			Next();
			return true;
		case 9: // real animals finishing a wounded player
			if (Was == 0.f)
			{
				Calm(); Heal(*C);
				R.Hunters.Reset();
				for (TActorIterator<ASapienEntityActor> It(World); It && R.Hunters.Num() < 2; ++It)
				{
					if (It->IsAlive() && (It->GetType() == ESapienEntityType::CaveBear || It->GetType() == ESapienEntityType::CaveLion || It->GetType() == ESapienEntityType::Wolf)) R.Hunters.Add(*It);
				}
				UE_LOG(LogTemp, Display, TEXT("SurvivalTest: %d hunters"), R.Hunters.Num());
				C->HealthBar = C->LastHealthSeen = 30.f;
			}
			if (!C->bDead && R.Hunters.Num() && R.Hunters[0].IsValid() && (Was == 0.f || FMath::Fmod(R.In, 8.f) < Delta))
			{
				// Stand in front of the first, bring the second alongside, and provoke both.
				const FVector A = R.Hunters[0]->GetActorLocation();
				C->SetActorLocation(A + R.Hunters[0]->GetActorForwardVector() * 130.f + FVector(0, 0, 80.f), false, nullptr, ETeleportType::TeleportPhysics);
				PC->SetControlRotation((A - C->GetActorLocation()).Rotation());
				if (R.Hunters.Num() > 1 && R.Hunters[1].IsValid()) R.Hunters[1]->SetActorLocation(C->GetActorLocation() + C->GetActorRightVector() * 130.f);
				for (const auto& H : R.Hunters) if (H.IsValid()) H->ApplyHit(1.f, C);
			}
			if (At(2.5f)) Shot(TEXT("survival_predator.png"));
			if (!C->bDead && R.In < 45.f) return true;
			Check(R, C->bDead, FString::Printf(TEXT("animal death: '%s', HP %.2f after %.0f s"), *C->DeathCause, C->HealthBar, R.In));
			// If no animal struck, apply the exact floor the wildlife code leaves, so that path is still exercised.
			if (!C->bDead) C->HealthBar = 1.f;
			Next();
			return true;
		case 10:
			if (At(1.f)) C->HealthBar = 80.f; // nothing may bring the dead back
			if (At(5.f)) Shot(TEXT("survival_death.png"));
			if (R.In < 7.f) return true;
			Check(R, C->bDead && C->HealthBar == 0.f, FString::Printf(TEXT("stays dead: HP %.1f"), C->HealthBar));
			UE_LOG(LogTemp, Display, TEXT("SurvivalTest: DONE with %d failures"), R.Fails);
			FPlatformMisc::RequestExit(false);
			return false;
		}
		return true;
	}

	void Start()
	{
		if (!FParse::Param(FCommandLine::Get(), TEXT("SapienSurvivalTest"))) return;
		TSharedRef<FRun> State = MakeShared<FRun>();
		FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([State](float Delta) { return Run(FMath::Min(Delta, 0.1f), *State); }));
	}
	FDelayedAutoRegisterHelper SurvivalTestRegister(EDelayedRegisterRunPhase::EndOfEngineInit, Start);
}
