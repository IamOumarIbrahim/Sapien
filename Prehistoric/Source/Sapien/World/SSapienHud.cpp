#include "World/SSapienHud.h"
#include "SapienCharacter.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Notifications/SProgressBar.h"
#include "Widgets/Text/STextBlock.h"

void SSapienHud::Construct(const FArguments& InArgs, ASapienCharacter* InCharacter)
{
	Character = InCharacter;
	SetVisibility(EVisibility::SelfHitTestInvisible);

	TSharedRef<SVerticalBox> LeftCol = SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
		[
			MakeBar(
				[this]() -> TOptional<float> { const auto* C = Character.Get(); return (C && C->MaxHealthBar > 0.f) ? C->HealthBar / C->MaxHealthBar : 0.f; },
				[this]() { const auto* C = Character.Get(); return C ? FText::FromString(FString::Printf(TEXT("Health: %.1f / %.0f"), C->HealthBar, C->MaxHealthBar)) : FText::FromString(TEXT("Health: --")); },
				FLinearColor(0.90f, 0.20f, 0.20f))
		]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
		[
			MakeBar(
				[this]() -> TOptional<float> { const auto* C = Character.Get(); return (C && C->MaxFoodBar > 0.f) ? C->FoodBar / C->MaxFoodBar : 0.f; },
				[this]() { const auto* C = Character.Get(); return C ? FText::FromString(FString::Printf(TEXT("Food: %.1f / %.0f"), C->FoodBar, C->MaxFoodBar)) : FText::FromString(TEXT("Food: --")); },
				FLinearColor(0.85f, 0.55f, 0.15f))
		]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
		[
			MakeBar(
				[this]() -> TOptional<float> { const auto* C = Character.Get(); return (C && C->MaxThirstBar > 0.f) ? C->ThirstBar / C->MaxThirstBar : 0.f; },
				[this]() { const auto* C = Character.Get(); return C ? FText::FromString(FString::Printf(TEXT("Thirst: %.1f / %.0f"), C->ThirstBar, C->MaxThirstBar)) : FText::FromString(TEXT("Thirst: --")); },
				FLinearColor(0.20f, 0.65f, 0.95f))
		]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
		[
			MakeBar(
				[this]() -> TOptional<float> { const auto* C = Character.Get(); return (C && C->MaxFatigueBar > 0.f) ? C->FatigueBar / C->MaxFatigueBar : 0.f; },
				[this]() { const auto* C = Character.Get(); return C ? FText::FromString(FString::Printf(TEXT("Fatigue: %.1f / %.0f"), C->FatigueBar, C->MaxFatigueBar)) : FText::FromString(TEXT("Fatigue: --")); },
				FLinearColor(0.75f, 0.45f, 0.90f))
		]
		+ SVerticalBox::Slot().AutoHeight()
		[
			MakeBar(
				[this]() -> TOptional<float> { const auto* C = Character.Get(); return (C && C->MaxStaminaBar > 0.f) ? C->StaminaBar / C->MaxStaminaBar : 0.f; },
				[this]() { const auto* C = Character.Get(); return C ? FText::FromString(FString::Printf(TEXT("Stamina: %.1f / %.0f"), C->StaminaBar, C->MaxStaminaBar)) : FText::FromString(TEXT("Stamina: --")); },
				FLinearColor(0.25f, 0.85f, 0.35f))
		];

	TSharedRef<SVerticalBox> RightCol = SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
		[
			MakeBar(
				[this]() -> TOptional<float> { const auto* C = Character.Get(); return (C && C->MaxOxygenBar > 0.f) ? C->OxygenBar / C->MaxOxygenBar : 0.f; },
				[this]() { const auto* C = Character.Get(); return C ? FText::FromString(FString::Printf(TEXT("Oxygen: %.1f / %.0f"), C->OxygenBar, C->MaxOxygenBar)) : FText::FromString(TEXT("Oxygen: --")); },
				FLinearColor(0.30f, 0.90f, 0.95f))
		]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
		[
			MakeBar(
				[this]() -> TOptional<float> { const auto* C = Character.Get(); return C ? C->HygieneBar / 100.f : 0.f; },
				[this]() { const auto* C = Character.Get(); return C ? FText::FromString(FString::Printf(TEXT("Hygiene: %.1f / 100"), C->HygieneBar)) : FText::FromString(TEXT("Hygiene: --")); },
				FLinearColor(0.50f, 0.85f, 0.75f))
		]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
		[
			MakeBar(
				[this]() -> TOptional<float> { const auto* C = Character.Get(); return C ? C->GutHealthBar / 100.f : 0.f; },
				[this]() { const auto* C = Character.Get(); return C ? FText::FromString(FString::Printf(TEXT("Gut Health: %.1f / 100"), C->GutHealthBar)) : FText::FromString(TEXT("Gut Health: --")); },
				FLinearColor(0.65f, 0.80f, 0.25f))
		]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
		[
			MakeBar(
				[this]() -> TOptional<float> { const auto* C = Character.Get(); return C ? C->SanityBar / 100.f : 0.f; },
				[this]() { const auto* C = Character.Get(); return C ? FText::FromString(FString::Printf(TEXT("Sanity: %.1f / 100"), C->SanityBar)) : FText::FromString(TEXT("Sanity: --")); },
				FLinearColor(0.95f, 0.85f, 0.30f))
		]
		+ SVerticalBox::Slot().AutoHeight()
		[
			MakeBar(
				[this]() -> TOptional<float> { const auto* C = Character.Get(); return C ? (C->BodyTemp - 30.f) / 12.f : 0.5f; },
				[this]() { const auto* C = Character.Get(); return C ? FText::FromString(FString::Printf(TEXT("Body Temp: %.1f C"), C->BodyTemp)) : FText::FromString(TEXT("Body Temp: --")); },
				FLinearColor(0.95f, 0.45f, 0.30f))
		];

	ChildSlot
	.HAlign(HAlign_Left)
	.VAlign(VAlign_Bottom)
	.Padding(20)
	[
		SNew(SBorder)
		.Padding(8)
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 12, 0)[ LeftCol ]
			+ SHorizontalBox::Slot().AutoWidth()[ RightCol ]
		]
	];
}

TSharedRef<SWidget> SSapienHud::MakeBar(TFunction<TOptional<float>()> PercentFn, TFunction<FText()> TextFn, FLinearColor Color)
{
	return SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 2)
		[
			SNew(STextBlock).Text_Lambda([TextFn]() { return TextFn(); })
		]
		+ SVerticalBox::Slot().AutoHeight()
		[
			SNew(SBox)
			.WidthOverride(170.f)
			.HeightOverride(12.f)
			[
				SNew(SProgressBar)
				.Percent_Lambda([PercentFn]() { return PercentFn(); })
				.FillColorAndOpacity(Color)
			]
		];
}
