#pragma once

#include "CoreMinimal.h"
#include "Widgets/SLeafWidget.h"

/**
 * Tutorial instructions: small centred Vollkorn lines near the top of the screen, *keywords* in ochre,
 * plus a marker over the thing to go to.
 */
class SSapienCaption : public SLeafWidget
{
public:
	SLATE_BEGIN_ARGS(SSapienCaption) {}
	SLATE_END_ARGS()

	void Construct(const FArguments& InArgs);
	/** Words between asterisks are highlighted. An empty string hides the caption. */
	void Show(const FString& InText);

	TWeakObjectPtr<class APlayerController> Player;
	TOptional<FVector> Marker;

	virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(16.f, 16.f); }
	virtual int32 OnPaint(const FPaintArgs&, const FGeometry& Geometry, const FSlateRect&, FSlateWindowElementList& Out,
		int32 Layer, const FWidgetStyle&, bool) const override;

private:
	struct FWord { FString Text; bool bKey = false; };
	TArray<FWord> Words;
	double Since = 0.0;
};
