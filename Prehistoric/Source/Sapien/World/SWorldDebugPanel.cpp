#include "World/SWorldDebugPanel.h"
#include "World/SapienClockSubsystem.h"
#include "World/SapienBiomeWorld.h"
#include "Lab/SapienModelLab.h"
#include "Kismet/GameplayStatics.h"
#include "UI/SapienDisplaySettings.h"
#include "SapienCharacter.h"
#include "EngineUtils.h"
#include "Entities/SapienEntityActor.h"
#include "Entities/SapienPickupActor.h"
#include "Entities/SapienCraftingTableActor.h"
#include "Entities/SapienCampfireActor.h"
#include "Entities/SapienEntityTypes.h"
#include "Engine/World.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "GameFramework/PlayerController.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SSlider.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/Text/STextBlock.h"

void SWorldDebugPanel::Construct(const FArguments& InArgs, USapienClockSubsystem* InSubsystem)
{
	Subsystem = InSubsystem;
	// The empty part of the screen must not block clicks.
	SetVisibility(EVisibility::SelfHitTestInvisible);

	TSharedRef<SHorizontalBox> WeatherRow = SNew(SHorizontalBox);
	for (EWeatherType Type : { EWeatherType::Clear, EWeatherType::Rain, EWeatherType::Snow,
		EWeatherType::Sunny, EWeatherType::Cloudy, EWeatherType::Foggy })
	{
		WeatherRow->AddSlot().AutoWidth().Padding(2)
		[
			MakeButton(StaticEnum<EWeatherType>()->GetDisplayValueAsText(Type),
				[Type](FSapienClock& Clock) { Clock.Weather = Type; })
		];
	}

	TSharedRef<SHorizontalBox> MoonRow = SNew(SHorizontalBox);
	for (ESapienMoonPhase Phase : { ESapienMoonPhase::NewMoon, ESapienMoonPhase::Waxing,
		ESapienMoonPhase::FullMoon, ESapienMoonPhase::Waning })
	{
		MoonRow->AddSlot().AutoWidth().Padding(2)
		[
			MakeButton(StaticEnum<ESapienMoonPhase>()->GetDisplayValueAsText(Phase),
				[Phase](FSapienClock& Clock) { Clock.SkipToMoonPhase(Phase); })
		];
	}

	TSharedRef<SHorizontalBox> TimeRow = SNew(SHorizontalBox);
	const TPair<const TCHAR*, double> Steps[] = {
		{ TEXT("+6 hours"), FSapienClock::DaySeconds / 4.0 },
		{ TEXT("+1 day"), FSapienClock::DaySeconds },
		{ TEXT("+1 season"), FSapienClock::SeasonSeconds } };
	for (const auto& Step : Steps)
	{
		const double Seconds = Step.Value;
		TimeRow->AddSlot().AutoWidth().Padding(2)
		[
			MakeButton(FText::FromString(Step.Key),
				[Seconds](FSapienClock& Clock) { Clock.Advance(Seconds); })
		];
	}

	TSharedRef<SHorizontalBox> DifficultyRow = SNew(SHorizontalBox);
	for (ESapienDifficulty Diff : { ESapienDifficulty::Casual, ESapienDifficulty::Normal, ESapienDifficulty::Hardcore })
	{
		DifficultyRow->AddSlot().AutoWidth().Padding(2)
		[
			MakeButton(StaticEnum<ESapienDifficulty>()->GetDisplayValueAsText(Diff),
				[Diff](FSapienClock& Clock) { Clock.Difficulty = Diff; })
		];
	}

	TSharedRef<SWrapBox> EventRow = SNew(SWrapBox).PreferredSize(600.f);
	for (ESapienEvent Ev : { ESapienEvent::None, ESapienEvent::VolcanoEruption, ESapienEvent::Drought,
		ESapienEvent::Flood, ESapienEvent::Sandstorm, ESapienEvent::Snowstorm,
		ESapienEvent::Earthquake, ESapienEvent::LunarEclipse, ESapienEvent::SolarEclipse })
	{
		EventRow->AddSlot().Padding(2)
		[
			MakeButton(StaticEnum<ESapienEvent>()->GetDisplayValueAsText(Ev),
				[Ev](FSapienClock& Clock) { Clock.CurrentEvent = Ev; })
		];
	}

	// Render distance and how things fade out there, to compare by eye.
	TSharedRef<SHorizontalBox> FadeRow = SNew(SHorizontalBox);
	auto AddViewButton = [this, &FadeRow](const TCHAR* Label, TFunction<void(ASapienBiomeWorld&)> Apply, TFunction<bool()> Active)
	{
		FadeRow->AddSlot().AutoWidth().Padding(2)
		[
			SNew(SButton).IsFocusable(false)
			.ButtonColorAndOpacity_Lambda([Active]() { return Active() ? FLinearColor(0.9f, 0.55f, 0.1f) : FLinearColor::White; })
			.Text(FText::FromString(Label))
			.OnClicked_Lambda([this, Apply]()
			{
				if (USapienClockSubsystem* Owner = Subsystem.Get())
					if (TActorIterator<ASapienBiomeWorld> It{ Owner->GetWorld() }) Apply(**It);
				return FReply::Handled();
			})
		];
	};
	const TPair<const TCHAR*, ASapienBiomeWorld::EFadeStyle> Styles[] = {
		{ TEXT("Fade: Sharp"), ASapienBiomeWorld::EFadeStyle::Sharp },
		{ TEXT("Fade: Staggered"), ASapienBiomeWorld::EFadeStyle::Staggered },
		{ TEXT("Fade: Haze"), ASapienBiomeWorld::EFadeStyle::Haze } };
	for (const auto& Style : Styles)
	{
		const ASapienBiomeWorld::EFadeStyle Value = Style.Value;
		AddViewButton(Style.Key, [Value](ASapienBiomeWorld& W) { W.SetFadeStyle(Value); }, [Value]() { return ASapienBiomeWorld::FadeStyle == Value; });
	}
	const TCHAR* Distances[] = { TEXT("Low"), TEXT("Medium"), TEXT("High"), TEXT("Epic") };
	for (int32 Level = 0; Level < ASapienBiomeWorld::NumRenderDistances; ++Level)
	{
		AddViewButton(Distances[Level], [Level](ASapienBiomeWorld& W) { W.SetRenderDistance(Level); }, [Level]() { return ASapienBiomeWorld::GetRenderDistance() == Level; });
	}

	// Sun and moon glare sliders with save to GameUserSettings.ini.
	TSharedRef<SHorizontalBox> GlareRow = SNew(SHorizontalBox);
	auto AddGlareSlider = [&GlareRow](const TCHAR* Label, float* Field)
	{
		GlareRow->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(4, 2)
		[
			SNew(STextBlock)
			.Text_Lambda([Label, Field]() { return FText::FromString(FString::Printf(TEXT("%s: %.2f"), Label, *Field)); })
		];
		GlareRow->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(2, 2)
		[
			SNew(SBox).WidthOverride(120.f)
			[
				SNew(SSlider)
				.IsFocusable(false)
				.MinValue(0.f)
				.MaxValue(3.f)
				.Value_Lambda([Field]() { return *Field; })
				.OnValueChanged_Lambda([Field](float V) { *Field = V; })
			]
		];
	};
	FSapienDisplaySettings& Display = FSapienDisplaySettings::Get();
	AddGlareSlider(TEXT("Sun Glare"), &Display.SunGlare);
	AddGlareSlider(TEXT("Moon Glare"), &Display.MoonGlare);
	GlareRow->AddSlot().AutoWidth().Padding(4, 2)
	[
		SNew(SButton).IsFocusable(false)
		.Text(FText::FromString(TEXT("Save Glare")))
		.OnClicked_Lambda([]()
		{
			FSapienDisplaySettings::Get().Save();
			return FReply::Handled();
		})
	];
	GlareRow->AddSlot().AutoWidth().Padding(2, 2)
	[
		SNew(SButton).IsFocusable(false)
		.Text(FText::FromString(TEXT("Reset Glare")))
		.OnClicked_Lambda([]()
		{
			FSapienDisplaySettings& S = FSapienDisplaySettings::Get();
			S.SunGlare = 1.f;
			S.MoonGlare = 1.f;
			S.Save();
			return FReply::Handled();
		})
	];

	TSharedRef<SHorizontalBox> FoodRow = SNew(SHorizontalBox);
	FoodRow->AddSlot().AutoWidth().Padding(2)
	[
		SNew(SButton).IsFocusable(false).Text(FText::FromString(TEXT("+25 Food")))
		.OnClicked_Lambda([this]()
		{
			if (USapienClockSubsystem* Owner = Subsystem.Get())
				if (APlayerController* PC = Owner->GetWorld() ? Owner->GetWorld()->GetFirstPlayerController() : nullptr)
					if (ASapienCharacter* Char = Cast<ASapienCharacter>(PC->GetPawn()))
						Char->FoodBar = FMath::Clamp(Char->FoodBar + 25.f, 0.f, Char->MaxFoodBar);
			return FReply::Handled();
		})
	];
	FoodRow->AddSlot().AutoWidth().Padding(2)
	[
		SNew(SButton).IsFocusable(false).Text(FText::FromString(TEXT("-25 Food")))
		.OnClicked_Lambda([this]()
		{
			if (USapienClockSubsystem* Owner = Subsystem.Get())
				if (APlayerController* PC = Owner->GetWorld() ? Owner->GetWorld()->GetFirstPlayerController() : nullptr)
					if (ASapienCharacter* Char = Cast<ASapienCharacter>(PC->GetPawn()))
						Char->FoodBar = FMath::Clamp(Char->FoodBar - 25.f, 0.f, Char->MaxFoodBar);
			return FReply::Handled();
		})
	];
	FoodRow->AddSlot().AutoWidth().Padding(2)
	[
		SNew(SButton).IsFocusable(false).Text(FText::FromString(TEXT("+25 Thirst")))
		.OnClicked_Lambda([this]()
		{
			if (USapienClockSubsystem* Owner = Subsystem.Get())
				if (APlayerController* PC = Owner->GetWorld() ? Owner->GetWorld()->GetFirstPlayerController() : nullptr)
					if (ASapienCharacter* Char = Cast<ASapienCharacter>(PC->GetPawn()))
						Char->ThirstBar = FMath::Clamp(Char->ThirstBar + 25.f, 0.f, Char->MaxThirstBar);
			return FReply::Handled();
		})
	];
	FoodRow->AddSlot().AutoWidth().Padding(2)
	[
		SNew(SButton).IsFocusable(false).Text(FText::FromString(TEXT("-25 Thirst")))
		.OnClicked_Lambda([this]()
		{
			if (USapienClockSubsystem* Owner = Subsystem.Get())
				if (APlayerController* PC = Owner->GetWorld() ? Owner->GetWorld()->GetFirstPlayerController() : nullptr)
					if (ASapienCharacter* Char = Cast<ASapienCharacter>(PC->GetPawn()))
						Char->ThirstBar = FMath::Clamp(Char->ThirstBar - 25.f, 0.f, Char->MaxThirstBar);
			return FReply::Handled();
		})
	];
	FoodRow->AddSlot().AutoWidth().Padding(2)
	[
		SNew(SButton).IsFocusable(false).Text(FText::FromString(TEXT("+25 Fatigue")))
		.OnClicked_Lambda([this]()
		{
			if (USapienClockSubsystem* Owner = Subsystem.Get())
				if (APlayerController* PC = Owner->GetWorld() ? Owner->GetWorld()->GetFirstPlayerController() : nullptr)
					if (ASapienCharacter* Char = Cast<ASapienCharacter>(PC->GetPawn()))
						Char->FatigueBar = FMath::Clamp(Char->FatigueBar + 25.f, 0.f, Char->MaxFatigueBar);
			return FReply::Handled();
		})
	];
	FoodRow->AddSlot().AutoWidth().Padding(2)
	[
		SNew(SButton).IsFocusable(false).Text(FText::FromString(TEXT("-25 Fatigue")))
		.OnClicked_Lambda([this]()
		{
			if (USapienClockSubsystem* Owner = Subsystem.Get())
				if (APlayerController* PC = Owner->GetWorld() ? Owner->GetWorld()->GetFirstPlayerController() : nullptr)
					if (ASapienCharacter* Char = Cast<ASapienCharacter>(PC->GetPawn()))
						Char->FatigueBar = FMath::Clamp(Char->FatigueBar - 25.f, 0.f, Char->MaxFatigueBar);
			return FReply::Handled();
		})
	];
	FoodRow->AddSlot().AutoWidth().Padding(2)
	[
		SNew(SButton).IsFocusable(false).Text(FText::FromString(TEXT("Attack (-1F/-1.5T)")))
		.OnClicked_Lambda([this]()
		{
			if (USapienClockSubsystem* Owner = Subsystem.Get())
				if (APlayerController* PC = Owner->GetWorld() ? Owner->GetWorld()->GetFirstPlayerController() : nullptr)
					if (ASapienCharacter* Char = Cast<ASapienCharacter>(PC->GetPawn()))
						Char->ConsumeFoodForAttack();
			return FReply::Handled();
		})
	];
	FoodRow->AddSlot().AutoWidth().Padding(2)
	[
		SNew(SButton).IsFocusable(false).Text(FText::FromString(TEXT("+Fire")))
		.OnClicked_Lambda([this]()
		{
			if (USapienClockSubsystem* Owner = Subsystem.Get())
				if (UWorld* World = Owner->GetWorld())
					if (APlayerController* PC = World->GetFirstPlayerController())
						if (APawn* Pawn = PC->GetPawn())
						{
							const FVector Loc = Pawn->GetActorLocation() + Pawn->GetActorForwardVector() * 180.f;
							World->SpawnActor<ASapienCampfireActor>(ASapienCampfireActor::StaticClass(), FVector(Loc.X, Loc.Y, 30.f), FRotator::ZeroRotator);
						}
			return FReply::Handled();
		})
	];
	FoodRow->AddSlot().AutoWidth().Padding(2)
	[
		SNew(SButton).IsFocusable(false).Text(FText::FromString(TEXT("+Stick")))
		.OnClicked_Lambda([this]()
		{
			if (USapienClockSubsystem* Owner = Subsystem.Get())
				if (UWorld* World = Owner->GetWorld())
					if (APlayerController* PC = World->GetFirstPlayerController())
						if (APawn* Pawn = PC->GetPawn())
						{
							const FVector Loc = Pawn->GetActorLocation() + Pawn->GetActorForwardVector() * 180.f;
							World->SpawnActor<ASapienPickupActor>(ASapienPickupActor::StaticClass(), FVector(Loc.X, Loc.Y, 25.f), FRotator::ZeroRotator);
						}
			return FReply::Handled();
		})
	];
	FoodRow->AddSlot().AutoWidth().Padding(2)
	[
		SNew(SButton).IsFocusable(false).Text(FText::FromString(TEXT("+Crafting Table")))
		.OnClicked_Lambda([this]()
		{
			if (USapienClockSubsystem* Owner = Subsystem.Get())
				if (UWorld* World = Owner->GetWorld())
					if (APlayerController* PC = World->GetFirstPlayerController())
						if (APawn* Pawn = PC->GetPawn())
						{
							const FVector Loc = Pawn->GetActorLocation() + Pawn->GetActorForwardVector() * 220.f;
							World->SpawnActor<ASapienCraftingTableActor>(ASapienCraftingTableActor::StaticClass(), FVector(Loc.X, Loc.Y, 40.f), FRotator::ZeroRotator);
						}
			return FReply::Handled();
		})
	];

	TSharedRef<SWrapBox> EntityRow = SNew(SWrapBox).PreferredSize(600.f);
	for (const FSapienEntityDef& Def : GetSapienEntityDefs())
	{
		EntityRow->AddSlot().Padding(2)
		[
			SNew(SButton)
			.IsFocusable(false)
			.Text(FText::FromString(FString::Printf(TEXT("+%s"), *Def.Name)))
			.OnClicked_Lambda([this, Def]()
			{
				if (USapienClockSubsystem* Owner = Subsystem.Get())
				{
					if (UWorld* World = Owner->GetWorld())
					{
						FVector SpawnLoc = FVector(0.f, 0.f, Def.SphereRadius);
						FRotator SpawnRot = FRotator::ZeroRotator;
						if (APlayerController* PC = World->GetFirstPlayerController())
						{
							FVector CamLoc;
							FRotator CamRot;
							PC->GetPlayerViewPoint(CamLoc, CamRot);
							SpawnLoc = CamLoc + CamRot.Vector() * 350.f;
							SpawnRot = FRotator(0.f, CamRot.Yaw + 180.f, 0.f);
						}
						if (ASapienEntityActor* Actor = World->SpawnActor<ASapienEntityActor>(SpawnLoc, SpawnRot))
						{
							Actor->InitFromDef(Def);
						}
					}
				}
				return FReply::Handled();
			})
		];
	}

	TSharedRef<SWrapBox> WeaponRow = SNew(SWrapBox).PreferredSize(680.f);
	struct FDebugWeaponDef { const TCHAR* Label; const TCHAR* AssetPath; };
	static const FDebugWeaponDef DebugWeapons[] = {
		{ TEXT("Throwing Stone"),      TEXT("/Game/Weapons/SM_Weapon_ThrowingStone.SM_Weapon_ThrowingStone") },
		{ TEXT("Fire-Hardened Spear"), TEXT("/Game/Weapons/SM_Weapon_FireHardenedSpear.SM_Weapon_FireHardenedSpear") },
		{ TEXT("Flint Spear"),         TEXT("/Game/Weapons/SM_Weapon_FlintSpear.SM_Weapon_FlintSpear") },
		{ TEXT("Bone Spear"),          TEXT("/Game/Weapons/SM_Weapon_BoneSpear.SM_Weapon_BoneSpear") },
		{ TEXT("Self Bow"),            TEXT("/Game/Weapons/SM_Weapon_SelfBow.SM_Weapon_SelfBow") },
		{ TEXT("Flint Arrow"),         TEXT("/Game/Weapons/SM_Weapon_FlintArrow.SM_Weapon_FlintArrow") },
		{ TEXT("Poison Arrow"),        TEXT("/Game/Weapons/SM_Weapon_PoisonArrow.SM_Weapon_PoisonArrow") },
		{ TEXT("Fire Arrow"),          TEXT("/Game/Weapons/SM_Weapon_FireArrow.SM_Weapon_FireArrow") },
		{ TEXT("Sling"),               TEXT("/Game/Weapons/SM_Weapon_Sling.SM_Weapon_Sling") },
	};

	auto SpawnDebugWeapon = [this](const TCHAR* Label, const TCHAR* AssetPath, float ForwardCm, float RightCm)
	{
		if (USapienClockSubsystem* Owner = Subsystem.Get())
		{
			if (UWorld* World = Owner->GetWorld())
			{
				if (UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, AssetPath))
				{
					FVector SpawnLoc(0.f, 0.f, 100.f);
					FRotator SpawnRot = FRotator::ZeroRotator;
					if (APlayerController* PC = World->GetFirstPlayerController())
					{
						FVector CamLoc;
						FRotator CamRot;
						PC->GetPlayerViewPoint(CamLoc, CamRot);
						const FVector Fwd2D = FVector(CamRot.Vector().X, CamRot.Vector().Y, 0.f).GetSafeNormal();
						const FVector Right2D = FVector::CrossProduct(FVector::UpVector, Fwd2D).GetSafeNormal();
						SpawnLoc = CamLoc + Fwd2D * ForwardCm + Right2D * RightCm;
						// Rest cleanly on the terrain right in front of the player (or slightly below camera if flying high)
						TActorIterator<ASapienBiomeWorld> It(World);
						if (It)
						{
							const float GroundZ = It->GetTerrainHeightAt(SpawnLoc.X, SpawnLoc.Y);
							if (FMath::Abs(CamLoc.Z - GroundZ) < 600.f)
							{
								SpawnLoc.Z = GroundZ + 4.f;
							}
							else
							{
								SpawnLoc.Z = CamLoc.Z - 50.f;
							}
						}
						SpawnRot = FRotator(0.f, CamRot.Yaw + 90.f, 0.f);
					}
					if (AStaticMeshActor* Act = World->SpawnActor<AStaticMeshActor>(AStaticMeshActor::StaticClass(), SpawnLoc, SpawnRot))
					{
						Act->GetStaticMeshComponent()->SetMobility(EComponentMobility::Movable);
						Act->GetStaticMeshComponent()->SetStaticMesh(Mesh);
						Act->GetStaticMeshComponent()->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
						if (UTextRenderComponent* Txt = NewObject<UTextRenderComponent>(Act))
						{
							Txt->SetupAttachment(Act->GetRootComponent());
							Txt->RegisterComponent();
							Txt->SetRelativeLocation(FVector(0.f, 0.f, Mesh->GetBoundingBox().GetSize().Z + 18.f));
							Txt->SetText(FText::FromString(Label));
							Txt->SetWorldSize(12.f);
							Txt->SetHorizontalAlignment(EHTA_Center);
							Txt->SetTextRenderColor(FColor(255, 240, 190));
						}
					}
				}
			}
		}
	};

	WeaponRow->AddSlot().Padding(2)
	[
		SNew(SButton)
		.IsFocusable(false)
		.Text(FText::FromString(TEXT("+ALL 9 Weapons")))
		.OnClicked_Lambda([SpawnDebugWeapon]()
		{
			constexpr int32 Count = UE_ARRAY_COUNT(DebugWeapons);
			for (int32 i = 0; i < Count; ++i)
			{
				const float OffsetRight = (i - (Count - 1) * 0.5f) * 65.f;
				SpawnDebugWeapon(DebugWeapons[i].Label, DebugWeapons[i].AssetPath, 240.f, OffsetRight);
			}
			return FReply::Handled();
		})
	];
	for (const FDebugWeaponDef& W : DebugWeapons)
	{
		WeaponRow->AddSlot().Padding(2)
		[
			SNew(SButton)
			.IsFocusable(false)
			.Text(FText::FromString(FString::Printf(TEXT("+%s"), W.Label)))
			.OnClicked_Lambda([SpawnDebugWeapon, W]()
			{
				SpawnDebugWeapon(W.Label, W.AssetPath, 180.f, 0.f);
				return FReply::Handled();
			})
		];
	}

	TSharedRef<SHorizontalBox> FlyRow = SNew(SHorizontalBox);
	FlyRow->AddSlot().AutoWidth().Padding(2)
	[
		SNew(SButton).IsFocusable(false)
		.Text_Lambda([this]()
		{
			if (const USapienClockSubsystem* Owner = Subsystem.Get())
				if (const UWorld* World = Owner->GetWorld())
					if (const APlayerController* PC = World->GetFirstPlayerController())
						if (const ASapienCharacter* Char = Cast<ASapienCharacter>(PC->GetPawn()))
							return FText::FromString(Char->IsFlyModeEnabled()
								? TEXT("Fly Mode: ON [F] (Space=Up, Ctrl=Down, Shift=Fast)")
								: TEXT("Fly Mode: OFF [F]"));
			return FText::FromString(TEXT("Fly Mode: OFF [F]"));
		})
		.OnClicked_Lambda([this]()
		{
			if (USapienClockSubsystem* Owner = Subsystem.Get())
				if (UWorld* World = Owner->GetWorld())
					if (APlayerController* PC = World->GetFirstPlayerController())
						if (ASapienCharacter* Char = Cast<ASapienCharacter>(PC->GetPawn()))
							Char->ToggleFlyMode();
			return FReply::Handled();
		})
	];
	const bool bInLab = SapienLab::bActive;
	FlyRow->AddSlot().AutoWidth().Padding(2)
	[
		SNew(SButton).IsFocusable(false).Text(FText::FromString(bInLab ? TEXT("Back to World") : TEXT("Model Lab")))
		.OnClicked_Lambda([this, bInLab]()
		{
			if (USapienClockSubsystem* Owner = Subsystem.Get())
				UGameplayStatics::OpenLevel(Owner->GetWorld(), FName(bInLab ? TEXT("/Game/Maps/L_TestPath") : SapienLab::Map), true,
					bInLab ? TEXT("SapienPlay") : TEXT("SapienLab?SapienPlay"));
			return FReply::Handled();
		})
	];
	auto AddBiomeTeleportBtn = [&](const TCHAR* Label, float TargetX, float TargetY)
	{
		FlyRow->AddSlot().AutoWidth().Padding(2)
		[
			SNew(SButton).IsFocusable(false).Text(FText::FromString(Label))
			.OnClicked_Lambda([this, TargetX, TargetY]()
			{
				if (USapienClockSubsystem* Owner = Subsystem.Get())
					if (UWorld* World = Owner->GetWorld())
						if (APlayerController* PC = World->GetFirstPlayerController())
							if (ASapienCharacter* Char = Cast<ASapienCharacter>(PC->GetPawn()))
							{
								float Z = 2500.f;
								TActorIterator<ASapienBiomeWorld> It(World);
								if (It)
								{
									Z = It->GetTerrainHeightAt(TargetX, TargetY) + 1200.f;
								}
								Char->SetFlyMode(true);
								Char->SetActorLocation(FVector(TargetX, TargetY, Z), false, nullptr, ETeleportType::TeleportPhysics);
							}
				return FReply::Handled();
			})
		];
	};
	AddBiomeTeleportBtn(TEXT("TP Highland"),  -38000.f, 0.f);
	AddBiomeTeleportBtn(TEXT("TP Temperate"),      0.f, 0.f);
	AddBiomeTeleportBtn(TEXT("TP Coastal"),    38000.f, 0.f);

	ChildSlot
	.HAlign(HAlign_Left)
	.VAlign(VAlign_Top)
	.Padding(16)
	[
		SNew(SBorder)
		.Padding(8)
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight()[ FlyRow ]
			+ SVerticalBox::Slot().AutoHeight()[ WeatherRow ]
			+ SVerticalBox::Slot().AutoHeight()[ FadeRow ]
			+ SVerticalBox::Slot().AutoHeight()[ GlareRow ]
			+ SVerticalBox::Slot().AutoHeight()[ MoonRow ]
			+ SVerticalBox::Slot().AutoHeight()[ TimeRow ]
			+ SVerticalBox::Slot().AutoHeight()[ DifficultyRow ]
			+ SVerticalBox::Slot().AutoHeight()[ FoodRow ]
			+ SVerticalBox::Slot().AutoHeight()[ EventRow ]
			+ SVerticalBox::Slot().AutoHeight()[ WeaponRow ]
			+ SVerticalBox::Slot().AutoHeight()[ EntityRow ]
			+ SVerticalBox::Slot().AutoHeight().Padding(2)
			[
				SNew(STextBlock).Text(this, &SWorldDebugPanel::GetReadout)
			]
		]
	];
}

