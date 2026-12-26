#include "World/SSapienHud.h"
#include "SapienCharacter.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Layout/SUniformGridPanel.h"
#include "Widgets/Input/SButton.h"
#include "Audio/SapienAudioSubsystem.h"
#include "Input/DragAndDrop.h"
#include "Styling/CoreStyle.h"
#include "Entities/SapienItems.h"
#include "SapienPlayerController.h"
#include "UI/SapienUIStyle.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Notifications/SProgressBar.h"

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

/** One inventory or hotbar place. Drag to move, click to hold, right click to use. */
class SInventorySlot : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SInventorySlot) : _SlotIndex(0) {}
		SLATE_ARGUMENT(TWeakObjectPtr<ASapienCharacter>, Character)
		SLATE_ARGUMENT(int32, SlotIndex)
	SLATE_END_ARGS()

	void Construct(const FArguments& InArgs)
	{
		Character = InArgs._Character;
		SlotIndex = InArgs._SlotIndex;
		static const FSlateRoundedBoxBrush Plain(SapienUI::Charcoal, 3.f, SapienUI::Edge, 1.f);
		static const FSlateRoundedBoxBrush Held(FLinearColor(0.11f, 0.062f, 0.016f, 1.f), 3.f, SapienUI::Ochre, 3.f);
		SetToolTip(SapienUI::Tip(TAttribute<FText>::CreateLambda([this]()
		{
			const FString Name = Item();
			if (Name.IsEmpty()) return FText::FromString(SlotIndex >= 20 ? TEXT("Empty hand slot") : TEXT("Empty"));
			const FSapienItemInfo I = SapienItems::Info(Name);
			FString Out = FString::Printf(TEXT("%s  (%s)\n%s\n%s"), *Name, SapienItems::KindName(I.Kind), *I.Description, *I.Use);
			if (I.Food > 0.f) Out += FString::Printf(TEXT("\nHunger +%.0f, gut %+.0f"), I.Food, I.Gut);
			return FText::FromString(Out);
		})));

		ChildSlot
		[
			SNew(SBox).WidthOverride(92.f).HeightOverride(82.f)
			[
				SNew(SBorder)
				.BorderImage_Lambda([this]() { const auto* C = Character.Get(); return C && SlotIndex == 20 + C->ActiveHotbarSlot ? &Held : &Plain; })
				.Padding(5.f)
				[
					SNew(SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight()
					[
						SNew(SHorizontalBox)
						+ SHorizontalBox::Slot().FillWidth(1.f)
						[
							SapienUI::Text(TAttribute<FText>::CreateLambda([this]()
							{
								// The hotbar shows its key; other places show the item's category.
								if (SlotIndex >= 20) return FText::AsNumber(SlotIndex - 19);
								return Item().IsEmpty() ? FText::GetEmpty() : FText::FromString(SapienItems::KindName(SapienItems::Info(Item()).Kind));
							}), 9, true, SapienUI::Ash)
						]
						+ SHorizontalBox::Slot().AutoWidth()
						[
							SapienUI::Text(TAttribute<FText>::CreateLambda([this]()
							{
								const auto* C = Character.Get();
								const int32 N = C && !Item().IsEmpty() ? C->CountItem(Item()) : 0;
								return N > 1 ? FText::FromString(FString::Printf(TEXT("x%d"), N)) : FText::GetEmpty();
							}), 10, true, SapienUI::Ochre)
						]
					]
					+ SVerticalBox::Slot().FillHeight(1.f).VAlign(VAlign_Center)
					[
						SNew(STextBlock)
						.Text_Lambda([this]() { return FText::FromString(Item()); })
						.Font(SapienUI::Font(10, true))
						.ColorAndOpacity(SapienUI::Bone)
						.Justification(ETextJustify::Center)
						.AutoWrapText(true)
					]
				]
			]
		];
	}

	virtual FReply OnMouseButtonDown(const FGeometry& Geometry, const FPointerEvent& Event) override
	{
		ASapienCharacter* C = Character.Get();
		if (!C || Item().IsEmpty()) return FReply::Unhandled();
		if (Event.GetEffectingButton() == EKeys::RightMouseButton)
		{
			C->UseSlot(SlotIndex);
			return FReply::Handled();
		}
		return FReply::Handled().DetectDrag(SharedThis(this), EKeys::LeftMouseButton);
	}

	virtual FReply OnMouseButtonUp(const FGeometry& Geometry, const FPointerEvent& Event) override
	{
		ASapienCharacter* C = Character.Get();
		if (!C || Event.GetEffectingButton() != EKeys::LeftMouseButton || Item().IsEmpty()) return FReply::Unhandled();
		C->EquipSlot(SlotIndex);
		return FReply::Handled();
	}

	virtual FReply OnDragDetected(const FGeometry& Geometry, const FPointerEvent& Event) override
	{
		if (Item().IsEmpty()) return FReply::Unhandled();
		return FReply::Handled().BeginDragDrop(FInventoryDragDropOp::New(SlotIndex, Item()));
	}

	virtual FReply OnDrop(const FGeometry& Geometry, const FDragDropEvent& Event) override
	{
		TSharedPtr<FInventoryDragDropOp> Op = Event.GetOperationAs<FInventoryDragDropOp>();
		ASapienCharacter* C = Character.Get();
		if (!Op.IsValid() || !C || !C->InventoryItems.IsValidIndex(Op->SourceIndex) || Op->SourceIndex == SlotIndex) return FReply::Unhandled();
		Swap(C->InventoryItems[Op->SourceIndex], C->InventoryItems[SlotIndex]);
		return FReply::Handled();
	}

private:
	FString Item() const
	{
		const auto* C = Character.Get();
		return C && C->InventoryItems.IsValidIndex(SlotIndex) ? C->InventoryItems[SlotIndex] : FString();
	}

	TWeakObjectPtr<ASapienCharacter> Character;
	int32 SlotIndex = 0;
};

