#include "SapienFirstPersonRigComponent.h"

#include "SapienCharacter.h"
#include "Components/CapsuleComponent.h"
#include "SapienConsumeComponent.h"
#include "Animation/AnimSequence.h"
#include "Audio/SapienAudioSubsystem.h"
#include "Camera/CameraComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "EngineUtils.h"
#include "Entities/SapienEntityActor.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "UnrealClient.h"
#include "World/SapienClockSubsystem.h"
#include "World/SapienTerrainGen.h"

namespace
{
	const TCHAR* FPArmsDir = TEXT("/Game/Characters/FPArms/");
	constexpr float ViewFov = 80.f;   // the clips are framed for this first-person field of view

	/** Inventory name to clip prefix. */
	struct FGrip { const TCHAR* Item; const TCHAR* Prefix; float Impact, HeavyImpact; };
	const FGrip Grips[] = {
		{ TEXT("Flint Spear"), TEXT("FlintSpear"), 0.26f, 0.50f }, { TEXT("Bone Spear"), TEXT("BoneSpear"), 0.26f, 0.50f },
		{ TEXT("Fire Hardened Spear"), TEXT("FireSpear"), 0.26f, 0.50f }, { TEXT("Wooden Spear"), TEXT("FireSpear"), 0.26f, 0.50f },
		{ TEXT("Flint Arrow"), TEXT("FlintArrow"), 0.26f, 0.42f }, { TEXT("Poison Arrow"), TEXT("PoisonArrow"), 0.26f, 0.42f },
		{ TEXT("Fire Arrow"), TEXT("FireArrow"), 0.26f, 0.42f }, { TEXT("Self Bow"), TEXT("SelfBow"), 1.10f, 1.65f },
		{ TEXT("Sling"), TEXT("Sling"), 1.02f, 1.38f }, { TEXT("Stone"), TEXT("Stone"), 0.36f, 0.60f },
		{ TEXT("Throwing Stone"), TEXT("Stone"), 0.36f, 0.60f },
		{ TEXT("FlintKnife"), TEXT("FlintKnife"), 0.25f, 0.44f }, { TEXT("Flint Knife"), TEXT("FlintKnife"), 0.25f, 0.44f },
		{ TEXT("Hand Axe"), TEXT("HandAxe"), 0.34f, 0.58f }, { TEXT("Stone Chopper"), TEXT("Chopper"), 0.34f, 0.58f },
		{ TEXT("Club"), TEXT("Club"), 0.45f, 0.62f }, { TEXT("Torch"), TEXT("Torch"), 0.25f, 0.44f },
		{ TEXT("Stick"), TEXT("Stick"), 0.34f, 0.58f }, { TEXT("Flint"), TEXT("Flint"), 0.26f, 0.42f },
		{ TEXT("Berries"), TEXT("Berries"), 0.26f, 0.42f } };
	const FGrip* FindGrip(FName Prefix)
	{
		for (const FGrip& G : Grips) if (Prefix == G.Prefix) return &G;
		return nullptr;
	}

	float Smooth(float T) { T = FMath::Clamp(T, 0.f, 1.f); return T * T * (3.f - 2.f * T); }

	/** Damped spring towards zero; underdamped a little, so a weight settles rather than stops dead. */
	template <typename T>
	void Spring(T& X, T& V, float Stiffness, float Damping, float Dt)
	{
		for (float Left = Dt; Left > 0.f; Left -= 1.f / 120.f)
		{
			const float H = FMath::Min(Left, 1.f / 120.f);
			V += (-Stiffness * X - Damping * V) * H;
			X += V * H;
		}
	}

	float GroundCm(const FVector& P)
	{
		namespace T = SapienTerrain;
		return 100.f * T::Get().Inner.At(FMath::Clamp(FMath::RoundToInt((P.X * 0.01f - T::X0) / T::Step), 0, T::NX - 1),
			FMath::Clamp(FMath::RoundToInt((P.Y * 0.01f - T::Y0) / T::Step), 0, T::NY - 1)).H;
	}
}

USapienFirstPersonRigComponent::USapienFirstPersonRigComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.TickGroup = TG_PostPhysics;   // after eating/drinking and movement
}

