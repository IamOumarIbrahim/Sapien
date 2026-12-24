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
	TOptional<float> GetFoodPercent() const;
	FText GetFoodText() const;
	TOptional<float> GetThirstPercent() const;
	FText GetThirstText() const;
};
