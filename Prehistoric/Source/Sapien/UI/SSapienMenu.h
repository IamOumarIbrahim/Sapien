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

	/** A labelled slider over [Min, Max]. */
	TSharedRef<SWidget> MakeSlider(const FText& Label, float Min, float Max, float Step, TFunction<float()> Read, TFunction<void(float)> Write, TFunction<FText(float)> Show);
	TSharedRef<SWidget> MakeSettings(const FSimpleDelegate& OnRenderDistance);

	bool bSettings = false;
	FButtonStyle ButtonStyle;
	TSharedPtr<SWidget> PrimaryButton;
	FSimpleDelegate Resume;
	bool bPause = false;
};

/** Permadeath: cause and survival time, and no way back into this life. */
class SSapienDeathScreen : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SSapienDeathScreen) : _SurvivedSeconds(0.f) {}
		SLATE_ARGUMENT(FString, Cause)
		SLATE_ARGUMENT(float, SurvivedSeconds)
		SLATE_EVENT(FSimpleDelegate, OnNewGame)
		SLATE_EVENT(FSimpleDelegate, OnMainMenu)
		SLATE_EVENT(FSimpleDelegate, OnQuit)
	SLATE_END_ARGS()

	void Construct(const FArguments& InArgs);
	TSharedPtr<SWidget> GetDefaultFocus() const { return NewGameButton; }

private:
	FButtonStyle ButtonStyle;
	TSharedPtr<SWidget> NewGameButton;
};
