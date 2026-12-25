#include "World/SapienTerrainGen.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <thread>

namespace SapienTerrain
{
namespace
{
	inline float Clamp01(float v) { return v < 0.f ? 0.f : (v > 1.f ? 1.f : v); }
	inline float Mix(float a, float b, float t) { return a + (b - a) * t; }
	inline float Sm(float e0, float e1, float x) { const float t = Clamp01((x - e0) / (e1 - e0)); return t * t * (3.f - 2.f * t); }
	inline float SMin(float a, float b, float k) { const float h = Clamp01(0.5f + 0.5f * (b - a) / k); return Mix(b, a, h) - k * h * (1.f - h); }
	inline float SMax(float a, float b, float k) { return -SMin(-a, -b, k); }

	inline uint32_t Hash(int x, int y, int s)
	{
		uint32_t h = uint32_t(x) * 374761393u + uint32_t(y) * 668265263u + uint32_t(s) * 1442695041u;
		h = (h ^ (h >> 13)) * 1274126177u;
		return h ^ (h >> 16);
	}

	float Noise(float x, float y, int s)
	{
		const int ix = int(std::floor(x)), iy = int(std::floor(y));
		const float fx = x - ix, fy = y - iy;
		const float u = fx * fx * fx * (fx * (fx * 6.f - 15.f) + 10.f);
		const float v = fy * fy * fy * (fy * (fy * 6.f - 15.f) + 10.f);
		auto G = [s](int gx, int gy, float dx, float dy)
		{
			const float a = float(Hash(gx, gy, s) & 1023u) * (6.2831853f / 1024.f);
			return std::cos(a) * dx + std::sin(a) * dy;
		};
		return 1.41f * Mix(Mix(G(ix, iy, fx, fy), G(ix + 1, iy, fx - 1.f, fy), u),
		                   Mix(G(ix, iy + 1, fx, fy - 1.f), G(ix + 1, iy + 1, fx - 1.f, fy - 1.f), u), v);
	}

	float Fbm(float x, float y, int Oct, int s)
	{
		float a = 0.5f, t = 0.f, n = 0.f;
		for (int k = 0; k < Oct; ++k)
		{
			t += a * Noise(x, y, s + k * 97); n += a; a *= 0.5f;
			const float nx = 1.62f * x - 1.21f * y; y = 1.21f * x + 1.62f * y; x = nx;
		}
		return t / n;
	}

	float Ridged(float x, float y, int Oct, int s)
	{
		float a = 0.5f, t = 0.f, n = 0.f, w = 1.f;
		for (int k = 0; k < Oct; ++k)
		{
			float r = Clamp01(1.f - std::fabs(Noise(x, y, s + k * 131)));
			r = r * r * w; w = Clamp01(r * 1.8f);
			t += r * a; n += a; a *= 0.52f;
			const float nx = 1.67f * x - 1.24f * y; y = 1.24f * x + 1.67f * y; x = nx;
		}
		return t / n;
	}

	struct P3 { float x, y, v; };

	// Distance to a polyline; V receives the value interpolated at the closest point.
	float Poly(const P3* P, int N, float x, float y, float& V, float* U = nullptr)
	{
		float Best = 1e18f; V = P[0].v;
		for (int i = 0; i + 1 < N; ++i)
		{
			const float dx = P[i + 1].x - P[i].x, dy = P[i + 1].y - P[i].y;
			const float t = Clamp01(((x - P[i].x) * dx + (y - P[i].y) * dy) / (dx * dx + dy * dy));
			const float rx = x - P[i].x - t * dx, ry = y - P[i].y - t * dy;
			const float d = rx * rx + ry * ry;
			if (d < Best) { Best = d; V = Mix(P[i].v, P[i + 1].v, t); if (U) *U = (i + t) / (N - 1); }
		}
		return std::sqrt(Best);
	}

	// ---------------------------------------------------------------- hydrology

