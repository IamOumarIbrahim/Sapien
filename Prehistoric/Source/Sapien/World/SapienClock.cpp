#include "World/SapienClock.h"

ESapienSeason FSapienClock::GetSeason() const
{
	return static_cast<ESapienSeason>(static_cast<int64>(Elapsed / SeasonSeconds) % 4);
}

ESapienMoonPhase FSapienClock::GetMoonPhase() const
{
	const double Fraction = FMath::Fmod(Elapsed, MoonCycleSeconds) / MoonCycleSeconds;
	return static_cast<ESapienMoonPhase>(FMath::Min(static_cast<int32>(Fraction * 4.0), 3));
}

void FSapienClock::SkipToMoonPhase(ESapienMoonPhase Phase)
{
	for (int32 Day = 0; Day < 30 && GetMoonPhase() != Phase; ++Day)
	{
		Advance(DaySeconds);
	}
}

float FSapienClock::GetVisibility() const
{
	float FromWeather = 15.f;
	switch (Weather)
	{
	case EWeatherType::Rain:   FromWeather = 5.f;  break;
	case EWeatherType::Cloudy: FromWeather = 10.f; break;
	case EWeatherType::Snow:
	case EWeatherType::Foggy:  FromWeather = 0.f;  break;
	default: break;
	}
	// The worse of the two wins, which keeps the 0 to 15 scale.
	return FMath::Min(FromWeather, IsDay() ? 15.f : 0.f);
}

float FSapienClock::GetTemperature() const
{
	const ESapienSeason Season = GetSeason();
	float Result = Season == ESapienSeason::Summer ? 15.f : Season == ESapienSeason::Winter ? 0.f : 10.f;
	switch (Weather)
	{
	case EWeatherType::Rain:
	case EWeatherType::Foggy:  Result -= 5.f;  break;
	case EWeatherType::Snow:   Result -= 10.f; break;
	case EWeatherType::Sunny:  Result += 15.f; break;
	case EWeatherType::Cloudy: Result -= 5.f;  break;
	default: break;
	}
	return Result + (IsDay() ? 15.f : -5.f);
}

float FSapienClock::GetMoonSkyLight() const
{
	switch (GetMoonPhase())
	{
	case ESapienMoonPhase::NewMoon:  return -5.f;
	case ESapienMoonPhase::FullMoon: return 15.f;
	default:                         return 5.f;
	}
}

float FSapienClock::GetTideLevel() const
{
	switch (GetMoonPhase())
	{
	case ESapienMoonPhase::NewMoon:  return 0.f;
	case ESapienMoonPhase::FullMoon: return 15.f;
	default:                         return 10.f;
	}
}
