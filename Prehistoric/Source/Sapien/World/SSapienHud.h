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

	/** Permadeath: puts up the end screen. */
	void ShowDeathScreen(const FString& CauseOfDeath);

private:
	TWeakObjectPtr<ASapienCharacter> Character;
	TSharedRef<SWidget> MakeBar(const TCHAR* Label, TFunction<float(const ASapienCharacter&)> Value, TFunction<float(const ASapienCharacter&)> Max, FLinearColor Color);
	TSharedRef<SWidget> MakeCrafting();
};