	// x, y, water level, channel half width, valley floor half width, wall slope, depth
	struct R { float x, y, wl, hw, fp, slope, depth; };
	const R RiverCtrl[] = {
		{ -450, -27, 33.0f, 2.2f,  3, 0.80f, 0.8f },
		{ -385,  -4, 26.0f, 3.0f,  5, 0.75f, 1.1f },
		{ -322, -34, 21.5f, 3.6f,  7, 0.70f, 1.2f },
		{ -265,  -2, 18.4f, 4.2f, 10, 0.45f, 1.3f },
		{ -228,  28, 17.0f, 5.0f, 12, 0.30f, 1.4f },
		{ -190,  38, 17.0f, 6.0f,  8, 0.28f, 1.6f },
		{ -158,  30, 17.0f, 5.0f,  5, 0.50f, 1.0f },
		{ -148,  27, 16.8f, 4.5f,  3, 1.10f, 0.8f },
		{ -141,  25,  6.0f, 7.0f,  5, 1.30f, 2.6f },
		{ -116,  10,  5.3f, 5.0f,  6, 0.95f, 1.4f },
		{  -70, -33,  4.5f, 5.0f, 14, 0.45f, 1.3f },
		{    0, -46,  3.6f, 5.5f, 22, 0.20f, 1.4f },
		{   72, -18,  2.9f, 6.5f, 30, 0.14f, 1.5f },
		{  150,  26,  2.1f, 7.0f, 34, 0.14f, 1.5f },
		{  240,   8,  1.4f, 7.5f, 24, 0.18f, 1.5f },
		{  328, -20,  0.8f, 8.5f, 16, 0.16f, 1.5f },
		{  398,  -6,  0.3f, 10.f, 12, 0.12f, 1.5f },
		{  452,   2,  0.0f, 16.f, 16, 0.10f, 1.8f },
		{  510,   4,  0.0f, 26.f, 20, 0.08f, 2.5f },
	};
	// northern river: NW range -> marsh lake -> north coast
	const R NorthCtrl[] = {
		{ -500, 440, 29.0f, 2.0f,  3, 0.80f, 0.8f },
		{ -420, 405, 24.0f, 2.6f,  5, 0.70f, 1.0f },
		{ -330, 425, 19.0f, 3.2f,  8, 0.50f, 1.1f },
		{ -205, 372, 12.5f, 4.0f, 10, 0.34f, 1.2f },
		{  -90, 352,  6.0f, 4.5f, 16, 0.22f, 1.2f },
		{   20, 318,  4.4f, 5.0f, 26, 0.14f, 1.3f },
		{   95, 322,  4.2f, 6.0f, 30, 0.12f, 1.3f },
		{  190, 368,  3.0f, 6.0f, 22, 0.14f, 1.4f },
		{  300, 385,  1.6f, 7.0f, 18, 0.15f, 1.4f },
		{  410, 430,  0.3f, 9.0f, 12, 0.12f, 1.5f },
		{  470, 438,  0.0f, 16.f, 16, 0.10f, 1.8f },
		{  520, 445,  0.0f, 24.f, 20, 0.08f, 2.5f },
	};

	std::vector<R> Spline(const R* Ctrl, int NR)
	{
			std::vector<R> O;
			auto Cr = [](float a, float b, float c, float d, float t)
			{
				return 0.5f * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t * t * t);
			};
			for (int i = 0; i + 1 < NR; ++i)
			{
				const R& A = Ctrl[std::max(i - 1, 0)]; const R& B = Ctrl[i];
				const R& C = Ctrl[i + 1]; const R& D = Ctrl[std::min(i + 2, NR - 1)];
				const int N = std::max(2, int(std::hypot(C.x - B.x, C.y - B.y) / 3.f));
				for (int k = 0; k < N; ++k)
				{
					const float t = float(k) / N;
					R p;
					p.x = Cr(A.x, B.x, C.x, D.x, t); p.y = Cr(A.y, B.y, C.y, D.y, t);
					p.wl = Mix(B.wl, C.wl, t); p.hw = Mix(B.hw, C.hw, t); p.fp = Mix(B.fp, C.fp, t);
					p.slope = Mix(B.slope, C.slope, t); p.depth = Mix(B.depth, C.depth, t);
					// natural small meanders away from lake and waterfall
					const float m = (p.x > -120.f && p.x < 380.f) ? Sm(-120, -60, p.x) * (1 - Sm(320, 380, p.x)) : 0.f;
					p.y += 7.f * m * Fbm(p.x * 0.03f, 0.37f, 2, 77);
					O.push_back(p);
				}
			}
			O.push_back(Ctrl[NR - 1]);
			return O;
	}

	const std::vector<R>& River(int Which)
	{
		static const std::vector<R> Main = Spline(RiverCtrl, int(sizeof(RiverCtrl) / sizeof(R)));
		static const std::vector<R> North = Spline(NorthCtrl, int(sizeof(NorthCtrl) / sizeof(R)));
		return Which ? North : Main;
	}

	struct RiverHit { float d; R p; };

	RiverHit NearestRiver(float x, float y, int Which)
	{
		const std::vector<R>& P = River(Which);
		float Best = 1e18f; size_t Bi = 0; float Bt = 0;
		for (size_t i = 0; i + 1 < P.size(); ++i)
		{
			const float dx = P[i + 1].x - P[i].x, dy = P[i + 1].y - P[i].y;
			const float px = x - P[i].x, py = y - P[i].y;
			if (px * px + py * py > Best + 400.f + 2 * std::sqrt(Best) * 20.f) continue;
			const float t = Clamp01((px * dx + py * dy) / (dx * dx + dy * dy + 1e-6f));
			const float rx = px - t * dx, ry = py - t * dy;
			const float d = rx * rx + ry * ry;
			if (d < Best) { Best = d; Bi = i; Bt = t; }
		}
		const R& A = P[Bi]; const R& B = P[Bi + 1];
		RiverHit H;
		H.d = std::sqrt(Best);
		H.p = { Mix(A.x, B.x, Bt), Mix(A.y, B.y, Bt), Mix(A.wl, B.wl, Bt), Mix(A.hw, B.hw, Bt),
		        Mix(A.fp, B.fp, Bt), Mix(A.slope, B.slope, Bt), Mix(A.depth, B.depth, Bt) };
		return H;
	}

	float ShoreX(float y)
	{
		return 445.f
		     + 34.f * std::sin(y * 0.0068f + 0.5f)
		     + 22.f * std::cos(y * 0.015f - 0.8f)
		     + 14.f * std::sin(y * 0.031f + 1.1f)
		     + 28.f * Fbm(y * 0.011f, 3.1f, 3, 641)
		     + 46.f * std::exp(-((y - 128.f) * (y - 128.f)) / (36.f * 36.f))
		     - 54.f * std::exp(-((y + 372.f) * (y + 372.f)) / (64.f * 64.f))
		     + 38.f * std::exp(-((y - 545.f) * (y - 545.f)) / (34.f * 34.f));
	}

