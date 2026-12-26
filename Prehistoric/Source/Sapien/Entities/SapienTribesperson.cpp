#include "Entities/SapienTribesperson.h"
#include "Components/PoseableMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/Pawn.h"
#include "TimerManager.h"
#include "TwoBoneIK.h"
#include "HAL/IConsoleManager.h"

namespace
{
	const TCHAR* TribeNames[] = {
		TEXT("Highland_Man_A"), TEXT("Highland_Man_B"), TEXT("Highland_Woman_A"), TEXT("Highland_Woman_B"),
		TEXT("Temperate_Man_A"), TEXT("Temperate_Man_B"), TEXT("Temperate_Woman_A"), TEXT("Temperate_Woman_B"),
		TEXT("Coastal_Man_A"), TEXT("Coastal_Man_B"), TEXT("Coastal_Woman_A"), TEXT("Coastal_Woman_B") };
}

ASapienTribesperson::ASapienTribesperson()
{
	PrimaryActorTick.bCanEverTick = true;
	Body = CreateDefaultSubobject<UPoseableMeshComponent>(TEXT("Body"));
	RootComponent = Body;
}

bool ASapienTribesperson::Setup(const FString& Name, ESapienRoutine InRoutine)
{
	Routine = InRoutine;
	USkeletalMesh* Mesh = LoadObject<USkeletalMesh>(nullptr, *FString::Printf(TEXT("/Game/Characters/Tribes/%s/SK_%s.SK_%s"), *Name, *Name, *Name));
	if (!Mesh) { return false; }
	Body->SetSkinnedAssetAndUpdate(Mesh);
	Body->RefreshBoneTransforms();
	const TCHAR* Feet[2] = { TEXT("foot_l"), TEXT("foot_r") };
	for (int32 i = 0; i < 2; ++i)
	{
		SoleToAnkle[i] = Body->GetBoneTransformByName(Feet[i], EBoneSpaces::ComponentSpace).GetLocation().Z;
	}
	HipHeight = Body->GetBoneTransformByName(TEXT("pelvis"), EBoneSpaces::ComponentSpace).GetLocation().Z;
	Phase = FMath::FRandRange(0.f, 6.28f);
	return true;
}

