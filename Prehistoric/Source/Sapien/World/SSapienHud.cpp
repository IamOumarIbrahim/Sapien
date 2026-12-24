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
			+ SVerticalBox::Slot().AutoHeight()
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
