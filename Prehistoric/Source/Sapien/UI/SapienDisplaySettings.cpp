#include "UI/SapienDisplaySettings.h"
#include "Misc/ConfigCacheIni.h"
#include "HAL/IConsoleManager.h"

namespace
{
	const TCHAR* DisplaySection = TEXT("Sapien.Display");

	// Menu order. MSAA is left out: it needs forward shading.
	struct FAAMethod { int32 Value; const TCHAR* Name; };
	const FAAMethod AAMethods[] = { { 4, TEXT("TSR") }, { 2, TEXT("TAA") }, { 5, TEXT("SMAA") }, { 1, TEXT("FXAA") }, { 0, TEXT("Off") } };

	int32 AAIndex(int32 Value)
	{
		for (int32 i = 0; i < UE_ARRAY_COUNT(AAMethods); ++i)
		{
			if (AAMethods[i].Value == Value) return i;
		}
		return 0;
	}
}

FSapienDisplaySettings& FSapienDisplaySettings::Get()
{
	static FSapienDisplaySettings Settings = []()
	{
		FSapienDisplaySettings S;
		if (GConfig)
		{
			GConfig->GetFloat(DisplaySection, TEXT("Glare"), S.Glare, GGameUserSettingsIni);
			GConfig->GetFloat(DisplaySection, TEXT("SunGlare"), S.SunGlare, GGameUserSettingsIni);
			GConfig->GetFloat(DisplaySection, TEXT("MoonGlare"), S.MoonGlare, GGameUserSettingsIni);
			GConfig->GetFloat(DisplaySection, TEXT("Bloom"), S.Bloom, GGameUserSettingsIni);
			GConfig->GetFloat(DisplaySection, TEXT("Brightness"), S.Brightness, GGameUserSettingsIni);
			GConfig->GetFloat(DisplaySection, TEXT("MotionBlur"), S.MotionBlur, GGameUserSettingsIni);
			GConfig->GetFloat(DisplaySection, TEXT("FieldOfView"), S.FieldOfView, GGameUserSettingsIni);
			GConfig->GetFloat(DisplaySection, TEXT("Gamma"), S.Gamma, GGameUserSettingsIni);
			GConfig->GetFloat(DisplaySection, TEXT("Contrast"), S.Contrast, GGameUserSettingsIni);
			GConfig->GetFloat(DisplaySection, TEXT("Saturation"), S.Saturation, GGameUserSettingsIni);
			GConfig->GetFloat(DisplaySection, TEXT("ShadowContrast"), S.ShadowContrast, GGameUserSettingsIni);
			GConfig->GetFloat(DisplaySection, TEXT("HighlightContrast"), S.HighlightContrast, GGameUserSettingsIni);
			GConfig->GetFloat(DisplaySection, TEXT("Firelight"), S.Firelight, GGameUserSettingsIni);
			GConfig->GetFloat(DisplaySection, TEXT("MouseSensitivity"), S.MouseSensitivity, GGameUserSettingsIni);
			S.MouseSensitivity = FMath::Clamp(S.MouseSensitivity, 0.1f, 3.f);
			GConfig->GetInt(DisplaySection, TEXT("AntiAliasing"), S.AntiAliasing, GGameUserSettingsIni);
		}
		return S;
	}();
	return Settings;
}

void FSapienDisplaySettings::Save() const
{
	GConfig->SetFloat(DisplaySection, TEXT("Glare"), Glare, GGameUserSettingsIni);
	GConfig->SetFloat(DisplaySection, TEXT("SunGlare"), SunGlare, GGameUserSettingsIni);
	GConfig->SetFloat(DisplaySection, TEXT("MoonGlare"), MoonGlare, GGameUserSettingsIni);
	GConfig->SetFloat(DisplaySection, TEXT("Bloom"), Bloom, GGameUserSettingsIni);
	GConfig->SetFloat(DisplaySection, TEXT("Brightness"), Brightness, GGameUserSettingsIni);
	GConfig->SetFloat(DisplaySection, TEXT("MotionBlur"), MotionBlur, GGameUserSettingsIni);
	GConfig->SetFloat(DisplaySection, TEXT("FieldOfView"), FieldOfView, GGameUserSettingsIni);
	GConfig->SetFloat(DisplaySection, TEXT("Gamma"), Gamma, GGameUserSettingsIni);
	GConfig->SetFloat(DisplaySection, TEXT("Contrast"), Contrast, GGameUserSettingsIni);
	GConfig->SetFloat(DisplaySection, TEXT("Saturation"), Saturation, GGameUserSettingsIni);
	GConfig->SetFloat(DisplaySection, TEXT("ShadowContrast"), ShadowContrast, GGameUserSettingsIni);
	GConfig->SetFloat(DisplaySection, TEXT("HighlightContrast"), HighlightContrast, GGameUserSettingsIni);
	GConfig->SetFloat(DisplaySection, TEXT("Firelight"), Firelight, GGameUserSettingsIni);
	GConfig->SetFloat(DisplaySection, TEXT("MouseSensitivity"), MouseSensitivity, GGameUserSettingsIni);
	GConfig->SetInt(DisplaySection, TEXT("AntiAliasing"), AntiAliasing, GGameUserSettingsIni);
	GConfig->Flush(false, GGameUserSettingsIni);
}

void FSapienDisplaySettings::ApplyAntiAliasing() const
{
	if (IConsoleVariable* Var = IConsoleManager::Get().FindConsoleVariable(TEXT("r.AntiAliasingMethod")))
	{
		// SetByCode, so it wins over the project setting in DefaultEngine.ini.
		Var->Set(AAMethods[AAIndex(AntiAliasing)].Value, ECVF_SetByCode);
	}
}

void FSapienDisplaySettings::CycleAntiAliasing()
{
	AntiAliasing = AAMethods[(AAIndex(AntiAliasing) + 1) % UE_ARRAY_COUNT(AAMethods)].Value;
	ApplyAntiAliasing();
	Save();
}

const TCHAR* FSapienDisplaySettings::GetAntiAliasingName() const
{
	return AAMethods[AAIndex(AntiAliasing)].Name;
}
