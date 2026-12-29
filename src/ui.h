#pragma once
#include "profile.h"

enum { WIDTH = 758, HEIGHT = 1024 };
enum { HOME, LOCK, FOCUS, SYSTEM, EXIT };
typedef struct {
    int page, minutes, checked, down, last_tap, started;
} Session;

typedef struct {
    int xmin, xmax, ymin, ymax, swap, invert_x, invert_y;
} Calibration;

#ifdef _WIN32
#define API __declspec(dllexport)
#else
#define API
#endif

API void start(Session *s, int now);
API int expired(const Session *s, int now);
API int touch(Session *s, int x, int y, int pressed, int now);
API int map_point(const Calibration *c, int raw_x, int raw_y, int *x, int *y);
API void draw(const Session *s, unsigned char *frame, const char *date, const char *time);
