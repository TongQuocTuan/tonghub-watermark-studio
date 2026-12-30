#ifndef BRAND_SPLASH_LVGL_H
#define BRAND_SPLASH_LVGL_H

/*
 * TongHub — LVGL v8 & v9 Drop-in Boot Splash (Tier 1) + Settings About Screen (Tier 2)
 *
 * Features:
 *   - Non-blocking 1800 ms Boot Splash using lv_timer_t (zero added Wi-Fi/BLE boot latency).
 *   - Draws the TongHub Chamfer T Emblem (solid T + Signal Orange #F97316 dot)
 *     using 3 lightweight LVGL objects (zero large image Flash overhead).
 *   - Adapts automatically to rectangular, square, and circular (is_round = true) screens.
 *   - Tier-2 `brand_lvgl_create_about_screen()` for Settings -> About diagnostics panel.
 */

#include "brand_identity.h"
#include "lvgl.h"

#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

#ifdef __cplusplus
extern "C" {
#endif

#if defined(LVGL_VERSION_MAJOR) && (LVGL_VERSION_MAJOR >= 9)
#define BRAND_LV_VER 9
#else
#define BRAND_LV_VER 8
#endif

typedef void (*brand_lvgl_done_cb_t)(void *user_data);

typedef struct {
    const char          *project_name;
    const char          *version;
    const lv_font_t     *font_title;   /* Optional display font for "TongHub" (NULL = default) */
    const lv_font_t     *font_meta;    /* Mono/small font for "<Project> · v<Ver>" (NULL = default) */
    uint32_t             duration_ms;  /* 0 -> defaults to BRAND_SPLASH_MS (1800 ms) */
    bool                 is_round;     /* true for circular 240x240 / 360x360 displays */
    brand_lvgl_done_cb_t on_complete;  /* Called when splash finishes to load main screen */
    void                *user_data;
} brand_lvgl_splash_cfg_t;

/* Internal timer state for non-blocking progress dot animation */
typedef struct {
    lv_obj_t            *dots[20];
    uint8_t              dot_count;
    uint32_t             elapsed_ms;
    uint32_t             duration_ms;
    brand_lvgl_done_cb_t on_complete;
    void                *user_data;
} brand_lvgl_splash_state_t;

static inline void brand_lvgl_draw_emblem(lv_obj_t *parent, lv_coord_t size_px) {
    lv_obj_t *box = lv_obj_create(parent);
    lv_obj_remove_style_all(box);
    lv_obj_set_size(box, size_px, size_px);
    lv_obj_clear_flag(box, LV_OBJ_FLAG_SCROLLABLE);

    /* Top crossbar of Chamfer T */
    lv_obj_t *top_bar = lv_obj_create(box);
    lv_obj_remove_style_all(top_bar);
    lv_obj_set_pos(top_bar, (size_px * 16) / 100, (size_px * 16) / 100);
    lv_obj_set_size(top_bar, (size_px * 44) / 100, (size_px * 19) / 100);
    lv_obj_set_style_bg_color(top_bar, lv_color_hex(BRAND_COLOR_FG_HEX), 0);
    lv_obj_set_style_bg_opa(top_bar, LV_OPA_COVER, 0);
    lv_obj_set_style_radius(top_bar, 2, 0);

    /* Vertical stem of Chamfer T */
    lv_obj_t *stem = lv_obj_create(box);
    lv_obj_remove_style_all(stem);
    lv_obj_set_pos(stem, (size_px * 41) / 100, (size_px * 16) / 100);
    lv_obj_set_size(stem, (size_px * 19) / 100, (size_px * 68) / 100);
    lv_obj_set_style_bg_color(stem, lv_color_hex(BRAND_COLOR_FG_HEX), 0);
    lv_obj_set_style_bg_opa(stem, LV_OPA_COVER, 0);
    lv_obj_set_style_radius(stem, 2, 0);

    /* Signature Signal Orange dot (#F97316) completing the right arm */
    lv_coord_t dot_sz = (size_px * 19) / 100;
    if (dot_sz < 6) dot_sz = 6;
    lv_obj_t *dot = lv_obj_create(box);
    lv_obj_remove_style_all(dot);
    lv_obj_set_pos(dot, (size_px * 66) / 100, (size_px * 16) / 100);
    lv_obj_set_size(dot, dot_sz, dot_sz);
    lv_obj_set_style_bg_color(dot, lv_color_hex(BRAND_COLOR_ACCENT_HEX), 0);
    lv_obj_set_style_bg_opa(dot, LV_OPA_COVER, 0);
    lv_obj_set_style_radius(dot, LV_RADIUS_CIRCLE, 0);
}

static inline void brand_lvgl_splash_timer_cb(lv_timer_t *timer) {
#if BRAND_LV_VER >= 9
    brand_lvgl_splash_state_t *st = (brand_lvgl_splash_state_t *)lv_timer_get_user_data(timer);
#else
    brand_lvgl_splash_state_t *st = (brand_lvgl_splash_state_t *)timer->user_data;
#endif
    if (!st) {
        lv_timer_del(timer);
        return;
    }

    st->elapsed_ms += 90U;
    uint32_t lit = (st->elapsed_ms * st->dot_count) / st->duration_ms;
    if (lit > st->dot_count) lit = st->dot_count;

    for (uint8_t i = 0; i < st->dot_count; ++i) {
        if (!st->dots[i]) continue;
        if (i + 1U == lit) {
            lv_obj_set_style_bg_color(st->dots[i], lv_color_hex(BRAND_COLOR_ACCENT_HEX), 0);
        } else if (i < lit) {
            lv_obj_set_style_bg_color(st->dots[i], lv_color_hex(BRAND_COLOR_FG_HEX), 0);
        } else {
            lv_obj_set_style_bg_color(st->dots[i], lv_color_hex(BRAND_COLOR_BORDER_HEX), 0);
        }
    }

    if (st->elapsed_ms >= st->duration_ms) {
        brand_lvgl_done_cb_t cb = st->on_complete;
        void *ud = st->user_data;
        free(st);
        lv_timer_del(timer);
        if (cb) cb(ud);
    }
}

/* Tier 1: Non-blocking Boot Splash (returns created screen so caller can load it) */
static inline lv_obj_t *brand_lvgl_show_splash(const brand_lvgl_splash_cfg_t *cfg) {
    volatile const char *sig = brand_binary_signature;
    (void)sig;

    lv_obj_t *scr = lv_obj_create(NULL);
    lv_obj_set_style_bg_color(scr, lv_color_hex(BRAND_COLOR_BG_HEX), 0);
    lv_obj_set_style_bg_opa(scr, LV_OPA_COVER, 0);
    lv_obj_clear_flag(scr, LV_OBJ_FLAG_SCROLLABLE);

    lv_coord_t w = lv_disp_get_hor_res(NULL);
    lv_coord_t h = lv_disp_get_ver_res(NULL);
    lv_coord_t min_dim = (w < h) ? w : h;
    lv_coord_t emblem_sz = (min_dim >= 240) ? 56 : ((min_dim >= 160) ? 44 : 34);

    /* Center vertical container */
    lv_obj_t *col = lv_obj_create(scr);
    lv_obj_remove_style_all(col);
    lv_obj_set_size(col, (cfg && cfg->is_round) ? (w * 76) / 100 : (w * 88) / 100, LV_SIZE_CONTENT);
    lv_obj_center(col);
    lv_obj_set_flex_flow(col, LV_FLEX_FLOW_COLUMN);
    lv_obj_set_flex_align(col, LV_FLEX_ALIGN_CENTER, LV_FLEX_ALIGN_CENTER, LV_FLEX_ALIGN_CENTER);
    lv_obj_set_style_pad_row(col, (min_dim >= 240) ? 8 : 5, 0);

    brand_lvgl_draw_emblem(col, emblem_sz);

    /* Wordmark: "TongHub" */
    lv_obj_t *lbl_brand = lv_label_create(col);
    lv_label_set_text(lbl_brand, BRAND_NAME_DISPLAY);
    lv_obj_set_style_text_color(lbl_brand, lv_color_hex(BRAND_COLOR_FG_HEX), 0);
    if (cfg && cfg->font_title) {
        lv_obj_set_style_text_font(lbl_brand, cfg->font_title, 0);
    }

    /* Dotted divider */
    lv_obj_t *lbl_div = lv_label_create(col);
    lv_label_set_text(lbl_div, "\xC2\xB7 \xC2\xB7 \xC2\xB7 \xC2\xB7 \xC2\xB7 \xC2\xB7");
    lv_obj_set_style_text_color(lbl_div, lv_color_hex(BRAND_COLOR_BORDER_HEX), 0);

    /* Project · vVersion */
    char meta[80];
    snprintf(meta, sizeof(meta), "%s \xC2\xB7 v%s",
             (cfg && cfg->project_name) ? cfg->project_name : "ESP32-FW",
             (cfg && cfg->version) ? cfg->version : "1.0.0");
    lv_obj_t *lbl_meta = lv_label_create(col);
    lv_label_set_text(lbl_meta, meta);
    lv_obj_set_style_text_color(lbl_meta, lv_color_hex(BRAND_COLOR_MUTED_HEX), 0);
    if (cfg && cfg->font_meta) {
        lv_obj_set_style_text_font(lbl_meta, cfg->font_meta, 0);
    }

    /* Progress dot strip */
    uint8_t dot_count = (min_dim >= 240) ? 18U : 12U;
    lv_obj_t *strip = lv_obj_create(col);
    lv_obj_remove_style_all(strip);
    lv_obj_set_size(strip, LV_SIZE_CONTENT, LV_SIZE_CONTENT);
    lv_obj_set_style_pad_top(strip, 6, 0);
    lv_obj_set_flex_flow(strip, LV_FLEX_FLOW_ROW);
    lv_obj_set_style_pad_column(strip, 4, 0);

    brand_lvgl_splash_state_t *st = (brand_lvgl_splash_state_t *)calloc(1, sizeof(*st));
    if (st) {
        st->dot_count   = dot_count;
        st->duration_ms = (cfg && cfg->duration_ms > 0U) ? cfg->duration_ms : BRAND_SPLASH_MS;
        st->on_complete = cfg ? cfg->on_complete : NULL;
        st->user_data   = cfg ? cfg->user_data : NULL;
        for (uint8_t i = 0; i < dot_count; ++i) {
            lv_obj_t *d = lv_obj_create(strip);
            lv_obj_remove_style_all(d);
            lv_obj_set_size(d, 4, 4);
            lv_obj_set_style_radius(d, LV_RADIUS_CIRCLE, 0);
            lv_obj_set_style_bg_color(d, lv_color_hex(BRAND_COLOR_BORDER_HEX), 0);
            lv_obj_set_style_bg_opa(d, LV_OPA_COVER, 0);
            st->dots[i] = d;
        }
        lv_timer_create(brand_lvgl_splash_timer_cb, 90U, st);
    }

    lv_scr_load(scr);
    return scr;
}

static inline void brand_lvgl_add_info_row(lv_obj_t *card, const char *k, const char *v) {
    if (!v || !v[0]) return;
    lv_obj_t *row = lv_obj_create(card);
    lv_obj_remove_style_all(row);
    lv_obj_set_width(row, LV_PCT(100));
    lv_obj_set_height(row, LV_SIZE_CONTENT);
    lv_obj_set_flex_flow(row, LV_FLEX_FLOW_ROW);
    lv_obj_set_flex_align(row, LV_FLEX_ALIGN_SPACE_BETWEEN, LV_FLEX_ALIGN_CENTER, LV_FLEX_ALIGN_CENTER);
    lv_obj_set_style_pad_ver(row, 4, 0);

    lv_obj_t *lk = lv_label_create(row);
    lv_label_set_text(lk, k);
    lv_obj_set_style_text_color(lk, lv_color_hex(BRAND_COLOR_MUTED_HEX), 0);

    lv_obj_t *lv = lv_label_create(row);
    lv_label_set_text(lv, v);
    lv_obj_set_style_text_color(lv, lv_color_hex(BRAND_COLOR_FG_HEX), 0);
}

/* Tier 2: Rich Settings -> About / Thông tin hệ thống screen */
static inline lv_obj_t *brand_lvgl_create_about_screen(lv_obj_t *parent,
                                                       const brand_about_info_t *info) {
    lv_obj_t *root = lv_obj_create(parent);
    lv_obj_remove_style_all(root);
    lv_obj_set_size(root, LV_PCT(100), LV_PCT(100));
    lv_obj_set_style_bg_color(root, lv_color_hex(BRAND_COLOR_BG_HEX), 0);
    lv_obj_set_style_bg_opa(root, LV_OPA_COVER, 0);
    lv_obj_set_style_pad_all(root, 12, 0);
    lv_obj_set_flex_flow(root, LV_FLEX_FLOW_COLUMN);
    lv_obj_set_style_pad_row(root, 10, 0);

    /* Identity Header Card */
    lv_obj_t *hdr = lv_obj_create(root);
    lv_obj_remove_style_all(hdr);
    lv_obj_set_width(hdr, LV_PCT(100));
    lv_obj_set_height(hdr, LV_SIZE_CONTENT);
    lv_obj_set_style_bg_color(hdr, lv_color_hex(BRAND_COLOR_SURFACE_HEX), 0);
    lv_obj_set_style_bg_opa(hdr, LV_OPA_COVER, 0);
    lv_obj_set_style_border_color(hdr, lv_color_hex(BRAND_COLOR_BORDER_HEX), 0);
    lv_obj_set_style_border_width(hdr, 1, 0);
    lv_obj_set_style_radius(hdr, 12, 0);
    lv_obj_set_style_pad_all(hdr, 10, 0);
    lv_obj_set_flex_flow(hdr, LV_FLEX_FLOW_ROW);
    lv_obj_set_flex_align(hdr, LV_FLEX_ALIGN_START, LV_FLEX_ALIGN_CENTER, LV_FLEX_ALIGN_CENTER);
    lv_obj_set_style_pad_column(hdr, 10, 0);

    brand_lvgl_draw_emblem(hdr, 40);

    lv_obj_t *txt = lv_obj_create(hdr);
    lv_obj_remove_style_all(txt);
    lv_obj_set_size(txt, LV_SIZE_CONTENT, LV_SIZE_CONTENT);
    lv_obj_set_flex_flow(txt, LV_FLEX_FLOW_COLUMN);
    lv_obj_set_style_pad_row(txt, 2, 0);

    lv_obj_t *t1 = lv_label_create(txt);
    lv_label_set_text(t1, BRAND_NAME_DISPLAY);
    lv_obj_set_style_text_color(t1, lv_color_hex(BRAND_COLOR_FG_HEX), 0);

    char sub[80];
    snprintf(sub, sizeof(sub), "%s · v%s",
             (info && info->project_name) ? info->project_name : "ESP32-FW",
             (info && info->version) ? info->version : "1.0.0");
    lv_obj_t *t2 = lv_label_create(txt);
    lv_label_set_text(t2, sub);
    lv_obj_set_style_text_color(t2, lv_color_hex(BRAND_COLOR_MUTED_HEX), 0);

    /* Diagnostics Card */
    lv_obj_t *diag = lv_obj_create(root);
    lv_obj_remove_style_all(diag);
    lv_obj_set_width(diag, LV_PCT(100));
    lv_obj_set_height(diag, LV_SIZE_CONTENT);
    lv_obj_set_style_bg_color(diag, lv_color_hex(BRAND_COLOR_SURFACE_HEX), 0);
    lv_obj_set_style_bg_opa(diag, LV_OPA_COVER, 0);
    lv_obj_set_style_border_color(diag, lv_color_hex(BRAND_COLOR_BORDER_HEX), 0);
    lv_obj_set_style_border_width(diag, 1, 0);
    lv_obj_set_style_radius(diag, 12, 0);
    lv_obj_set_style_pad_all(diag, 10, 0);
    lv_obj_set_flex_flow(diag, LV_FLEX_FLOW_COLUMN);

    char build_str[64];
    snprintf(build_str, sizeof(build_str), "%s (%s)", BRAND_BUILD_DATE, BRAND_GIT_SHA);
    brand_lvgl_add_info_row(diag, "Build", build_str);
    if (info) {
        brand_lvgl_add_info_row(diag, "Chip", info->chip_model);
        brand_lvgl_add_info_row(diag, "Memory", info->flash_info);
        if (info->free_heap_kb > 0U) {
            char heap_s[32];
            snprintf(heap_s, sizeof(heap_s), "%lu KB", (unsigned long)info->free_heap_kb);
            brand_lvgl_add_info_row(diag, "Free Heap", heap_s);
        }
        if (info->uptime_sec > 0U) {
            char up_s[32];
            snprintf(up_s, sizeof(up_s), "%luh %02lum",
                     (unsigned long)(info->uptime_sec / 3600U),
                     (unsigned long)((info->uptime_sec % 3600U) / 60U));
            brand_lvgl_add_info_row(diag, "Uptime", up_s);
        }
        brand_lvgl_add_info_row(diag, "Network", info->net_info);
        brand_lvgl_add_info_row(diag, "License", info->license_note);
    }

    return root;
}

#ifdef __cplusplus
}
#endif

#endif /* BRAND_SPLASH_LVGL_H */
