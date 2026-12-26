#include "Lab/SSapienLabPanel.h"
#include "Lab/SapienModelLab.h"
#include "Engine/World.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SSearchBox.h"
#include "Widgets/Input/SSlider.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

TSharedRef<SWidget> SSapienLabPanel::Button(const FString& Label, TFunction<void(ASapienModelLab&)> Action)
{
	return SNew(SButton).IsFocusable(false).Text(FText::FromString(Label))
		.OnClicked_Lambda([this, Action]()
		{
			if (ASapienModelLab* L = Lab.Get()) Action(*L);
			return FReply::Handled();
		});
}

TSharedRef<SWidget> SSapienLabPanel::Slider(const TCHAR* Label, float Min, float Max,
	TFunction<float(const ASapienModelLab&)> Get, TFunction<void(ASapienModelLab&, float)> Set)
{
	return SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
		[
			SNew(SBox).WidthOverride(70.f)[ SNew(STextBlock).Text(FText::FromString(Label)) ]
		]
		+ SHorizontalBox::Slot().FillWidth(1.f)
		[
			SNew(SSlider).IsFocusable(false).MinValue(Min).MaxValue(Max)
			.Value_Lambda([this, Get]() { return Lab.IsValid() ? Get(*Lab) : 0.f; })
			.OnValueChanged_Lambda([this, Set](float V) { if (ASapienModelLab* L = Lab.Get()) Set(*L, V); })
		];
}

void SSapienLabPanel::Construct(const FArguments& InArgs, ASapienModelLab* InLab)
{
	Lab = InLab;
	SetVisibility(EVisibility::SelfHitTestInvisible);
	using EView = ASapienModelLab::EView;

	TSharedRef<SWrapBox> Views = SNew(SWrapBox).PreferredSize(340.f);
	const TPair<const TCHAR*, EView> ViewButtons[] = { { TEXT("Walk"), EView::Walk }, { TEXT("+X"), EView::PosX },
		{ TEXT("+Y"), EView::PosY }, { TEXT("-X"), EView::NegX }, { TEXT("Top"), EView::Top }, { TEXT("3/4"), EView::Quarter } };
	for (const auto& V : ViewButtons)
	{
		const EView Value = V.Value;
		Views->AddSlot().Padding(1)[ Button(V.Key, [Value](ASapienModelLab& L) { L.SetView(Value); }) ];
	}

	TSharedRef<SWrapBox> Toggles = SNew(SWrapBox).PreferredSize(340.f);
	Toggles->AddSlot().Padding(1)[ Button(TEXT("Clay"), [](ASapienModelLab& L) { L.bClay = !L.bClay; L.bWire = false; L.ApplyViewMode(); }) ];
	Toggles->AddSlot().Padding(1)[ Button(TEXT("Bones"), [](ASapienModelLab& L) { L.bBones = !L.bBones; }) ];
	Toggles->AddSlot().Padding(1)[ Button(TEXT("Wireframe"), [](ASapienModelLab& L)
	{
		L.bWire = !L.bWire;
		L.ApplyViewMode();
	}) ];
	Toggles->AddSlot().Padding(1)[ Button(TEXT("Sky / Studio"), [](ASapienModelLab& L) { L.SetSky(!L.bSky); }) ];
	Toggles->AddSlot().Padding(1)[ Button(TEXT("Spin"), [](ASapienModelLab& L) { L.bSpin = !L.bSpin; }) ];

	TSharedRef<SHorizontalBox> Transport = SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().AutoWidth().Padding(1)[ Button(TEXT("Play / Pause"), [](ASapienModelLab& L) { L.TogglePlay(); }) ]
		+ SHorizontalBox::Slot().AutoWidth().Padding(1)[ Button(TEXT("< Frame"), [](ASapienModelLab& L) { L.StepFrame(-1); }) ]
		+ SHorizontalBox::Slot().AutoWidth().Padding(1)[ Button(TEXT("Frame >"), [](ASapienModelLab& L) { L.StepFrame(1); }) ];

	ChildSlot.HAlign(HAlign_Right).VAlign(VAlign_Fill).Padding(16)
	[
		SNew(SBox).WidthOverride(360.f)
		[
			SNew(SBorder).Padding(8)
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight()[ SNew(STextBlock).Text(FText::FromString(TEXT("MODEL LAB   Home: hide   Insert: debug"))) ]
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 4)
				[
					SNew(SSearchBox).OnTextChanged_Lambda([this](const FText& T) { Filter = T.ToString(); FillMeshes(); })
				]
				+ SVerticalBox::Slot().FillHeight(1.f)[ SNew(SScrollBox) + SScrollBox::Slot()[ SAssignNew(MeshList, SVerticalBox) ] ]
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 4)[ SNew(STextBlock).Text(FText::FromString(TEXT("Animations"))) ]
				+ SVerticalBox::Slot().MaxHeight(170.f)[ SNew(SScrollBox) + SScrollBox::Slot()[ SAssignNew(ClipList, SVerticalBox) ] ]
				+ SVerticalBox::Slot().AutoHeight()[ Transport ]
				+ SVerticalBox::Slot().AutoHeight()[ Slider(TEXT("Time"), 0.f, 1.f,
					[](const ASapienModelLab& L) { return L.ClipTime() / FMath::Max(L.ClipLength(), 0.001f); },
					[](ASapienModelLab& L, float V) { L.Seek(V * L.ClipLength()); }) ]
				+ SVerticalBox::Slot().AutoHeight()[ Slider(TEXT("Speed"), 0.05f, 2.f,
					[](const ASapienModelLab& L) { return L.Rate; }, [](ASapienModelLab& L, float V) { L.Rate = V; }) ]
				+ SVerticalBox::Slot().AutoHeight()[ Slider(TEXT("Turn"), 0.f, 360.f,
					[](const ASapienModelLab& L) { return L.TurnYaw; }, [](ASapienModelLab& L, float V) { L.TurnYaw = V; }) ]
				+ SVerticalBox::Slot().AutoHeight()[ Slider(TEXT("Distance"), 0.3f, 3.f,
					[](const ASapienModelLab& L) { return L.Zoom; }, [](ASapienModelLab& L, float V) { L.Zoom = V; L.SetView(L.CurrentView); }) ]
				+ SVerticalBox::Slot().AutoHeight()[ Slider(TEXT("Sun yaw"), -180.f, 180.f,
					[](const ASapienModelLab& L) { return L.SunYaw; }, [](ASapienModelLab& L, float V) { L.SetSun(V, L.SunPitch); }) ]
				+ SVerticalBox::Slot().AutoHeight()[ Slider(TEXT("Sun height"), -89.f, -2.f,
					[](const ASapienModelLab& L) { return L.SunPitch; }, [](ASapienModelLab& L, float V) { L.SetSun(L.SunYaw, V); }) ]
				+ SVerticalBox::Slot().AutoHeight()[ Views ]
				+ SVerticalBox::Slot().AutoHeight()[ Toggles ]
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 4)
				[
					SNew(STextBlock).AutoWrapText(true)
					.Text_Lambda([this]() { return FText::FromString(Lab.IsValid() ? Lab->Describe() : FString()); })
				]
			]
		]
	];
	FillMeshes();
}