void ASapienTribesperson::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!Body->GetSkinnedAsset()) { return; }

	// Out of sight range the pose stands still, once it has been set.
	if (const APlayerController* PC = GetWorld()->GetFirstPlayerController())
	{
		if (PC->PlayerCameraManager && bPosed
			&& FVector::DistSquared(PC->PlayerCameraManager->GetCameraLocation(), GetActorLocation()) > FMath::Square(7000.f)) { return; }
	}
	bPosed = true;

	const EBoneSpaces::Type CS = EBoneSpaces::ComponentSpace;
	auto Get = [&](FName Bone) { return Body->GetBoneTransformByName(Bone, CS); };
	auto Set = [&](FName Bone, const FTransform& T) { Body->SetBoneTransformByName(Bone, T, CS); Body->RefreshBoneTransforms(); };
	// Swing a bone about its own joint; children follow.
	auto Turn = [&](FName Bone, const FQuat& Q) { FTransform T = Get(Bone); T.SetRotation(Q * T.GetRotation()); Set(Bone, T); };

	// Always start again from the reference pose so nothing accumulates.
	static const FName Posed[] = { TEXT("pelvis"), TEXT("spine_02"), TEXT("neck_01"), TEXT("head"),
		TEXT("upperarm_l"), TEXT("lowerarm_l"), TEXT("hand_l"), TEXT("upperarm_r"), TEXT("lowerarm_r"), TEXT("hand_r"),
		TEXT("thigh_l"), TEXT("calf_l"), TEXT("foot_l"), TEXT("thigh_r"), TEXT("calf_r"), TEXT("foot_r") };
	for (const FName& Bone : Posed) { Body->ResetBoneTransformByName(Bone); }
	Body->RefreshBoneTransforms();

	// Breathing, about 14 breaths a minute.
	const float Now = GetWorld()->GetTimeSeconds() + Phase;
	const float Breath = FMath::Sin(Now * 1.47f);

	// How far the hips drop, move back (the mesh faces +Y), the trunk leans, and where the feet go.
	float Drop = 0.f, Back = 0.f, Lean = 0.f, FootY[2] = { 0.f, 0.f };
	switch (Routine)
	{
	case ESapienRoutine::Knap:   Drop = 0.52f; Back = 14.f; Lean = 26.f; FootY[0] = 16.f; FootY[1] = -6.f;  break;
	case ESapienRoutine::Scrape: Drop = 0.60f; Back = 18.f; Lean = 44.f; FootY[0] = 18.f; FootY[1] = -26.f; break;
	case ESapienRoutine::Tend:   Drop = 0.55f; Back = 16.f; Lean = 24.f; FootY[0] = 14.f; FootY[1] = -10.f; break;
	case ESapienRoutine::Sit:    Drop = 0.80f; Back = 6.f;  Lean = 6.f;  FootY[0] = 50.f; FootY[1] = 40.f;  break;
	default: break;
	}
	const bool bLow = Drop > 0.f;
	if (bLow)
	{
		FTransform Low = Get(TEXT("pelvis"));
		Low.AddToTranslation(FVector(0.f, -Back, -Drop * HipHeight));
		Set(TEXT("pelvis"), Low);
	}
	const float LeanRad = FMath::DegreesToRadians(Lean + 0.7f * Breath);
	Turn(TEXT("spine_02"), FQuat::FindBetweenNormals(FVector::UpVector, FVector(0.f, FMath::Sin(LeanRad), FMath::Cos(LeanRad))));
	// The head keeps looking round, and lifts again when the trunk bends.
	const float Glance = FMath::Sin(Now * 0.23f) * FMath::Sin(Now * 0.11f + 1.f) * (Routine == ESapienRoutine::Watch ? 40.f : 18.f);
	Turn(TEXT("neck_01"), FQuat(FVector::UpVector, FMath::DegreesToRadians(Glance))
		* FQuat::FindBetweenNormals(FVector::UpVector, FVector(0.f, -0.3f * FMath::Sin(LeanRad), 1.f).GetSafeNormal()));

	// Hands: hung at the sides, or driven to a working spot in front of the body.
	const FVector Hip = Get(TEXT("pelvis")).GetLocation();
	for (int32 i = 0; i < 2; ++i)
	{
		const TCHAR* Side = i ? TEXT("_r") : TEXT("_l");
		const FName Upper(*FString::Printf(TEXT("upperarm%s"), Side)), Lower(*FString::Printf(TEXT("lowerarm%s"), Side)), Hand(*FString::Printf(TEXT("hand%s"), Side));
		const float Out = FMath::Sign(Get(Upper).GetLocation().X);
		FVector Target = FVector::ZeroVector;
		bool bReach = true;
		if (Routine == ESapienRoutine::Knap)
		{
			// left holds the core still, right strikes: slow lift, quick blow
			const float t = FMath::Frac(Now * 0.9f);
			const float Lift = i ? (t < 0.75f ? FMath::SmoothStep(0.f, 1.f, t / 0.75f) : 1.f - FMath::Square((t - 0.75f) * 4.f)) : 0.f;
			Target = FVector(Out * 9.f, Hip.Y + 40.f, 34.f + 22.f * Lift);
		}
		else if (Routine == ESapienRoutine::Scrape)
		{
			Target = FVector(Out * 11.f, Hip.Y + 46.f + 13.f * FMath::Sin(Now * 2.4f), 16.f);
		}
		else if (Routine == ESapienRoutine::Tend)
		{
			Target = i ? FVector(Out * 12.f, Hip.Y + 52.f + 7.f * FMath::Sin(Now * 1.3f), 30.f + 4.f * FMath::Sin(Now * 2.9f))
			           : FVector(Out * 17.f, Hip.Y + 24.f, 45.f);
		}
		else if (Routine == ESapienRoutine::Sit)
		{
			Target = FVector(Out * 20.f, Hip.Y + 30.f + 2.f * Breath, Hip.Z + 14.f);
		}
		else if (Routine == ESapienRoutine::Watch && i == 1 && FMath::Sin(Now * 0.19f) > 0.55f)
		{
			const FVector Head = Get(TEXT("head")).GetLocation();
			Target = Head + FVector(Out * 7.f, 11.f, 7.f);
		}
		else { bReach = false; }

		if (bReach)
		{
			FTransform Root = Get(Upper), Mid = Get(Lower), End = Get(Hand);
			const FVector Pole = Mid.GetLocation() + FVector(Out * 50.f, -30.f, -20.f);
			AnimationCore::SolveTwoBoneIK(Root, Mid, End, Pole, Target, false, 1.0, 1.0);
			Set(Upper, Root);
			Set(Lower, Mid);
		}
		else
		{
			// Arms hang about 12 degrees out from the trunk instead of the modelling A-pose.
			const FVector Dir = (Get(Lower).GetLocation() - Get(Upper).GetLocation()).GetSafeNormal();
			Turn(Upper, FQuat::FindBetweenNormals(Dir, FVector(Out * 0.21f, Dir.Y * 0.3f, -0.97f).GetSafeNormal()));
		}
	}

	// Ground under each foot.
	const FTransform ToWorld = Body->GetComponentTransform();
	FCollisionQueryParams Query(SCENE_QUERY_STAT(TribeFoot), false, this);
	const FName Thigh[2] = { TEXT("thigh_l"), TEXT("thigh_r") }, Calf[2] = { TEXT("calf_l"), TEXT("calf_r") }, Foot[2] = { TEXT("foot_l"), TEXT("foot_r") };
	float Offset[2] = { 0.f, 0.f };
	FVector Normal[2] = { FVector::UpVector, FVector::UpVector };
	for (int32 i = 0; i < 2; ++i)
	{
		const FVector At = ToWorld.TransformPosition(Get(Foot[i]).GetLocation());
		FHitResult Hit;
		if (GetWorld()->LineTraceSingleByChannel(Hit, FVector(At.X, At.Y, GetActorLocation().Z + 60.f), FVector(At.X, At.Y, GetActorLocation().Z - 60.f), ECC_WorldStatic, Query))
		{
			Offset[i] = FMath::Clamp(Hit.ImpactPoint.Z - GetActorLocation().Z, -35.f, 35.f);
			Normal[i] = ToWorld.InverseTransformVectorNoScale(Hit.ImpactNormal);
		}
	}

	// Drop the hips to the lower foot; a slight extra bend keeps the knees from locking straight.
	FTransform Hips = Get(TEXT("pelvis"));
	Hips.AddToTranslation(FVector(0.f, 0.f, FMath::Min3(Offset[0], Offset[1], 0.f) - (bLow ? 0.f : 1.2f) + 0.25f * Breath));
	Set(TEXT("pelvis"), Hips);

	for (int32 i = 0; i < 2; ++i)
	{
		FTransform Root = Get(Thigh[i]), Mid = Get(Calf[i]), End = Get(Foot[i]);
		FTransform Rest = End;
		if (bLow) { Rest.AddToTranslation(FVector(0.f, 0.f, Drop * HipHeight)); }
		const FVector Target(Rest.GetLocation().X * (bLow ? 1.25f : 1.f), Rest.GetLocation().Y + FootY[i] + (bLow ? Back : 0.f), SoleToAnkle[i] + Offset[i]);
		// The mesh faces +Y, so the pole in front of the knee lets it bend forwards only.
		const FVector Pole = Mid.GetLocation() + FVector(0.f, 60.f, 0.f);
		AnimationCore::SolveTwoBoneIK(Root, Mid, End, Pole, Target, false, 1.0, 1.0);
		Set(Thigh[i], Root);
		Set(Calf[i], Mid);
		// Sole follows the slope, limited to the ankle's range.
		FVector Axis; float Angle;
		FQuat::FindBetweenNormals(FVector::UpVector, Normal[i].GetSafeNormal()).ToAxisAndAngle(Axis, Angle);
		FTransform FootT = Get(Foot[i]);
		FootT.SetRotation(FQuat(Axis, FMath::Min(Angle, FMath::DegreesToRadians(14.f))) * Rest.GetRotation());
		Set(Foot[i], FootT);
	}
}