ASapienCharacter* USapienFirstPersonRigComponent::Character() const
{
	return Cast<ASapienCharacter>(GetOwner());
}

FVector USapienFirstPersonRigComponent::CameraRest() const
{
	return bHaveBase ? CameraBase : Character()->GetFirstPersonCameraComponent()->GetRelativeLocation();
}

bool USapienFirstPersonRigComponent::Prepare()
{
	if (bPrepared) return Arms != nullptr;
	bPrepared = true;
	ASapienCharacter* Owner = Character();
	USkeletalMesh* Mesh = LoadObject<USkeletalMesh>(nullptr, *FString::Printf(TEXT("%sSK_FPArms.SK_FPArms"), FPArmsDir));
	if (!Mesh || !Owner)
	{
		UE_LOG(LogTemp, Warning, TEXT("FPRig: arm assets missing, keeping the template view"));
		return false;
	}
	UCameraComponent* Camera = Owner->GetFirstPersonCameraComponent();
	CameraBase = Camera->GetRelativeLocation();
	bHaveBase = true;
	Camera->FirstPersonFieldOfView = ViewFov;

	Arms = NewObject<USkeletalMeshComponent>(Owner, TEXT("FirstPersonArms"));
	Arms->SetupAttachment(Camera);
	Arms->SetSkeletalMeshAsset(Mesh);
	// Rendered with the first-person projection and scale, so a long shaft never sinks into walls or the near plane.
	Arms->FirstPersonPrimitiveType = EFirstPersonPrimitiveType::FirstPerson;
	Arms->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Arms->SetOnlyOwnerSee(true);
	Arms->SetCastShadow(false);
	Arms->SetBoundsScale(8.f);
	Arms->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	Arms->RegisterComponent();
	const int32 SkinSlot = Mesh->GetMaterials().IndexOfByPredicate([](const FSkeletalMaterial& M)
		{ return M.MaterialSlotName.ToString().Contains(TEXT("Skin")); });
	if (SkinSlot != INDEX_NONE) Skin = Arms->CreateDynamicMaterialInstance(SkinSlot);
	Owner->GetFirstPersonMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	return true;
}

FName USapienFirstPersonRigComponent::ItemInHand() const
{
	const ASapienCharacter* Owner = Character();
	const int32 Slot = 20 + Owner->ActiveHotbarSlot;
	if (Owner->InventoryItems.IsValidIndex(Slot))
	{
		for (const FGrip& G : Grips) if (Owner->InventoryItems[Slot] == G.Item) return G.Prefix;
	}
	return TEXT("Hands");
}

bool USapienFirstPersonRigComponent::Play(FName Clip, bool bLoop)
{
	TObjectPtr<UAnimSequence>& Found = Clips.FindOrAdd(Clip);
	if (!Found)
	{
		Found = LoadObject<UAnimSequence>(nullptr, *FString::Printf(TEXT("%sA_FP_%s.A_FP_%s"), FPArmsDir, *Clip.ToString(), *Clip.ToString()));
	}
	if (!Found)
	{
		UE_LOG(LogTemp, Error, TEXT("FPRig: missing clip %s"), *Clip.ToString());
		return false;
	}
	Arms->PlayAnimation(Found, bLoop);
	Playing = Clip;
	ActionLength = Found->GetPlayLength();
	return true;
}

void USapienFirstPersonRigComponent::Attack(bool bHeavy)
{
	if (!Prepare() || IsBusy() || Held == NAME_None) return;
	if (ActionTime >= 0.f && ActionTime < ActionLength * 0.7f) return;   // committed to the swing
	const FString Clip = Held.ToString() + (bHeavy ? TEXT("_Heavy") : TEXT("_Attack"));
	if (Play(*Clip, false))
	{
		ActionTime = 0.f;
		const FGrip* G = FindGrip(Held);
		Impact = G ? (bHeavy ? G->HeavyImpact : G->Impact) : (bHeavy ? 0.43f : 0.31f);
	}
}

