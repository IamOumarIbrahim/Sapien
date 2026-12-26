// Copyright Epic Games, Inc. All Rights Reserved.
// Use of this file is governed by the Unreal Engine End User License Agreement in LICENSE.txt (https://www.unrealengine.com/eula), unless a custom license from Epic governs your use.


#include "SapienPlayerController.h"
#include "EnhancedInputSubsystems.h"
#include "Engine/LocalPlayer.h"
#include "InputMappingContext.h"
#include "SapienCameraManager.h"
#include "Blueprint/UserWidget.h"
#include "Sapien.h"
#include "Widgets/Input/SVirtualJoystick.h"
#include "World/SWorldDebugPanel.h"
#include "World/SSapienHud.h"
#include "World/SapienViewShot.h"
#include "World/SapienUXTest.h"
#include "World/SapienClockSubsystem.h"
#include "SapienCharacter.h"
#include "UI/SSapienMenu.h"
#include "UI/SapienDisplaySettings.h"
#include "Containers/Ticker.h"
#include "UnrealClient.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "World/SapienBiomeWorld.h"
#include "Cinematics/SapienIntroCutscene.h"
#include "Tutorial/SapienTutorial.h"
#include "Lab/SapienModelLab.h"

ASapienPlayerController::ASapienPlayerController()
{
	// set the player camera manager class
	PlayerCameraManagerClass = ASapienCameraManager::StaticClass();
}

void ASapienPlayerController::BeginPlay()
{
	Super::BeginPlay();

	if (IsLocalPlayerController())
	{
		FSapienDisplaySettings::Get().ApplyAntiAliasing();

		// A clean launch shows the title screen. New Game and Restart reload with ?SapienPlay.
		const TCHAR* Cmd = FCommandLine::Get();
		const bool bSkipTitle = GetWorld()->URL.HasOption(TEXT("SapienPlay"))
			|| FParse::Param(Cmd, TEXT("SapienMapAudit")) || FParse::Param(Cmd, TEXT("SapienBiomeAudit"))
			|| FParse::Param(Cmd, TEXT("SapienBenchmark")) || FParse::Param(Cmd, TEXT("SapienAudioAudit")) || FParse::Param(Cmd, TEXT("ConsumeTest")) || FParse::Param(Cmd, TEXT("SapienUXTest"))
			|| FCString::Stristr(Cmd, TEXT("SapienView="));
		SapienViewShot::Start(this);
		SapienUXTest::Start(this);
		const bool bIntro = GetWorld()->URL.HasOption(TEXT("SapienIntro")) || FParse::Param(Cmd, TEXT("SapienIntroShots"));
		if (bIntro)
		{
			// The HUD appears once the opening has played or been skipped.
			SetShowMouseCursor(false);
			SetInputMode(FInputModeGameOnly());
			Intro = GetWorld()->SpawnActor<ASapienIntroCutscene>();
			Intro->OnFinished.BindUObject(this, &ASapienPlayerController::StartTutorial);
		}
		else if (GetWorld()->URL.HasOption(TEXT("SapienTutorial")) || FParse::Param(Cmd, TEXT("SapienTutorial")) || FParse::Param(Cmd, TEXT("SapienTutorialTest")))
		{
			StartTutorial();
			SetShowMouseCursor(false);
			SetInputMode(FInputModeGameOnly());
		}
		else if (bSkipTitle)
		{
			if (!SapienLab::IsLab(GetWorld())) ShowHud();
			SetShowMouseCursor(false);
			SetInputMode(FInputModeGameOnly());
		}
		else
		{
			ShowMenu(false);
			// -SapienMenuShot saves a picture of the title screen, UI included, then quits (visual checks).
			if (FParse::Param(FCommandLine::Get(), TEXT("SapienMenuShot")))
			{
				FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([](float)
				{
					FScreenshotRequest::RequestScreenshot(FPaths::ProjectSavedDir() / TEXT("menu.png"), true, false);
					return false;
				}), 12.f);
				FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([](float)
				{
					FPlatformMisc::RequestExit(false);
					return false;
				}), 15.f);
			}
		}
	}
	
	// only spawn touch controls on local player controllers
	if (IsLocalPlayerController() && ShouldUseTouchControls())
	{
		// spawn the mobile controls widget
		MobileControlsWidget = CreateWidget<UUserWidget>(this, MobileControlsWidgetClass);

		if (MobileControlsWidget)
		{
			// add the controls to the player screen
			MobileControlsWidget->AddToPlayerScreen(0);

		} else {

			UE_LOG(LogSapien, Error, TEXT("Could not spawn mobile controls widget."));

		}

	}
}