// Console: Sapien.Tribes [shot]  -- stands all twelve in front of the player, optionally saving a screenshot.
static FAutoConsoleCommandWithWorldAndArgs GSapienTribes(TEXT("Sapien.Tribes"), TEXT("Spawn the twelve tribe members in front of the player."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateStatic([](const TArray<FString>& Args, UWorld* World)
	{
		APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
		APawn* Pawn = PC ? PC->GetPawn() : nullptr;
		if (!Pawn) { return; }
		const FRotator Yaw(0.f, PC->GetControlRotation().Yaw, 0.f);
		int32 Spawned = 0;
		for (int32 i = 0; i < UE_ARRAY_COUNT(TribeNames); ++i)
		{
			const int32 Row = i / 6, Col = i % 6;
			FVector At = Pawn->GetActorLocation() + Yaw.RotateVector(FVector(420.f + Row * 170.f, (Col - 2.5f) * 105.f + Row * 50.f, 0.f));
			FHitResult Hit;
			if (World->LineTraceSingleByChannel(Hit, At + FVector(0, 0, 800), At - FVector(0, 0, 1500), ECC_WorldStatic)) { At = Hit.ImpactPoint; }
			// Mesh front is +Y, so turn it back towards the player.
			ASapienTribesperson* Person = World->SpawnActor<ASapienTribesperson>(At, FRotator(0.f, Yaw.Yaw + 90.f, 0.f));
			if (Person && Person->Setup(TribeNames[i])) { ++Spawned; } else if (Person) { Person->Destroy(); }
		}
		UE_LOG(LogTemp, Display, TEXT("SAPIEN_TRIBES spawned %d"), Spawned);
		if (Args.Contains(TEXT("shot")))
		{
			PC->SetControlRotation(FRotator(-8.f, Yaw.Yaw, 0.f));
			FTimerHandle Handle;
			World->GetTimerManager().SetTimer(Handle, FTimerDelegate::CreateWeakLambda(PC, [PC]() { PC->ConsoleCommand(TEXT("HighResShot 1600x900")); }), 8.f, false);
		}
	}));