void SSapienHud::ShowDeathScreen(const FString& CauseOfDeath)
{
	if (const auto* C = Character.Get())
		if (ASapienPlayerController* PC = Cast<ASapienPlayerController>(C->GetController()))
			PC->ShowDeathScreen(CauseOfDeath);
}

TSharedRef<SWidget> SSapienHud::MakeBar(const TCHAR* Label, TFunction<float(const ASapienCharacter&)> Value, TFunction<float(const ASapienCharacter&)> Max, FLinearColor Color)
{
	static const FProgressBarStyle BarStyle = FProgressBarStyle()
		.SetBackgroundImage(FSlateRoundedBoxBrush(FLinearColor(0.09f, 0.08f, 0.07f), 1.f))
		.SetFillImage(FSlateRoundedBoxBrush(FLinearColor::White, 1.f))
		.SetMarqueeImage(FSlateNoResource());
	const bool bTemperature = FCString::Strcmp(Label, TEXT("Body temp")) == 0;
	return SNew(SBox).WidthOverride(158.f).Padding(FMargin(0.f, 3.f))
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight()
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1.f)[ SapienUI::Text(FText::FromString(Label), 10, true) ]
				+ SHorizontalBox::Slot().AutoWidth()
				[
					SapienUI::Text(TAttribute<FText>::CreateLambda([this, Value, bTemperature]()
					{
						const auto* C = Character.Get();
						if (!C) return FText::GetEmpty();
						return FText::FromString(bTemperature ? FString::Printf(TEXT("%.1f C"), C->BodyTemp) : FString::Printf(TEXT("%d"), FMath::CeilToInt(Value(*C))));
					}), 10, true)
				]
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 2.f, 0.f, 0.f)
			[
				SNew(SBox).HeightOverride(7.f)
				[
					SNew(SProgressBar).Style(&BarStyle).BorderPadding(FVector2D::ZeroVector)
					.Percent_Lambda([this, Value, Max]() -> TOptional<float>
					{
						const auto* C = Character.Get();
						return C ? Value(*C) / FMath::Max(1.f, Max(*C)) : 0.f;
					})
					.FillColorAndOpacity(Color)
				]
			]
		];
}

