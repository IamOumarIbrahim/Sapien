// Copyright Epic Games, Inc. All Rights Reserved.
// Use of this file is governed by the Unreal Engine End User License Agreement in LICENSE.txt (https://www.unrealengine.com/eula), unless a custom license from Epic governs your use.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "SapienPlayerController.generated.h"

class UInputMappingContext;
class UUserWidget;

/**
 *  Simple first person Player Controller
 *  Manages the input mapping context.
 *  Overrides the Player Camera Manager class.
 */
UCLASS(abstract, config="Game")
class SAPIEN_API ASapienPlayerController : public APlayerController
{
	GENERATED_BODY()
	
public:

	/** Permadeath end screen. The game stays paused until the player leaves it. */
	void ShowDeathScreen(const FString& CauseOfDeath);
	void ToggleDebugPanel();
	TSharedPtr<class SWidget> DeathScreen;

	/** Constructor */
	ASapienPlayerController();

	/** Permadeath end screen. The UI lane can replace the body with its own screen. */
	void ShowDeathScreen(const FString& Cause, float SecondsAlive);

protected:

	/** Input Mapping Contexts */
	UPROPERTY(EditAnywhere, Category="Input|Input Mappings")
	TArray<UInputMappingContext*> DefaultMappingContexts;

	/** Input Mapping Contexts */
	UPROPERTY(EditAnywhere, Category="Input|Input Mappings")
	TArray<UInputMappingContext*> MobileExcludedMappingContexts;

	/** Mobile controls widget to spawn */
	UPROPERTY(EditAnywhere, Category="Input|Touch Controls")
	TSubclassOf<UUserWidget> MobileControlsWidgetClass;

	/** Pointer to the mobile controls widget */
	UPROPERTY()
	TObjectPtr<UUserWidget> MobileControlsWidget;

	/** If true, the player will use UMG touch controls even if not playing on mobile platforms */
	UPROPERTY(EditAnywhere, Config, Category = "Input|Touch Controls")
	bool bForceTouchControls = false;

	/** Gameplay initialization */
	virtual void BeginPlay() override;

	/** Input mapping context setup */
	virtual void SetupInputComponent() override;

	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	/** Debug overlay, valid only while shown */
	TSharedPtr<class SWidget> DebugPanel;
	TSharedPtr<class SWidget> HudWidget;

	/** Blood and frost drawn over the view. */
	void AddBodyOverlay();
	TSharedPtr<class SWidget> BodyOverlay;
	TSharedPtr<struct FSlateBrush> EdgeBrush, FrostBrush;
	UPROPERTY() TArray<TObjectPtr<class UTexture2D>> OverlayTextures;
	void HideDebugPanel();
	/** Puts the cursor back the way the open panels need it. */
	void RestoreInput();
	void MainMenu();

	TSharedPtr<class SSapienMenu> Menu;

	void ShowHud();
	/** HUD plus the guided first minutes that follow the opening. */
	void StartTutorial();
	TWeakObjectPtr<class ASapienTutorial> Tutorial;
	void ShowMenu(bool bPauseMenu);
	void HideMenu();
	void OpenPauseMenu();
	void CycleRenderDistance();
	void ResumeGame();
	void RestartLevel();
	/** Reloads into the opening cutscene. */
	void NewGame();
	TWeakObjectPtr<class ASapienIntroCutscene> Intro;
	void QuitGame();

	/** Returns true if the player should use UMG touch controls */
	bool ShouldUseTouchControls() const;
};
