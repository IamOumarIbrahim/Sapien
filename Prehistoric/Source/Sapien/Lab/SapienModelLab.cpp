#include "Lab/SapienModelLab.h"
#include "Lab/SSapienLabPanel.h"
#include "SapienCharacter.h"
#include "Entities/SapienEntityActor.h"
#include "Animation/AnimSequence.h"
#include "Animation/Skeleton.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/InputComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Containers/Ticker.h"
#include "DrawDebugHelpers.h"
#include "Engine/GameViewportClient.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureCube.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "UnrealClient.h"

const TCHAR* SapienLab::Map = TEXT("/Engine/Maps/Entry");
bool SapienLab::bActive = false;

bool SapienLab::IsLab(const UWorld* World)
{
	return World && (World->URL.HasOption(TEXT("SapienLab")) || World->URL.Map == Map);
}

ASapienModelLab::ASapienModelLab()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Turntable = CreateDefaultSubobject<USceneComponent>(TEXT("Turntable"));
	Turntable->SetupAttachment(RootComponent);

	Skeletal = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Specimen"));
	Skeletal->SetupAttachment(Turntable);
	Skeletal->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	Skeletal->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Static = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("StaticSpecimen"));
	Static->SetupAttachment(Turntable);
	Static->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	Sun = CreateDefaultSubobject<UDirectionalLightComponent>(TEXT("Sun"));
	Sun->SetupAttachment(RootComponent);
	Sun->SetMobility(EComponentMobility::Movable);
	Sun->Intensity = 3.f;
	Sun->bAtmosphereSunLight = true;
	Ambient = CreateDefaultSubobject<USkyLightComponent>(TEXT("Ambient"));
	Ambient->SetupAttachment(RootComponent);
	Ambient->SetMobility(EComponentMobility::Movable);
	Atmosphere = CreateDefaultSubobject<USkyAtmosphereComponent>(TEXT("Atmosphere"));
	Atmosphere->SetupAttachment(RootComponent);
	Atmosphere->SetVisibleFlag(false);

	// Fixed exposure and no lens effects, so two looks at a model can be compared.
	Exposure = CreateDefaultSubobject<UPostProcessComponent>(TEXT("Exposure"));
	Exposure->SetupAttachment(RootComponent);
	Exposure->bUnbound = true;
	FPostProcessSettings& P = Exposure->Settings;
	P.bOverride_AutoExposureMethod = true;              P.AutoExposureMethod = AEM_Manual;
	P.bOverride_AutoExposureApplyPhysicalCameraExposure = true; P.AutoExposureApplyPhysicalCameraExposure = false;
	P.bOverride_AutoExposureBias = true;                P.AutoExposureBias = 0.f;
	P.bOverride_BloomIntensity = true;                  P.BloomIntensity = 0.f;
	P.bOverride_VignetteIntensity = true;               P.VignetteIntensity = 0.f;
	P.bOverride_MotionBlurAmount = true;                P.MotionBlurAmount = 0.f;
}