	constexpr float LakeX = -193.f, LakeY = 42.f, LakeWL = 17.f;
	float LakeE(float x, float y)
	{
		const float ex = (x - LakeX) / 32.f, ey = (y - LakeY) / 36.f;
		return std::sqrt(ex * ex + ey * ey) + 0.22f * Fbm(x * 0.045f, y * 0.045f, 3, 811);
	}
	constexpr float PondX = -52.f, PondY = 92.f, PondWL = 7.2f;
	float PondE(float x, float y)
	{
		return std::hypot(x - PondX, (y - PondY) * 1.3f) / 19.f + 0.2f * Fbm(x * 0.08f, y * 0.08f, 2, 812);
	}
	// marsh lake on the northern river, and a mountain tarn in the south west
	struct LakeDef { float x, y, rx, ry, wl, depth; };
	const LakeDef Lakes[] = { { 62, 321, 52, 34, 4.3f, 2.4f }, { -415, -395, 34, 27, 27.0f, 5.0f } };
	float LakeShape(const LakeDef& L, float x, float y)
	{
		const float ex = (x - L.x) / L.rx, ey = (y - L.y) / L.ry;
		return std::sqrt(ex * ex + ey * ey) + 0.25f * Fbm(x * 0.04f, y * 0.04f, 3, 813);
	}
	constexpr float GeyX = -335.f, GeyY = 82.f;
	constexpr float VolX = -468.f, VolY = 112.f;

	// ---------------------------------------------------------------- landforms (no water carving)

	float DuneMask(float x, float y)
	{
		return Sm(195, 285, x + 48 * Fbm(x * .017f, y * .017f, 3, 31)) * (1 - Sm(385, 425, x))
		     * (1 - Sm(-85, -45, y + 22 * Fbm(x * .025f, y * .025f, 2, 32)))
		     * Sm(-430, -350, y + 40 * Fbm(x * .012f, y * .012f, 2, 33));
	}

	float Regional(float x)
	{
		static const float K[][2] = { {-1400,55},{-600,38},{-450,31},{-330,23},{-240,19},{-130,8.5f},{0,7.2f},{150,5.8f},{300,4.6f},{430,3.2f},{1400,3} };
		for (int i = 0; i < 10; ++i)
			if (x < K[i + 1][0]) return Mix(K[i][1], K[i + 1][1], Sm(0, 1, (x - K[i][0]) / (K[i + 1][0] - K[i][0])) * 0.6f + 0.4f * Clamp01((x - K[i][0]) / (K[i + 1][0] - K[i][0])));
		return 3.f;
	}

