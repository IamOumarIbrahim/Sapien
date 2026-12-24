#include "World/SWorldDebugPanel.h"
#include "World/SapienClockSubsystem.h"
#include "Entities/SapienEntityActor.h"
#include "Entities/SapienEntityTypes.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SWrapBox.h"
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

	TSharedRef<SWrapBox> EventRow = SNew(SWrapBox).PreferredSize(600.f);
	for (ESapienEvent Ev : { ESapienEvent::None, ESapienEvent::VolcanoEruption, ESapienEvent::Drought,
		ESapienEvent::Flood, ESapienEvent::Sandstorm, ESapienEvent::Snowstorm,
		ESapienEvent::Earthquake, ESapienEvent::LunarEclipse, ESapienEvent::SolarEclipse })
	{
		EventRow->AddSlot().Padding(2)
		[
			MakeButton(StaticEnum<ESapienEvent>()->GetDisplayValueAsText(Ev),
				[Ev](FSapienClock& Clock) { Clock.CurrentEvent = Ev; })
		];
	}

	TSharedRef<SWrapBox> EntityRow = SNew(SWrapBox).PreferredSize(600.f);
	for (const FSapienEntityDef& Def : GetSapienEntityDefs())
	{
		EntityRow->AddSlot().Padding(2)
		[
			SNew(SButton)
			.IsFocusable(false)
			.Text(FText::FromString(FString::Printf(TEXT("+%s"), *Def.Name)))
			.OnClicked_Lambda([this, Def]()
			{
				if (USapienClockSubsystem* Owner = Subsystem.Get())
				{
					if (UWorld* World = Owner->GetWorld())
					{
						FVector SpawnLoc = FVector(0.f, 0.f, Def.SphereRadius);
						FRotator SpawnRot = FRotator::ZeroRotator;
						if (APlayerController* PC = World->GetFirstPlayerController())
						{
							FVector CamLoc;
							FRotator CamRot;
							PC->GetPlayerViewPoint(CamLoc, CamRot);
							SpawnLoc = CamLoc + CamRot.Vector() * 350.f;
							SpawnRot = FRotator(0.f, CamRot.Yaw + 180.f, 0.f);
						}
						if (ASapienEntityActor* Actor = World->SpawnActor<ASapienEntityActor>(SpawnLoc, SpawnRot))
						{
							Actor->InitFromDef(Def);
						}
					}
				}
				return FReply::Handled();
			})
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
			+ SVerticalBox::Slot().AutoHeight()[ EventRow ]
			+ SVerticalBox::Slot().AutoHeight()[ EntityRow ]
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
		TEXT("hour: %.1f (%s)\nseason: %s\nweather: %s\nmoon: %s\nevent: %s\nvisibility: %g\ntemp: %g\nsky_light: %g\ntide: %g"),
		Clock.GetGameHour(), Clock.IsDay() ? TEXT("day") : TEXT("night"),
		*StaticEnum<ESapienSeason>()->GetDisplayValueAsText(Clock.GetSeason()).ToString(),
		*StaticEnum<EWeatherType>()->GetDisplayValueAsText(Clock.Weather).ToString(),
		*StaticEnum<ESapienMoonPhase>()->GetDisplayValueAsText(Clock.GetMoonPhase()).ToString(),
		*StaticEnum<ESapienEvent>()->GetDisplayValueAsText(Clock.CurrentEvent).ToString(),
		Clock.GetVisibility(), Clock.GetTemperature(), Clock.GetMoonSkyLight(), Clock.GetTideLevel()));
}
