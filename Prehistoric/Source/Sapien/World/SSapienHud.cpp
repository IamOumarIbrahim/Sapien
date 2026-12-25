#include "World/SSapienHud.h"
#include "SapienCharacter.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Layout/SUniformGridPanel.h"
#include "Widgets/Input/SButton.h"
#include "Audio/SapienAudioSubsystem.h"
#include "Input/DragAndDrop.h"
#include "Styling/CoreStyle.h"
#include "Entities/SapienCampfireActor.h"

class FInventoryDragDropOp : public FDragDropOperation
{
public:
	DRAG_DROP_OPERATOR_TYPE(FInventoryDragDropOp, FDragDropOperation)
	int32 SourceIndex = INDEX_NONE;
	FString ItemName;

	static TSharedRef<FInventoryDragDropOp> New(int32 InSourceIndex, const FString& InItemName)
	{
		TSharedRef<FInventoryDragDropOp> Op = MakeShared<FInventoryDragDropOp>();
		Op->SourceIndex = InSourceIndex;
		Op->ItemName = InItemName;
		Op->Construct();
		return Op;
	}
};

class SInventorySlot : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SInventorySlot) : _SlotIndex(0), _IsHotbar(false) {}
		SLATE_ARGUMENT(TWeakObjectPtr<ASapienCharacter>, Character)
		SLATE_ARGUMENT(int32, SlotIndex)
		SLATE_ARGUMENT(bool, IsHotbar)
	SLATE_END_ARGS()

	void Construct(const FArguments& InArgs)
	{
		Character = InArgs._Character;
		SlotIndex = InArgs._SlotIndex;

		const FLinearColor BgColor = InArgs._IsHotbar
			? FLinearColor(0.55f, 0.40f, 0.10f, 0.92f)
			: FLinearColor(0.10f, 0.10f, 0.13f, 0.92f);

		ChildSlot
		[
			SNew(SBox)
			.WidthOverride(76.f)
			.HeightOverride(76.f)
			[
				SNew(SBorder)
				.BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
				.BorderBackgroundColor(BgColor)
				.Padding(4)
				.HAlign(HAlign_Center)
				.VAlign(VAlign_Center)
				[
					SNew(STextBlock)
					.Text_Lambda([this]()
					{
						const auto* C = Character.Get();
						if (C && C->InventoryItems.IsValidIndex(SlotIndex) && !C->InventoryItems[SlotIndex].IsEmpty())
						{
							return FText::FromString(C->InventoryItems[SlotIndex]);
						}
						return FText::GetEmpty();
					})
				]
			]
		];
	}

	virtual FReply OnMouseButtonDown(const FGeometry& MyGeometry, const FPointerEvent& MouseEvent) override
	{
		const auto* C = Character.Get();
		if (MouseEvent.GetEffectingButton() == EKeys::LeftMouseButton && C && C->InventoryItems.IsValidIndex(SlotIndex) && !C->InventoryItems[SlotIndex].IsEmpty())
		{
			return FReply::Handled().DetectDrag(SharedThis(this), EKeys::LeftMouseButton);
		}
		return FReply::Unhandled();
	}

	virtual FReply OnDragDetected(const FGeometry& MyGeometry, const FPointerEvent& MouseEvent) override
	{
		const auto* C = Character.Get();
		if (C && C->InventoryItems.IsValidIndex(SlotIndex) && !C->InventoryItems[SlotIndex].IsEmpty())
		{
			return FReply::Handled().BeginDragDrop(FInventoryDragDropOp::New(SlotIndex, C->InventoryItems[SlotIndex]));
		}
		return FReply::Unhandled();
	}

	virtual FReply OnDrop(const FGeometry& MyGeometry, const FDragDropEvent& DragDropEvent) override
	{
		TSharedPtr<FInventoryDragDropOp> Op = DragDropEvent.GetOperationAs<FInventoryDragDropOp>();
		ASapienCharacter* C = Character.Get();
		if (Op.IsValid() && C && C->InventoryItems.IsValidIndex(Op->SourceIndex) && C->InventoryItems.IsValidIndex(SlotIndex) && Op->SourceIndex != SlotIndex)
		{
			Swap(C->InventoryItems[Op->SourceIndex], C->InventoryItems[SlotIndex]);
			return FReply::Handled();
		}
		return FReply::Unhandled();
	}

private:
	TWeakObjectPtr<ASapienCharacter> Character;
	int32 SlotIndex = 0;
};