bool USapienFirstPersonRigComponent::TryInteract()
{
	if (IsBusy()) return true;
	if (!Prepare() || ItemInHand() != TEXT("FlintKnife")) return false;
	ASapienCharacter* Owner = Character();
	const FVector At = Owner->GetActorLocation();
	for (TActorIterator<ASapienEntityActor> It(GetWorld()); It; ++It)
	{
		if (It->IsAlive() || !It->bHasHealth || Butchered.Contains(*It) || FVector::Dist2D(At, It->GetActorLocation()) > 260.f) continue;
		Carcass = *It;
		bButcher = true;
		const FVector Prey = It->GetActorLocation();
		const FVector Toward = (Prey - At).GetSafeNormal2D();
		StandYaw = Toward.IsNearlyZero() ? Owner->GetControlRotation().Yaw : Toward.Rotation().Yaw;
		StandFrom = At;
		// Kneel with the belly where the hands work: 39 cm ahead of the eyes.
		StandAt = FVector(Prey.X, Prey.Y, At.Z) - FRotator(0.f, StandYaw, 0.f).Vector() * 39.f;
		Start({ { TEXT("Butcher_Cut"), TEXT("eat_tear"), 0.55f }, { TEXT("Butcher_Skin"), TEXT("craft"), 0.75f },
			{ TEXT("Butcher_Gut"), TEXT("eat_tear"), 0.9f } }, -48.f);
		return true;
	}
	return false;
}

bool USapienFirstPersonRigComponent::BeginCraft()
{
	if (bCraftNow) return false;
	if (IsBusy()) return true;
	if (!Prepare()) return false;
	const ASapienCharacter* Owner = Character();
	int32 Flints = 0, Sticks = 0;
	for (const FString& Item : Owner->InventoryItems)
	{
		Flints += Item == TEXT("Flint");
		Sticks += Item == TEXT("Stick");
	}
	bMakeAxe = Flints >= 2 && Sticks == 0;   // two flints and no haft: knap a hand axe
	if (!bMakeAxe && (Flints == 0 || Sticks == 0)) return false;
	bButcher = false;
	TArray<FStage> Stages = { { TEXT("Knap"), nullptr, 0.f } };
	if (!bMakeAxe) Stages.Add({ TEXT("Bind"), TEXT("craft"), 1.2f });
	Start(MoveTemp(Stages), -22.f);
	return true;
}

void USapienFirstPersonRigComponent::Start(TArray<FStage>&& Stages, float Pitch)
{
	Sequence = MoveTemp(Stages);
	Stage = 0;
	StageTime = 0.f;
	SoundTime = 0.f;
	SequencePitch = Pitch;
	ActionTime = -1.f;
	EyeDrop = 0.f;
	ASapienCharacter* Owner = Character();
	StartHealth = Owner->HealthBar;
	Owner->GetCharacterMovement()->StopMovementImmediately();
	if (APlayerController* PC = Cast<APlayerController>(Owner->GetController()))
	{
		PC->SetIgnoreMoveInput(true);
		PC->SetIgnoreLookInput(true);
	}
	Play(Sequence[0].Clip, false);
}

void USapienFirstPersonRigComponent::TickSequence(float DeltaTime)
{
	ASapienCharacter* Owner = Character();
	if (Owner->HealthBar < StartHealth - 3.f)   // attacked: drop the work
	{
		EndSequence(false);
		return;
	}
	const bool bKnap = Sequence[Stage].Clip == TEXT("Knap");
	const float Before = StageTime;
	StageTime += DeltaTime;
	SoundTime -= DeltaTime;
	if (bKnap)
	{
		// The four strikes of the clip land at these moments.
		for (float Strike : { 0.71f, 1.43f, 2.15f, 2.87f })
		{
			if (Before < Strike && StageTime >= Strike)
			{
				USapienAudioSubsystem::Cue(this, TEXT("craft"), 0.9f);
				Kick = 1.f;
			}
		}
	}
	else if (Sequence[Stage].Sound && SoundTime <= 0.f)
	{
		USapienAudioSubsystem::Cue(this, Sequence[Stage].Sound, 0.55f);
		SoundTime = Sequence[Stage].SoundEvery;
	}
	if (APlayerController* PC = Cast<APlayerController>(Owner->GetController()))
	{
		FRotator Look = PC->GetControlRotation();
		Look.Pitch = FMath::FInterpTo(FRotator::NormalizeAxis(Look.Pitch), SequencePitch, DeltaTime, 5.f);
		if (bButcher) Look.Yaw = FMath::FixedTurn(Look.Yaw, StandYaw, 180.f * DeltaTime);
		PC->SetControlRotation(Look);
	}
	if (bButcher && Stage == 0 && Before < 0.5f)
	{
		Owner->SetActorLocation(FMath::Lerp(StandFrom, StandAt, Smooth(StageTime / 0.45f)), false, nullptr, ETeleportType::TeleportPhysics);
	}
	if (StageTime >= ActionLength)
	{
		if (++Stage >= Sequence.Num())
		{
			EndSequence(true);
			return;
		}
		StageTime = 0.f;
		SoundTime = 0.f;
		Play(Sequence[Stage].Clip, false);
	}
}

