#include "World/SapienBenchmark.h"
#include "World/SapienBiomeWorld.h"
#include "World/SapienClockSubsystem.h"
#include "SapienCharacter.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "HAL/FileManager.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "RenderTimer.h"
#include "RHIStats.h"
#include "DynamicRHI.h"
#include "UnrealClient.h"

namespace
{
	struct FBenchView
	{
		const TCHAR* Name;
		FVector From;    // X, Y in cm, Z = height above the terrain
		FVector To;      // end position (equal to From for a still view)
		float Yaw, Pitch, YawSweep;
		double ClockElapsed;
	};

	constexpr double Morning = FSapienClock::DaySeconds * 0.1875;
	constexpr double Night = 675.0;

	const FBenchView Views[] = {
		{ TEXT("spawn_east"),       FVector(0, 0, 100),          FVector(0, 0, 100),          0.f,   0.f,   0.f, Morning },
		{ TEXT("spawn_west"),       FVector(0, 0, 100),          FVector(0, 0, 100),          180.f, 0.f,   0.f, Morning },
		{ TEXT("temperate_forest"), FVector(2000, 7000, 100),    FVector(2000, 7000, 100),    146.f, 2.f,   0.f, Morning },
		{ TEXT("highland"),         FVector(-29000, -4000, 250), FVector(-29000, -4000, 250), 209.f, 5.f,   0.f, Morning },
		{ TEXT("coastal"),          FVector(30000, 1500, 400),   FVector(30000, 1500, 400),   30.f,  -3.f,  0.f, Morning },
		{ TEXT("walk_route"),       FVector(0, 0, 100),          FVector(5200, 0, 100),       -15.f, 0.f,  30.f, Morning },
		{ TEXT("overview"),         FVector(6000, -19000, 14000),FVector(6000, -19000, 14000),130.f, -28.f, 0.f, Morning },
		{ TEXT("spawn_night"),      FVector(0, 0, 100),          FVector(0, 0, 100),          0.f,   8.f,   0.f, Night },
	};

	constexpr double Warmup = 6.0;

	// -BenchViews=N runs the first N views. -BenchSeconds=S is the measured time over all of them.
	int32 NumViews()
	{
		int32 Count = UE_ARRAY_COUNT(Views);
		FParse::Value(FCommandLine::Get(), TEXT("BenchViews="), Count);
		return FMath::Clamp(Count, 1, static_cast<int32>(UE_ARRAY_COUNT(Views)));
	}

	double MeasureSeconds()
	{
		float Total = 8.f * UE_ARRAY_COUNT(Views);
		FParse::Value(FCommandLine::Get(), TEXT("BenchSeconds="), Total);
		return Total / NumViews();
	}
	constexpr double ShotTail = 1.0;

	void SetCVar(const TCHAR* Name, int32 Value)
	{
		if (IConsoleVariable* Var = IConsoleManager::Get().FindConsoleVariable(Name))
		{
			Var->Set(Value, ECVF_SetByConsole);
		}
	}

	FString OutDir()
	{
		FString Label = TEXT("run");
		FParse::Value(FCommandLine::Get(), TEXT("BenchLabel="), Label);
		return FPaths::ProjectSavedDir() / TEXT("Benchmark") / Label;
	}
}

bool USapienBenchmarkSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return World && World->IsGameWorld() && FParse::Param(FCommandLine::Get(), TEXT("SapienBenchmark"));
}

void USapienBenchmarkSubsystem::PlaceCamera(float Alpha)
{
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	ASapienCharacter* Char = PC ? Cast<ASapienCharacter>(PC->GetPawn()) : nullptr;
	TActorIterator<ASapienBiomeWorld> Terrain(GetWorld());
	if (!Char || !Terrain)
	{
		return;
	}
	const FBenchView& V = Views[View];
	FVector Pos = FMath::Lerp(V.From, V.To, Alpha);
	Pos.Z += Terrain->GetTerrainHeightAt(Pos.X, Pos.Y);
	const FRotator Look(V.Pitch, V.Yaw + V.YawSweep * FMath::Sin(Alpha * 2.f * PI), 0.f);
	Char->SetActorLocationAndRotation(Pos, FRotator(0.f, Look.Yaw, 0.f), false, nullptr, ETeleportType::TeleportPhysics);
	PC->SetControlRotation(Look);
}

void USapienBenchmarkSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	ASapienCharacter* Char = PC ? Cast<ASapienCharacter>(PC->GetPawn()) : nullptr;
	if (!Char)
	{
		return;
	}
	const double Real = FApp::GetDeltaTime();
	const double Measure = MeasureSeconds();

	if (!bStarted)
	{
		bStarted = true;
		SetCVar(TEXT("r.VSync"), 0);
		SetCVar(TEXT("t.MaxFPS"), 0);
		Char->SetFlyMode(true);
		Csv = TEXT("view,avg_fps,low1_fps,frame_ms,gpu_ms,game_ms,render_ms\n");
		IFileManager::Get().MakeDirectory(*OutDir(), true);
		// The first view also absorbs level load and shader compilation.
		Time = -20.0;
	}

	const FBenchView& V = Views[View];
	if (Time <= 0.0)
	{
		if (USapienClockSubsystem* Clock = GetWorld()->GetSubsystem<USapienClockSubsystem>())
		{
			Clock->Clock.Elapsed = V.ClockElapsed;
			Clock->Clock.Weather = EWeatherType::Clear;
			Clock->Clock.CurrentEvent = ESapienEvent::None;
		}
	}
	Time += FMath::Min(Real, 0.25);
	PlaceCamera(FMath::Clamp(static_cast<float>((Time - Warmup) / Measure), 0.f, 1.f));

	if (Time > Warmup && Time <= Warmup + Measure)
	{
		Frames.Add(static_cast<float>(Real * 1000.0));
		GpuSum += FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles());
		GameSum += FPlatformTime::ToMilliseconds(GGameThreadTime);
		RenderSum += FPlatformTime::ToMilliseconds(GRenderThreadTime);
	}
	if (Time > Warmup + Measure && !bShotTaken)
	{
		bShotTaken = true;
		FScreenshotRequest::RequestScreenshot(OutDir() / FString::Printf(TEXT("%s.png"), V.Name), false, false);
	}
	if (Time < Warmup + Measure + ShotTail || Frames.IsEmpty())
	{
		return;
	}

	TArray<float> Sorted = Frames;
	Sorted.Sort([](float A, float B) { return A > B; });
	const int32 Worst = FMath::Max(1, Sorted.Num() / 100);
	double Sum = 0.0, WorstSum = 0.0;
	for (int32 i = 0; i < Sorted.Num(); ++i)
	{
		Sum += Sorted[i];
		if (i < Worst) WorstSum += Sorted[i];
	}
	const double N = Sorted.Num(), Mean = Sum / N;
	Csv += FString::Printf(TEXT("%s,%.1f,%.1f,%.2f,%.2f,%.2f,%.2f\n"), V.Name, 1000.0 / Mean, 1000.0 / (WorstSum / Worst),
		Mean, GpuSum / N, GameSum / N, RenderSum / N);
	FFileHelper::SaveStringToFile(Csv, *(OutDir() / TEXT("results.csv")));

	Frames.Reset();
	GpuSum = GameSum = RenderSum = 0.0;
	Time = 0.0;
	bShotTaken = false;
	if (++View >= NumViews())
	{
		View = 0;
		FPlatformMisc::RequestExit(false);
	}
}