UStaticMeshComponent* ASapienModelLab::AddBox(const FVector& Centre, const FVector& SizeCm, const FLinearColor& Color)
{
	UStaticMeshComponent* Box = NewObject<UStaticMeshComponent>(this);
	Box->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
	UMaterialInstanceDynamic* Paint = UMaterialInstanceDynamic::Create(
		LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial")), this);
	Paint->SetVectorParameterValue(TEXT("Color"), Color);
	Box->SetMaterial(0, Paint);
	Box->SetupAttachment(RootComponent);
	Box->SetRelativeLocation(Centre);
	Box->SetRelativeScale3D(SizeCm / 100.f);
	Box->RegisterComponent();
	return Box;
}

void ASapienModelLab::BuildStage()
{
	// 40 m floor with its top at exactly Z = 0, a line every metre, and a 2 m ruler in 10 cm bands.
	AddBox(FVector(0.f, 0.f, -50.f), FVector(40000.f, 40000.f, 100.f), FLinearColor(0.18f, 0.18f, 0.18f));
	for (int32 Side = 0; Side < 4; ++Side)
	{
		const FVector Out = FRotator(0.f, Side * 90.f, 0.f).Vector();
		UStaticMeshComponent* Wall = AddBox(Out * 2000.f + FVector(0.f, 0.f, 1000.f),
			FMath::Abs(Out.X) > 0.5f ? FVector(10.f, 4010.f, 2000.f) : FVector(4010.f, 10.f, 2000.f), FLinearColor(0.3f, 0.3f, 0.3f));
		Wall->SetCastShadow(false);
		Backdrop.Add(Wall);
	}
	for (int32 M = -20; M <= 20; ++M)
	{
		const float Width = M % 5 == 0 ? 1.6f : 0.6f;
		AddBox(FVector(M * 100.f, 0.f, 0.f), FVector(Width, 4000.f, 0.1f), FLinearColor(0.35f, 0.35f, 0.35f))->SetCastShadow(false);
		AddBox(FVector(0.f, M * 100.f, 0.f), FVector(4000.f, Width, 0.1f), FLinearColor(0.35f, 0.35f, 0.35f))->SetCastShadow(false);
	}
	for (int32 Band = 0; Band < 20; ++Band)
	{
		AddBox(FVector(150.f, 150.f, Band * 10.f + 5.f), FVector(4.f, 4.f, 10.f),
			Band % 2 ? FLinearColor(0.75f, 0.75f, 0.75f) : FLinearColor(0.04f, 0.04f, 0.04f));
	}
}

void ASapienModelLab::BeginPlay()
{
	Super::BeginPlay();
	SapienLab::bActive = true;
	BuildStage();

	Ambient->SourceType = SLS_SpecifiedCubemap;
	Ambient->Intensity = 1.6f;
	Ambient->Cubemap = LoadObject<UTextureCube>(nullptr, TEXT("/Engine/MapTemplates/Sky/DaylightAmbientCubemap.DaylightAmbientCubemap"));
	SetSun(SunYaw, SunPitch);
	SetSky(false);

	// Every mesh of the game itself; template leftovers are skipped.
	IAssetRegistry& Registry = FModuleManager::LoadModuleChecked<FAssetRegistryModule>(TEXT("AssetRegistry")).Get();
	Registry.ScanPathsSynchronous({ TEXT("/Game") });
	for (UClass* Class : { USkeletalMesh::StaticClass(), UStaticMesh::StaticClass() })
	{
		TArray<FAssetData> Found;
		Registry.GetAssetsByClass(Class->GetClassPathName(), Found);
		Found.Sort([](const FAssetData& A, const FAssetData& B) { return A.AssetName.LexicalLess(B.AssetName); });
		for (const FAssetData& Asset : Found)
		{
			const FString Path = Asset.PackageName.ToString();
			if (Path.StartsWith(TEXT("/Game/")) && !Path.Contains(TEXT("/LevelPrototyping/")) && !Path.Contains(TEXT("/Variant_")))
			{
				Meshes.Add(Asset);
			}
		}
	}

	Camera = GetWorld()->SpawnActor<ACameraActor>();
	Camera->GetCameraComponent()->SetFieldOfView(45.f);
	Camera->GetCameraComponent()->SetConstraintAspectRatio(false);

	SpawnHandle = GetWorld()->AddOnActorSpawnedHandler(FOnActorSpawned::FDelegate::CreateWeakLambda(this,
		[this](AActor* Spawned) { ToGround.Add(Spawned); }));

	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (PC && PC->GetPawn())
	{
		PC->GetPawn()->SetActorLocation(FVector(-450.f, 0.f, 100.f), false, nullptr, ETeleportType::TeleportPhysics);
		PC->SetControlRotation(FRotator(-5.f, 0.f, 0.f));
		EnableInput(PC);
		InputComponent->BindKey(EKeys::Home, IE_Pressed, this, &ASapienModelLab::TogglePanel);
	}
	if (PC && GetWorld()->GetGameViewport())
	{
		Panel = SNew(SSapienLabPanel, this);
		TogglePanel();
	}
	if (Meshes.Num())
	{
		const FAssetData* First = Meshes.FindByPredicate([](const FAssetData& A) { return A.AssetName == TEXT("SK_Deer"); });
		Show(First ? *First : Meshes[0]);
	}
	RunShotRequest();
}

void ASapienModelLab::EndPlay(const EEndPlayReason::Type Reason)
{
	SapienLab::bActive = false;
	GetWorld()->RemoveOnActorSpawnedHandler(SpawnHandle);
	if (bPanelShown) TogglePanel();
	Super::EndPlay(Reason);
}

void ASapienModelLab::TogglePanel()
{
	UGameViewportClient* Viewport = GetWorld()->GetGameViewport();
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (!Viewport || !Panel || !PC) return;
	bPanelShown = !bPanelShown;
	PC->SetShowMouseCursor(bPanelShown);
	if (bPanelShown)
	{
		Viewport->AddViewportWidgetContent(Panel.ToSharedRef(), 8);
		PC->SetInputMode(FInputModeGameAndUI());
	}
	else
	{
		Viewport->RemoveViewportWidgetContent(Panel.ToSharedRef());
		PC->SetInputMode(FInputModeGameOnly());
	}
}

void ASapienModelLab::Show(const FAssetData& Asset)
{
	UObject* Object = Asset.GetAsset();
	USkeletalMesh* Rigged = Cast<USkeletalMesh>(Object);
	UStaticMesh* Solid = Cast<UStaticMesh>(Object);
	Clip = nullptr;
	ClipIndex = INDEX_NONE;
	Clips.Reset();
	Skeletal->SetSkeletalMeshAsset(Rigged);
	Static->SetStaticMesh(Solid);
	Turntable->SetRelativeRotation(FRotator::ZeroRotator);
	TurnYaw = 0.f;

	// Stand the lowest point of the model on the floor; Describe() reports how far the pivot was off.
	const FBoxSphereBounds Bounds = Rigged ? Rigged->GetImportedBounds() : Solid ? Solid->GetBounds() : FBoxSphereBounds(ForceInit);
	const float Lift = -(Bounds.Origin.Z - Bounds.BoxExtent.Z);
	Skeletal->SetRelativeLocation(FVector(0.f, 0.f, Lift));
	Static->SetRelativeLocation(FVector(0.f, 0.f, Lift));

	if (Rigged && Rigged->GetSkeleton())
	{
		IAssetRegistry& Registry = FModuleManager::GetModuleChecked<FAssetRegistryModule>(TEXT("AssetRegistry")).Get();
		TArray<FAssetData> All;
		Registry.GetAssetsByClass(UAnimSequence::StaticClass()->GetClassPathName(), All);
		const FString Skeleton = Rigged->GetSkeleton()->GetPathName();
		for (const FAssetData& A : All)
		{
			if (A.GetTagValueRef<FString>(TEXT("Skeleton")).Contains(Skeleton)) Clips.Add(A);
		}
		Clips.Sort([](const FAssetData& A, const FAssetData& B) { return A.AssetName.LexicalLess(B.AssetName); });
	}
	if (Clips.Num())
	{
		const int32 Idle = Clips.IndexOfByPredicate([](const FAssetData& A) { return A.AssetName.ToString().Contains(TEXT("Idle")); });
		PlayClip(FMath::Max(Idle, 0));
	}
	SetView(CurrentView);
}

void ASapienModelLab::PlayClip(int32 Index)
{
	if (!Clips.IsValidIndex(Index)) return;
	ClipIndex = Index;
	Clip = Cast<UAnimSequence>(Clips[Index].GetAsset());
	if (!Clip) return;
	Skeletal->PlayAnimation(Clip, true);
	Skeletal->SetPlayRate(Rate);
	bPlaying = true;
}

void ASapienModelLab::TogglePlay()
{
	bPlaying = !bPlaying;
	Skeletal->bPauseAnims = !bPlaying;
}

void ASapienModelLab::Seek(float Seconds)
{
	if (!Clip) return;
	if (bPlaying) TogglePlay();
	Skeletal->SetPosition(FMath::Clamp(Seconds, 0.f, ClipLength()), false);
}

void ASapienModelLab::StepFrame(int32 Frames)
{
	if (!Clip) return;
	const float Frame = 1.f / FMath::Max(Clip->GetSamplingFrameRate().AsDecimal(), 1.0);
	Seek(FMath::Fmod(ClipTime() + Frames * Frame + ClipLength(), ClipLength()));
}

float ASapienModelLab::ClipLength() const { return Clip ? Clip->GetPlayLength() : 0.f; }
float ASapienModelLab::ClipTime() const { return Clip ? Skeletal->GetPosition() : 0.f; }

FBox ASapienModelLab::SubjectBox() const
{
	const UPrimitiveComponent* Shown = Skeletal->GetSkeletalMeshAsset() ? static_cast<const UPrimitiveComponent*>(Skeletal) : Static;
	FBoxSphereBounds Local(ForceInit);
	if (const USkeletalMesh* Rigged = Skeletal->GetSkeletalMeshAsset()) Local = Rigged->GetImportedBounds();
	else if (const UStaticMesh* Solid = Static->GetStaticMesh()) Local = Solid->GetBounds();
	return Local.GetBox().TransformBy(Shown->GetComponentTransform());
}

void ASapienModelLab::SetView(EView View)
{
	CurrentView = View;
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (!PC || !Camera) return;
	if (PC->GetPawn()) PC->GetPawn()->SetActorHiddenInGame(View != EView::Walk);
	if (View == EView::Walk)
	{
		PC->SetViewTarget(PC->GetPawn());
		return;
	}
	const FBox Box = SubjectBox();
	const FVector Focus = Box.GetCenter();
	const float Distance = FMath::Max(Box.GetExtent().Size() * 3.7f, 80.f) * Zoom;
	const FVector Dir =
		View == EView::PosX ? FVector(1.f, 0.f, 0.08f) :
		View == EView::PosY ? FVector(0.f, 1.f, 0.08f) :
		View == EView::NegX ? FVector(-1.f, 0.f, 0.08f) :
		View == EView::Top  ? FVector(-0.01f, 0.f, 1.f) : FVector(0.7f, 0.7f, 0.35f);
	const FVector From = Focus + Dir.GetSafeNormal() * Distance;
	Camera->SetActorLocationAndRotation(From, (Focus - From).Rotation());
	PC->SetViewTarget(Camera);
}

// Engine view modes, so no material of ours is involved: "lighting only" shades everything as plain clay.
void ASapienModelLab::ApplyViewMode()
{
	if (APlayerController* PC = GetWorld()->GetFirstPlayerController())
	{
		PC->ConsoleCommand(bWire ? TEXT("viewmode wireframe") : bClay ? TEXT("viewmode lightingonly") : TEXT("viewmode lit"));
	}
}

void ASapienModelLab::SetSky(bool bOn)
{
	bSky = bOn;
	Atmosphere->SetVisibility(bOn);
	for (UStaticMeshComponent* Wall : Backdrop) Wall->SetVisibility(!bOn);
	Ambient->RecaptureSky();
}

void ASapienModelLab::SetSun(float Yaw, float Pitch)
{
	SunYaw = Yaw;
	SunPitch = Pitch;
	Sun->SetWorldRotation(FRotator(Pitch, Yaw, 0.f));
}

FString ASapienModelLab::Describe() const
{
	const USkeletalMesh* Rigged = Skeletal->GetSkeletalMeshAsset();
	const UStaticMesh* Solid = Static->GetStaticMesh();
	if (!Rigged && !Solid) return TEXT("Nothing shown");
	const FBoxSphereBounds B = Rigged ? Rigged->GetImportedBounds() : Solid->GetBounds();
	const int32 Triangles = Rigged ? Rigged->GetResourceForRendering()->LODRenderData[0].GetTotalFaces() : Solid->GetNumTriangles(0);
	FString Text = FString::Printf(TEXT("%s\nsize X %.1f  Y %.1f  Z %.1f cm\nlowest point from pivot: %.1f cm\ntriangles: %d   materials: %d"),
		*(Rigged ? Rigged->GetName() : Solid->GetName()), B.BoxExtent.X * 2.f, B.BoxExtent.Y * 2.f, B.BoxExtent.Z * 2.f,
		B.Origin.Z - B.BoxExtent.Z, Triangles, Rigged ? Skeletal->GetNumMaterials() : Static->GetNumMaterials());
	if (Rigged)
	{
		float Low = BIG_NUMBER;
		for (int32 i = 0; i < Skeletal->GetNumBones(); ++i) Low = FMath::Min(Low, Skeletal->GetBoneTransform(i).GetLocation().Z);
		Text += FString::Printf(TEXT("\nbones: %d   lowest bone now: %.1f cm"), Skeletal->GetNumBones(), Low);
	}
	if (Clip)
	{
		Text += FString::Printf(TEXT("\n%s\n%.2f / %.2f s at x%.2f"), *Clip->GetName(), ClipTime(), ClipLength(), Rate);
	}
	return Text;
}

/** Things spawned from the debug panel expect terrain under them; put them on the lab floor. */
void ASapienModelLab::GroundSpawned()
{
	for (const TWeakObjectPtr<AActor>& Weak : ToGround)
	{
		AActor* Actor = Weak.Get();
		// Creatures place themselves.
		if (!Actor || Actor->IsA<APawn>() || Actor->IsA<ASapienEntityActor>()) continue;
		FBox Box(ForceInit);
		Actor->ForEachComponent<UStaticMeshComponent>(false, [&Box](const UStaticMeshComponent* Mesh)
		{
			if (Mesh->GetStaticMesh()) Box += Mesh->Bounds.GetBox();
		});
		if (Box.IsValid) Actor->AddActorWorldOffset(FVector(0.f, 0.f, -Box.Min.Z), false, nullptr, ETeleportType::TeleportPhysics);
	}
	ToGround.Reset();
}

void ASapienModelLab::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	GroundSpawned();
	Skeletal->SetPlayRate(Rate);
	if (bSpin)
	{
		TurnYaw = FMath::Fmod(TurnYaw + 30.f * DeltaSeconds, 360.f);
	}
	Turntable->SetRelativeRotation(FRotator(0.f, TurnYaw, 0.f));
	if (bBones && Skeletal->GetSkeletalMeshAsset())
	{
		for (int32 i = 0; i < Skeletal->GetNumBones(); ++i)
		{
			const FName Bone = Skeletal->GetBoneName(i), Parent = Skeletal->GetParentBone(Bone);
			if (Parent.IsNone()) continue;
			DrawDebugLine(GetWorld(), Skeletal->GetBoneLocation(Bone), Skeletal->GetBoneLocation(Parent),
				FColor::Green, false, -1.f, SDPG_Foreground, 0.4f);
		}
	}
	// A long session must not starve the tester.
	if (const APlayerController* PC = GetWorld()->GetFirstPlayerController())
	{
		if (ASapienCharacter* Char = Cast<ASapienCharacter>(PC->GetPawn()))
		{
			Char->FoodBar = Char->MaxFoodBar;
			Char->ThirstBar = Char->MaxThirstBar;
			Char->FatigueBar = Char->MaxFatigueBar;
			Char->HealthBar = Char->MaxHealthBar;
		}
	}
}

