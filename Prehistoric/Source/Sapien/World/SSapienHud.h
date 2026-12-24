#pragma once

#include "CoreMinimal.h"
#include "Widgets/SCompoundWidget.h"

class ASapienCharacter;

class SSapienHud : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SSapienHud) {}
	SLATE_END_ARGS()

	void Construct(const FArguments& InArgs, ASapienCharacter* InCharacter);

private:
	TWeakObjectPtr<ASapienCharacter> Character;
	TSharedRef<SWidget> MakeBar(TFunction<TOptional<float>()> PercentFn, TFunction<FText()> TextFn, FLinearColor Color);
};