	float Shape(float x, float y)
	{
		const float wx = x + 16.f * Fbm(x * 0.012f, y * 0.012f, 3, 101);
		const float wy = y + 16.f * Fbm(x * 0.012f + 6.1f, y * 0.012f - 3.7f, 3, 202);

		const float High = 1.f - Sm(-270, -120, wx);
		const float Coast = Sm(150, 330, wx);
		const float Temp = Clamp01(1.f - High - Coast);

		float h = Regional(wx);

		// waterfall escarpment: sharp near the river, dying out into a slope away from it
		{
			const float xe = -144.f + 9.f * Fbm(y * 0.035f, 1.7f, 3, 411) * Sm(8, 30, std::fabs(y - 26));
			const float Along = 1.f - Sm(55, 140, std::fabs(y - 30));
			const float Half = Mix(42.f, 5.f, Along);
			const float Up = 1.f - Sm(xe - Half, xe + Half, x);
			h += (Up - (1.f - Sm(-185, -105, x))) * 9.5f;
		}

		h += Fbm(wx * 0.0085f, wy * 0.0085f, 4, 808) * (8.f * High + 4.6f * Temp + 1.4f * Coast);
		h += Fbm(wx * 0.028f, wy * 0.028f, 3, 818) * (2.2f * High + 1.1f * Temp + 0.45f * Coast);

		// mountain ranges: crest polylines with asymmetric flanks and spur/gully noise
		{
			const float sx = x + 26.f * Fbm(x * 0.017f, y * 0.017f, 3, 511);
			const float sy = y + 26.f * Fbm(x * 0.017f + 9.f, y * 0.017f, 3, 512);
			static const P3 South[] = { {-640,-135,50},{-525,-118,86},{-458,-148,62},{-392,-118,76},{-322,-145,48},{-245,-162,30},{-170,-196,12} };
			static const P3 Glac[]  = { {-660,20,62},{-570,28,56},{-505,22,36},{-450,30,16} };
			static const P3 North[] = { {-420,185,30},{-362,158,52},{-300,140,44},{-232,168,34},{-140,195,13} };
			auto Range = [&](const P3* P, int N, float Wn, float Ws)
			{
				float Cr; const float d = Poly(P, N, sx, sy, Cr);
				float Cy; Poly(P, N, sx, 0.f, Cy);
				const float W = (sy > P[N / 2].y) ? Wn : Ws;
				const float t = Clamp01(1.f - d / W);
				const float Spur = 0.62f + 0.55f * Ridged(sx * 0.02f, sy * 0.02f, 5, 505);
				return Cr * std::pow(t, 1.55f) * Mix(Spur, 1.0f, 0.25f * t);
			};
			const float M = SMax(SMax(Range(South, 7, 108, 80), Range(Glac, 4, 55, 75), 6.f), Range(North, 5, 62, 80), 6.f);
			h += std::max(0.f, M);

			static const P3 FarNorth[] = { {-660,520,40},{-545,545,78},{-430,515,55},{-330,560,66},{-215,530,32},{-90,575,12} };
			static const P3 FarSouth[] = { {-660,-520,48},{-540,-545,72},{-430,-505,50},{-340,-548,62},{-215,-515,28},{-80,-570,10} };
			static const P3 Spine[]    = { {-560,285,26},{-455,262,38},{-360,285,22},{-285,262,9} };
			static const P3 SouthSpur[]= { {-545,-265,30},{-470,-295,44},{-380,-262,24},{-300,-290,8} };
			const float M2 = SMax(SMax(Range(FarNorth, 6, 95, 80), Range(FarSouth, 6, 80, 95), 6.f),
			                      SMax(Range(Spine, 4, 55, 50), Range(SouthSpur, 4, 50, 58), 6.f), 6.f);
			h += std::max(0.f, M2);
		}

		// flat-topped mesas with rocky rims
		{
			static const float Mesa[][4] = { {215,515,62,17}, {315,540,34,12}, {168,-285,48,14}, {250,-335,26,10}, {-40,520,40,11} };
			for (const auto& Ms : Mesa)
			{
				const float r = std::hypot(wx - Ms[0], (wy - Ms[1]) * 1.25f) * (1.f + 0.35f * Fbm(x * .03f, y * .03f, 3, 681)) / Ms[2];
				if (r < 1.6f)
				{
					h += Ms[3] * (0.82f * (1.f - Sm(0.78f, 0.98f, r)) + 0.18f * (1.f - Sm(0.95f, 1.6f, r)));
				}
			}
		}

		// dry canyon across the southern temperate land
		{
			static const P3 Can[] = { {-300,-395,0},{-190,-430,9},{-70,-385,15},{45,-440,15},{150,-425,11},{275,-480,5},{360,-470,0} };
			float Depth; const float d = Poly(Can, 7, x + 20.f * Fbm(x * .02f, y * .02f, 3, 691), y + 20.f * Fbm(x * .02f + 5.f, y * .02f, 3, 692), Depth);
			if (d < 42.f)
			{
				const float Wall = 1.f - Sm(9.f, 30.f, d + 6.f * Ridged(x * .06f, y * .06f, 3, 693));
				const float Ledge = std::floor(Wall * 4.f) / 4.f;
				h -= Depth * Mix(Wall, Ledge + 0.25f * Sm(0.5f, 1.f, Wall * 4.f - std::floor(Wall * 4.f)), 0.6f);
			}
		}

		// volcano edifice: concave flanks, radial gullies, breached crater
		{
			const float dx = x - VolX, dy = y - VolY;
			const float r = std::hypot(dx, dy) * (1.f + 0.10f * Fbm(x * 0.03f, y * 0.03f, 3, 611));
			constexpr float Rv = 140.f, Hv = 80.f, Rim = 15.f;
			if (r < Rv)
			{
				auto Cone = [&](float rr) { return Hv * std::pow(1.f - rr / Rv, 1.85f); };
				const float a = std::atan2(dy, dx);
				const float Gul = Ridged(std::cos(a) * 7.f + Fbm(r * .05f, a, 2, 614), std::sin(a) * 7.f + r * 0.008f, 3, 613);
				float c = Cone(std::max(r, Rim));
				c -= 5.f * (1.f - Gul) * Sm(Rim, 40.f, r) * (1.f - Sm(85.f, Rv, r));
				if (r < Rim * 1.35f)
				{
					const float Breach = std::pow(std::max(0.f, std::cos(a + 0.7f)), 8.f);
					c += 2.4f * std::exp(-((r - Rim) * (r - Rim)) / 16.f) * (1.f - Breach);
					if (r < Rim) c -= (13.f + 3.f * Breach) * (1.f - (r / Rim) * (r / Rim));
					c -= 5.f * Breach * Sm(4.f, Rim, r) * (1.f - Sm(Rim, Rim * 1.35f, r));
				}
				h += std::max(0.f, c);
			}
		}

		// highland fault scarp south of the river
		{
			const float xs = -268.f + 12.f * Fbm(y * 0.04f, 4.2f, 3, 431);
			const float Along = Sm(-138, -105, y) * (1.f - Sm(-66, -40, y));
			h += 13.f * Along * ((1.f - Sm(xs - 4, xs + 4, x)) - (1.f - Sm(xs - 60, xs + 60, x)));
		}

		// glacial U valley and ice tongue feeding the river
		{
			static const P3 G[] = { {-660,-44,68},{-575,-46,54},{-528,-50,45},{-488,-40,39},{-452,-28,33.5f} };
			float Floor; const float d = Poly(G, 5, x + 7.f * Fbm(x * .02f, y * .02f, 2, 441), y, Floor);
			const float Wall = Floor + 20.f * std::pow(d / 30.f, 2.6f);
			if (d < 75.f)
			{
				h = SMin(h, Wall, 5.f);
				h = Mix(h, std::max(h, Floor - 0.5f), 1.f - Sm(18, 40, d));
			}
		}

		// geyser sinter terraces
		{
			const float r = std::hypot(x - GeyX, y - GeyY) * (1.f + 0.25f * Fbm(x * .07f, y * .07f, 2, 451));
			if (r < 34.f)
			{
				const float Base = Regional(GeyX) + 2.f;
				float m = Base + 4.5f * (1.f - Sm(4, 30, r));
				const float st = m / 0.7f;
				m = 0.7f * (std::floor(st) + Sm(0.6f, 1.f, st - std::floor(st)));
				h = Mix(h, m, 1.f - Sm(20, 34, r));
				h -= 1.6f * (1.f - Sm(2.5f, 6.f, r));
			}
		}

		// dunes: long windward face, short slip face, crests bent across the wind
		{
			const float m = DuneMask(x, y);
			if (m > 0.f)
			{
				const float ph = (x + 22.f * Fbm(x * .018f, y * .018f, 3, 461) + 9.f * std::sin(y * .06f)) / 37.f;
				const float f = ph - std::floor(ph);
				const float prof = f < 0.72f ? Sm(0, 0.72f, f) : 1.f - Sm(0.70f, 1.0f, f);
				const float amp = 3.2f + 2.6f * Fbm(x * .012f, y * .012f, 2, 462);
				h = Mix(h, 3.2f + amp * prof + 0.4f * Fbm(x * .06f, y * .06f, 2, 463), m);
			}
		}

		// coast: beach ramp, seabed, headland with sea cliff, islands
		{
			const float sx = ShoreX(y);
			const float d = x - sx;
			if (d > -85.f)
			{
				const float Beach = d < 0 ? 0.05f * -d : -std::min(10.f, d * 0.075f);
				h = Mix(h, Beach, Sm(-85, -22, d));
			}
			const float ex = (wx - (sx - 26.f)) / 52.f, ey = (wy - 130.f) / 56.f;
			const float e = std::sqrt(ex * ex + ey * ey);
			if (e < 1.f)
			{
				const float Head = 21.f * Sm(0.f, 0.65f, 1.f - e) * (0.82f + 0.3f * Ridged(x * .035f, y * .035f, 3, 655));
				const float Cliff = Sm(-5, 6, d + 5.f * Fbm(x * .08f, y * .08f, 3, 656));
				h = std::max(h, Mix(h + Head, -3.f, Cliff));
			}
			static const float Isl[][4] = { {538,-112,36,13}, {572,-52,17,6}, {532,82,25,9}, {556,104,11,4}, {548,268,24,10}, {578,238,12,5}, {534,-372,34,12}, {566,-452,16,7} };
			for (const auto& I : Isl)
			{
				const float r = std::hypot(x - I[0], (y - I[1]) * 1.2f) * (1.f + 0.35f * Fbm(x * .05f, y * .05f, 3, 661)) / I[2];
				if (r < 1.5f)
				{
					const float z = -5.f + (I[3] + 5.f) * std::pow(std::max(0.f, 1.f - (r / 1.5f) * (r / 1.5f)), 1.8f) + 1.2f * Fbm(x * .1f, y * .1f, 3, 662);
					h = SMax(h, z, 1.5f);
				}
			}
		}

		// dry tributary gullies descending to the trunk river (monotonic floor)
		{
			static const float T[][4] = { {-520,-95,-385,-4}, {-355,-130,-322,-34}, {-372,120,-265,-2}, {-250,-130,-245,8}, {-30,-170,0,-46}, {110,160,120,10}, {-60,170,-70,-33} };
			const float tx = x + 14.f * Fbm(x * .028f, y * .028f, 3, 941);
			const float ty = y + 14.f * Fbm(x * .028f + 4.3f, y * .028f, 3, 942);
			for (const auto& S : T)
			{
				const P3 P[2] = { {S[0], S[1], 0}, {S[2], S[3], 1} };
				float u; const float d = Poly(P, 2, tx, ty, u);
				if (d > 45.f) continue;
				const float Depth = (1.2f + 3.2f * Sm(0.f, 0.6f, u)) * Sm(0.f, 0.25f, u);
				h -= Depth * std::pow(Clamp01(1.f - d / (10.f + 22.f * u)), 1.6f);
			}
		}

		// far field: ranges and hills closing the horizon (sea stays open to the east)
		{
			const float ox = std::max(0.f, std::max(-600.f - x, x - 600.f));
			const float oy = std::max(0.f, std::fabs(y) - 600.f);
			const float Out = std::hypot(ox, oy);
			if (Out > 0.f)
			{
				const float CoastEdge = ShoreX(y);
				const float Land = 1.f - Sm(CoastEdge - 90.f, CoastEdge + 25.f, x + 30.f * Fbm(y * .008f, 2.f, 3, 971));
				const float Amp = Mix(95.f, 22.f, Sm(-420, 150, x));
				h += Sm(5, 260, Out) * Land * Amp * (0.15f + 0.85f * Ridged(x * .0042f, y * .0042f, 5, 972));
				h = Mix(h, -12.f, Sm(0, 120, Out) * (1.f - Land));
			}
		}

		h += Fbm(x * 0.11f, y * 0.11f, 3, 909) * (0.35f * High + 0.22f * Temp + 0.07f);
		return h;
	}

