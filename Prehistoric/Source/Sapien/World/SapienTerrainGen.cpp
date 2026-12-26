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

	// rainforest river: central lowlands -> north coast
	const R ForestCtrl[] = {
		{ -330,  815, 11.5f, 2.0f, 14, 0.30f, 0.8f },
		{ -215,  925,  9.5f, 3.2f, 30, 0.14f, 1.1f },
		{  -60, 1035,  7.6f, 4.2f, 48, 0.09f, 1.3f },
		{   45, 1190,  6.0f, 5.0f, 60, 0.08f, 1.4f },
		{  -10, 1340,  4.4f, 5.5f, 55, 0.08f, 1.4f },
		{  105, 1480,  2.6f, 6.5f, 45, 0.09f, 1.5f },
		{  130, 1620,  1.0f, 8.0f, 32, 0.10f, 1.6f },
		{  175, 1745,  0.0f, 14.f, 14, 0.10f, 1.8f },
		{  200, 1860,  0.0f, 22.f, 18, 0.08f, 2.4f },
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
		static const std::vector<R> Woods = Spline(ForestCtrl, int(sizeof(ForestCtrl) / sizeof(R)));
		return Which == 2 ? Woods : Which ? North : Main;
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

	// west, north and south shores (the east shore is ShoreX)
	float OtherShores(float x, float y)
	{
		const float W = x - (-1760.f + 55.f * Fbm(y * .004f, 7.3f, 4, 1201) + 24.f * Fbm(y * .017f, 1.1f, 3, 1202)
		                     + 150.f * std::exp(-((y + 60.f) * (y + 60.f)) / (55.f * 55.f)));            // fjord in the snow country
		const float N = 1745.f + 60.f * Fbm(x * .004f, 2.9f, 4, 1203) + 22.f * Fbm(x * .019f, 5.1f, 3, 1204)
		                - 190.f * std::exp(-((x + 640.f) * (x + 640.f)) / (90.f * 90.f)) - y;            // northern bay
		const float S = y - (-590.f + 34.f * Fbm(x * .006f, 8.2f, 4, 1205) + 16.f * Fbm(x * .023f, 3.3f, 3, 1206)
		                     + 130.f * std::exp(-((x + 940.f) * (x + 940.f)) / (80.f * 80.f)));
		float d = SMin(W, N, 260.f);
		d = SMin(d, S, 120.f);
		// round the corners and break the outline into capes and bays
		const float ax = std::fabs(x + 600.f) / 1250.f, ay = std::fabs(y - 600.f) / 1285.f;
		const float Round = (1.f - std::pow(std::pow(ax, 4.6f) + std::pow(ay, 4.6f), 1.f / 4.6f)) * 1150.f;
		d = SMin(d, Round + 40.f, 140.f);
		auto Bay = [&](float bx, float by, float r) { return std::hypot(x - bx, y - by) - r + 45.f * Fbm(x * .012f, y * .012f, 3, 1210); };
		d = SMin(d, Bay(-1820.f, 560.f, 190.f), 90.f);   // bight between desert and snow
		d = SMin(d, Bay(-30.f, 1860.f, 170.f), 80.f);
		d = SMin(d, Bay(-1620.f, 1640.f, 150.f), 90.f);
		return d + 62.f * Fbm(x * .0032f, y * .0032f, 4, 1211) * Sm(-650.f, -350.f, -x);
	}
	float Land(float x, float y) { return SMin(OtherShores(x, y), ShoreX(y) - x, 180.f); }

	Climate Regions(float x, float y)
	{
		const float wx = x + 90.f * Fbm(x * .004f, y * .004f, 3, 1301) + 20.f * Fbm(x * .02f, y * .02f, 2, 1303);
		const float wy = y + 90.f * Fbm(x * .004f + 3.f, y * .004f, 3, 1302) + 20.f * Fbm(x * .02f, y * .02f + 7.f, 2, 1304);
		Climate c;
		c.Snow = (1.f - Sm(-800.f, -580.f, wx)) * (1.f - Sm(500.f, 720.f, wy));
		c.Desert = (1.f - Sm(-740.f, -500.f, wx)) * Sm(520.f, 740.f, wy);
		c.Rainforest = Sm(-520.f, -320.f, wx) * Sm(520.f, 700.f, wy);
		return c;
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
				const float Spur = 0.62f + 0.55f * Ridged(sx * 0.02f, sy * 0.02f, 4, 505);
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

		const Climate Cl = Regions(x, y);
		// south-west: a second, colder mountain system
		if (Cl.Snow > 0.f)
		{
			static const P3 A[] = { {-1660,-190,45},{-1480,40,112},{-1330,-70,66},{-1150,120,128},{-990,40,70},{-860,160,38},{-720,120,6} };
			static const P3 B[] = { {-1600,-430,30},{-1420,-330,78},{-1220,-420,52},{-1050,-300,86},{-880,-360,44},{-700,-300,10} };
			static const P3 C[] = { {-1650,330,30},{-1450,420,82},{-1290,350,48},{-1100,470,66},{-950,400,28},{-800,460,4} };
			const float sx = x + 40.f * Fbm(x * 0.011f, y * 0.011f, 4, 1401), sy = y + 40.f * Fbm(x * 0.011f + 4.f, y * 0.011f, 4, 1402);
			auto Peak = [&](const P3* P, int N, float Wd)
			{
				float Cr; const float d = Poly(P, N, sx, sy, Cr);
				const float t = Clamp01(1.f - d / Wd);
				return Cr * std::pow(t, 1.7f) * Mix(0.5f + 0.75f * Ridged(sx * 0.013f, sy * 0.013f, 4, 1403), 1.0f, 0.3f * t);
			};
			h += Cl.Snow * SMax(SMax(Peak(A, 7, 170.f), Peak(B, 6, 140.f), 8.f), Peak(C, 6, 130.f), 8.f);
		}
		// north-west: low red plateau country with buttes, slot canyons and a dune sea
		if (Cl.Desert > 0.f)
		{
			float Flat = 14.f + 7.f * Fbm(x * .0045f, y * .0045f, 4, 1501) + 0.8f * Fbm(x * .03f, y * .03f, 3, 1502);
			static const float Butte[][4] = { {-1520,800,75,30},{-1390,930,34,22},{-1080,780,58,19},{-900,1010,90,26},{-760,940,30,16},
				{-1600,1180,48,24},{-870,1420,62,34},{-1020,1560,28,20},{-1480,1560,80,18},{-720,1270,40,13},{-1150,990,18,24} };
			for (const auto& B : Butte)
			{
				const float r = std::hypot(wx - B[0], (wy - B[1]) * 1.2f) * (1.f + 0.45f * Fbm(x * .022f, y * .022f, 3, 1503)) / B[2];
				if (r < 1.8f)
				{
					const float Cap = 1.f - Sm(0.72f, 0.92f, r), Apron = 1.f - Sm(0.8f, 1.8f, r);
					Flat += B[3] * (0.72f * Cap + 0.28f * Apron * Apron);
				}
			}
			static const P3 Slot[] = { {-1640,1010,0},{-1450,1080,9},{-1250,1020,12},{-1060,1120,10},{-930,1240,12},{-760,1180,4},{-620,1210,0} };
			float Depth; const float ds = Poly(Slot, 7, x + 28.f * Fbm(x * .015f, y * .015f, 3, 1504), y + 28.f * Fbm(x * .015f + 2.f, y * .015f, 3, 1505), Depth);
			if (ds < 45.f) Flat -= Depth * (1.f - Sm(8.f, 34.f, ds + 5.f * Ridged(x * .05f, y * .05f, 3, 1506)));
			const float Erg = 1.f - Sm(170.f, 330.f, std::hypot(x + 1310.f, (y - 1390.f) * 1.4f) + 60.f * Fbm(x * .01f, y * .01f, 3, 1507));
			if (Erg > 0.f)
			{
				const float ph = (x * 0.8f + y * 0.45f + 30.f * Fbm(x * .011f, y * .011f, 3, 1508)) / 52.f;
				const float f = ph - std::floor(ph);
				const float prof = f < 0.74f ? Sm(0, 0.74f, f) : 1.f - Sm(0.72f, 1.0f, f);
				Flat = Mix(Flat, 11.f + (5.f + 3.f * Fbm(x * .008f, y * .008f, 2, 1509)) * prof, Erg);
			}
			h = Mix(h, Flat, Cl.Desert);
		}
		// north-east: rolling rainforest ridges and hollows
		if (Cl.Rainforest > 0.f)
		{
			h += Cl.Rainforest * (7.f + 15.f * Ridged(x * .0036f, y * .0036f, 4, 1601) + 5.f * Fbm(x * .014f, y * .014f, 3, 1602));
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
			static const float Isl[][4] = { {538,-112,36,13}, {572,-52,17,6}, {532,82,25,9}, {556,104,11,4}, {-1830,640,40,18}, {-1800,1420,26,11}, {-1180,-690,34,16}, {-250,-668,22,9}, {330,1830,42,15}, {-1100,1830,30,10}, {560,1150,28,13}, {548,268,24,10}, {578,238,12,5}, {534,-372,34,12}, {566,-452,16,7} };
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

		// shoreline on the other three sides: beaches in places, sea cliffs elsewhere
		{
			const float d = OtherShores(x, y);
			if (d < 0.f) h = -std::min(12.f, 0.3f - d * 0.085f) + 0.8f * Fbm(x * .03f, y * .03f, 3, 1701) * Clamp01(-d / 30.f);
			else if (d < 130.f)
			{
				const float Cliff = Sm(-0.05f, 0.3f, Fbm(x * .006f, y * .006f, 3, 1702));
				const float Reach = Mix(130.f, 22.f, Cliff);
				const float Beach = 0.15f + 0.045f * d;
				h = Mix(std::min(h, Beach), h, Sm(Mix(14.f, 1.f, Cliff), Reach, d));
			}
		}

		h += Fbm(x * 0.07f, y * 0.07f, 2, 909) * (0.30f * High + 0.22f * Temp + 0.07f);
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
					const int Nb[8] = { k - 1, k + 1, k - W, k + W, k - W - 1, k - W + 1, k + W - 1, k + W + 1 };
					for (int e = 0; e < 8; ++e)
					{
						const float df = H[k] - H[Nb[e]];
						const float Lim = e < 4 ? Max : Max * 1.41421f;
						if (df > Lim) { const float mv = (df - Lim) * 0.06f; Dl[k] -= mv; Dl[Nb[e]] += mv; }
					}
				}
			for (size_t k = 0; k < H.size(); ++k) H[k] += Dl[k];
		}
	}

	// Removes single-cell spikes and pits on slopes without shrinking ridges (Taubin's two-pass filter).
	void Fair(int W, int D, float Cell, std::vector<float>& H, int Iters)
	{
		std::vector<float> Src(H.size());
		for (int it = 0; it < Iters * 2; ++it)
		{
			const float Gain = (it & 1) ? -0.53f : 0.50f;
			Src = H;
			ParallelRows(D - 2, [&](int r)
			{
				const int j = r + 1;
				for (int i = 1; i < W - 1; ++i)
				{
					const int k = j * W + i;
					const float Avg = (2.f * (Src[k - 1] + Src[k + 1] + Src[k - W] + Src[k + W])
						+ Src[k - W - 1] + Src[k - W + 1] + Src[k + W - 1] + Src[k + W + 1]) / 12.f;
					const float gx = (Src[k + 1] - Src[k - 1]) / (2.f * Cell), gy = (Src[k + W] - Src[k - W]) / (2.f * Cell);
					const float Steep = Sm(0.25f, 0.6f, std::hypot(gx, gy) + std::fabs(Avg - Src[k]) / Cell);
					H[k] = Src[k] + Gain * Steep * (Avg - Src[k]);
				}
			});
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
		const float Ld = Land(x, y);
		for (int Which = 0; Which < 3; ++Which)
		{
			// the northern rivers only exist in the north
			if (Which == 1 && (y < 200.f || y > 640.f)) continue;
			if (Which == 2 && (y < 740.f || x < -420.f || x > 330.f)) continue;
		const RiverHit Rv = NearestRiver(x, y, Which);
		const R& p = Rv.p;
		// uneven banks: natural pools, narrows and point bars
		const float d = Rv.d * (1.f + 0.28f * Fbm(x * .06f, y * .06f, 3, 921) + 0.42f * Fbm(x * .018f, y * .018f, 2, 924));
		if (x > (Which == 1 ? -505.f : -455.f) && d < p.hw + p.fp + 90.f)
		{
			const float Fade = Which == 2 ? Sm(790, 840, y) : Which ? Sm(-505, -480, x) * Sm(200, 240, y) * (1.f - Sm(580, 640, y)) : Sm(-455, -430, x);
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
			if (Ld > 14.f && d >= p.hw * 0.92f && d < p.hw + p.fp + 4.f)
			{
				const float Lip = p.wl + 0.45f;
				const float w = 1.f - Sm(p.hw + p.fp, p.hw + p.fp + 4.f, d);
				c = std::max(c, Mix(c, Lip, w * Sm(p.hw * 0.92f, p.hw * 1.15f, d)));
			}
			h = Mix(h, c, Fade);
			if (d < p.hw + 1.2f && Ld > -6.f && h < p.wl) Water = p.wl;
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
		// lakes of the new quarters: rainforest tarns, a desert oasis and a mountain lake
		static const LakeDef Wild[] = { {-190,1420,48,36,0,3.f}, {265,1010,30,38,0,2.5f}, {-1270,1175,36,26,0,2.f}, {-1215,235,62,44,0,5.f} };
		static const float WildWl[] = { Shape(-190,1420) - 3.f, Shape(265,1010) - 3.f, Shape(-1270,1175) - 2.f, Shape(-1215,235) - 3.f };
		for (int k = 0; k < 4; ++k)
		{
			const LakeDef& L = Wild[k];
			const float E = LakeShape(L, x, y);
			if (E >= 1.9f) continue;
			const float Wl = std::max(1.2f, WildWl[k]);
			if (E < 1.f) { h = std::min(h, Wl - 0.25f - L.depth * (1.f - E * E)); Water = Wl; }
			else h = Mix(h, Wl + 0.4f + (E - 1.f) * 2.f, 1.f - Sm(1.25f, 1.9f, E));
		}
		if (std::hypot(x - GeyX, y - GeyY) < 6.5f) { const float z = Regional(GeyX) + 5.4f; if (h < z) Water = z; }

		if (Water == NoWater && h < 0.f && Ld < 30.f) Water = 0.f;
		if (Ld < -6.f && Natural < 0.f) Water = 0.f;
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

				const float d = -Land(x, y);
				const Climate Cl = Regions(x, y);
				const float Beach = Sm(-42, -18, d + 12 * n1) * (1 - Sm(2.6f, 4.2f, h + n1));
				const float Desert = Sm(0.02f, 0.5f, DuneMask(x, y));
				const float Dry = Sm(230, 320, x + 45 * n2 + 20 * n1) * Sm(-60, 90, -y + 60 * n2) * 0.9f;
				v.Sand = Clamp01(std::max({ Beach, Desert, Dry, d > 0 && h < 1.2f ? 1.f : 0.f }));
				if (std::hypot(x - GeyX, y - GeyY) < 30.f) v.Sand = std::max(v.Sand, 0.8f * (1 - Sm(16, 30, std::hypot(x - GeyX, y - GeyY) + 6 * n1)));

				// new quarters
				const float Flatish = 1.f - Sm(34.f, 48.f, Slope + 6.f * n1 - 5.f * Cav);
				const float Dry2 = Cl.Desert * (1.f - Sm(0.6f, 1.8f, Wet * 2.f));
				v.Snow = std::max(v.Snow, Cl.Snow * Flatish * Sm(-0.55f, 0.05f, n2 + 0.5f * n1 + 0.12f * Cav + h * 0.008f) * Sm(1.5f, 4.f, h));
				v.Snow *= 1.f - Cl.Desert;
				v.Sand = std::max(v.Sand, Dry2 * Sm(-0.6f, 0.1f, n2 + 0.3f * n1) * (1.f - v.Rock));
				v.Rock = std::max(v.Rock, Cl.Desert * Sm(17.f, 30.f, Slope + 5.f * n1));
				v.Desert = Cl.Desert;

				const float Wood = Sm(-0.08f, 0.28f, Fbm(x * .014f, y * .014f, 4, 1003) + 0.12f * n1 + 0.06f * Cav);
				const float Band = Sm(-250, -150, x) * (1 - Sm(120, 240, x + 30 * n2));
				v.Forest = Wood * std::max(Band, 0.6f * (1 - Sm(20, 34, h)) * (1 - Sm(-250, -150, x))) * (1 - v.Sand);
				const float Dense = Sm(-0.42f, 0.0f, Fbm(x * .011f, y * .011f, 4, 1005) + 0.1f * n1);
				v.Forest = std::max(v.Forest, Cl.Rainforest * Dense * (1.f - v.Sand) * Sm(1.0f, 2.5f, h));
				v.Forest = std::max(v.Forest, Cl.Snow * Sm(-0.1f, 0.25f, n2 + 0.2f * n1) * (1.f - Sm(55.f, 72.f, h)) * Sm(1.5f, 3.f, h));
				v.Forest *= 1.f - Cl.Desert;
			}
		});
	}

	// ---------------------------------------------------------------- camps and trails

	// Height, slope and surface at the nearest grid point, for choosing camp sites.
	bool Site(const Grid& G, float x, float y, float Radius, float& Range, float& Mean)
	{
		float Lo = 1e9f, Hi = -1e9f, Sum = 0.f; int N = 0;
		for (float oy = -Radius; oy <= Radius; oy += 2.f)
			for (float ox = -Radius; ox <= Radius; ox += 2.f)
			{
				const int i = int((x + ox - G.MinX) / G.Cell + 0.5f), j = int((y + oy - G.MinY) / G.Cell + 0.5f);
				if (i < 1 || j < 1 || i >= G.W - 1 || j >= G.D - 1) return false;
				const Vertex& v = G.At(i, j);
				if (v.Water > NoWater || v.H < 0.6f) return false;
				Lo = std::min(Lo, v.H); Hi = std::max(Hi, v.H); Sum += v.H; ++N;
			}
		Range = Hi - Lo; Mean = Sum / N;
		return true;
	}

	float Height(const Grid& G, float x, float y)
	{
		const int i = std::min(std::max(int((x - G.MinX) / G.Cell + 0.5f), 0), G.W - 1);
		const int j = std::min(std::max(int((y - G.MinY) / G.Cell + 0.5f), 0), G.D - 1);
		return G.At(i, j).H;
	}

	// The best site within Reach of (cx, cy). The open side of the camp faces downhill, or the sea.
	Camp FindCamp(const Grid& G, ECamp Kind, float cx, float cy, float Reach)
	{
		Camp Best{ Kind, cx, cy, 0.f };
		float BestScore = 1e9f;
		for (float y = cy - Reach; y <= cy + Reach; y += 4.f)
			for (float x = cx - Reach; x <= cx + Reach; x += 4.f)
			{
				float Range, Mean;
				if (!Site(G, x, y, 8.f, Range, Mean)) continue;
				float Score = Range + 0.004f * std::hypot(x - cx, y - cy);
				float Yaw = 0.f;
				if (Kind == ECamp::Beach)
				{
					// on the sand a few metres above the tide line
					const float d = -Land(x, y);
					if (d > -14.f || d < -45.f || Mean > 3.5f) continue;
					Score += 0.02f * std::fabs(d + 24.f);
				}
				else
				{
					// downhill direction, and for a cave mouth the steepest rise behind
					float Low = 1e9f, Rise = 0.f;
					for (int a = 0; a < 16; ++a)
					{
						const float t = a * 0.3926991f;
						const float h = Height(G, x + 18.f * std::cos(t), y + 18.f * std::sin(t));
						if (h < Low) { Low = h; Yaw = a * 22.5f; }
						Rise = std::max(Rise, h - Mean);
					}
					if (Kind == ECamp::Cave) Score -= 0.35f * std::min(Rise, 14.f);
				}
				if (Score < BestScore) { BestScore = Score; Best = { Kind, x, y, Yaw }; }
			}
		if (Kind == ECamp::Beach) Best.Yaw = 0.f; // the sea is to the east
		return Best;
	}

	void Level(Grid& G, const Camp& C, float Inner, float Outer)
	{
		float Range, Mean;
		if (!Site(G, C.X, C.Y, 5.f, Range, Mean)) return;
		for (int j = 0; j < G.D; ++j)
			for (int i = 0; i < G.W; ++i)
			{
				const float d = std::hypot(G.MinX + i * G.Cell - C.X, G.MinY + j * G.Cell - C.Y);
				Vertex& v = G.At(i, j);
				if (d < Outer && v.Water <= NoWater) v.H = Mix(v.H, Mean, 0.85f * (1.f - Sm(Inner, Outer, d)));
			}
	}

	// The first camp goes on the flattest dry ground near the spawn point, so nothing hangs over a bank.
	Camp HomeCamp(const Grid& G)
	{
		float Bx = -3.5f, By = 0.f, Best = 1e9f;
		for (float cx = -18.f; cx <= 12.f; cx += 1.f)
			for (float cy = -15.f; cy <= 15.f; cy += 1.f)
			{
				if (std::hypot(cx, cy) < 3.5f) continue;
				float Lo = 1e9f, Hi = -1e9f;
				for (float ox = -1.5f; ox <= 1.5f; ox += 0.75f)
					for (float oy = -3.f; oy <= 1.5f; oy += 0.75f)
					{
						const float z = Height(G, cx + ox, cy + oy);
						Lo = std::min(Lo, z); Hi = std::max(Hi, z);
					}
				const float Score = (Hi - Lo) + 0.01f * std::hypot(cx, cy);
				if (Score < Best && G.At(int((cx - G.MinX) / G.Cell + 0.5f), int((cy - G.MinY) / G.Cell + 0.5f)).Water <= NoWater)
				{
					Best = Score; Bx = cx; By = cy;
				}
			}
		return { ECamp::Home, Bx, By - 2.2f, 90.f };
	}

	void PlaceCamps(World& Wd)
	{
		Grid& G = Wd.Inner;
		Wd.Camps = {
			FindCamp(G, ECamp::Forest,   -40.f,  -120.f,  70.f),
			FindCamp(G, ECamp::Cave,    -150.f,   -60.f,  80.f),
			FindCamp(G, ECamp::Beach,    415.f,    60.f, 130.f),
			FindCamp(G, ECamp::Highland, -900.f,  120.f, 140.f),
		};
		for (const Camp& C : Wd.Camps) Level(G, C, 9.f, 18.f);
		Wd.Camps.insert(Wd.Camps.begin(), HomeCamp(G));
	}

	// Beaten earth: a trodden floor round each camp and one winding path leading away from it.
	void Trails(World& Wd)
	{
		Grid& G = Wd.Inner;
		auto Stamp = [&](float x, float y, float Radius, float Strength)
		{
			const int ci = int((x - G.MinX) / G.Cell), cj = int((y - G.MinY) / G.Cell), R = int(Radius / G.Cell) + 2;
			for (int j = std::max(0, cj - R); j <= std::min(G.D - 1, cj + R); ++j)
				for (int i = std::max(0, ci - R); i <= std::min(G.W - 1, ci + R); ++i)
				{
					Vertex& v = G.At(i, j);
					const float px = G.MinX + i * G.Cell, py = G.MinY + j * G.Cell;
					const float d = std::hypot(px - x, py - y) + 1.2f * Fbm(px * .25f, py * .25f, 2, 1801);
					if (v.Water <= NoWater) v.Trail = std::max(v.Trail, Strength * (1.f - Sm(Radius * 0.55f, Radius, d)));
				}
		};
		for (size_t c = 0; c < Wd.Camps.size(); ++c)
		{
			const Camp& C = Wd.Camps[c];
			Stamp(C.X, C.Y, 8.f, 1.f);
			const float a = C.Yaw * 0.0174533f, dx = std::cos(a), dy = std::sin(a);
			const float Length = C.Kind == ECamp::Beach ? 40.f : 70.f;
			for (float t = 6.f; t < Length; t += 1.f)
			{
				const float Bend = 9.f * Fbm(t * 0.035f, float(c) * 3.7f, 2, 1802);
				Stamp(C.X + dx * t - dy * Bend, C.Y + dy * t + dx * Bend, 1.9f, 0.9f * (1.f - Sm(Length * 0.6f, Length, t)));
			}
		}
		// the shore path: a leading line from the beach camp along the sand, both ways
		for (const Camp& C : Wd.Camps)
		{
			if (C.Kind != ECamp::Beach) continue;
			const float Off = C.X - ShoreX(C.Y);
			for (float t = -110.f; t <= 110.f; t += 1.f)
				Stamp(ShoreX(C.Y + t) + Off - 2.f, C.Y + t, 1.7f, 0.75f * (1.f - Sm(70.f, 110.f, std::fabs(t))));
		}
	}

	// The water surface spread a few cells past the shore, so the material knows the depth everywhere under water.
	void Levels(Grid& G)
	{
		for (Vertex& v : G.V) v.Level = v.Water;
		for (int Pass = 0; Pass < 3; ++Pass)
		{
			std::vector<float> Src(G.V.size());
			for (size_t k = 0; k < Src.size(); ++k) Src[k] = G.V[k].Level;
			for (int j = 1; j < G.D - 1; ++j)
				for (int i = 1; i < G.W - 1; ++i)
				{
					const size_t k = size_t(j) * G.W + i;
					if (Src[k] > NoWater) continue;
					G.V[k].Level = std::max({ Src[k - 1], Src[k + 1], Src[k - G.W], Src[k + G.W] });
				}
		}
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
		Droplets(G, H, 1000000);
		for (size_t k = 0; k < H.size(); ++k)
		{
			const float x = X0 + float(k % NX) * Step, y = Y0 + float(k / NX) * Step;
			// keep dunes, sea floor and beaches crisp
			const float Keep = std::max(DuneMask(x, y), Sm(-35, -10, -Land(x, y)));
			H[k] = Mix(H[k], Before[k], Keep);
		}
		Thermal(NX, NY, Step, H, 43.f, 14);
		Fair(NX, NY, Step, H, 4);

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
		constexpr int Ratio = int(OStep / Step), Feather = 24;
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

		// relax the ground where it meets water, so shorelines curve instead of zig-zagging along the grid
		for (Grid* Gr : { &G, &O })
		{
			for (int It = 0; It < 4; ++It)
			{
				std::vector<float> Src(Gr->V.size());
				for (size_t k = 0; k < Src.size(); ++k) Src[k] = Gr->V[k].H;
				for (int j = 2; j < Gr->D - 2; ++j)
					for (int i = 2; i < Gr->W - 2; ++i)
					{
						float Level = NoWater;
						for (int oy = -2; oy <= 2; ++oy)
							for (int ox = -2; ox <= 2; ++ox) Level = std::max(Level, Gr->At(i + ox, j + oy).Water);
						const size_t k = size_t(j) * Gr->W + i;
						if (Level == NoWater || std::fabs(Src[k] - Level) > 1.2f) continue;
						float Sum = 0.f;
						for (int oy = -1; oy <= 1; ++oy)
							for (int ox = -1; ox <= 1; ++ox) Sum += Src[k + oy * Gr->W + ox] * (ox ? 1.f : 2.f) * (oy ? 1.f : 2.f);
						Gr->At(i, j).H = Sum / 16.f;
					}
			}
		}

		PlaceCamps(Wd);
		Weights(G);
		Weights(O);
		Trails(Wd);
		Levels(G);
		Levels(O);
		return Wd;
	}
}

Climate ClimateAt(float x, float y) { return Regions(x, y); }
float LandDistance(float x, float y) { return Land(x, y); }

const World& Get()
{
	static const World W = Build();
	return W;
}
}
