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

	ChildSlot
	.HAlign(HAlign_Left)
	.VAlign(VAlign_Bottom)
	.Padding(20)
	[
		SNew(SBorder)
		.Padding(8)
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
			[
				SNew(STextBlock).Text(this, &SSapienHud::GetFoodText)
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
			[
				SNew(SBox)
				.WidthOverride(220.f)
				.HeightOverride(16.f)
				[
					SNew(SProgressBar)
					.Percent(this, &SSapienHud::GetFoodPercent)
					.FillColorAndOpacity(FLinearColor(0.85f, 0.55f, 0.15f))
				]
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
			[
				SNew(STextBlock).Text(this, &SSapienHud::GetThirstText)
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
			[
				SNew(SBox)
				.WidthOverride(220.f)
				.HeightOverride(16.f)
				[
					SNew(SProgressBar)
					.Percent(this, &SSapienHud::GetThirstPercent)
					.FillColorAndOpacity(FLinearColor(0.20f, 0.65f, 0.95f))
				]
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
			[
				SNew(STextBlock).Text(this, &SSapienHud::GetFatigueText)
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
			[
				SNew(SBox)
				.WidthOverride(220.f)
				.HeightOverride(16.f)
				[
					SNew(SProgressBar)
					.Percent(this, &SSapienHud::GetFatiguePercent)
					.FillColorAndOpacity(FLinearColor(0.75f, 0.45f, 0.90f))
				]
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
			[
				SNew(STextBlock).Text(this, &SSapienHud::GetStaminaText)
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
			[
				SNew(SBox)
				.WidthOverride(220.f)
				.HeightOverride(16.f)
				[
					SNew(SProgressBar)
					.Percent(this, &SSapienHud::GetStaminaPercent)
					.FillColorAndOpacity(FLinearColor(0.25f, 0.85f, 0.35f))
				]
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
			[
				SNew(STextBlock).Text(this, &SSapienHud::GetOxygenText)
			]
			+ SVerticalBox::Slot().AutoHeight()
			[
				SNew(SBox)
				.WidthOverride(220.f)
				.HeightOverride(16.f)
				[
					SNew(SProgressBar)
					.Percent(this, &SSapienHud::GetOxygenPercent)
					.FillColorAndOpacity(FLinearColor(0.30f, 0.90f, 0.95f))
				]
			]
		]
	];
}

TOptional<float> SSapienHud::GetFoodPercent() const
{
	if (const ASapienCharacter* Char = Character.Get())
	{
		return Char->MaxFoodBar > 0.f ? Char->FoodBar / Char->MaxFoodBar : 0.f;
	}
	return 0.f;
}

FText SSapienHud::GetFoodText() const
{
	if (const ASapienCharacter* Char = Character.Get())
	{
		return FText::FromString(FString::Printf(TEXT("Food: %.1f / %.0f"), Char->FoodBar, Char->MaxFoodBar));
	}
	return FText::FromString(TEXT("Food: --"));
}

TOptional<float> SSapienHud::GetThirstPercent() const
{
	if (const ASapienCharacter* Char = Character.Get())
	{
		return Char->MaxThirstBar > 0.f ? Char->ThirstBar / Char->MaxThirstBar : 0.f;
	}
	return 0.f;
}

FText SSapienHud::GetThirstText() const
{
	if (const ASapienCharacter* Char = Character.Get())
	{
		return FText::FromString(FString::Printf(TEXT("Thirst: %.1f / %.0f"), Char->ThirstBar, Char->MaxThirstBar));
	}
	return FText::FromString(TEXT("Thirst: --"));
}

TOptional<float> SSapienHud::GetFatiguePercent() const
{
	if (const ASapienCharacter* Char = Character.Get())
	{
		return Char->MaxFatigueBar > 0.f ? Char->FatigueBar / Char->MaxFatigueBar : 0.f;
	}
	return 0.f;
}

FText SSapienHud::GetFatigueText() const
{
	if (const ASapienCharacter* Char = Character.Get())
	{
		return FText::FromString(FString::Printf(TEXT("Fatigue: %.1f / %.0f"), Char->FatigueBar, Char->MaxFatigueBar));
	}
	return FText::FromString(TEXT("Fatigue: --"));
}

TOptional<float> SSapienHud::GetStaminaPercent() const
{
	if (const ASapienCharacter* Char = Character.Get())
	{
		return Char->MaxStaminaBar > 0.f ? Char->StaminaBar / Char->MaxStaminaBar : 0.f;
	}
	return 0.f;
}

FText SSapienHud::GetStaminaText() const
{
	if (const ASapienCharacter* Char = Character.Get())
	{
		return FText::FromString(FString::Printf(TEXT("Stamina: %.1f / %.0f"), Char->StaminaBar, Char->MaxStaminaBar));
	}
	return FText::FromString(TEXT("Stamina: --"));
}

TOptional<float> SSapienHud::GetOxygenPercent() const
{
	if (const ASapienCharacter* Char = Character.Get())
	{
		return Char->MaxOxygenBar > 0.f ? Char->OxygenBar / Char->MaxOxygenBar : 0.f;
	}
	return 0.f;
}

FText SSapienHud::GetOxygenText() const
{
	if (const ASapienCharacter* Char = Character.Get())
	{
		return FText::FromString(FString::Printf(TEXT("Oxygen: %.1f / %.0f"), Char->OxygenBar, Char->MaxOxygenBar));
	}
	return FText::FromString(TEXT("Oxygen: --"));
}
