#include "UI/SapienDisplaySettings.h"
#include "Misc/ConfigCacheIni.h"

namespace
{
	const TCHAR* DisplaySection = TEXT("Sapien.Display");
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
	GConfig->Flush(false, GGameUserSettingsIni);
}