void ASapienPlayerController::SetupInputComponent()
{
	Super::SetupInputComponent();

	// Esc stops Play-In-Editor, so P opens the pause menu too.
	InputComponent->BindKey(EKeys::Escape, IE_Pressed, this, &ASapienPlayerController::OpenPauseMenu);
	InputComponent->BindKey(EKeys::P, IE_Pressed, this, &ASapienPlayerController::OpenPauseMenu);

#if !UE_BUILD_SHIPPING
	InputComponent->BindKey(EKeys::Insert, IE_Pressed, this, &ASapienPlayerController::ToggleDebugPanel);
#endif

	// only add IMCs for local player controllers
	if (IsLocalPlayerController())
	{
		// Add Input Mapping Context
		if (UEnhancedInputLocalPlayerSubsystem* Subsystem = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(GetLocalPlayer()))
		{
			for (UInputMappingContext* CurrentContext : DefaultMappingContexts)
			{
				Subsystem->AddMappingContext(CurrentContext, 0);
			}

			// only add these IMCs if we're not using mobile touch input
			if (!ShouldUseTouchControls())
			{
				for (UInputMappingContext* CurrentContext : MobileExcludedMappingContexts)
				{
					Subsystem->AddMappingContext(CurrentContext, 0);
				}
			}
		}
	}
	
}

bool ASapienPlayerController::ShouldUseTouchControls() const
{
	// are we on a mobile platform? Should we force touch?
	return SVirtualJoystick::ShouldDisplayTouchInterface() || bForceTouchControls;
}

void ASapienPlayerController::ToggleDebugPanel()
{
	if (DebugPanel.IsValid())
	{
		HideDebugPanel();
		RestoreInput();
		return;
	}

	UGameViewportClient* Viewport = GetWorld()->GetGameViewport();
	USapienClockSubsystem* Clock = GetWorld()->GetSubsystem<USapienClockSubsystem>();
	if (!IsLocalPlayerController() || !Viewport || !Clock)
	{
		return;
	}

	DebugPanel = SNew(SWorldDebugPanel, Clock);
	Viewport->AddViewportWidgetForPlayer(GetLocalPlayer(), DebugPanel.ToSharedRef(), 10);
	SetShowMouseCursor(true);
	SetInputMode(FInputModeGameAndUI());
}

void ASapienPlayerController::HideDebugPanel()
{
	UGameViewportClient* Viewport = GetWorld()->GetGameViewport();
	if (DebugPanel.IsValid() && Viewport && GetLocalPlayer())
	{
		Viewport->RemoveViewportWidgetForPlayer(GetLocalPlayer(), DebugPanel.ToSharedRef());
	}
	DebugPanel.Reset();
}

void ASapienPlayerController::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	HideDebugPanel();
	HideMenu();
	if (DeathScreen.IsValid() && GetWorld()->GetGameViewport() && GetLocalPlayer())
	{
		GetWorld()->GetGameViewport()->RemoveViewportWidgetForPlayer(GetLocalPlayer(), DeathScreen.ToSharedRef());
		DeathScreen.Reset();
	}
	Super::EndPlay(EndPlayReason);
}

void ASapienPlayerController::ShowHud()
{
	UGameViewportClient* Viewport = GetWorld()->GetGameViewport();
	if (Viewport && GetLocalPlayer() && !HudWidget.IsValid())
	{
		SAssignNew(HudWidget, SSapienHud, Cast<ASapienCharacter>(GetPawn()));
		Viewport->AddViewportWidgetForPlayer(GetLocalPlayer(), HudWidget.ToSharedRef(), 5);
	}
}

void ASapienPlayerController::StartTutorial()
{
	ShowHud();
	Tutorial = GetWorld()->SpawnActor<ASapienTutorial>();
}

void ASapienPlayerController::ShowMenu(bool bPauseMenu)
{
	UGameViewportClient* Viewport = GetWorld()->GetGameViewport();
	if (!Viewport || !GetLocalPlayer())
	{
		return;
	}
	HideMenu();
	SAssignNew(Menu, SSapienMenu)
		.bPauseMenu(bPauseMenu)
		.OnPrimary(FSimpleDelegate::CreateUObject(this, bPauseMenu ? &ASapienPlayerController::ResumeGame : &ASapienPlayerController::NewGame))
		.OnRestart(FSimpleDelegate::CreateUObject(this, &ASapienPlayerController::RestartLevel))
		.OnQuit(FSimpleDelegate::CreateUObject(this, &ASapienPlayerController::QuitGame))
		.OnRenderDistance(FSimpleDelegate::CreateUObject(this, &ASapienPlayerController::CycleRenderDistance));
	Viewport->AddViewportWidgetForPlayer(GetLocalPlayer(), Menu.ToSharedRef(), 20);

	FInputModeUIOnly Mode;
	Mode.SetWidgetToFocus(Menu->GetDefaultFocus());
	SetInputMode(Mode);
	SetShowMouseCursor(true);
}

