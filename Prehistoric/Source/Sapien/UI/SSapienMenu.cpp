#include "UI/SSapienMenu.h"
#include "World/SapienBiomeWorld.h"
#include "Audio/SapienAudioSubsystem.h"
#include "Widgets/Input/SSlider.h"
#include "GameFramework/GameUserSettings.h"
#include "Styling/CoreStyle.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

#define LOCTEXT_NAMESPACE "SapienMenu"

void SSapienMenu::Construct(const FArguments& InArgs)
{
	bPause = InArgs._bPauseMenu;
	Resume = InArgs._OnPrimary;

	const FLinearColor Edge(0.45f, 0.30f, 0.14f, 0.9f);
	ButtonStyle = FButtonStyle()
		.SetNormal(FSlateRoundedBoxBrush(FLinearColor(0.025f, 0.018f, 0.012f, 0.85f), 3.f, Edge * 0.45f, 1.f))
		.SetHovered(FSlateRoundedBoxBrush(FLinearColor(0.11f, 0.065f, 0.028f, 0.95f), 3.f, Edge, 2.f))
		.SetPressed(FSlateRoundedBoxBrush(FLinearColor(0.06f, 0.035f, 0.015f, 1.f), 3.f, Edge, 2.f))
		.SetDisabled(FSlateRoundedBoxBrush(FLinearColor(0.012f, 0.011f, 0.010f, 0.7f), 3.f, Edge * 0.2f, 1.f));

	TSharedRef<SVerticalBox> Column = SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 0.f, 0.f, 36.f)
		[
			SNew(STextBlock)
			.Text(bPause ? LOCTEXT("Paused", "PAUSED") : LOCTEXT("Title", "SAPIEN"))
			.Font(FCoreStyle::GetDefaultFontStyle("Bold", bPause ? 36 : 56))
			.ColorAndOpacity(FLinearColor(0.80f, 0.68f, 0.48f))
			.ShadowOffset(FVector2D(2.f, 2.f))
			.ShadowColorAndOpacity(FLinearColor(0.f, 0.f, 0.f, 0.8f))
		];

	auto Add = [&Column](TSharedRef<SWidget> Widget)
	{
		Column->AddSlot().AutoHeight().Padding(0.f, 6.f)[ Widget ];
	};

	if (bPause)
	{
		Add(MakeButton(LOCTEXT("Resume", "Resume"), InArgs._OnPrimary, true, &PrimaryButton));
		Add(MakeButton(LOCTEXT("Restart", "Restart"), InArgs._OnRestart, true));
	}
	else
	{
		Add(MakeButton(LOCTEXT("NewGame", "New Game"), InArgs._OnPrimary, true, &PrimaryButton));
		Add(MakeButton(LOCTEXT("Continue", "Continue (no save yet)"), FSimpleDelegate(), false));
	}
	const TAttribute<FText> Distance = TAttribute<FText>::CreateLambda([]()
	{
		return FText::Format(LOCTEXT("Distance", "Render Distance: {0}"), FText::FromString(ASapienBiomeWorld::GetRenderDistanceName()));
	});
	Add(MakeButton(Distance, InArgs._OnRenderDistance, true));
	const TAttribute<FText> Screen = TAttribute<FText>::CreateLambda([]()
	{
		return GSystemResolution.WindowMode == EWindowMode::Windowed
			? LOCTEXT("FullscreenOff", "Fullscreen: Off") : LOCTEXT("FullscreenOn", "Fullscreen: On");
	});
	Add(MakeButton(Screen, FSimpleDelegate::CreateLambda([]()
	{
		UGameUserSettings* Settings = GEngine->GetGameUserSettings();
		const bool bGoFull = GSystemResolution.WindowMode == EWindowMode::Windowed;
		Settings->SetFullscreenMode(bGoFull ? EWindowMode::WindowedFullscreen : EWindowMode::Windowed);
		Settings->SetScreenResolution(bGoFull ? Settings->GetDesktopResolution() : FIntPoint(1600, 900));
		Settings->ApplyResolutionSettings(false);
		Settings->SaveSettings();
	}), true));
	const TAttribute<FText> Mute = TAttribute<FText>::CreateLambda([]()
	{
		return FSapienAudioSettings::Get().bMuted ? LOCTEXT("SoundOff", "Sound: Off") : LOCTEXT("SoundOn", "Sound: On");
	});
	Add(MakeButton(Mute, FSimpleDelegate::CreateLambda([]()
	{
		FSapienAudioSettings& S = FSapienAudioSettings::Get();
		S.bMuted = !S.bMuted;
		S.Save();
	}), true));
	Add(MakeVolume(LOCTEXT("Master", "Master"), &FSapienAudioSettings::Master));
	Add(MakeVolume(LOCTEXT("Ambience", "Ambience"), &FSapienAudioSettings::Ambience));
	Add(MakeVolume(LOCTEXT("Effects", "Effects"), &FSapienAudioSettings::Effects));
	Add(MakeButton(LOCTEXT("Quit", "Quit"), InArgs._OnQuit, true));

	ChildSlot
	[
		SNew(SBorder)
		.BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
		.BorderBackgroundColor(FLinearColor(0.f, 0.f, 0.f, bPause ? 0.55f : 0.35f))
		.HAlign(HAlign_Left)
		.VAlign(VAlign_Center)
		.Padding(FMargin(110.f, 0.f))
		[
			SNew(SBox).WidthOverride(360.f)[ Column ]
		]
	];
}

