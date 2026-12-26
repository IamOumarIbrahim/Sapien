#pragma once

#include "CoreMinimal.h"
#include "SapienClock.generated.h"

UENUM()
enum class ESapienSeason : uint8 { Spring, Summer, Autumn, Winter };

/** Order is the order of the lunar cycle. */
UENUM()
enum class ESapienMoonPhase : uint8 { NewMoon, Waxing, FullMoon, Waning };

UENUM()
enum class EWeatherType : uint8 { Clear, Rain, Snow, Sunny, Cloudy, Foggy, Overcast };

UENUM()
enum class ESapienDifficulty : uint8 { Casual, Normal, Hardcore };

UENUM()
enum class ESapienEvent : uint8
{
	None,
	VolcanoEruption,
	Drought,
	Flood,
	Sandstorm,
	Snowstorm,
	Earthquake,
	LunarEclipse,
	SolarEclipse
};

/** Plain C++ world clock. Values should be checked against data/world.json. */
struct SAPIEN_API FSapienClock
{
	static constexpr double DaySeconds = 15.0 * 60.0;
	static constexpr double SeasonSeconds = 60.0 * 60.0;
	static constexpr double MoonCycleSeconds = 4.0 * DaySeconds; // 4 GAME days (1 day = 25% of cycle)

	double Elapsed = 0.0;
	EWeatherType Weather = EWeatherType::Clear;
	ESapienEvent CurrentEvent = ESapienEvent::None;
	ESapienDifficulty Difficulty = ESapienDifficulty::Normal;
	/** 0 open sky to 1 solid storm deck. Eased by the weather, read by the sky. */
	float Overcast = 0.f;
	/** A disaster that is on its way: the land gives warning before it starts. */
	ESapienEvent Omen = ESapienEvent::None;

	float GetDifficultyMultiplier() const
	{
		switch (Difficulty)
		{
		case ESapienDifficulty::Casual:   return 0.5f;
		case ESapienDifficulty::Hardcore: return 1.5f;
		default:                          return 1.0f;
		}
	}

	void Advance(double Seconds) { Elapsed += Seconds; }

	double GetDayFraction() const { return FMath::Fmod(Elapsed, DaySeconds) / DaySeconds; }
	/** Continuous lunar cycle fraction in [0, 1): 0.0=New, 0.25=Waxing Quarter, 0.5=Full, 0.75=Waning Quarter. */
	double GetMoonPhaseFraction() const { return FMath::Fmod(Elapsed, MoonCycleSeconds) / MoonCycleSeconds; }
	bool IsDay() const { return GetDayFraction() < 0.5; }
	/** The cycle starts at 06:00, so day is 06:00 to 18:00. */
	double GetGameHour() const { return FMath::Fmod(6.0 + GetDayFraction() * 24.0, 24.0); }

	ESapienSeason GetSeason() const;
	ESapienMoonPhase GetMoonPhase() const;
	/** Skips whole days, so the time of day is kept. The season can change. */
	void SkipToMoonPhase(ESapienMoonPhase Phase);

	float GetVisibility() const;
	float GetTemperature() const;
	float GetMoonSkyLight() const;
	float GetTideLevel() const;

	float GetRainOrSnowChance() const { return (IsDay() ? 0.f : 10.f) * GetDifficultyMultiplier(); }
	float GetSunburnRisk() const { return Weather == EWeatherType::Sunny ? 15.f * GetDifficultyMultiplier() : 0.f; }
	bool SlowsMovement() const { return Weather == EWeatherType::Snow; }
	bool HasMist() const { return Weather == EWeatherType::Foggy; }
	bool BlocksDirectSun() const { return Weather != EWeatherType::Sunny && Weather != EWeatherType::Clear; }
};