	// Runs Row(j) for every j on all cores. Every row is independent, so the result stays deterministic.
	template <typename F>
	void ParallelRows(int Rows, F Row)
	{
		const int N = std::max(1u, std::thread::hardware_concurrency());
		std::vector<std::thread> Threads;
		for (int t = 0; t < N; ++t) Threads.emplace_back([=]() { for (int j = t; j < Rows; j += N) Row(j); });
		for (std::thread& T : Threads) T.join();
	}

	// ---------------------------------------------------------------- erosion

	void Droplets(Grid& G, std::vector<float>& H, int Count)
	{
		const int W = G.W, D = G.D;
		uint32_t s = 1234567u;
		auto Rnd = [&s]() { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return float(s & 0xFFFFFF) / 16777216.f; };
		for (int n = 0; n < Count; ++n)
		{
			float px = 2 + Rnd() * (W - 5), py = 2 + Rnd() * (D - 5), dx = 0, dy = 0, spd = 1, water = 1, sed = 0;
			for (int life = 0; life < 48; ++life)
			{
				const int ix = int(px), iy = int(py);
				const float fx = px - ix, fy = py - iy;
				const int k = iy * W + ix;
				const float a = H[k], b = H[k + 1], c = H[k + W], e = H[k + W + 1];
				const float gx = (b - a) * (1 - fy) + (e - c) * fy;
				const float gy = (c - a) * (1 - fx) + (e - b) * fx;
				const float h0 = Mix(Mix(a, b, fx), Mix(c, e, fx), fy);
				dx = dx * 0.15f - gx * 0.85f; dy = dy * 0.15f - gy * 0.85f;
				const float len = std::hypot(dx, dy);
				if (len < 1e-6f) break;
				dx /= len; dy /= len; px += dx; py += dy;
				if (px < 2 || py < 2 || px >= W - 3 || py >= D - 3) break;
				const int jx = int(px), jy = int(py); const float qx = px - jx, qy = py - jy; const int m = jy * W + jx;
				const float h1 = Mix(Mix(H[m], H[m + 1], qx), Mix(H[m + W], H[m + W + 1], qx), qy);
				const float dh = h1 - h0;
				const float cap = std::max(-dh, 0.02f) * spd * water * 3.0f;
				if (sed > cap || dh > 0)
				{
					const float amt = dh > 0 ? std::min(dh, sed) : (sed - cap) * 0.25f;
					sed -= amt;
					H[k] += amt * (1 - fx) * (1 - fy); H[k + 1] += amt * fx * (1 - fy);
					H[k + W] += amt * (1 - fx) * fy; H[k + W + 1] += amt * fx * fy;
				}
				else
				{
					const float amt = std::min((cap - sed) * 0.22f, -dh);
					// 3x3 brush keeps gullies smooth instead of single-vertex scratches
					for (int oy = -1; oy <= 1; ++oy)
						for (int ox = -1; ox <= 1; ++ox)
						{
							const float w = (ox == 0 ? 2.f : 1.f) * (oy == 0 ? 2.f : 1.f) / 16.f;
							H[k + oy * W + ox] -= amt * w;
						}
					sed += amt;
				}
				spd = std::sqrt(std::max(0.05f, spd * spd - dh * 2.f));
				water *= 0.975f;
			}
		}
	}