TSharedRef<SWidget> SSapienHud::MakeCrafting()
{
	TSharedRef<SVerticalBox> Box = SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 0.f, 0.f, 8.f)[ SapienUI::Text(FText::FromString(TEXT("Crafting table")), 15, true) ];
	static FButtonStyle Style = FButtonStyle()
		.SetNormal(FSlateRoundedBoxBrush(SapienUI::Charcoal, 3.f, SapienUI::Edge, 1.f))
		.SetHovered(FSlateRoundedBoxBrush(SapienUI::Charcoal, 3.f, SapienUI::Ochre, 2.f))
		.SetPressed(FSlateRoundedBoxBrush(SapienUI::Soot, 3.f, SapienUI::Ochre, 2.f))
		.SetDisabled(FSlateRoundedBoxBrush(SapienUI::Soot, 3.f, SapienUI::Edge * 0.5f, 1.f));
	for (const TCHAR* Result : { TEXT("Stone Axe"), TEXT("Flint Spear"), TEXT("Wooden Spear"), TEXT("Self Bow"), TEXT("Flint Arrow"), TEXT("Campfire") })
	{
		FString Needs;
		for (const auto& N : ASapienCharacter::Recipe(Result)) Needs += FString::Printf(TEXT("%s%d %s"), Needs.IsEmpty() ? TEXT("") : TEXT(", "), N.Value, *N.Key);
		const FString Name = Result;
		auto Ready = [this, Name]()
		{
			const auto* C = Character.Get();
			if (!C) return false;
			for (const auto& N : ASapienCharacter::Recipe(Name)) if (C->CountItem(N.Key) < N.Value) return false;
			return true;
		};
		Box->AddSlot().AutoHeight().Padding(0.f, 3.f)
		[
			SNew(SButton).ButtonStyle(&Style).IsFocusable(false).ContentPadding(FMargin(12.f, 6.f))
			.IsEnabled_Lambda(Ready)
			.OnClicked_Lambda([this, Name]() { if (auto* C = Character.Get()) C->Craft(Name); return FReply::Handled(); })
			[
				SNew(SBox).WidthOverride(230.f)
				[
					SNew(SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight()
					[
						SNew(STextBlock).Text(FText::FromString(Name)).Font(SapienUI::Font(12, true))
						.ColorAndOpacity_Lambda([Ready]() { return FSlateColor(Ready() ? SapienUI::Bone : SapienUI::Ash); })
					]
					+ SVerticalBox::Slot().AutoHeight()[ SapienUI::Text(FText::FromString(TEXT("Needs ") + Needs), 9, false, SapienUI::Ash) ]
				]
			]
		];
	}
	return SapienUI::Panel(Box);
}

