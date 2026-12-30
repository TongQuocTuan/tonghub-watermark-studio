#ifndef BRAND_SPLASH_U8G2_H
#define BRAND_SPLASH_U8G2_H

/*
 * TongHub — U8g2 Monochrome OLED Boot Splash (128x64 & 128x32)
 * Compatible with pure C (C99/C11) and C++17.
 *
 * Uses the 1-bit TongHub Chamfer T XBM bitmap (sharp 45-deg chamfers + accent dot),
 * and the pure-ASCII "TongHub" wordmark — zero missing-glyph boxes on any tiny font.
 */

#include "brand_identity.h"
#include "../assets/tonghub-emblem-xbm.h"
#include "u8g2.h"

#include <stdint.h>
#include <stdio.h>

#ifdef __cplusplus
extern "C" {
#endif

static inline void brand_u8g2_draw_splash_frame(u8g2_t *u8g2,
                                                const char *project_name,
                                                const char *version,
                                                uint8_t progress_pct,
                                                uint8_t use_utf8) {
    volatile const char *sig = brand_binary_signature;
    (void)sig;
    if (!u8g2) return;

    const u8g2_uint_t w = u8g2_GetDisplayWidth(u8g2);
    const u8g2_uint_t h = u8g2_GetDisplayHeight(u8g2);
    const char *brand_txt = use_utf8 ? BRAND_NAME_DISPLAY : BRAND_NAME_ASCII;

    char meta[48];
    snprintf(meta, sizeof(meta), "%s v%s",
             project_name ? project_name : "Node",
             version ? version : "1.0");

    u8g2_ClearBuffer(u8g2);

    if (h <= 32) {
        /* Ultra-compact 128x32 layout: 24x24 emblem left + 2 crisp text lines right */
        u8g2_DrawXBMP(u8g2, 4, 4, BRAND_EMBLEM_24_W, BRAND_EMBLEM_24_H, brand_emblem_24x24_xbm);
        if (use_utf8) {
            u8g2_DrawUTF8(u8g2, 34, 15, brand_txt);
        } else {
            u8g2_DrawStr(u8g2, 34, 15, brand_txt);
        }
        u8g2_DrawStr(u8g2, 34, 28, meta);
    } else {
        /* Standard 128x64 layout: 32x32 emblem left + brand/project right + dot strip bottom */
        u8g2_DrawXBMP(u8g2, 6, 10, BRAND_EMBLEM_32_W, BRAND_EMBLEM_32_H, brand_emblem_32x32_xbm);
        if (use_utf8) {
            u8g2_DrawUTF8(u8g2, 44, 24, brand_txt);
        } else {
            u8g2_DrawStr(u8g2, 44, 24, brand_txt);
        }
        u8g2_DrawHLine(u8g2, 44, 29, (w > 50) ? (w - 50) : 40);
        u8g2_DrawStr(u8g2, 44, 42, meta);

        /* Subtle 12-dot progress strip along bottom */
        const uint8_t total_dots = 12U;
        const uint8_t lit = (uint8_t)(((uint16_t)progress_pct * total_dots) / 100U);
        const u8g2_uint_t start_x = (w > 72) ? (u8g2_uint_t)((w - 72) / 2) : 4;
        for (uint8_t i = 0; i < total_dots; ++i) {
            if (i < lit) {
                u8g2_DrawBox(u8g2, start_x + (u8g2_uint_t)(i * 6), h - 7, 3, 3);
            } else {
                u8g2_DrawPixel(u8g2, start_x + (u8g2_uint_t)(i * 6) + 1, h - 6);
            }
        }
    }

    u8g2_SendBuffer(u8g2);
}

#ifdef __cplusplus
}
#endif

#endif /* BRAND_SPLASH_U8G2_H */