	void Thermal(int W, int D, float Cell, std::vector<float>& H, float TalusDeg, int Iters)
	{
		const float Max = std::tan(TalusDeg * 0.0174533f) * Cell;
		std::vector<float> Dl(H.size());
		for (int it = 0; it < Iters; ++it)
		{
			std::fill(Dl.begin(), Dl.end(), 0.f);
			for (int j = 1; j < D - 1; ++j)
				for (int i = 1; i < W - 1; ++i)
				{
					const int k = j * W + i;
					for (int n : { k - 1, k + 1, k - W, k + W })
					{
						const float df = H[k] - H[n];
						if (df > Max) { const float mv = (df - Max) * 0.12f; Dl[k] -= mv; Dl[n] += mv; }
					}
				}
			for (size_t k = 0; k < H.size(); ++k) H[k] += Dl[k];
		}
	}

	// ---------------------------------------------------------------- water carving

	// Carves the bed and banks, returns the new height and sets the water surface if this point is wet.
	float Carve(float x, float y, float h, float& Water)
	{
		Water = NoWater;
		const float Sx = ShoreX(y);
		const float Natural = h;
		float MainD = 1e9f, MainHw = 0.f;
		for (int Which = 0; Which < 2; ++Which)
		{
			// the northern river only exists in the north
			if (Which == 1 && y < 200.f) break;
		const RiverHit Rv = NearestRiver(x, y, Which);
		const R& p = Rv.p;
		// uneven banks: natural pools, narrows and point bars
		const float d = Rv.d * (1.f + 0.28f * Fbm(x * .06f, y * .06f, 3, 921) + 0.42f * Fbm(x * .018f, y * .018f, 2, 924));
		if (x > (Which ? -505.f : -455.f) && d < p.hw + p.fp + 90.f)
		{
			const float Fade = Which ? Sm(-505, -480, x) * Sm(200, 240, y) : Sm(-455, -430, x);
			float Ceil;
			if (d < p.hw) Ceil = p.wl - p.depth * (1.f - (d / p.hw) * (d / p.hw)) - 0.15f;
			else if (d < p.hw + p.fp) Ceil = p.wl + 0.15f + 0.9f * Sm(p.hw, p.hw + 3.f, d) + 0.35f * Fbm(x * .05f, y * .05f, 3, 922) * Sm(p.hw + 1, p.hw + 6, d);
			else
			{
				const float o = d - p.hw - p.fp;
				Ceil = p.wl + 1.05f + o * p.slope * (0.75f + 0.5f * Ridged(x * .035f, y * .035f, 3, 923)) + 0.004f * o * o;
			}
			float c = SMin(h, Ceil, 1.6f);
			if (d < p.hw) c = std::min(h, Ceil);
			// banks must hold the water (not at the open coast)
			if (x < Sx - 14.f && d >= p.hw * 0.92f && d < p.hw + p.fp + 4.f)
			{
				const float Lip = p.wl + 0.45f;
				const float w = 1.f - Sm(p.hw + p.fp, p.hw + p.fp + 4.f, d);
				c = std::max(c, Mix(c, Lip, w * Sm(p.hw * 0.92f, p.hw * 1.15f, d)));
			}
			h = Mix(h, c, Fade);
			if (d < p.hw + 1.2f && x < Sx + 6.f && h < p.wl) Water = p.wl;
		}

			if (d - p.hw < MainD - MainHw) { MainD = d; MainHw = p.hw; }
		}
		const float Le = LakeE(x, y);
		if (Le < 1.6f && x < -153.f)
		{
			if (Le < 1.f) { h = std::min(h, LakeWL - 0.3f - 3.6f * (1.f - Le * Le)); Water = LakeWL; }
			else if (MainD > MainHw + 0.5f) { h = SMax(h, Mix(LakeWL + 0.55f, std::min(h, LakeWL + 0.55f), Sm(1.25f, 1.6f, Le)), 0.4f); }
		}
		const float Pe = PondE(x, y);
		if (Pe < 1.8f)
		{
			if (Pe < 1.f) { h = std::min(h, PondWL - 0.2f - 2.2f * (1.f - Pe * Pe)); Water = PondWL; }
			else h = Mix(h, PondWL + 0.35f + (Pe - 1.f) * 1.2f, 1.f - Sm(1.2f, 1.8f, Pe));
		}
		for (const LakeDef& L : Lakes)
		{
			const float E = LakeShape(L, x, y);
			if (E >= 1.7f) continue;
			if (E < 1.f) { h = std::min(h, L.wl - 0.25f - L.depth * (1.f - E * E)); Water = L.wl; }
			else if (MainD > MainHw + 0.5f) { h = Mix(h, L.wl + 0.4f + (E - 1.f) * 2.f, 1.f - Sm(1.2f, 1.7f, E)); }
		}
		if (std::hypot(x - GeyX, y - GeyY) < 6.5f) { const float z = Regional(GeyX) + 5.4f; if (h < z) Water = z; }

		if (Water == NoWater && h < 0.f && x > Sx - 30.f) Water = 0.f;
		if (x > Sx + 6.f && Natural < 0.f) Water = 0.f;
		return h;
	}

