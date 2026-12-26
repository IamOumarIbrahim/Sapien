#include "World/SapienUXTest.h"
#include "Containers/Ticker.h"
#include "EngineUtils.h"
#include "Entities/SapienCampfireActor.h"
#include "Entities/SapienEntityActor.h"
#include "Entities/SapienPickupActor.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "SapienCharacter.h"
#include "SapienPlayerController.h"
#include "UI/SapienDisplaySettings.h"
#include "UnrealClient.h"
#include "World/SWorldDebugPanel.h"
#include "World/SapienClockSubsystem.h"

void SapienUXTest::Start(ASapienPlayerController* Controller)
{
	if (!FParse::Param(FCommandLine::Get(), TEXT("SapienUXTest"))) return;
	TWeakObjectPtr<ASapienPlayerController> Player = Controller;
	TArray<TPair<float, TFunction<void(ASapienPlayerController&, ASapienCharacter&)>>> Steps;
	auto Step = [&Steps](float Wait, TFunction<void(ASapienPlayerController&, ASapienCharacter&)> Do) { Steps.Emplace(Wait, MoveTemp(Do)); };
	auto Shot = [&Step](const TCHAR* Name)
	{
		const FString File = FString::Printf(TEXT("ux_%s"), Name);
		Step(2.f, [File](ASapienPlayerController&, ASapienCharacter&) { FScreenshotRequest::RequestScreenshot(File, true, false); });
		Step(1.f, [](ASapienPlayerController&, ASapienCharacter&) {});
	};
	auto Look = [](ASapienPlayerController& PC, float Pitch) { PC.SetControlRotation(FRotator(Pitch, PC.GetControlRotation().Yaw, 0.f)); };
	auto Skip = [](ASapienCharacter& C, double Seconds) { C.GetWorld()->GetSubsystem<USapienClockSubsystem>()->Clock.Advance(Seconds); };
#define UX [=](ASapienPlayerController& PC, ASapienCharacter& C)
#define UXLOG(Format, ...) UE_LOG(LogTemp, Display, TEXT("UXTest: " Format), ##__VA_ARGS__)

	Step(20.f, UX
	{
		C.GetWorld()->GetSubsystem<USapienClockSubsystem>()->Clock.Elapsed = 200.0;
		C.InventoryItems.Init(TEXT(""), C.MaxInventorySlots);
		C.InventorySlotsUsed = 0;
		for (TActorIterator<ASapienPickupActor> It(C.GetWorld()); It; ++It) It->Destroy();
		Look(PC, -52.f);
		SWorldDebugPanel::SpawnItem(C.GetWorld(), TEXT("Stone Axe"));
	});
	Shot(TEXT("1_axe_on_ground"));
	Step(0.5f, UX { C.InteractPressed(); UXLOG("picked up, held=%s used=%d", *C.HeldItemName(), C.InventorySlotsUsed); Look(PC, -5.f); });
	Shot(TEXT("2_axe_held"));
	// Every item: spawn it, pick it up.
	Step(0.5f, UX
	{
		for (const TCHAR* Item : { TEXT("Stick"), TEXT("Stone"), TEXT("Flint"), TEXT("Plant Fibre"), TEXT("Cord"), TEXT("Berries"), TEXT("Wooden Spear"),
			TEXT("Flint Spear"), TEXT("Bone Spear"), TEXT("Self Bow"), TEXT("Flint Arrow"), TEXT("Fire Arrow"), TEXT("Poison Arrow"), TEXT("Sling"),
			TEXT("Throwing Stone"), TEXT("Fire-Hardened Spear"), TEXT("Raw Deer Meat"), TEXT("Cooked Viper Meat") })
		{
			ASapienPickupActor* P = SWorldDebugPanel::SpawnItem(C.GetWorld(), Item);
			const int32 Before = C.CountItem(Item);
			if (P && C.AddItem(P->ItemName)) P->Destroy();
			UXLOG("item %s carried %d->%d", Item, Before, C.CountItem(Item));
		}
		C.ToggleInventory();
		C.bCraftingOpen = true;
	});
	Shot(TEXT("3_pack"));
	Step(0.5f, UX
	{
		C.ToggleInventory();
		C.InventoryItems[C.InventoryItems.IndexOfByKey(FString(TEXT("Self Bow")))] = C.HeldItemName();
		C.InventoryItems[20 + C.ActiveHotbarSlot] = TEXT("Self Bow");
		Look(PC, 0.f);
	});
	Shot(TEXT("4_bow"));
	Step(0.5f, UX { const int32 N = C.CountItem(TEXT("Flint Arrow")); C.UseHeldItem(); UXLOG("shot arrow %d->%d", N, C.CountItem(TEXT("Flint Arrow"))); });
	// The spit.
	Step(1.f, UX
	{
		for (TActorIterator<ASapienPickupActor> It(C.GetWorld()); It; ++It) It->Destroy();
		C.InventoryItems.Init(TEXT(""), C.MaxInventorySlots);
		C.InventorySlotsUsed = 0;
		C.Craft(TEXT("Campfire"));
		C.AddItem(TEXT("Stick")); C.AddItem(TEXT("Stick"));
		C.Craft(TEXT("Campfire"));
		for (const TCHAR* Meat : { TEXT("Raw Viper Meat"), TEXT("Raw Deer Meat"), TEXT("Raw Cave bear Meat") }) C.AddItem(Meat);
		Look(PC, -46.f);
	});
	for (int32 i = 0; i < 3; ++i) Step(1.f, UX { C.InteractPressed(); UXLOG("spit: %s", *C.Notice); });
	Shot(TEXT("5_spit_raw"));
	Step(0.2f, UX { Skip(C, 30.0); });
	Shot(TEXT("6_spit_30s"));
	Step(0.2f, UX { Skip(C, 28.0); UXLOG("prompt %s", *C.FocusPrompt().Replace(TEXT("\n"), TEXT(" | "))); });
	Shot(TEXT("7_spit_60s"));
	Step(0.2f, UX { C.InteractPressed(); UXLOG("took: %s", *C.Notice); });
	Step(0.5f, UX
	{
		const int32 Slot = C.InventoryItems.IndexOfByPredicate([](const FString& N) { return !N.IsEmpty(); });
		C.FoodBar = 30.f;
		if (Slot != INDEX_NONE) { UXLOG("eating %s at food 30", *C.InventoryItems[Slot]); C.UseSlot(Slot); }
	});
	Step(9.f, UX { UXLOG("food after meal %.1f", C.FoodBar); Skip(C, 200.0); Look(PC, -46.f); });
	Shot(TEXT("8_spit_charred"));
	// Butchering.
	Step(0.5f, UX
	{
		C.InventoryItems.Init(TEXT(""), C.MaxInventorySlots);
		C.InventorySlotsUsed = 0;
		for (TActorIterator<ASapienEntityActor> It(C.GetWorld()); It; ++It)
		{
			if (It->GetType() == ESapienEntityType::Deer && It->IsAlive())
			{
				It->ApplyHit(10000.f, &C);
				C.AddItem(TEXT("Stone Axe"));
				const bool bCut = C.Butcher(**It);
				UXLOG("butcher %d: %s, meat carried %d", bCut, *C.Notice, C.CountItem(TEXT("Raw Deer Meat")));
				break;
			}
		}
	});
	Step(0.5f, UX { PC.ToggleDebugPanel(); SWorldDebugPanel::ActiveTab = 3; });
	Shot(TEXT("9_debug_items"));
	Step(0.2f, UX { SWorldDebugPanel::ActiveTab = 4; });
	Shot(TEXT("10_debug_player"));
	Step(0.2f, UX
	{
		PC.ToggleDebugPanel();
		FSapienDisplaySettings::Get().MouseSensitivity = 1.65f;
		FSapienDisplaySettings::Get().Save();
		PC.ShowDeathScreen(TEXT("Mauled by a cave bear"));
	});
	Shot(TEXT("11_death"));
	Step(1.f, UX { UXLOG("done"); FPlatformMisc::RequestExit(false); });
#undef UX
#undef UXLOG

	TSharedRef<int32> Index = MakeShared<int32>(0);
	TSharedRef<float> Waited = MakeShared<float>(0.f);
	FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Steps, Index, Waited, Player](float DeltaSeconds)
	{
		ASapienCharacter* Char = Player.IsValid() ? Cast<ASapienCharacter>(Player->GetPawn()) : nullptr;
		if (!Char || *Index >= Steps.Num()) return false;
		*Waited += DeltaSeconds;
		if (*Waited >= Steps[*Index].Key)
		{
			*Waited = 0.f;
			Steps[(*Index)++].Value(*Player, *Char);
		}
		return true;
	}));
}
