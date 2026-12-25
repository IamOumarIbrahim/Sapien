#include "Tutorial/SSapienCaption.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"
#include "Misc/Paths.h"
#include "Styling/CoreStyle.h"

namespace
{
	const FLinearColor Parchment(0.92f, 0.88f, 0.78f);
	const FLinearColor Ochre(0.95f, 0.50f, 0.08f);

	FSlateFontInfo Vollkorn(int32 Size)
	{
		FSlateFontInfo Font(FPaths::ProjectContentDir() / TEXT("UI/Fonts/Vollkorn.ttf"), Size);
		Font.OutlineSettings = FFontOutlineSettings(1, FLinearColor(0.f, 0.f, 0.f, 0.85f));
		return Font;
	}
}

void SSapienCaption::Construct(const FArguments&)
{
	SetVisibility(EVisibility::HitTestInvisible);
}

void SSapienCaption::Show(const FString& InText)
{
	Words.Reset();
	Since = FSlateApplication::Get().GetCurrentTime();
	// Odd segments between asterisks are keywords.
	TArray<FString> Segments;
	InText.ParseIntoArray(Segments, TEXT("*"), false);
	for (int32 i = 0; i < Segments.Num(); ++i)
	{
		TArray<FString> Parts;
		Segments[i].ParseIntoArray(Parts, TEXT(" "), true);
		for (int32 j = 0; j < Parts.Num(); ++j)
		{
			// Punctuation that directly follows a keyword stays attached to it.
			const bool bGlue = j == 0 && i > 0 && !Segments[i].StartsWith(TEXT(" ")) && !Words.IsEmpty() && FChar::IsPunct(Parts[j][0]);
			if (bGlue) Words.Last().Text += Parts[j];
			else Words.Add({ Parts[j], i % 2 == 1 });
		}
	}
}

int32 SSapienCaption::OnPaint(const FPaintArgs&, const FGeometry& Geometry, const FSlateRect&, FSlateWindowElementList& Out,
	int32 Layer, const FWidgetStyle&, bool) const
{
	const FVector2f Size(Geometry.GetLocalSize());
	const TSharedRef<FSlateFontMeasure> Measure = FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
	const float Scale = Size.Y / 900.f;
	auto Text = [&](const FString& T, const FSlateFontInfo& Font, FVector2f At, FLinearColor Colour)
	{
		auto Line = [&](FVector2f P, const FSlateFontInfo& F, FLinearColor C)
		{
			FSlateDrawElement::MakeText(Out, Layer, Geometry.ToPaintGeometry(FVector2f(Measure->Measure(T, F)), FSlateLayoutTransform(P)), T, F, ESlateDrawEffect::None, C);
		};
		// A soft drop shadow keeps the words readable over snow, sky and firelight.
		FSlateFontInfo Shade = Font;
		Shade.OutlineSettings = FFontOutlineSettings(3, FLinearColor(0.f, 0.f, 0.f, 0.3f * Colour.A));
		Line(At + FVector2f(1.f, 2.f), Shade, FLinearColor(0.f, 0.f, 0.f, 0.5f * Colour.A));
		Line(At, Font, Colour);
	};

	if (!Words.IsEmpty())
	{
		const float Alpha = FMath::Clamp(float(FSlateApplication::Get().GetCurrentTime() - Since) / 0.35f, 0.f, 1.f);
		const FSlateFontInfo Font = Vollkorn(FMath::RoundToInt(17.f * Scale));
		const float Space = Measure->Measure(TEXT("n"), Font).X * 0.85f;
		const float LineHeight = Measure->Measure(TEXT("Ag"), Font).Y * 1.1f;
		float Y = Size.Y * 0.075f;
		for (int32 First = 0; First < Words.Num();)
		{
			// Greedy wrap to a narrow column, then centre the line.
			float Width = 0.f;
			int32 End = First;
			for (; End < Words.Num(); ++End)
			{
				const float Add = Measure->Measure(Words[End].Text, Font).X + (End > First ? Space : 0.f);
				if (End > First && Width + Add > Size.X * 0.6f) break;
				Width += Add;
			}
			float X = (Size.X - Width) * 0.5f;
			for (; First < End; ++First)
			{
				FLinearColor Colour = Words[First].bKey ? Ochre : Parchment;
				Colour.A = Alpha;
				Text(Words[First].Text, Font, FVector2f(X, Y), Colour);
				X += Measure->Measure(Words[First].Text, Font).X + Space;
			}
			Y += LineHeight;
		}
	}

	APlayerController* PC = Player.Get();
	FVector2D Screen;
	if (Marker.IsSet() && PC && PC->ProjectWorldLocationToScreen(Marker.GetValue(), Screen, true))
	{
		int32 ViewX = 0, ViewY = 0;
		PC->GetViewportSize(ViewX, ViewY);
		if (ViewX > 0 && ViewY > 0)
		{
			const FVector2f At(Screen.X / ViewX * Size.X, Screen.Y / ViewY * Size.Y);
			FVector Eye; FRotator Look;
			PC->GetPlayerViewPoint(Eye, Look);
			const FString Label = FString::Printf(TEXT("%d m"), FMath::RoundToInt32(FVector::Dist(Eye, Marker.GetValue()) / 100.f));
			const FSlateFontInfo Small = Vollkorn(FMath::RoundToInt(11.f * Scale));
			const float R = 6.f * Scale;
			const TArray<FVector2f> Diamond = { At + FVector2f(0, -R), At + FVector2f(R, 0), At + FVector2f(0, R), At + FVector2f(-R, 0), At + FVector2f(0, -R) };
			FSlateDrawElement::MakeLines(Out, Layer, Geometry.ToPaintGeometry(), Diamond, ESlateDrawEffect::None, Ochre, true, 2.f);
			Text(Label, Small, At + FVector2f(-float(Measure->Measure(Label, Small).X) * 0.5f, R + 2.f), Parchment);
		}
	}
	return Layer;
}