void USapienFirstPersonRigComponent::EndSequence(bool bComplete)
{
	ASapienCharacter* Owner = Character();
	Sequence.Reset();
	Playing = NAME_None;
	Held = NAME_None;
	Equip = 1.f;
	if (APlayerController* PC = Cast<APlayerController>(Owner->GetController()))
	{
		PC->SetIgnoreMoveInput(false);
		PC->SetIgnoreLookInput(false);
	}
	if (!bComplete) return;
	auto Give = [Owner](const TCHAR* Item)
	{
		const int32 Slot = Owner->InventoryItems.IndexOfByKey(FString());
		if (Slot == INDEX_NONE) return;
		Owner->InventoryItems[Slot] = Item;
		++Owner->InventorySlotsUsed;
	};
	if (bButcher)
	{
		if (Carcass.IsValid()) Butchered.Add(Carcass);
		Give(TEXT("Hide"));
		USapienAudioSubsystem::Cue(this, TEXT("pickup"), 0.7f);
	}
	else if (bMakeAxe)
	{
		for (int32 i = 0; i < 2; ++i)
		{
			const int32 Slot = Owner->InventoryItems.IndexOfByKey(FString(TEXT("Flint")));
			if (Slot != INDEX_NONE) { Owner->InventoryItems[Slot].Empty(); --Owner->InventorySlotsUsed; }
		}
		Give(TEXT("Hand Axe"));
	}
	else
	{
		TGuardValue<bool> Now(bCraftNow, true);
		Owner->CraftByHand();
	}
}

/** Sway, breathing weight, walk and sneak bob, sprint carry, crouch and landing. Grips are baked, so the
 *  arms always move as one piece and nothing can come apart. */