void SSapienLabPanel::FillMeshes()
{
	if (!Lab.IsValid()) return;
	MeshList->ClearChildren();
	for (const FAssetData& Asset : Lab->Meshes)
	{
		const FString Name = Asset.AssetName.ToString();
		if (!Filter.IsEmpty() && !Name.Contains(Filter)) continue;
		const bool bRigged = Asset.AssetClassPath.GetAssetName() == TEXT("SkeletalMesh");
		MeshList->AddSlot().AutoHeight()[ Button((bRigged ? TEXT("[rig] ") : TEXT("")) + Name,
			[Asset](ASapienModelLab& L) { L.Show(Asset); }) ];
	}
}

void SSapienLabPanel::FillClips()
{
	ClipList->ClearChildren();
	for (int32 i = 0; i < Lab->Clips.Num(); ++i)
	{
		ClipList->AddSlot().AutoHeight()[ Button(Lab->Clips[i].AssetName.ToString(), [i](ASapienModelLab& L) { L.PlayClip(i); }) ];
	}
}

void SSapienLabPanel::Tick(const FGeometry& Geometry, const double Time, const float DeltaTime)
{
	SCompoundWidget::Tick(Geometry, Time, DeltaTime);
	if (!Lab.IsValid()) return;
	// Rebuild the animation list when the specimen changes.
	const FName First = Lab->Clips.Num() ? Lab->Clips[0].PackageName : NAME_None;
	if (Lab->Clips.Num() != ListedClips || First != ListedFirst)
	{
		ListedClips = Lab->Clips.Num();
		ListedFirst = First;
		FillClips();
	}
}
