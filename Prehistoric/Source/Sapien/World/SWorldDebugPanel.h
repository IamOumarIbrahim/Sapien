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

private:
	TSharedRef<SWidget> MakeButton(const FText& Label, TFunction<void(FSapienClock&)> Action);
	FText GetReadout() const;

	TWeakObjectPtr<USapienClockSubsystem> Subsystem;
};