void USapienFirstPersonRigComponent::TickMotion(float DeltaTime)
{
	ASapienCharacter* Owner = Character();
	const UCharacterMovementComponent* Move = Owner->GetCharacterMovement();
	UCameraComponent* Camera = Owner->GetFirstPersonCameraComponent();
	const APlayerController* PC = Cast<APlayerController>(Owner->GetController());
	const FRotator Look = PC ? PC->GetControlRotation() : Owner->GetActorRotation();
	const float Speed = Owner->GetVelocity().Size2D();
	const bool bWorking = IsBusy();

	// Look sway: the weight lags behind the turn and settles.
	const float Turn = FMath::Clamp(FRotator::NormalizeAxis(Look.Yaw - LastLook.Yaw), -10.f, 10.f);
	const float Tip = FMath::Clamp(FRotator::NormalizeAxis(Look.Pitch - LastLook.Pitch), -8.f, 8.f);
	LastLook = Look;
	SwayVel += FVector2D(-Turn, -Tip) * 9.f;
	Spring(Sway.X, SwayVel.X, 90.f, 14.f, DeltaTime);
	Spring(Sway.Y, SwayVel.Y, 90.f, 14.f, DeltaTime);

	Crouch = FMath::FInterpConstantTo(Crouch, Owner->bIsCrouched ? 1.f : 0.f, DeltaTime, 3.2f);
	const bool bRunning = Speed > 380.f && !Owner->bIsCrouched && Move->IsMovingOnGround() && !bWorking && ActionTime < 0.f;
	Sprint = FMath::FInterpTo(Sprint, bRunning ? 1.f : 0.f, DeltaTime, bRunning ? 6.f : 11.f);

	// Footfalls: one vertical dip per step, one side sway per stride. Sneaking is slow and small.
	const float Gait = Move->IsMovingOnGround() ? FMath::Clamp(Speed / 300.f, 0.f, 1.6f) : 0.f;
	BobAmount = FMath::FInterpTo(BobAmount, Gait, DeltaTime, 8.f);
	BobPhase = FMath::Fmod(BobPhase + DeltaTime * Speed / FMath::Lerp(75.f, 60.f, Crouch) * PI, 2.f * PI * 100.f);
	const float Quiet = FMath::Lerp(1.f, 0.45f, Crouch);
	const float BobSide = FMath::Sin(BobPhase) * 0.9f * BobAmount * Quiet;
	const float BobUp = (FMath::Abs(FMath::Cos(BobPhase)) - 0.6f) * 1.3f * BobAmount * Quiet;

	// Landing and jumping load the arms.
	const float Fall = Move->Velocity.Z;
	if (LastFall < -250.f && Move->IsMovingOnGround()) LandVel -= FMath::Min(-LastFall, 900.f) * 0.09f;
	LastFall = Move->IsMovingOnGround() ? 0.f : Fall;
	Spring(Land, LandVel, 130.f, 15.f, DeltaTime);
	Kick = FMath::FInterpTo(Kick, 0.f, DeltaTime, 14.f);

	const float C = Smooth(Crouch), S = Smooth(Sprint);
	const float Lower = Smooth(Equip);
	// Offsets in camera space (x forward, y right, z up). Crouched: hands drawn in and held low and still.
	FVector Offset(-2.f * C - 4.f * S, BobSide - 1.f * C - 2.f * S, BobUp + Land - 2.5f * C - 5.f * S - 30.f * Lower);
	FRotator Tilt(Sway.Y * 0.6f - 2.f * C - 12.f * S - 1.2f * Kick - 25.f * Lower, Sway.X * 0.6f + 10.f * S, -3.f * C - 8.f * S + BobSide * 0.6f);
	if (bWorking) { Offset = FVector::ZeroVector; Tilt = FRotator(-1.5f * Kick, 0.f, 0.f); }

	// Work on the ground and at the lap stays level in the world while the head looks down at it.
	const FQuat Level = bWorking ? FRotator(-FRotator::NormalizeAxis(Look.Pitch), 0.f, 0.f).Quaternion() : FQuat::Identity;
	const FQuat Rot = Level * Tilt.Quaternion();
	Arms->SetRelativeLocationAndRotation(Rot.RotateVector(FVector(-12.5f, 0.f, -166.5f)) + Level.RotateVector(Offset),
		Rot * FRotator(0.f, -90.f, 0.f).Quaternion());

	// The camera itself: capsule crouching leaves the eyes where they were, so lower them here.
	Camera->SetRelativeLocation(CameraBase);
	if (const USceneComponent* Parent = Camera->GetAttachParent())
	{
		const FTransform Frame = Parent->GetSocketTransform(Camera->GetAttachSocketName());
		float Drop = 52.f * C;
		if (bWorking && bButcher)
		{
			const float Eye = Frame.TransformPosition(CameraBase).Z;
			EyeDrop = FMath::FInterpTo(EyeDrop, FMath::Max(Drop, Eye - (Owner->GetActorLocation().Z - Owner->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 85.f)), DeltaTime, 5.f);
		}
		else
		{
			EyeDrop = FMath::FInterpTo(EyeDrop, Drop, DeltaTime, 14.f);
		}
		const FVector World(0.f, 0.f, -EyeDrop + Land * 0.5f + BobUp * C * 1.2f - Kick * 0.4f);
		Camera->SetRelativeLocation(CameraBase + Frame.InverseTransformVector(World));
	}

	if (Skin)
	{
		// Sweat from effort, water from swimming and rain; both dry slowly.
		const USapienClockSubsystem* Clock = GetWorld()->GetSubsystem<USapienClockSubsystem>();
		const bool bRain = Clock && Clock->Clock.Weather == EWeatherType::Rain;
		const float Target = Move->IsSwimming() ? 1.f : bRain ? 0.8f : bRunning ? 0.45f : 0.08f;
		Wetness = FMath::FInterpTo(Wetness, Target, DeltaTime, Target > Wetness ? 0.5f : 0.06f);
		Skin->SetScalarParameterValue(TEXT("Wetness"), Wetness);
	}
}

void USapienFirstPersonRigComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* Function)
{
	Super::TickComponent(DeltaTime, TickType, Function);
	ASapienCharacter* Owner = Character();
	if (!Owner || !Owner->IsLocallyControlled() || !Prepare()) return;
	static const bool bTest = FParse::Param(FCommandLine::Get(), TEXT("FPTest"));
	if (bTest) TickTest(DeltaTime);

	const USapienConsumeComponent* Consume = Owner->FindComponentByClass<USapienConsumeComponent>();
	if (Consume && Consume->IsBusy())   // eating and drinking bring their own arms and camera
	{
		Arms->SetVisibility(false);
		Held = NAME_None;
		Equip = 1.f;
		ActionTime = -1.f;
		return;
	}
	Owner->GetFirstPersonMesh()->SetHiddenInGame(true, false);
	Arms->SetVisibility(!Owner->IsFlyModeEnabled() && !Owner->GetCharacterMovement()->IsSwimming());

	if (IsBusy())
	{
		TickSequence(DeltaTime);
	}
	else
	{
		const FName Wanted = ItemInHand();
		if (Wanted != Held)
		{
			// Put one thing away, then raise the next.
			Equip = Held == NAME_None ? 1.f : Equip + DeltaTime / 0.16f;
			if (Equip >= 1.f)
			{
				Held = Wanted;
				ActionTime = -1.f;
				Equip = 1.f;
				Play(*(Held.ToString() + TEXT("_Idle")), true);
			}
		}
		else
		{
			Equip = FMath::Max(0.f, Equip - DeltaTime / 0.24f);
			if (ActionTime >= 0.f)
			{
				const float Before = ActionTime;
				ActionTime += DeltaTime;
				if (Before < Impact && ActionTime >= Impact) Kick = 1.f;
				if (ActionTime >= ActionLength)
				{
					ActionTime = -1.f;
					Play(*(Held.ToString() + TEXT("_Idle")), true);
				}
			}
		}
	}
	TickMotion(DeltaTime);
}

