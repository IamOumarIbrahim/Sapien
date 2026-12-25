#include "World/SapienViewShot.h"
#include "World/SapienBiomeWorld.h"
#include "World/SapienCelestialSky.h"
#include "World/SapienClockSubsystem.h"
#include "Entities/SapienCampfireActor.h"
#include "Entities/SapienEntityActor.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/OverlapResult.h"
#include "SapienCharacter.h"
#include "Containers/Ticker.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"

void SapienViewShot::Start(APlayerController* PC)
{
	const TCHAR* Cmd = FCommandLine::Get();
	FString Name;
	if (!FParse::Value(Cmd, TEXT("SapienView="), Name)) return;
	TWeakObjectPtr<APlayerController> Player = PC;
	auto Later = [](float Seconds, TFunction<void()> Do)
	{
		FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Do](float) { Do(); return false; }), Seconds);
	};

	Later(1.f, [Player]()
	{
		const TCHAR* Args = FCommandLine::Get();
		ASapienCharacter* Char = Player.IsValid() ? Cast<ASapienCharacter>(Player->GetPawn()) : nullptr;
		if (!Char) return;
		UWorld* World = Char->GetWorld();
		float Time = 225.f;
		FParse::Value(Args, TEXT("SapienTime="), Time);
		if (USapienClockSubsystem* Sub = World->GetSubsystem<USapienClockSubsystem>()) Sub->Clock.Elapsed = Time;

		FVector At = Char->GetActorLocation();
		float X = At.X, Y = At.Y, Yaw = Player->GetControlRotation().Yaw, Pitch = 0.f, Above = 110.f;
		FParse::Value(Args, TEXT("SapienX="), X);
		FParse::Value(Args, TEXT("SapienY="), Y);
		FParse::Value(Args, TEXT("SapienYaw="), Yaw);
		FParse::Value(Args, TEXT("SapienPitch="), Pitch);
		FParse::Value(Args, TEXT("SapienAbove="), Above);
		if (TActorIterator<ASapienBiomeWorld> It{ World })
		{
			Char->SetActorLocation(FVector(X, Y, It->GetTerrainHeightAt(X, Y) + Above), false, nullptr, ETeleportType::TeleportPhysics);
		}
		if (Above > 200.f) Char->SetFlyMode(true);
		Player->SetControlRotation(FRotator(Pitch, Yaw, 0.f));
	});
	Later(2.f, [Player]()
	{
		const TCHAR* Args = FCommandLine::Get();
		ASapienCharacter* Char = Player.IsValid() ? Cast<ASapienCharacter>(Player->GetPawn()) : nullptr;
		if (!Char) return;
		UWorld* World = Char->GetWorld();
		if (FParse::Param(Args, TEXT("SapienAimSun")))
		{
			if (TActorIterator<ASapienCelestialSky> Sky{ World })
			{
				const FVector Body = Sky->GetSunDirection().Z > -0.03f ? Sky->GetSunDirection() : Sky->GetMoonDirection();
				FRotator Aim = Body.Rotation();
				Aim.Yaw += 12.f;
				Aim.Pitch -= 7.f;
				Player->SetControlRotation(Aim);
			}
		}
		if (FParse::Param(Args, TEXT("SapienFire")))
		{
			const FVector Ahead = Char->GetActorLocation() + FRotator(0.f, Player->GetControlRotation().Yaw, 0.f).Vector() * 320.f;
			float Ground = Ahead.Z - 96.f;
			if (TActorIterator<ASapienBiomeWorld> It{ World }) Ground = It->GetTerrainHeightAt(Ahead.X, Ahead.Y);
			World->SpawnActor<ASapienCampfireActor>(FVector(Ahead.X, Ahead.Y, Ground), FRotator::ZeroRotator);
		}
		FString Item;
		if (FParse::Value(Args, TEXT("SapienItem="), Item) && Char->InventoryItems.IsValidIndex(20))
		{
			Char->InventoryItems[20] = Item;
			Char->SelectHotbarSlot(0);
		}
	});
	float Wait = 14.f;
	FParse::Value(Cmd, TEXT("SapienWait="), Wait);
	Later(Wait, [Name]()
	{
		FScreenshotRequest::RequestScreenshot(FPaths::ProjectSavedDir() / TEXT("Views") / (Name + TEXT(".png")), false, false);
	});
	// how many living animals are standing inside something solid
	Later(Wait, [Player]()
	{
		if (!Player.IsValid()) return;
		UWorld* World = Player->GetWorld();
		int32 Total = 0, Inside = 0;
		for (TActorIterator<ASapienEntityActor> It(World); It; ++It)
		{
			if (!It->IsAlive()) continue;
			++Total;
			TArray<FOverlapResult> Overlaps;
			FCollisionQueryParams Query;
			Query.AddIgnoredActor(*It);
			World->OverlapMultiByObjectType(Overlaps, It->GetActorLocation() + FVector(0.f, 0.f, 15.f), FQuat::Identity,
				FCollisionObjectQueryParams(ECC_WorldStatic), FCollisionShape::MakeSphere(6.f), Query);
			for (const FOverlapResult& O : Overlaps)
			{
				if (O.GetComponent() && O.GetComponent()->IsA<UInstancedStaticMeshComponent>()) { ++Inside; break; }
			}
		}
		UE_LOG(LogTemp, Display, TEXT("SAPIEN_SOLID animals=%d inside_solid=%d"), Total, Inside);
	});
	Later(Wait + 2.f, []() { FPlatformMisc::RequestExit(false); });
}