TSharedRef<SWidget> SSapienMenu::MakeButton(const TAttribute<FText>& Label, const FSimpleDelegate& Action, bool bEnabled, TSharedPtr<SWidget>* Out)
{
	TSharedRef<SButton> Button = SNew(SButton)
		.ButtonStyle(&ButtonStyle)
		.IsEnabled(bEnabled)
		.ContentPadding(FMargin(22.f, 12.f))
		.OnClicked_Lambda([Action]()
		{
			Action.ExecuteIfBound();
			return FReply::Handled();
		})
		[
			SNew(STextBlock)
			.Text(Label)
			.Font(FCoreStyle::GetDefaultFontStyle("Regular", 18))
			.ColorAndOpacity(bEnabled ? FLinearColor(0.85f, 0.80f, 0.70f) : FLinearColor(0.22f, 0.20f, 0.17f))
		];
	if (Out)
	{
		*Out = Button;
	}
	return Button;
}

TSharedRef<SWidget> SSapienMenu::MakeVolume(const FText& Label, float FSapienAudioSettings::* Level)
{
	return SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
		[
			SNew(SBox).WidthOverride(150.f)
			[
				SNew(STextBlock)
				.Text_Lambda([Label, Level]()
				{
					return FText::Format(LOCTEXT("Volume", "{0} {1}%"), Label, FMath::RoundToInt(FSapienAudioSettings::Get().*Level * 100.f));
				})
				.Font(FCoreStyle::GetDefaultFontStyle("Regular", 14))
				.ColorAndOpacity(FLinearColor(0.85f, 0.80f, 0.70f))
				.ShadowOffset(FVector2D(1.f, 1.f))
				.ShadowColorAndOpacity(FLinearColor::Black)
			]
		]
		+ SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
		[
			SNew(SSlider)
			.StepSize(0.05f)
			.Value_Lambda([Level]() { return FSapienAudioSettings::Get().*Level; })
			.OnValueChanged_Lambda([Level](float Value) { FSapienAudioSettings::Get().*Level = Value; })
			.OnMouseCaptureEnd_Lambda([]() { FSapienAudioSettings::Get().Save(); })
			.OnControllerCaptureEnd_Lambda([]() { FSapienAudioSettings::Get().Save(); })
		];
}

FReply SSapienMenu::OnKeyDown(const FGeometry& Geometry, const FKeyEvent& Event)
{
	if (bPause && (Event.GetKey() == EKeys::Escape || Event.GetKey() == EKeys::P))
	{
		Resume.ExecuteIfBound();
		return FReply::Handled();
	}
	return SCompoundWidget::OnKeyDown(Geometry, Event);
}

#undef LOCTEXT_NAMESPACE
