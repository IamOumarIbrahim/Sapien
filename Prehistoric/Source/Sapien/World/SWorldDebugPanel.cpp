#include "World/SWorldDebugPanel.h"
#include "World/SapienClockSubsystem.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Text/STextBlock.h"

void SWorldDebugPanel::Construct(const FArguments& InArgs, USapienClockSubsystem* InSubsystem)
{
	Subsystem = InSubsystem;
	// The empty part of the screen must not block clicks.
	SetVisibility(EVisibility::SelfHitTestInvisible);

	TSharedRef<SHorizontalBox> WeatherRow = SNew(SHorizontalBox);
	for (EWeatherType Type : { EWeatherType::Clear, EWeatherType::Rain, EWeatherType::Snow,
		EWeatherType::Sunny, EWeatherType::Cloudy, EWeatherType::Foggy })
	{
		WeatherRow->AddSlot().AutoWidth().Padding(2)
		[
			MakeButton(StaticEnum<EWeatherType>()->GetDisplayValueAsText(Type),
				[Type](FSapienClock& Clock) { Clock.Weather = Type; })
		];
	}

	TSharedRef<SHorizontalBox> MoonRow = SNew(SHorizontalBox);
	for (ESapienMoonPhase Phase : { ESapienMoonPhase::NewMoon, ESapienMoonPhase::Waxing,
		ESapienMoonPhase::FullMoon, ESapienMoonPhase::Waning })
	{
		MoonRow->AddSlot().AutoWidth().Padding(2)
		[
			MakeButton(StaticEnum<ESapienMoonPhase>()->GetDisplayValueAsText(Phase),
				[Phase](FSapienClock& Clock) { Clock.SkipToMoonPhase(Phase); })
		];
	}

	TSharedRef<SHorizontalBox> TimeRow = SNew(SHorizontalBox);
	const TPair<const TCHAR*, double> Steps[] = {
		{ TEXT("+6 hours"), FSapienClock::DaySeconds / 4.0 },
		{ TEXT("+1 day"), FSapienClock::DaySeconds },
		{ TEXT("+1 season"), FSapienClock::SeasonSeconds } };
	for (const auto& Step : Steps)
	{
		const double Seconds = Step.Value;
		TimeRow->AddSlot().AutoWidth().Padding(2)
		[
			MakeButton(FText::FromString(Step.Key),
				[Seconds](FSapienClock& Clock) { Clock.Advance(Seconds); })
		];
	}

	ChildSlot
	.HAlign(HAlign_Left)
	.VAlign(VAlign_Top)
	.Padding(16)
	[
		SNew(SBorder)
		.Padding(8)
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight()[ WeatherRow ]
			+ SVerticalBox::Slot().AutoHeight()[ MoonRow ]
			+ SVerticalBox::Slot().AutoHeight()[ TimeRow ]
			+ SVerticalBox::Slot().AutoHeight().Padding(2)
			[
				SNew(STextBlock).Text(this, &SWorldDebugPanel::GetReadout)
			]
		]
	];
}

TSharedRef<SWidget> SWorldDebugPanel::MakeButton(const FText& Label, TFunction<void(FSapienClock&)> Action)
{
	return SNew(SButton)
		.IsFocusable(false)
		.Text(Label)
		.OnClicked_Lambda([this, Action]()
		{
			if (USapienClockSubsystem* Owner = Subsystem.Get())
			{
				Action(Owner->Clock);
			}
			return FReply::Handled();
		});
}

FText SWorldDebugPanel::GetReadout() const
{
	const USapienClockSubsystem* Owner = Subsystem.Get();
	if (!Owner)
	{
		return FText::FromString(TEXT("no clock"));
	}
	const FSapienClock& Clock = Owner->Clock;
	return FText::FromString(FString::Printf(
		TEXT("hour: %.1f (%s)\nseason: %s\nweather: %s\nmoon: %s\nvisibility: %g\ntemp: %g\nsky_light: %g\ntide: %g"),
		Clock.GetGameHour(), Clock.IsDay() ? TEXT("day") : TEXT("night"),
		*StaticEnum<ESapienSeason>()->GetDisplayValueAsText(Clock.GetSeason()).ToString(),
		*StaticEnum<EWeatherType>()->GetDisplayValueAsText(Clock.Weather).ToString(),
		*StaticEnum<ESapienMoonPhase>()->GetDisplayValueAsText(Clock.GetMoonPhase()).ToString(),
		Clock.GetVisibility(), Clock.GetTemperature(), Clock.GetMoonSkyLight(), Clock.GetTideLevel()));
}