class SCraftingInputSlot : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SCraftingInputSlot) : _SlotIndex(0) {}
		SLATE_ARGUMENT(TWeakObjectPtr<ASapienCharacter>, Character)
		SLATE_ARGUMENT(int32, SlotIndex)
	SLATE_END_ARGS()

	void Construct(const FArguments& InArgs)
	{
		Character = InArgs._Character;
		SlotIndex = InArgs._SlotIndex;
		ChildSlot
		[
			SNew(SBox)
			.WidthOverride(140.f)
			.HeightOverride(76.f)
			[
				SNew(SBorder)
				.BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
				.BorderBackgroundColor(FLinearColor(0.12f, 0.12f, 0.15f, 0.95f))
				.HAlign(HAlign_Center)
				.VAlign(VAlign_Center)
				[
					SNew(STextBlock)
					.Text_Lambda([this]()
					{
						const auto* C = Character.Get();
						if (C)
						{
							const FString& Item = (SlotIndex == 0) ? C->CraftingInputItem : C->CraftingInputItem2;
							if (!Item.IsEmpty())
							{
								return FText::FromString(Item);
							}
						}
						return FText::FromString(TEXT("Drop Stick"));
					})
				]
			]
		];
	}

	virtual FReply OnDrop(const FGeometry& MyGeometry, const FDragDropEvent& DragDropEvent) override
	{
		TSharedPtr<FInventoryDragDropOp> Op = DragDropEvent.GetOperationAs<FInventoryDragDropOp>();
		ASapienCharacter* C = Character.Get();
		if (Op.IsValid() && C && C->InventoryItems.IsValidIndex(Op->SourceIndex))
		{
			FString& TargetSlot = (SlotIndex == 0) ? C->CraftingInputItem : C->CraftingInputItem2;
			if (TargetSlot.IsEmpty())
			{
				TargetSlot = C->InventoryItems[Op->SourceIndex];
				C->InventoryItems[Op->SourceIndex].Empty();
				int32 Used = 0;
				for (const FString& Item : C->InventoryItems) { if (!Item.IsEmpty()) ++Used; }
				C->InventorySlotsUsed = Used;
				return FReply::Handled();
			}
		}
		return FReply::Unhandled();
	}