/** Puts every item in hand in turn, attacks, crouches, sprints, crafts and butchers, saving screenshots, then quits. */
void USapienFirstPersonRigComponent::TickTest(float DeltaTime)
{
	ASapienCharacter* Owner = Character();
	APlayerController* PC = Cast<APlayerController>(Owner->GetController());
	if (!PC) return;
	TestTime += DeltaTime;
	auto Shot = [](const FString& Name) { FScreenshotRequest::RequestScreenshot(TEXT("fp_") + Name, false, false); };
	auto Give = [Owner](const TCHAR* Item) { Owner->InventoryItems[20 + Owner->ActiveHotbarSlot] = Item; };
	static const TCHAR* Items[] = { TEXT("Flint Spear"), TEXT("Bone Spear"), TEXT("Self Bow"), TEXT("Sling"), TEXT("Stone"), TEXT("FlintKnife"),
		TEXT("Hand Axe"), TEXT("Stone Chopper"), TEXT("Club"), TEXT("Torch"), TEXT("Flint Arrow"), TEXT("Berries"), TEXT("") };
	constexpr int32 NumItems = UE_ARRAY_COUNT(Items);
	static int32 Item = 0, Phase = 0;
	auto Next = [this]() { ++TestStep; TestTime = 0.f; Phase = 0; };

	if (TestStep == 0)
	{
		float Noon = 0.f;
		USapienClockSubsystem* Sub = GetWorld()->GetSubsystem<USapienClockSubsystem>();
		if (Sub && FParse::Value(FCommandLine::Get(), TEXT("SapienTime="), Noon) && TestTime < 1.f) Sub->Clock.Elapsed = Noon;
		if (TestTime < 25.f) return;
		PC->SetControlRotation(FRotator(-6.f, 0.f, 0.f));
		Give(Items[0]);
		Next();
	}
	else if (TestStep == 1)   // every item: idle, then the impact frame of the attack
	{
		const FString Name = ItemInHand().ToString();
		const FGrip* G = FindGrip(ItemInHand());
		if (Phase == 0 && TestTime > 1.6f) { Shot(Name + TEXT("_idle")); ++Phase; }
		else if (Phase == 1 && TestTime > 1.9f) { Attack(false); ++Phase; }
		else if (Phase == 2 && ActionTime >= (G ? G->Impact - 0.03f : 0.3f)) { Shot(Name + TEXT("_attack")); ++Phase; }
		else if (Phase == 3 && TestTime > 4.2f)
		{
			if (++Item >= NumItems) { Give(TEXT("Flint Spear")); Next(); return; }
			Give(Items[Item]);
			TestTime = 0.f;
			Phase = 0;
		}
	}
	else if (TestStep == 2)   // heavy thrust
	{
		if (Phase == 0 && TestTime > 1.5f) { Attack(true); ++Phase; }
		else if (Phase == 1 && ActionTime >= 0.47f) { Shot(TEXT("spear_heavy")); ++Phase; }
		else if (Phase == 2 && TestTime > 3.5f) { Owner->Crouch(); Next(); }
	}
	else if (TestStep == 3)   // sneaking
	{
		Owner->AddMovementInput(Owner->GetActorForwardVector(), 1.f);
		if (Phase == 0 && TestTime > 2.f) { Shot(TEXT("sneak")); ++Phase; }
		else if (TestTime > 2.5f) { Owner->UnCrouch(); Next(); }
	}
	else if (TestStep == 4)
	{
		Owner->StartSprint();
		Owner->AddMovementInput(Owner->GetActorForwardVector(), 1.f);
		if (Phase == 0 && TestTime > 1.5f) { Shot(TEXT("sprint")); ++Phase; }
		else if (TestTime > 2.f) { Owner->StopSprint(); Next(); }
	}
	else if (TestStep == 5)   // knap and bind a spear
	{
		if (Phase == 0 && TestTime > 1.5f)
		{
			Give(TEXT(""));
			Owner->InventoryItems[0] = TEXT("Flint");
			Owner->InventoryItems[1] = TEXT("Flint");
			Owner->InventoryItems[2] = TEXT("Stick");
			Owner->CraftByHand();
			++Phase;
		}
		else if (Phase == 1 && Stage == 0 && StageTime > 0.69f) { Shot(TEXT("knap")); ++Phase; }
		else if (Phase == 2 && Stage == 1 && StageTime > 1.2f) { Shot(TEXT("bind")); ++Phase; }
		else if (Phase == 3 && !IsBusy()) Next();
	}
	else if (TestStep == 6)   // take a deer
	{
		if (TestTime < 1.f) return;
		ASapienEntityActor* Best = nullptr;
		for (TActorIterator<ASapienEntityActor> It(GetWorld()); It; ++It)
		{
			if (It->GetType() == ESapienEntityType::Deer && It->IsAlive()
				&& (!Best || It->GetActorLocation().Size2D() < Best->GetActorLocation().Size2D())) Best = *It;
		}
		if (!Best) return;
		Best->ApplyHit(10000.f, Owner);
		Carcass = Best;
		Next();
	}
	else if (TestStep == 7)
	{
		if (Phase == 0 && TestTime > 4.f && Carcass.IsValid())
		{
			Owner->SetActorLocation(Carcass->GetActorLocation() + FVector(-160.f, 0.f, 110.f), false, nullptr, ETeleportType::TeleportPhysics);
			PC->SetControlRotation(FRotator(-25.f, 0.f, 0.f));
			Give(TEXT("FlintKnife"));
			++Phase;
		}
		else if (Phase == 1 && TestTime > 7.f) { UE_LOG(LogTemp, Display, TEXT("FPTest: butcher=%d"), TryInteract()); ++Phase; }
		else if (Phase == 2 && Stage == 0 && StageTime > 1.9f) { Shot(TEXT("butcher_cut")); ++Phase; }
		else if (Phase == 3 && Stage == 1 && StageTime > 2.0f) { Shot(TEXT("butcher_skin")); ++Phase; }
		else if (Phase == 4 && Stage == 2 && StageTime > 2.3f) { Shot(TEXT("butcher_gut")); ++Phase; }
		else if (Phase == 5 && !IsBusy()) Next();
	}
	else if (TestTime > 3.f)
	{
		UE_LOG(LogTemp, Display, TEXT("FPTest: done"));
		UKismetSystemLibrary::QuitGame(this, PC, EQuitPreference::Quit, false);
	}
}