	// ---------------------------------------------------------------- surface weights

	void Weights(Grid& G)
	{
		const int W = G.W, D = G.D;
		auto H = [&](int i, int j) { return G.At(std::min(std::max(i, 0), W - 1), std::min(std::max(j, 0), D - 1)).H; };
		auto Wat = [&](int i, int j) { return G.At(std::min(std::max(i, 0), W - 1), std::min(std::max(j, 0), D - 1)).Water; };
		const int R4 = std::max(1, int(5.f / G.Cell));
		ParallelRows(D, [&](int j)
		{
			for (int i = 0; i < W; ++i)
			{
				Vertex& v = G.At(i, j);
				const float x = G.MinX + i * G.Cell, y = G.MinY + j * G.Cell, h = v.H;
				const float gx = (H(i + 1, j) - H(i - 1, j)) / (2 * G.Cell), gy = (H(i, j + 1) - H(i, j - 1)) / (2 * G.Cell);
				const float Slope = std::atan(std::hypot(gx, gy)) * 57.2958f;
				const float Cav = (H(i - R4, j) + H(i + R4, j) + H(i, j - R4) + H(i, j + R4)) * 0.25f - h; // >0 in hollows
				const float n1 = Fbm(x * .045f, y * .045f, 4, 1001), n2 = Fbm(x * .016f, y * .016f, 4, 1002);
				const float High = 1.f - Sm(-260, -130, x + 30 * n2);

				v.Rock = Sm(25, 39, Slope + 9 * n1 - 4 * Cav);
				v.Rock = std::max(v.Rock, High * Sm(27, 46, h + 14 * n2) * Sm(-0.25f, 0.35f, n1 + 0.3f * n2) * 0.85f);
				const float SnowDrift = 13.f * n2 + 7.f * n1 + 6.f * Cav;
				v.Snow = Sm(46, 68, h + SnowDrift) * (1 - Sm(36, 54, Slope - 6 * Cav + 6 * n1)) * (1 - Sm(-330, -210, x));

				static const P3 Ice[] = { {-660,-44,0},{-575,-46,0},{-528,-50,0},{-488,-40,0},{-455,-29,0} };
				float tmp; const float di = Poly(Ice, 5, x + 7.f * Fbm(x * .02f, y * .02f, 2, 441), y, tmp);
				const float Snout = Sm(-520, -450, x);
				v.Ice = (1 - Sm(13 - 9 * Snout, 20 - 11 * Snout, di + 6 * n1 + 4 * n2)) * (1 - Sm(-462, -446, x + 7 * n1));

				const float rv = std::hypot(x - VolX, y - VolY);
				v.Ash = 1 - Sm(95, 150, rv + 35 * n2 + 12 * n1);
				v.Snow *= Sm(30, 75, rv);

				float Wet = 0.f;
				float Near = NoWater;
				for (int r : { 0, 2, 4 })
				{
					const int o = int(r / G.Cell + 0.5f);
					for (float z : { Wat(i + o, j), Wat(i - o, j), Wat(i, j + o), Wat(i, j - o) }) Near = std::max(Near, z);
					if (Near > NoWater && Wet == 0.f) Wet = (1 - Sm(Near + 0.15f, Near + 0.9f, h)) * (1.f - r / 6.f);
				}
				v.Wet = std::max(Wet, 0.45f * Sm(0.5f, 1.8f, Cav) * (1 - High) * (1 - Sm(150, 250, x)));

				const float d = x - ShoreX(y);
				const float Beach = Sm(-42, -18, d + 12 * n1) * (1 - Sm(2.6f, 4.2f, h + n1));
				const float Desert = Sm(0.02f, 0.5f, DuneMask(x, y));
				const float Dry = Sm(230, 320, x + 45 * n2 + 20 * n1) * Sm(-60, 90, -y + 60 * n2) * 0.9f;
				v.Sand = Clamp01(std::max({ Beach, Desert, Dry, d > 0 && h < 1.2f ? 1.f : 0.f }));
				if (std::hypot(x - GeyX, y - GeyY) < 30.f) v.Sand = std::max(v.Sand, 0.8f * (1 - Sm(16, 30, std::hypot(x - GeyX, y - GeyY) + 6 * n1)));

				const float Wood = Sm(-0.08f, 0.28f, Fbm(x * .014f, y * .014f, 4, 1003) + 0.12f * n1 + 0.06f * Cav);
				const float Band = Sm(-250, -150, x) * (1 - Sm(120, 240, x + 30 * n2));
				v.Forest = Wood * std::max(Band, 0.6f * (1 - Sm(20, 34, h)) * (1 - Sm(-250, -150, x))) * (1 - v.Sand);
			}
		});
	}