void ASapienPlayerController::HideMenu()
{
	UGameViewportClient* Viewport = GetWorld()->GetGameViewport();
	if (Menu.IsValid() && Viewport && GetLocalPlayer())
	{
		Viewport->RemoveViewportWidgetForPlayer(GetLocalPlayer(), Menu.ToSharedRef());
	}
	Menu.Reset();
}

void ASapienPlayerController::CycleRenderDistance()
{
	if (TActorIterator<ASapienBiomeWorld> It{ GetWorld() })
	{
		It->SetRenderDistance((ASapienBiomeWorld::GetRenderDistance() + 1) % ASapienBiomeWorld::NumRenderDistances);
	}
}

void ASapienPlayerController::RestoreInput()
{
	ASapienCharacter* Char = Cast<ASapienCharacter>(GetPawn());
	if (DebugPanel.IsValid())
	{
		SetShowMouseCursor(true);
		SetInputMode(FInputModeGameAndUI());
	}
	else if (Char)
	{
		Char->bAltHeld = false;   // its release may have gone to a menu
		Char->UpdateCursorState();
	}
	else
	{
		SetShowMouseCursor(false);
		SetInputMode(FInputModeGameOnly());
	}
}

void ASapienPlayerController::ShowDeathScreen(const FString& CauseOfDeath)
{
	UGameViewportClient* Viewport = GetWorld()->GetGameViewport();
	if (DeathScreen.IsValid() || !Viewport || !GetLocalPlayer()) return;
	HideMenu();
	HideDebugPanel();
	TSharedRef<SSapienDeathScreen> Screen = SNew(SSapienDeathScreen)
		.Cause(CauseOfDeath)
		.SurvivedSeconds(GetWorld()->GetTimeSeconds())
		.OnNewGame(FSimpleDelegate::CreateUObject(this, &ASapienPlayerController::NewGame))
		.OnMainMenu(FSimpleDelegate::CreateUObject(this, &ASapienPlayerController::MainMenu))
		.OnQuit(FSimpleDelegate::CreateUObject(this, &ASapienPlayerController::QuitGame));
	DeathScreen = Screen;
	Viewport->AddViewportWidgetForPlayer(GetLocalPlayer(), Screen, 30);
	SetPause(true);
	FInputModeUIOnly Mode;
	Mode.SetWidgetToFocus(Screen->GetDefaultFocus());
	SetInputMode(Mode);
	SetShowMouseCursor(true);
}

void ASapienPlayerController::MainMenu()
{
	UGameplayStatics::OpenLevel(this, FName(*UGameplayStatics::GetCurrentLevelName(this, true)), true);
}

void ASapienPlayerController::OpenPauseMenu()
{
	ASapienCharacter* Char = Cast<ASapienCharacter>(GetPawn());
	// Escape closes the pack before it opens the menu.
	if (Char && Char->bInventoryOpen && !DeathScreen.IsValid())
	{
		Char->ToggleInventory();
		RestoreInput();
		return;
	}
	if (!Menu.IsValid() && !Intro.IsValid() && !DeathScreen.IsValid())
	{
		SetPause(true);
		ShowMenu(true);
	}
}

void ASapienPlayerController::ResumeGame()
{
	HideMenu();
	SetPause(false);
	// Keys released while the menu had focus must not stay held.
	FlushPressedKeys();
	RestoreInput();
}

void ASapienPlayerController::RestartLevel()
{
	UGameplayStatics::OpenLevel(this, FName(*UGameplayStatics::GetCurrentLevelName(this, true)), true, Tutorial.IsValid() ? TEXT("SapienPlay?SapienTutorial") : TEXT("SapienPlay"));
}

void ASapienPlayerController::NewGame()
{
	// From the model lab, a new game goes back to the world's map.
	const FString Level = SapienLab::IsLab(GetWorld()) ? FString(TEXT("/Game/Maps/L_TestPath")) : UGameplayStatics::GetCurrentLevelName(this, true);
	UGameplayStatics::OpenLevel(this, FName(*Level), true, TEXT("SapienPlay?SapienIntro"));
}

void ASapienPlayerController::QuitGame()
{
	UKismetSystemLibrary::QuitGame(this, this, EQuitPreference::Quit, false);
}