void ASapienModelLab::RunShotRequest()
{
	const TCHAR* Cmd = FCommandLine::Get();
	FString Shot;
	if (!FParse::Value(Cmd, TEXT("LabShot="), Shot)) return;

	FString Name;
	if (FParse::Value(Cmd, TEXT("LabAsset="), Name))
	{
		if (const FAssetData* Found = Meshes.FindByPredicate([&Name](const FAssetData& A) { return A.AssetName == FName(*Name); }))
		{
			Show(*Found);
		}
	}
	if (FParse::Value(Cmd, TEXT("LabClip="), Name))
	{
		PlayClip(Clips.IndexOfByPredicate([&Name](const FAssetData& A) { return A.AssetName.ToString().EndsWith(Name); }));
	}
	float At = 0.f;
	if (FParse::Value(Cmd, TEXT("LabAt="), At)) Seek(At * ClipLength());
	bClay = FParse::Param(Cmd, TEXT("LabClay"));
	ApplyViewMode();
	if (FParse::Param(Cmd, TEXT("LabSky"))) SetSky(true);
	bBones = FParse::Param(Cmd, TEXT("LabBones"));

	FString View = TEXT("quarter");
	FParse::Value(Cmd, TEXT("LabView="), View);
	SetView(View == TEXT("front") ? EView::PosX : View == TEXT("side") ? EView::PosY : View == TEXT("back") ? EView::NegX
		: View == TEXT("top") ? EView::Top : View == TEXT("walk") ? EView::Walk : EView::Quarter);

	const bool bUI = FParse::Param(Cmd, TEXT("LabUI"));
	FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Shot, bUI](float)
	{
		FScreenshotRequest::RequestScreenshot(FPaths::ProjectSavedDir() / TEXT("Views") / (Shot + TEXT(".png")), bUI, false);
		return false;
	}), 20.f);
	FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([](float)
	{
		FPlatformMisc::RequestExit(false);
		return false;
	}), 23.f);
}
