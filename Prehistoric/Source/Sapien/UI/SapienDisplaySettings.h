#pragma once

#include "CoreMinimal.h"

/** Player display options that the engine's own user settings do not cover. Kept in GameUserSettings.ini. */
struct FSapienDisplaySettings
{
	float Glare = 1.f;       // sun, moon and fire glare, 0..2
	float SunGlare = 1.f;    // sun glare multiplier, 0..3
	float MoonGlare = 1.f;   // moon glare multiplier, 0..3
	float Bloom = 1.f;       // 0..2
	float Brightness = 0.f;  // exposure offset in stops, -1..3
	float MotionBlur = 0.f;  // 0..1
	float FieldOfView = 90.f;
	float Gamma = 1.f;              // 0.7..1.4, above 1 lifts the mid tones
	float Contrast = 0.94f;         // 0.7..1.3
	float Saturation = 1.f;         // 0.5..1.5
	float ShadowContrast = 0.5f;    // local exposure: lower opens up the shadows
	float HighlightContrast = 0.65f; // lower holds back bright areas
	float Firelight = 1.f;          // 0.3..2

	float MouseSensitivity = 1.f;  // 0.1..3, same scale for both axes
	int32 AntiAliasing = 4;         // EAntiAliasingMethod: 0 off, 1 FXAA, 2 TAA, 4 TSR, 5 SMAA

	static FSapienDisplaySettings& Get();
	void ApplyAntiAliasing() const;
	void CycleAntiAliasing();
	const TCHAR* GetAntiAliasingName() const;
	void Save() const;
};
