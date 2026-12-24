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
#include "World/SapienClockSubsystem.h"
#include "SapienCharacter.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"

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
		if (UGameViewportClient* Viewport = GetWorld() ? GetWorld()->GetGameViewport() : nullptr)
		{
			SAssignNew(HudWidget, SSapienHud, Cast<ASapienCharacter>(GetPawn()));
			Viewport->AddViewportWidgetForPlayer(GetLocalPlayer(), HudWidget.ToSharedRef(), 5);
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
		SetShowMouseCursor(false);
		SetInputMode(FInputModeGameOnly());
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
	Super::EndPlay(EndPlayReason);
}