void SSapienHud::Construct(const FArguments& InArgs, ASapienCharacter* InCharacter)
{
	Character = InCharacter;
	SetVisibility(EVisibility::SelfHitTestInvisible);
	using C = ASapienCharacter;

	auto Full = [](const C&) { return 100.f; };
	TSharedRef<SVerticalBox> LeftCol = SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight()[ MakeBar(TEXT("Health"), [](const C& P) { return P.HealthBar; }, [](const C& P) { return P.MaxHealthBar; }, FLinearColor(0.75f, 0.09f, 0.06f)) ]
		+ SVerticalBox::Slot().AutoHeight()[ MakeBar(TEXT("Food"), [](const C& P) { return P.FoodBar; }, [](const C& P) { return P.MaxFoodBar; }, FLinearColor(0.80f, 0.38f, 0.04f)) ]
		+ SVerticalBox::Slot().AutoHeight()[ MakeBar(TEXT("Water"), [](const C& P) { return P.ThirstBar; }, [](const C& P) { return P.MaxThirstBar; }, FLinearColor(0.08f, 0.38f, 0.75f)) ]
		+ SVerticalBox::Slot().AutoHeight()[ MakeBar(TEXT("Rest"), [](const C& P) { return P.FatigueBar; }, [](const C& P) { return P.MaxFatigueBar; }, FLinearColor(0.38f, 0.20f, 0.60f)) ]
		+ SVerticalBox::Slot().AutoHeight()[ MakeBar(TEXT("Stamina"), [](const C& P) { return P.StaminaBar; }, [](const C& P) { return P.MaxStaminaBar; }, FLinearColor(0.20f, 0.55f, 0.12f)) ];
	TSharedRef<SVerticalBox> RightCol = SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight()[ MakeBar(TEXT("Breath"), [](const C& P) { return P.OxygenBar; }, [](const C& P) { return P.MaxOxygenBar; }, FLinearColor(0.10f, 0.60f, 0.65f)) ]
		+ SVerticalBox::Slot().AutoHeight()[ MakeBar(TEXT("Hygiene"), [](const C& P) { return P.HygieneBar; }, Full, FLinearColor(0.28f, 0.55f, 0.45f)) ]
		+ SVerticalBox::Slot().AutoHeight()[ MakeBar(TEXT("Gut"), [](const C& P) { return P.GutHealthBar; }, Full, FLinearColor(0.40f, 0.52f, 0.08f)) ]
		+ SVerticalBox::Slot().AutoHeight()[ MakeBar(TEXT("Sanity"), [](const C& P) { return P.SanityBar; }, Full, FLinearColor(0.75f, 0.60f, 0.10f)) ]
		+ SVerticalBox::Slot().AutoHeight()[ MakeBar(TEXT("Body temp"), [](const C& P) { return P.BodyTemp - 30.f; }, [](const C&) { return 12.f; }, FLinearColor(0.70f, 0.22f, 0.10f)) ];

	TSharedRef<SUniformGridPanel> Pack = SNew(SUniformGridPanel).SlotPadding(FMargin(3.f));
	for (int32 Index = 0; Index < 20; ++Index)
	{
		Pack->AddSlot(Index % 5, Index / 5)[ SNew(SInventorySlot).Character(Character).SlotIndex(Index) ];
	}
	TSharedRef<SHorizontalBox> Hotbar = SNew(SHorizontalBox);
	for (int32 Index = 20; Index < 25; ++Index)
	{
		Hotbar->AddSlot().AutoWidth().Padding(3.f, 0.f)[ SNew(SInventorySlot).Character(Character).SlotIndex(Index) ];
	}

	auto Prompt = [this]() { const auto* P = Character.Get(); return P ? P->FocusPrompt() : FString(); };
	auto Notice = [this]() { const auto* P = Character.Get(); return P && P->GetWorld()->GetTimeSeconds() < P->NoticeUntil ? P->Notice : FString(); };
	auto Floating = [](TFunction<FString()> Read, int32 Size)
	{
		return SNew(SBorder).BorderImage(SapienUI::PanelBrush()).Padding(FMargin(16.f, 8.f))
			.Visibility_Lambda([Read]() { return Read().IsEmpty() ? EVisibility::Collapsed : EVisibility::HitTestInvisible; })
			[
				SNew(STextBlock).Text_Lambda([Read]() { return FText::FromString(Read()); })
				.Font(SapienUI::Font(Size, true)).ColorAndOpacity(SapienUI::Bone).Justification(ETextJustify::Center)
			];
	};
	auto Open = [this](bool ASapienCharacter::* Flag)
	{
		return TAttribute<EVisibility>::CreateLambda([this, Flag]()
		{
			const auto* P = Character.Get();
			return P && P->*Flag ? EVisibility::Visible : EVisibility::Collapsed;
		});
	};

	ChildSlot
	[
		SNew(SOverlay)
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0, 0, 0, 16)
		[
			SapienUI::Panel(Hotbar, FMargin(5.f))
		]
		+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Bottom).Padding(16)
		[
			SapienUI::Panel(SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 14, 0)[ LeftCol ]
				+ SHorizontalBox::Slot().AutoWidth()[ RightCol ], FMargin(12.f, 8.f))
		]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center).Padding(0, 130, 0, 0)
		[
			Floating(Prompt, 13)
		]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top).Padding(0, 90, 0, 0)
		[
			Floating(Notice, 13)
		]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center).Padding(0, 0, 0, 90)
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth()
			[
				SNew(SBox).Visibility(Open(&ASapienCharacter::bInventoryOpen))
				[
					SapienUI::Panel(SNew(SVerticalBox)
						+ SVerticalBox::Slot().AutoHeight().Padding(3, 0, 0, 8)
						[
							SapienUI::Text(TAttribute<FText>::CreateLambda([this]()
							{
								const auto* P = Character.Get();
								return P ? FText::FromString(FString::Printf(TEXT("Pack  %d of %d places used"), P->InventorySlotsUsed, P->MaxInventorySlots)) : FText::GetEmpty();
							}), 15, true)
						]
						+ SVerticalBox::Slot().AutoHeight()[ Pack ]
						+ SVerticalBox::Slot().AutoHeight().Padding(3, 8, 0, 0)
						[
							SapienUI::Text(FText::FromString(TEXT("Click to hold. Right click to eat. Drag to move. Hand slots are below.")), 10, false, SapienUI::Ash)
						])
				]
			]
			+ SHorizontalBox::Slot().AutoWidth().Padding(14, 0, 0, 0).VAlign(VAlign_Top)
			[
				SNew(SBox).Visibility(Open(&ASapienCharacter::bCraftingOpen))[ MakeCrafting() ]
			]
		]
	];
}