private:
	TWeakObjectPtr<ASapienCharacter> Character;
	int32 SlotIndex = 0;
};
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

	TSharedRef<SUniformGridPanel> InvGrid = SNew(SUniformGridPanel).SlotPadding(FMargin(4.f));
	for (int32 Index = 0; Index < 25; ++Index)
	{
		const bool bIsHotbar = (Index >= 20);
		InvGrid->AddSlot(Index % 5, Index / 5)
		[
			SNew(SInventorySlot)
			.Character(Character)
			.SlotIndex(Index)
			.IsHotbar(bIsHotbar)
		];
	}

	TSharedRef<SHorizontalBox> HotbarBox = SNew(SHorizontalBox);
	for (int32 Index = 20; Index < 25; ++Index)
	{
		HotbarBox->AddSlot()
		.AutoWidth()
		.Padding(3, 0)
		[
			SNew(SBox)
			.WidthOverride(68.f)
			.HeightOverride(68.f)
			[
				SNew(SBorder)
				.BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
				.BorderBackgroundColor_Lambda([this, Index]()
				{
					const auto* C = Character.Get();
					const bool bActive = (C && C->ActiveHotbarSlot == (Index - 20));
					return bActive ? FLinearColor(0.85f, 0.65f, 0.15f, 0.98f) : FLinearColor(0.55f, 0.40f, 0.10f, 0.92f);
				})
				.HAlign(HAlign_Center)
				.VAlign(VAlign_Center)
				[
					SNew(STextBlock)
					.Text_Lambda([this, Index]()
					{
						const auto* C = Character.Get();
						if (C && C->InventoryItems.IsValidIndex(Index))
						{
							return FText::FromString(C->InventoryItems[Index]);
						}
						return FText::FromString(FString::Printf(TEXT("%d"), Index - 19));
					})
				]
			]
		];
	}

	ChildSlot
	[
		SNew(SOverlay)
		+ SOverlay::Slot()
		.HAlign(HAlign_Center)
		.VAlign(VAlign_Bottom)
		.Padding(0, 0, 0, 20)
		[
			SNew(SBorder)
			.BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
			.BorderBackgroundColor(FLinearColor(0.05f, 0.05f, 0.07f, 0.85f))
			.Padding(6)
			[
				HotbarBox
			]
		]
		+ SOverlay::Slot()
		.HAlign(HAlign_Left)
		.VAlign(VAlign_Bottom)
		.Padding(20)
		[
			SNew(SBorder)
			.BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
			.BorderBackgroundColor(FLinearColor(0.05f, 0.05f, 0.07f, 0.85f))
			.Padding(8)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 12, 0)[ LeftCol ]
				+ SHorizontalBox::Slot().AutoWidth()[ RightCol ]
			]
		]
		+ SOverlay::Slot()
		.HAlign(HAlign_Center)
		.VAlign(VAlign_Center)
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth()
			[
				SNew(SBorder)
				.BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
				.BorderBackgroundColor(FLinearColor(0.05f, 0.05f, 0.07f, 0.90f))
				.Padding(12)
				.Visibility_Lambda([this]()
				{
					const auto* C = Character.Get();
					return (C && C->bInventoryOpen) ? EVisibility::Visible : EVisibility::Collapsed;
				})
				[
					SNew(SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
					[
						SNew(STextBlock)
						.Text_Lambda([this]()
						{
							const auto* C = Character.Get();
							return C ? FText::FromString(FString::Printf(TEXT("Inventory (%d / %d)"), C->InventorySlotsUsed, C->MaxInventorySlots)) : FText::FromString(TEXT("Inventory"));
						})
					]
					+ SVerticalBox::Slot().AutoHeight()
					[
						InvGrid
					]
				]
			]
			+ SHorizontalBox::Slot().AutoWidth().Padding(16, 0, 0, 0)
			[
				SNew(SBorder)
				.BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
				.BorderBackgroundColor(FLinearColor(0.05f, 0.05f, 0.07f, 0.90f))
				.Padding(12)
				.Visibility_Lambda([this]()
				{
					const auto* C = Character.Get();
					return (C && C->bCraftingOpen) ? EVisibility::Visible : EVisibility::Collapsed;
				})
				[
					SNew(SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
					[
						SNew(STextBlock).Text(FText::FromString(TEXT("Crafting Table")))
					]
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
					[
						SNew(SCraftingInputSlot).Character(Character).SlotIndex(0)
					]
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
					[
						SNew(SCraftingInputSlot).Character(Character).SlotIndex(1)
					]
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
					[
						SNew(SButton)
						.Text(FText::FromString(TEXT("Craft Wooden Spear (1 Stick)")))
						.OnClicked_Lambda([this]()
						{
							ASapienCharacter* C = Character.Get();
							if (C && C->CraftingInputItem == TEXT("Stick"))
							{
								C->CraftingInputItem.Empty();
								for (int32 i = 0; i < C->InventoryItems.Num(); ++i)
								{
									if (C->InventoryItems[i].IsEmpty())
									{
										C->InventoryItems[i] = TEXT("Wooden Spear");
										break;
									}
								}
								int32 Used = 0;
								for (const FString& Item : C->InventoryItems) { if (!Item.IsEmpty()) ++Used; }
								C->InventorySlotsUsed = Used;
								USapienAudioSubsystem::Cue(C, TEXT("craft"), 0.8f);
							}
							return FReply::Handled();
						})
					]
					+ SVerticalBox::Slot().AutoHeight()
					[
						SNew(SButton)
						.Text(FText::FromString(TEXT("Craft Fire (2 Sticks)")))
						.OnClicked_Lambda([this]()
						{
							ASapienCharacter* C = Character.Get();
							if (C && C->CraftingInputItem == TEXT("Stick") && C->CraftingInputItem2 == TEXT("Stick"))
							{
								C->CraftingInputItem.Empty();
								C->CraftingInputItem2.Empty();
								USapienAudioSubsystem::Cue(C, TEXT("craft"), 0.8f);
								USapienAudioSubsystem::Cue(C, TEXT("fire_start"), 0.9f);
								if (UWorld* World = C->GetWorld())
								{
									const FVector SpawnLoc = C->GetActorLocation() + C->GetActorForwardVector() * 180.f;
									World->SpawnActor<ASapienCampfireActor>(ASapienCampfireActor::StaticClass(), FVector(SpawnLoc.X, SpawnLoc.Y, 30.f), FRotator::ZeroRotator);
								}
							}
							return FReply::Handled();
						})
					]
				]
			]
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
