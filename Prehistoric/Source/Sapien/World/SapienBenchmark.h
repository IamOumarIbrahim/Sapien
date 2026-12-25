#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "SapienBenchmark.generated.h"

/**
 * Repeatable FPS benchmark. Run the game with -SapienBenchmark [-BenchLabel=name].
 * Writes Saved/Benchmark/<label>/results.csv and one screenshot per view, then quits.
 */
UCLASS()
class SAPIEN_API USapienBenchmarkSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(USapienBenchmarkSubsystem, STATGROUP_Tickables); }

private:
	void PlaceCamera(float Alpha);

	int32 View = 0;
	double Time = 0.0;
	bool bStarted = false;
	bool bShotTaken = false;
	TArray<float> Frames;
	double GpuSum = 0.0, GameSum = 0.0, RenderSum = 0.0;
	FString Csv;
};
