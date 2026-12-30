#ifndef BRAND_SPLASH_GFX_H
#define BRAND_SPLASH_GFX_H

/*
 * TongHub — LovyanGFX / TFT_eSPI Responsive Boot Splash (C++17)
 *
 * Works with any display object providing:
 *   width(), height(), fillScreen(c), fillRect(x,y,w,h,c),
 *   fillTriangle(x0,y0,x1,y1,x2,y2,c), fillCircle(x,y,r,c),
 *   setTextColor(fg,bg), drawString(str,x,y)
 *
 * Designed for non-blocking parallel startup:
 *   brand::GfxSplash splash(tft, "SmartHUD", "3.2.0", isRound);
 *   splash.begin();
 *   while (!splash.isDone(millis() - t0)) {
 *       wifiOrBlePollStep();
 *       splash.update(millis() - t0);
 *   }
 */

#include "brand_identity.h"
#include <cstdint>
#include <cstdio>

namespace brand {

template <typename GfxT>
class GfxSplash {
public:
    GfxSplash(GfxT &gfx, const char *projectName, const char *version,
              bool isRound = false, uint32_t durationMs = BRAND_SPLASH_MS)
        : gfx_(gfx),
          projectName_(projectName ? projectName : "ESP32-FW"),
          version_(version ? version : "1.0.0"),
          isRound_(isRound),
          durationMs_(durationMs > 0U ? durationMs : BRAND_SPLASH_MS),
          lastLit_(0) {}

    void begin() {
        volatile const char *sig = brand_binary_signature;
        (void)sig;

        const int w = gfx_.width();
        const int h = gfx_.height();
        const int cx = w / 2;
        const int minDim = (w < h) ? w : h;

        gfx_.fillScreen(BRAND_RGB565_BG);
        drawCornerAccents(w, h);

        /* TongHub Chamfer T Emblem above center */
        const int emblemSz = (minDim >= 240) ? 56 : ((minDim >= 160) ? 44 : 32);
        const int emblemY  = (h * 30) / 100;
        drawChamferTEmblem(cx, emblemY, emblemSz);

        /* Wordmark: "TongHub" (ASCII-safe on every embedded font) */
        gfx_.setTextColor(BRAND_RGB565_FG, BRAND_RGB565_BG);
        gfx_.drawString(BRAND_NAME_DISPLAY, cx, emblemY + (emblemSz / 2) + 18);

        /* Dotted divider */
        const int divY = emblemY + (emblemSz / 2) + 34;
        for (int i = -3; i <= 3; ++i) {
            gfx_.fillCircle(cx + i * 8, divY, 1, BRAND_RGB565_DIM);
        }

        /* Project · vVersion */
        char meta[72];
        std::snprintf(meta, sizeof(meta), "%s · v%s", projectName_, version_);
        gfx_.setTextColor(BRAND_RGB565_MUTED, BRAND_RGB565_BG);
        gfx_.drawString(meta, cx, divY + 14);

        /* Initial empty progress dot strip */
        lastLit_ = 0;
        drawProgressDots(0);
    }

    void update(uint32_t elapsedMs) {
        const int dotCount = getDotCount();
        int lit = static_cast<int>((elapsedMs * static_cast<uint32_t>(dotCount)) / durationMs_);
        if (lit > dotCount) lit = dotCount;
        if (lit != lastLit_) {
            drawProgressDots(lit);
            lastLit_ = lit;
        }
    }

    bool isDone(uint32_t elapsedMs) const {
        return elapsedMs >= durationMs_;
    }

private:
    GfxT       &gfx_;
    const char *projectName_;
    const char *version_;
    bool        isRound_;
    uint32_t    durationMs_;
    int         lastLit_;

    int getDotCount() const {
        return (gfx_.width() >= 240) ? 18 : 12;
    }