	void Fill(Grid& G, int W, int D, float MinX, float MinY, float Cell)
	{
		G.W = W; G.D = D; G.MinX = MinX; G.MinY = MinY; G.Cell = Cell;
		G.V.assign(size_t(W) * D, Vertex());
	}

	World Build()
	{
		World Wd;
		Grid& O = Wd.Outer;
		Fill(O, OX, OY, OX0, OY0, OStep);
		ParallelRows(OY, [&](int j)
		{
			for (int i = 0; i < OX; ++i)
			{
				Vertex& v = O.At(i, j);
				const float x = OX0 + i * OStep, y = OY0 + j * OStep;
				v.H = Carve(x, y, Shape(x, y), v.Water);
			}
		});

		Grid& G = Wd.Inner;
		Fill(G, NX, NY, X0, Y0, Step);
		std::vector<float> H(size_t(NX) * NY);
		ParallelRows(NY, [&](int j)
		{
			for (int i = 0; i < NX; ++i) H[j * NX + i] = Shape(X0 + i * Step, Y0 + j * Step);
		});
		const std::vector<float> Before = H;
		Droplets(G, H, 510000);
		for (size_t k = 0; k < H.size(); ++k)
		{
			const float x = X0 + float(k % NX) * Step, y = Y0 + float(k / NX) * Step;
			// keep dunes, sea floor and beaches crisp
			const float Keep = std::max(DuneMask(x, y), Sm(-35, -10, x - ShoreX(y)));
			H[k] = Mix(H[k], Before[k], Keep);
		}
		Thermal(NX, NY, Step, H, 43.f, 14);

		ParallelRows(NY, [&](int j)
		{
			for (int i = 0; i < NX; ++i)
			{
				Vertex& v = G.At(i, j);
				const float x = X0 + i * Step, y = Y0 + j * Step;
				v.H = Carve(x, y, H[j * NX + i], v.Water);
			}
		});

		// stitch the inner rim exactly onto the coarse far field
		constexpr int Ratio = 8, Feather = 14;
		const int Oi0 = int((X0 - OX0) / OStep), Oj0 = int((Y0 - OY0) / OStep);
		for (int j = 0; j < NY; ++j)
			for (int i = 0; i < NX; ++i)
			{
				const int Edge = std::min({ i, j, NX - 1 - i, NY - 1 - j });
				if (Edge >= Feather) continue;
				const int ci = std::min(i / Ratio, (NX - 1) / Ratio - 1), cj = std::min(j / Ratio, (NY - 1) / Ratio - 1);
				const float fx = float(i - ci * Ratio) / Ratio, fy = float(j - cj * Ratio) / Ratio;
				const float Far = Mix(Mix(O.At(Oi0 + ci, Oj0 + cj).H, O.At(Oi0 + ci + 1, Oj0 + cj).H, fx),
				                      Mix(O.At(Oi0 + ci, Oj0 + cj + 1).H, O.At(Oi0 + ci + 1, Oj0 + cj + 1).H, fx), fy);
				G.At(i, j).H = Mix(Far, G.At(i, j).H, float(Edge) / Feather);
			}

		Weights(G);
		Weights(O);
		return Wd;
	}
}

const World& Get()
{
	static const World W = Build();
	return W;
}
}
