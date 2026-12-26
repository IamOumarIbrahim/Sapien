#include "UI/SSapienMenu.h"
#include "UI/SapienUIStyle.h"
#include "World/SapienBiomeWorld.h"
#include "World/SapienClock.h"
#include "Audio/SapienAudioSubsystem.h"
#include "Widgets/Input/SSlider.h"
#include "UI/SapienDisplaySettings.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SWidgetSwitcher.h"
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
	bSettings = FParse::Param(FCommandLine::Get(), TEXT("SapienSettingsShot"));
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
	Add(MakeButton(LOCTEXT("Settings", "Settings"), FSimpleDelegate::CreateLambda([this]() { bSettings = true; }), true));
	Add(MakeButton(LOCTEXT("Quit", "Quit"), InArgs._OnQuit, true));

	ChildSlot
	[
		SNew(SBorder)
		.BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
		.BorderBackgroundColor_Lambda([this]() { return FSlateColor(FLinearColor(0.f, 0.f, 0.f, bSettings ? 0.08f : bPause ? 0.55f : 0.35f)); })
		.HAlign(HAlign_Left)
		.VAlign(VAlign_Center)
		.Padding(FMargin(110.f, 0.f))
		[
			SNew(SWidgetSwitcher)
			.WidgetIndex_Lambda([this]() { return bSettings ? 1 : 0; })
			+ SWidgetSwitcher::Slot()[ SNew(SBox).WidthOverride(360.f)[ Column ] ]
			+ SWidgetSwitcher::Slot()[ SNew(SBox).WidthOverride(560.f).MaxDesiredHeight(780.f)[ SapienUI::Panel(MakeSettings(InArgs._OnRenderDistance), FMargin(18.f)) ] ]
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

TSharedRef<SWidget> SSapienMenu::MakeSlider(const FText& Label, float Min, float Max, float Step, TFunction<float()> Read, TFunction<void(float)> Write, TFunction<FText(float)> Show)
{
	return SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
		[
			SNew(SBox).WidthOverride(260.f)
			[
				SNew(STextBlock)
				.Text_Lambda([Label, Read, Show]() { return FText::Format(LOCTEXT("Slider", "{0}: {1}"), Label, Show(Read())); })
				.Font(FCoreStyle::GetDefaultFontStyle("Regular", 14))
				.ColorAndOpacity(FLinearColor(0.85f, 0.80f, 0.70f))
				.ShadowOffset(FVector2D(1.f, 1.f))
				.ShadowColorAndOpacity(FLinearColor::Black)
			]
		]
		+ SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
		[
			SNew(SSlider)
			.MouseUsesStep(true)
			.StepSize(Step / (Max - Min))
			.Value_Lambda([Read, Min, Max]() { return (Read() - Min) / (Max - Min); })
			.OnValueChanged_Lambda([Write, Min, Max, Step](float V) { Write(FMath::GridSnap(Min + V * (Max - Min), Step)); })
		];
}

TSharedRef<SWidget> SSapienMenu::MakeSettings(const FSimpleDelegate& OnRenderDistance)
{
	TSharedRef<SScrollBox> List = SNew(SScrollBox);
	auto Add = [&List](TSharedRef<SWidget> Widget) { List->AddSlot().Padding(0.f, 4.f, 12.f, 4.f)[ Widget ]; };
	auto Heading = [&Add](const FText& Text)
	{
		Add(SNew(STextBlock).Text(Text).Font(FCoreStyle::GetDefaultFontStyle("Bold", 18)).ColorAndOpacity(FLinearColor(0.80f, 0.68f, 0.48f)));
	};
	auto Percent = [](float V) { return FText::FromString(FString::Printf(TEXT("%d%%"), FMath::RoundToInt(V * 100.f))); };
	UGameUserSettings* User = GEngine->GetGameUserSettings();

	auto Display = [this, &Add, Percent](const FText& Label, float FSapienDisplaySettings::* Value, float Min, float Max, float Step, TFunction<FText(float)> Show)
	{
		Add(MakeSlider(Label, Min, Max, Step,
			[Value]() { return FSapienDisplaySettings::Get().*Value; },
			[Value](float V) { FSapienDisplaySettings::Get().*Value = V; FSapienDisplaySettings::Get().Save(); }, Show));
	};
	Heading(LOCTEXT("Controls", "CONTROLS"));
	Add(MakeSlider(LOCTEXT("Mouse", "Mouse sensitivity"), 0.1f, 3.f, 0.05f,
		[]() { return FSapienDisplaySettings::Get().MouseSensitivity; },
		[](float V) { FSapienDisplaySettings::Get().MouseSensitivity = V; FSapienDisplaySettings::Get().Save(); },
		[](float V) { return FText::FromString(FString::Printf(TEXT("%.2fx"), V)); }));
	Add(MakeButton(LOCTEXT("ResetMouse", "Reset mouse sensitivity (1.00x)"), FSimpleDelegate::CreateLambda([]()
	{
		FSapienDisplaySettings::Get().MouseSensitivity = 1.f;
		FSapienDisplaySettings::Get().Save();
	}), true));
	Heading(LOCTEXT("Picture", "PICTURE"));
	Display(LOCTEXT("Glare", "Glare"), &FSapienDisplaySettings::Glare, 0.f, 2.f, 0.1f, Percent);
	Display(LOCTEXT("Bloom", "Bloom"), &FSapienDisplaySettings::Bloom, 0.f, 2.f, 0.1f, Percent);
	Display(LOCTEXT("Brightness", "Brightness"), &FSapienDisplaySettings::Brightness, -1.f, 3.f, 0.1f,
		[](float V) { return FText::FromString(FString::Printf(TEXT("%+.1f"), V)); });
	Display(LOCTEXT("Blur", "Motion blur"), &FSapienDisplaySettings::MotionBlur, 0.f, 1.f, 0.1f, Percent);
	Display(LOCTEXT("FOV", "Field of view"), &FSapienDisplaySettings::FieldOfView, 70.f, 110.f, 1.f,
		[](float V) { return FText::AsNumber(FMath::RoundToInt(V)); });

	Display(LOCTEXT("Gamma", "Gamma"), &FSapienDisplaySettings::Gamma, 0.7f, 1.4f, 0.05f, Percent);
	Display(LOCTEXT("Contrast", "Contrast"), &FSapienDisplaySettings::Contrast, 0.7f, 1.3f, 0.02f, Percent);
	Display(LOCTEXT("Saturation", "Saturation"), &FSapienDisplaySettings::Saturation, 0.5f, 1.5f, 0.05f, Percent);
	Display(LOCTEXT("ShadowC", "Shadow contrast"), &FSapienDisplaySettings::ShadowContrast, 0.2f, 1.f, 0.05f, Percent);
	Display(LOCTEXT("HighC", "Highlight contrast"), &FSapienDisplaySettings::HighlightContrast, 0.3f, 1.f, 0.05f, Percent);
	Display(LOCTEXT("Firelight", "Firelight"), &FSapienDisplaySettings::Firelight, 0.3f, 2.f, 0.1f, Percent);
	Add(MakeButton(LOCTEXT("SaveSettings", "Save settings"), FSimpleDelegate::CreateLambda([this]()
	{
		FSapienDisplaySettings::Get().Save();
		FSapienAudioSettings::Get().Save();
		GEngine->GetGameUserSettings()->SaveSettings();
		bSettings = false;
	}), true));
	Add(MakeButton(LOCTEXT("ResetPicture", "Reset picture to defaults"), FSimpleDelegate::CreateLambda([]()
	{
		const float Mouse = FSapienDisplaySettings::Get().MouseSensitivity;
		FSapienDisplaySettings::Get() = FSapienDisplaySettings();
		FSapienDisplaySettings::Get().MouseSensitivity = Mouse;
		FSapienDisplaySettings::Get().ApplyAntiAliasing();
		FSapienDisplaySettings::Get().Save();
	}), true));

	Heading(LOCTEXT("Screen", "DISPLAY"));
	const TAttribute<FText> Screen = TAttribute<FText>::CreateLambda([]()
	{
		return GSystemResolution.WindowMode == EWindowMode::Windowed
			? LOCTEXT("FullscreenOff", "Fullscreen: Off") : LOCTEXT("FullscreenOn", "Fullscreen: On");
	});
	Add(MakeButton(Screen, FSimpleDelegate::CreateLambda([User]()
	{
		const bool bGoFull = GSystemResolution.WindowMode == EWindowMode::Windowed;
		User->SetFullscreenMode(bGoFull ? EWindowMode::WindowedFullscreen : EWindowMode::Windowed);
		User->SetScreenResolution(bGoFull ? User->GetDesktopResolution() : FIntPoint(1600, 900));
		User->ApplyResolutionSettings(false);
		User->SaveSettings();
	}), true));
	const TAttribute<FText> Sync = TAttribute<FText>::CreateLambda([User]()
	{
		return User->IsVSyncEnabled() ? LOCTEXT("SyncOn", "VSync: On") : LOCTEXT("SyncOff", "VSync: Off");
	});
	Add(MakeButton(Sync, FSimpleDelegate::CreateLambda([User]()
	{
		User->SetVSyncEnabled(!User->IsVSyncEnabled());
		User->ApplyNonResolutionSettings();
		User->SaveSettings();
	}), true));
	// the engine stores 0 for "no limit"; the slider shows that at its right end
	Add(MakeSlider(LOCTEXT("Fps", "Frame rate limit"), 30.f, 165.f, 5.f,
		[User]() { const float L = User->GetFrameRateLimit(); return L <= 0.f ? 165.f : L; },
		[User](float V) { User->SetFrameRateLimit(V >= 165.f ? 0.f : V); User->ApplyNonResolutionSettings(); User->SaveSettings(); },
		[](float V) { return V >= 165.f ? LOCTEXT("NoLimit", "none") : FText::AsNumber(FMath::RoundToInt(V)); }));
	Add(MakeSlider(LOCTEXT("Scale", "Resolution scale"), 50.f, 100.f, 5.f,
		[User]() { float N = 1.f, V = 100.f, Lo = 0.f, Hi = 100.f; User->GetResolutionScaleInformationEx(N, V, Lo, Hi); return FMath::Clamp(V <= 0.f ? 100.f : V, 50.f, 100.f); },
		[User](float V) { User->SetResolutionScaleValueEx(V); User->ApplyNonResolutionSettings(); User->SaveSettings(); },
		[](float V) { return FText::FromString(FString::Printf(TEXT("%d%%"), FMath::RoundToInt(V))); }));

	Heading(LOCTEXT("Graphics", "GRAPHICS"));
	const TAttribute<FText> Distance = TAttribute<FText>::CreateLambda([]()
	{
		return FText::Format(LOCTEXT("Distance", "Render Distance: {0}"), FText::FromString(ASapienBiomeWorld::GetRenderDistanceName()));
	});
	Add(MakeButton(Distance, OnRenderDistance, true));
	auto Level = [this, &Add, User](const FText& Label, int32 (UGameUserSettings::*Read)() const, void (UGameUserSettings::*Write)(int32))
	{
		Add(MakeSlider(Label, 0.f, 3.f, 1.f,
			[User, Read]() { return static_cast<float>(FMath::Clamp((User->*Read)(), 0, 3)); },
			[User, Write](float V) { (User->*Write)(FMath::RoundToInt(V)); User->ApplyNonResolutionSettings(); User->SaveSettings(); },
			[](float V)
			{
				const FText Names[] = { LOCTEXT("Low", "Low"), LOCTEXT("Medium", "Medium"), LOCTEXT("High", "High"), LOCTEXT("Epic", "Epic") };
				return Names[FMath::Clamp(FMath::RoundToInt(V), 0, 3)];
			}));
	};
	Level(LOCTEXT("Shadows", "Shadows"), &UGameUserSettings::GetShadowQuality, &UGameUserSettings::SetShadowQuality);
	Level(LOCTEXT("GI", "Global illumination"), &UGameUserSettings::GetGlobalIlluminationQuality, &UGameUserSettings::SetGlobalIlluminationQuality);
	Level(LOCTEXT("Reflections", "Reflections"), &UGameUserSettings::GetReflectionQuality, &UGameUserSettings::SetReflectionQuality);
	Level(LOCTEXT("Textures", "Textures"), &UGameUserSettings::GetTextureQuality, &UGameUserSettings::SetTextureQuality);
	Level(LOCTEXT("Effects3", "Effects"), &UGameUserSettings::GetVisualEffectQuality, &UGameUserSettings::SetVisualEffectQuality);
	Level(LOCTEXT("Foliage", "Foliage"), &UGameUserSettings::GetFoliageQuality, &UGameUserSettings::SetFoliageQuality);
	const TAttribute<FText> Method = TAttribute<FText>::CreateLambda([]()
	{
		return FText::Format(LOCTEXT("AAMethod", "Anti-aliasing: {0}"), FText::FromString(FSapienDisplaySettings::Get().GetAntiAliasingName()));
	});
	Add(MakeButton(Method, FSimpleDelegate::CreateLambda([]() { FSapienDisplaySettings::Get().CycleAntiAliasing(); }), true));
	Level(LOCTEXT("AA", "Anti-aliasing quality"), &UGameUserSettings::GetAntiAliasingQuality, &UGameUserSettings::SetAntiAliasingQuality);
	Level(LOCTEXT("Post", "Post-processing"), &UGameUserSettings::GetPostProcessingQuality, &UGameUserSettings::SetPostProcessingQuality);

	Heading(LOCTEXT("Sound", "SOUND"));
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
	Add(MakeButton(LOCTEXT("Back", "Back"), FSimpleDelegate::CreateLambda([this]() { bSettings = false; }), true));
	return List;
}

FReply SSapienMenu::OnKeyDown(const FGeometry& Geometry, const FKeyEvent& Event)
{
	if (bSettings && Event.GetKey() == EKeys::Escape)
	{
		bSettings = false;
		return FReply::Handled();
	}
	if (bPause && (Event.GetKey() == EKeys::Escape || Event.GetKey() == EKeys::P))
	{
		Resume.ExecuteIfBound();
		return FReply::Handled();
	}
	return SCompoundWidget::OnKeyDown(Geometry, Event);
}

void SSapienDeathScreen::Construct(const FArguments& InArgs)
{
	ButtonStyle = FButtonStyle()
		.SetNormal(FSlateRoundedBoxBrush(SapienUI::Charcoal, 3.f, SapienUI::Edge, 1.f))
		.SetHovered(FSlateRoundedBoxBrush(SapienUI::Charcoal, 3.f, SapienUI::Ochre, 2.f))
		.SetPressed(FSlateRoundedBoxBrush(SapienUI::Soot, 3.f, SapienUI::Ochre, 2.f));
	auto Button = [this](const FText& Label, FSimpleDelegate Action, TSharedPtr<SWidget>* Out)
	{
		TSharedRef<SButton> B = SNew(SButton).ButtonStyle(&ButtonStyle).HAlign(HAlign_Center).ContentPadding(FMargin(20.f, 12.f))
			.OnClicked_Lambda([Action]() { Action.ExecuteIfBound(); return FReply::Handled(); })
			[ SapienUI::Text(Label, 16) ];
		if (Out) *Out = B;
		return SNew(SBox).WidthOverride(320.f).Padding(FMargin(0.f, 5.f))[ B ];
	};
	const int32 Seconds = FMath::FloorToInt(InArgs._SurvivedSeconds);
	const FString Lived = FString::Printf(TEXT("%d min %02d s  (%.1f days)"), Seconds / 60, Seconds % 60,
		InArgs._SurvivedSeconds / FSapienClock::DaySeconds);
	auto Row = [](const FText& Label, const FString& Value)
	{
		return SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[ SapienUI::Text(Label, 12, false, SapienUI::Ash) ]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, 2.f, 0.f, 16.f)[ SapienUI::Text(FText::FromString(Value), 22, true) ];
	};
	ChildSlot
	[
		SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).BorderBackgroundColor(FLinearColor(0.004f, 0.002f, 0.002f, 0.94f))
		.HAlign(HAlign_Center).VAlign(VAlign_Center)
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, 0.f, 0.f, 30.f)
			[ SapienUI::Text(LOCTEXT("Dead", "You died"), 54, true, FLinearColor(0.75f, 0.10f, 0.06f)) ]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[ Row(LOCTEXT("Cause", "Cause of death"), InArgs._Cause) ]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[ Row(LOCTEXT("Lived", "Survived"), Lived) ]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, 16.f, 0.f, 0.f)[ Button(LOCTEXT("NewGame2", "New Game"), InArgs._OnNewGame, &NewGameButton) ]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[ Button(LOCTEXT("MainMenu", "Main Menu"), InArgs._OnMainMenu, nullptr) ]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[ Button(LOCTEXT("Quit2", "Quit"), InArgs._OnQuit, nullptr) ]
		]
	];
}

#undef LOCTEXT_NAMESPACE
