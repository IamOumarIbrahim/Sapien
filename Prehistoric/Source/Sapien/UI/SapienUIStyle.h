// Shared look of the HUD and panels: soot backing, bone text, ochre for what is selected.
// Text on a backing stays above 7:1 contrast over snow or forest, since the backing is nearly opaque.
#pragma once

#include "CoreMinimal.h"
#include "Styling/CoreStyle.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Text/STextBlock.h"
#include "Widgets/SToolTip.h"

namespace SapienUI
{
	inline const FLinearColor Soot(0.010f, 0.009f, 0.008f, 0.95f);
	inline const FLinearColor Charcoal(0.033f, 0.030f, 0.026f, 1.f);
	inline const FLinearColor Edge(0.23f, 0.19f, 0.13f, 1.f);
	inline const FLinearColor Bone(0.86f, 0.81f, 0.69f, 1.f);
	inline const FLinearColor Ash(0.50f, 0.47f, 0.40f, 1.f);
	inline const FLinearColor Ochre(0.90f, 0.48f, 0.08f, 1.f);

	inline FSlateFontInfo Font(int32 Size, bool bBold = false) { return FCoreStyle::GetDefaultFontStyle(bBold ? "Bold" : "Regular", Size); }

	inline const FSlateBrush* PanelBrush()
	{
		static const FSlateRoundedBoxBrush Brush(Soot, 3.f, Edge, 1.f);
		return &Brush;
	}

	inline TSharedRef<SBorder> Panel(TSharedRef<SWidget> Content, const FMargin& Padding = FMargin(12.f))
	{
		return SNew(SBorder).BorderImage(PanelBrush()).Padding(Padding)[ Content ];
	}

	inline TSharedRef<STextBlock> Text(const TAttribute<FText>& Value, int32 Size = 12, bool bBold = false, const FLinearColor& Colour = Bone)
	{
		return SNew(STextBlock).Text(Value).Font(Font(Size, bBold)).ColorAndOpacity(Colour)
			.ShadowOffset(FVector2D(1.f, 1.f)).ShadowColorAndOpacity(FLinearColor::Black);
	}

	inline TSharedRef<SToolTip> Tip(const TAttribute<FText>& Value)
	{
		return SNew(SToolTip).BorderImage(PanelBrush()).TextMargin(FMargin(12.f, 9.f))
			[ SNew(STextBlock).Text(Value).Font(Font(11)).ColorAndOpacity(Bone).WrapTextAt(280.f) ];
	}
}
