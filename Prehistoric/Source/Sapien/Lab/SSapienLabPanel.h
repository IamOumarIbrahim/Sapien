#pragma once

#include "CoreMinimal.h"
#include "Widgets/SCompoundWidget.h"

class ASapienModelLab;

/** Controls of the model lab, on the right side. Holds no logic of its own. */
class SSapienLabPanel : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SSapienLabPanel) {}
	SLATE_END_ARGS()

	void Construct(const FArguments& InArgs, ASapienModelLab* InLab);
	virtual void Tick(const FGeometry& Geometry, const double Time, const float DeltaTime) override;

private:
	TWeakObjectPtr<ASapienModelLab> Lab;
	TSharedPtr<class SVerticalBox> MeshList, ClipList;
	FString Filter;
	int32 ListedClips = INDEX_NONE;
	FName ListedFirst;

	void FillMeshes();
	void FillClips();
	TSharedRef<SWidget> Button(const FString& Label, TFunction<void(ASapienModelLab&)> Action);
	TSharedRef<SWidget> Slider(const TCHAR* Label, float Min, float Max,
		TFunction<float(const ASapienModelLab&)> Get, TFunction<void(ASapienModelLab&, float)> Set);
};
