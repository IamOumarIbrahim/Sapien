"""Hooks the first-person rig into the character and the consume component with minimal edits. Run once."""
import os
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../Prehistoric/Source/Sapien"))
def edit(path, old, new, count=1):
    s = open(path).read()
    assert s.count(old) == count, (path, old, s.count(old))
    open(path, "w").write(s.replace(old, new))

h = "SapienCharacter.h"
edit(h, "	UPROPERTY() TObjectPtr<class USapienConsumeComponent> Consume;\n",
     "	UPROPERTY() TObjectPtr<class USapienConsumeComponent> Consume;\n	/** First-person arms: held items, attacks, crafting, butchery and body motion. */\n	UPROPERTY() TObjectPtr<class USapienFirstPersonRigComponent> FPRig;\n")
c = "SapienCharacter.cpp"
edit(c, '#include "SapienConsumeComponent.h"\n', '#include "SapienConsumeComponent.h"\n#include "SapienFirstPersonRigComponent.h"\n')
edit(c, '	Consume = CreateDefaultSubobject<USapienConsumeComponent>(TEXT("Consume"));\n',
     '	Consume = CreateDefaultSubobject<USapienConsumeComponent>(TEXT("Consume"));\n	FPRig = CreateDefaultSubobject<USapienFirstPersonRigComponent>(TEXT("FirstPersonRig"));\n')
edit(c, "	if (TryEatOrDrink())\n", "	if (FPRig->TryInteract() || TryEatOrDrink())\n")
edit(c, '	if (!Consume->IsBusy() && StaminaBar >= 10.f && IsHolding(TEXT("Flint Spear"))) Consume->Thrust();\n	if (Consume->IsBusy() || StaminaBar < 10.f)\n	{\n		return;\n	}\n',
     '	if (Consume->IsBusy() || FPRig->IsBusy() || StaminaBar < 10.f)\n	{\n		return;\n	}\n	FPRig->Attack(false);\n')
edit(c, '	if (!Consume->IsBusy() && StaminaBar >= 25.f && IsHolding(TEXT("Flint Spear"))) Consume->Thrust();\n	if (Consume->IsBusy() || StaminaBar < 25.f)\n	{\n		return;\n	}\n',
     '	if (Consume->IsBusy() || FPRig->IsBusy() || StaminaBar < 25.f)\n	{\n		return;\n	}\n	FPRig->Attack(true);\n')
edit(c, "void ASapienCharacter::UpdateHeldItem()\n{\n", "void ASapienCharacter::UpdateHeldItem()\n{\n	if (FPRig->Owns())   // the arm rig holds everything in its hands\n	{\n		HeldMesh->SetVisibility(false);\n		return;\n	}\n")
edit(c, "void ASapienCharacter::CraftByHand()\n{\n", "void ASapienCharacter::CraftByHand()\n{\n	if (FPRig->BeginCraft())   // knap and bind first; the rig calls back here when the work is done\n	{\n		return;\n	}\n")

h = "SapienConsumeComponent.h"
edit(h, "	/** A spear jab: fast out, slower back. */\n	void Thrust() { ThrustTime = 0.f; }\n\n", "")
edit(h, "	float ThrustTime = -1.f;\n", "")
edit(h, "	FVector CameraBase = FVector::ZeroVector, HeldBase = FVector::ZeroVector;\n", "	FVector CameraBase = FVector::ZeroVector;\n")
edit(h, "	void TickThrust(float DeltaTime);\n", "")
c = "SapienConsumeComponent.cpp"
s = open(c).read()
a, b = s.index("void USapienConsumeComponent::TickThrust"), s.index("void USapienConsumeComponent::TickComponent")
open(c, "w").write(s[:a] + s[b:])
edit(c, "	TickThrust(DeltaTime);\n", "")
edit(c, '#include "SapienCharacter.h"\n', '#include "SapienCharacter.h"\n#include "SapienFirstPersonRigComponent.h"\n')
edit(c, "		CameraBase = Owner->GetFirstPersonCameraComponent()->GetRelativeLocation();\n",
     "		// The rig may have the camera lowered for a crouch: start from its resting place.\n		const USapienFirstPersonRigComponent* Rig = Owner->FindComponentByClass<USapienFirstPersonRigComponent>();\n		CameraBase = Rig ? Rig->CameraRest() : Owner->GetFirstPersonCameraComponent()->GetRelativeLocation();\n")
print("hooked")