TSharedRef<SWidget> SWorldDebugPanel::MakeButton(const FText& Label, TFunction<void(FSapienClock&)> Action)
{
	return SNew(SButton)
		.IsFocusable(false)
		.Text(Label)
		.OnClicked_Lambda([this, Action]()
		{
			if (USapienClockSubsystem* Owner = Subsystem.Get())
			{
				Action(Owner->Clock);
			}
			return FReply::Handled();
		});
}

FText SWorldDebugPanel::GetReadout() const
{
	const USapienClockSubsystem* Owner = Subsystem.Get();
	if (!Owner)
	{
		return FText::FromString(TEXT("no clock"));
	}
	const FSapienClock& Clock = Owner->Clock;
	float FoodVal = 0.f;
	float ThirstVal = 0.f;
	float FatigueVal = 0.f;
	float StaminaVal = 0.f;
	float OxygenVal = 0.f;
	float HealthVal = 0.f;
	float HygieneVal = 0.f;
	float GutVal = 0.f;
	float SanityVal = 0.f;
	float BodyTempVal = 37.f;
	int32 InvSlots = 0;
	int32 ActiveSlotNum = 1;
	FString ActiveItemText = TEXT("None");
	bool bCrouched = false;
	bool bFlying = false;
	FVector PlayerLoc = FVector::ZeroVector;
	if (const UWorld* World = Owner->GetWorld())
		if (const APlayerController* PC = World->GetFirstPlayerController())
			if (const ASapienCharacter* Char = Cast<ASapienCharacter>(PC->GetPawn()))
			{
				FoodVal = Char->FoodBar;
				ThirstVal = Char->ThirstBar;
				FatigueVal = Char->FatigueBar;
				StaminaVal = Char->StaminaBar;
				OxygenVal = Char->OxygenBar;
				HealthVal = Char->HealthBar;
				HygieneVal = Char->HygieneBar;
				GutVal = Char->GutHealthBar;
				SanityVal = Char->SanityBar;
				BodyTempVal = Char->BodyTemp;
				InvSlots = Char->InventorySlotsUsed;
				ActiveSlotNum = Char->ActiveHotbarSlot + 1;
				const int32 Idx = 20 + Char->ActiveHotbarSlot;
				if (Char->InventoryItems.IsValidIndex(Idx) && !Char->InventoryItems[Idx].IsEmpty())
				{
					ActiveItemText = Char->InventoryItems[Idx];
				}
				bCrouched = Char->bIsCrouched;
				bFlying = Char->IsFlyModeEnabled();
				PlayerLoc = Char->GetActorLocation();
			}
	return FText::FromString(FString::Printf(
		TEXT("fly_mode: %s | pos: (%.0f, %.0f, %.0f)\nhour: %.1f (%s)\nseason: %s\nweather: %s\nmoon: %s\ndifficulty: %s (x%.1f)\nevent: %s\ncrouched: %s\nhealth: %.1f / 100\nfood: %.1f / 100\nthirst: %.1f / 100\nfatigue: %.1f / 100\nstamina: %.1f / 100\noxygen: %.1f / 100\nhygiene: %.1f / 100\ngut: %.1f / 100\nsanity: %.1f / 100\nbody_temp: %.1f C\ninv_slots: %d / 25\nactive_item: Slot %d (%s)\nvisibility: %g\ntemp: %g\nsky_light: %g\ntide: %g"),
		bFlying ? TEXT("ON") : TEXT("OFF"), PlayerLoc.X, PlayerLoc.Y, PlayerLoc.Z,
		Clock.GetGameHour(), Clock.IsDay() ? TEXT("day") : TEXT("night"),
		*StaticEnum<ESapienSeason>()->GetDisplayValueAsText(Clock.GetSeason()).ToString(),
		*StaticEnum<EWeatherType>()->GetDisplayValueAsText(Clock.Weather).ToString(),
		*StaticEnum<ESapienMoonPhase>()->GetDisplayValueAsText(Clock.GetMoonPhase()).ToString(),
		*StaticEnum<ESapienDifficulty>()->GetDisplayValueAsText(Clock.Difficulty).ToString(),
		Clock.GetDifficultyMultiplier(),
		*StaticEnum<ESapienEvent>()->GetDisplayValueAsText(Clock.CurrentEvent).ToString(),
		bCrouched ? TEXT("true") : TEXT("false"),
		HealthVal, FoodVal, ThirstVal, FatigueVal, StaminaVal, OxygenVal,
		HygieneVal, GutVal, SanityVal, BodyTempVal, InvSlots, ActiveSlotNum, *ActiveItemText,
		Clock.GetVisibility(), Clock.GetTemperature(), Clock.GetMoonSkyLight(), Clock.GetTideLevel()));
}
