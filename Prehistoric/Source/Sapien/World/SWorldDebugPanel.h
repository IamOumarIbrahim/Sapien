#pragma once

#include "CoreMinimal.h"
#include "Widgets/SCompoundWidget.h"

class USapienClockSubsystem;
struct FSapienClock;

/** Debug overlay. Reads and changes the clock, holds no game logic. */
class SWorldDebugPanel : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SWorldDebugPanel) {}
	SLATE_END_ARGS()

	void Construct(const FArguments& InArgs, USapienClockSubsystem* InSubsystem);

	/** Drops a real, carryable item in front of the player. */
	static class ASapienPickupActor* SpawnItem(class UWorld* World, const FString& Item);
	static int32 ActiveTab;

private:
	TSharedRef<SWidget> MakeButton(const FText& Label, TFunction<void(FSapienClock&)> Action);
	FText GetReadout() const;

	TWeakObjectPtr<USapienClockSubsystem> Subsystem;
};
