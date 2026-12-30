#ifndef BRAND_IDENTITY_H
#define BRAND_IDENTITY_H

/*
 * TongHub — Personal Firmware & Embedded Identity Header
 * Compatible with pure C (C99/C11) and C++17 across ESP-IDF, PlatformIO, Arduino.
 *
 * Emblem (Chamfer T):
 *   - 45-deg chamfered solid T (#FFFFFF / RGB565: 0xFFFF)
 *   - Signal Orange accent dot (#F97316 / RGB565: 0xFB82)
 */

#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

/* ---- Canonical Identity Constants (Unified Display & ASCII) ---- */
#define BRAND_NAME_DISPLAY      "TongHub"
#define BRAND_NAME_ASCII        "TongHub"
#define BRAND_BLE_MANUFACTURER  "TongHub"
#define BRAND_USB_MANUFACTURER  "TongHub"
#define BRAND_SPLASH_MS         1800U

/* ---- Signature Palette Tokens ---- */
#define BRAND_COLOR_BG_HEX         0x000000UL
#define BRAND_COLOR_SURFACE_HEX    0x0E0E11UL
#define BRAND_COLOR_BORDER_HEX     0x27272AUL
#define BRAND_COLOR_FG_HEX         0xFFFFFFUL
#define BRAND_COLOR_MUTED_HEX      0xA1A1AAUL
#define BRAND_COLOR_ACCENT_HEX     0xF97316UL /* Signal Orange */
#define BRAND_COLOR_ORANGE_HEX     0xF97316UL

/* Precomputed RGB565 constants for TFT / LovyanGFX / TFT_eSPI */
#define BRAND_RGB565_BG            0x0000U
#define BRAND_RGB565_FG            0xFFFFU
#define BRAND_RGB565_MUTED         0xA514U
#define BRAND_RGB565_DIM           0x2945U
#define BRAND_RGB565_ACCENT        0xFB82U /* Signal Orange #F97316 */
#define BRAND_RGB565_ORANGE        0xFB82U

/* ---- Build Metadata (override via -DBRAND_GIT_SHA=\"abc1234\" in build flags) ---- */
#ifndef BRAND_GIT_SHA
#define BRAND_GIT_SHA "dev"
#endif

#ifndef BRAND_BUILD_DATE
#define BRAND_BUILD_DATE __DATE__
#endif

#ifndef BRAND_BUILD_TIME
#define BRAND_BUILD_TIME __TIME__
#endif

/* ---- Immutable .rodata Binary Signature ----
 * Verified post-build with:
 *   strings <firmware.bin> | grep -i "TongHub"
 */
#define BRAND_BINARY_SIGNATURE \
    "FIRMWARE_BRAND::TongHub | BUILD::" BRAND_BUILD_DATE

#if defined(__GNUC__) || defined(__clang__)
#define BRAND_USED_ATTR __attribute__((used))
#else
#define BRAND_USED_ATTR
#endif

static BRAND_USED_ATTR const char brand_binary_signature[] = BRAND_BINARY_SIGNATURE;

/* ---- Tier-2 About / System Info Metadata Struct ---- */
typedef struct {
    const char *project_name;
    const char *version;
    const char *chip_model;     /* e.g. "ESP32-S3" */
    const char *flash_info;     /* e.g. "8MB Flash · 8MB PSRAM" */
    const char *net_info;       /* e.g. "192.168.1.42" or "BLE Ready" */
    const char *license_note;   /* e.g. "MIT · Upstream: OpenDash" (optional) */
    const char *support_url;    /* Optional URL/QR target; NULL to omit */
    uint32_t    free_heap_kb;   /* Optional runtime heap in KB (0 = hide) */
    uint32_t    uptime_sec;     /* Optional runtime uptime in seconds (0 = hide) */
} brand_about_info_t;

/* ---- Serial Boot Banner (keeps .rodata watermark alive against linker GC) ---- */
static inline void brand_print_boot_banner(const char *project_name, const char *version) {
    volatile const char *sig = brand_binary_signature;
    (void)sig;
    printf("\n"
           "+----------------------------------------------+\n"
           "|  %s v%s\n"
           "|  Brand : %s\n"
           "|  Build : %s %s (%s)\n"
           "+----------------------------------------------+\n\n",
           project_name ? project_name : "ESP32-FW",
           version ? version : "0.0.0",
           BRAND_NAME_DISPLAY,
           BRAND_BUILD_DATE, BRAND_BUILD_TIME, BRAND_GIT_SHA);
}

/* ---- Standardized JSON Payload for HTTP /api/info, BLE, or Serial CLI ---- */
static inline int brand_format_info_json(char *buf, size_t buf_size,
                                         const char *project_name,
                                         const char *version,
                                         const char *chip_model) {
    volatile const char *sig = brand_binary_signature;
    (void)sig;
    if (!buf || buf_size == 0) {
        return 0;
    }
    return snprintf(
        buf, buf_size,
        "{\"brand\":\"%s\",\"brand_ascii\":\"%s\",\"author\":\"%s\","
        "\"project\":\"%s\",\"version\":\"%s\",\"chip\":\"%s\","
        "\"build_date\":\"%s\",\"build_time\":\"%s\",\"git_sha\":\"%s\"}",
        BRAND_NAME_DISPLAY, BRAND_NAME_ASCII, BRAND_NAME_DISPLAY,
        project_name ? project_name : "ESP32-FW",
        version ? version : "0.0.0",
        chip_model ? chip_model : "ESP32",
        BRAND_BUILD_DATE, BRAND_BUILD_TIME, BRAND_GIT_SHA);
}

#ifdef __cplusplus
namespace brand {

inline constexpr const char *kBrandDisplay      = BRAND_NAME_DISPLAY;
inline constexpr const char *kBrandAscii        = BRAND_NAME_ASCII;
inline constexpr const char *kAuthorDisplay     = BRAND_NAME_DISPLAY;
inline constexpr const char *kAuthorAscii       = BRAND_NAME_ASCII;
inline constexpr const char *kBleManufacturer   = BRAND_BLE_MANUFACTURER;
inline constexpr const char *kUsbManufacturer   = BRAND_USB_MANUFACTURER;
inline constexpr unsigned    kSplashDurationMs  = BRAND_SPLASH_MS;
inline const char *const     kBinarySignature   = brand_binary_signature;

inline void printBootBanner(const char *projectName, const char *version) {
    brand_print_boot_banner(projectName, version);
}

inline int formatInfoJson(char *buf, size_t bufSize,
                          const char *projectName,
                          const char *version,
                          const char *chipModel = "ESP32") {
    return brand_format_info_json(buf, bufSize, projectName, version, chipModel);
}

}  // namespace brand
#endif /* __cplusplus */

#endif /* BRAND_IDENTITY_H */
