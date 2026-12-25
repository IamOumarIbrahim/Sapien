#pragma once

#include "CoreMinimal.h"
#include "Widgets/SCompoundWidget.h"
#include "Styling/SlateTypes.h"

struct FSapienAudioSettings;

/** Title screen and pause menu. */
class SSapienMenu : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SSapienMenu) : _bPauseMenu(false) {}
		SLATE_ARGUMENT(bool, bPauseMenu)
		/** New Game on the title screen, Resume in the pause menu. */
		SLATE_EVENT(FSimpleDelegate, OnPrimary)
		SLATE_EVENT(FSimpleDelegate, OnRestart)
		SLATE_EVENT(FSimpleDelegate, OnQuit)
		SLATE_EVENT(FSimpleDelegate, OnRenderDistance)
	SLATE_END_ARGS()

	void Construct(const FArguments& InArgs);

	/** The button that should take keyboard focus. */
	TSharedPtr<SWidget> GetDefaultFocus() const { return PrimaryButton; }

	virtual FReply OnKeyDown(const FGeometry& Geometry, const FKeyEvent& Event) override;

private:
	TSharedRef<SWidget> MakeButton(const TAttribute<FText>& Label, const FSimpleDelegate& Action, bool bEnabled, TSharedPtr<SWidget>* Out = nullptr);

	TSharedRef<SWidget> MakeVolume(const FText& Label, float FSapienAudioSettings::* Level);

	FButtonStyle ButtonStyle;
	TSharedPtr<SWidget> PrimaryButton;
	FSimpleDelegate Resume;
	bool bPause = false;
};