    void drawChamferTEmblem(int cx, int cy, int sz) {
        const int x0 = cx - sz / 2;
        const int y0 = cy - sz / 2;
        auto sx = [&](int v) { return x0 + (sz * v) / 64; };
        auto sy = [&](int v) { return y0 + (sz * v) / 64; };

        /* 45-deg chamfered solid T: M 14 10 H 38 V 50 L 34 54 H 26 V 22 H 10 V 14 Z */
        /* Top-bar main rect: x=14..38, y=10..22 */
        gfx_.fillRect(sx(14), sy(10), sx(38) - sx(14), sy(22) - sy(10), BRAND_RGB565_FG);
        /* Top-left lower fill rect: x=10..14, y=14..22 */
        gfx_.fillRect(sx(10), sy(14), sx(14) - sx(10), sy(22) - sy(14), BRAND_RGB565_FG);
        /* Top-left 45-deg chamfer triangle */
        gfx_.fillTriangle(sx(10), sy(14), sx(14), sy(10), sx(14), sy(14), BRAND_RGB565_FG);

        /* Vertical stem main rect: x=26..38, y=22..50 */
        gfx_.fillRect(sx(26), sy(22), sx(38) - sx(26), sy(50) - sy(22), BRAND_RGB565_FG);
        /* Bottom-left fill rect: x=26..34, y=50..54 */
        gfx_.fillRect(sx(26), sy(50), sx(34) - sx(26), sy(54) - sy(50), BRAND_RGB565_FG);
        /* Bottom-right 45-deg chamfer triangle */
        gfx_.fillTriangle(sx(34), sy(50), sx(38), sy(50), sx(34), sy(54), BRAND_RGB565_FG);

        /* Signature Signal Orange dot (#F97316) at (48, 16), r=6.2 */
        int r = (sz * 62) / 640;
        if (r < 2) r = 2;
        gfx_.fillCircle(sx(48), sy(16), r, BRAND_RGB565_ACCENT);
    }

    void drawCornerAccents(int w, int h) {
        if (isRound_) {
            /* 4 cardinal micro-dots around circular bezel */
            const int inset = (w * 6) / 100;
            gfx_.fillCircle(w / 2, inset, 2, BRAND_RGB565_DIM);
            gfx_.fillCircle(w / 2, h - inset, 2, BRAND_RGB565_DIM);
            gfx_.fillCircle(inset, h / 2, 2, BRAND_RGB565_DIM);
            gfx_.fillCircle(w - inset, h / 2, 2, BRAND_RGB565_ACCENT);
            return;
        }
        /* Rectangular dot-matrix corner brackets */
        const int m = 10;
        const int step = 5;
        const int corners[4][2] = {{m, m}, {w - m, m}, {m, h - m}, {w - m, h - m}};
        const int dx[4] = {1, -1, 1, -1};
        const int dy[4] = {1, 1, -1, -1};
        for (int c = 0; c < 4; ++c) {
            gfx_.fillCircle(corners[c][0], corners[c][1], 1, BRAND_RGB565_DIM);
            gfx_.fillCircle(corners[c][0] + dx[c] * step, corners[c][1], 1, BRAND_RGB565_DIM);
            gfx_.fillCircle(corners[c][0], corners[c][1] + dy[c] * step, 1, BRAND_RGB565_DIM);
        }
    }

    void drawProgressDots(int lit) {
        const int w = gfx_.width();
        const int h = gfx_.height();
        const int n = getDotCount();
        const int pitch = (w >= 240) ? 7 : 6;
        const int totalW = (n - 1) * pitch;
        const int startX = (w - totalW) / 2;
        const int y = isRound_ ? (h * 82) / 100 : (h * 88) / 100;

        for (int i = 0; i < n; ++i) {
            uint16_t col = BRAND_RGB565_DIM;
            if (i + 1 == lit) {
                col = BRAND_RGB565_ACCENT;
            } else if (i < lit) {
                col = BRAND_RGB565_FG;
            }
            gfx_.fillCircle(startX + i * pitch, y, 1, col);
        }
    }
};

}  // namespace brand

#endif /* BRAND_SPLASH_GFX_H */
