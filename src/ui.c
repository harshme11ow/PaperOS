#include "ui.h"

typedef struct {
    int offset, left, top, width, height, advance;
} Glyph;
typedef struct {
    const unsigned char *pixels;
    const Glyph *glyphs;
} Font;
#include "font.h"

enum { MARGIN = 54, FIRST = 342, STEP = 156, ROW_HEIGHT = 136, FOOTER = 870 };

void start(Session *s, int now) {
    s->page = HOME;
    s->minutes = 25;
    s->checked = 0;
    s->down = -1;
    s->last_tap = -1;
    s->started = now;
}

int expired(const Session *s, int now) {
    return now < s->started || now - s->started >= SESSION * 1000;
}

int map_point(const Calibration *c, int raw_x, int raw_y, int *x, int *y) {
    if (c->xmin < 0 || c->ymin < 0 || c->xmax > 65535 || c->ymax > 65535 ||
        c->xmin >= c->xmax || c->ymin >= c->ymax ||
        raw_x < c->xmin || raw_x > c->xmax || raw_y < c->ymin || raw_y > c->ymax ||
        (unsigned)c->swap > 1 || (unsigned)c->invert_x > 1 || (unsigned)c->invert_y > 1)
        return 0;
    int a = raw_x - c->xmin, b = raw_y - c->ymin;
    int dx = c->xmax - c->xmin, dy = c->ymax - c->ymin;
    *x = (c->swap ? b : a) * (WIDTH - 1) / (c->swap ? dy : dx);
    *y = (c->swap ? a : b) * (HEIGHT - 1) / (c->swap ? dx : dy);
    if (c->invert_x) *x = WIDTH - 1 - *x;
    if (c->invert_y) *y = HEIGHT - 1 - *y;
    return 1;
}

static int hit(int page, int x, int y) {
    if (x < MARGIN || x >= WIDTH - MARGIN) return -1;
    if (y >= FOOTER && y < FOOTER + 100) return page == HOME ? EXIT : HOME;
    if (page == SYSTEM) return -1;
    for (int row = 0; row < 3; row++) {
        int top = FIRST + row * STEP;
        if (y >= top && y < top + ROW_HEIGHT) return row + 1;
    }
    return -1;
}

int touch(Session *s, int x, int y, int pressed, int now) {
    if (s->page == EXIT || expired(s, now)) return 0;
    int button = hit(s->page, x, y);
    if (pressed) {
        s->down = button;
        return 0;
    }
    int down = s->down;
    s->down = -1;
    if (button < 0 || button != down || (s->last_tap >= 0 && now - s->last_tap < 220))
        return 0;
    s->last_tap = now;
    if (button == HOME || button == EXIT || s->page == HOME) s->page = button;
    else if (s->page == LOCK) s->checked ^= 1 << (button - 1);
    else if (s->page == FOCUS) {
        int choices[] = {15, 25, 45};
        if (s->minutes == choices[button - 1]) return 0;
        s->minutes = choices[button - 1];
    }
    return 1;
}

static void rect(unsigned char *frame, int x, int y, int w, int h, int color) {
    for (int row = y; row < y + h && row < HEIGHT; row++) {
        if (row < RESERVED) continue;
        for (int col = x; col < x + w && col < WIDTH; col++)
            if (col >= 0) frame[row * WIDTH + col] = color;
    }
}

static void text(unsigned char *frame, Font font, int x, int baseline, const char *label) {
    for (; *label; label++) {
        if (*label < 32 || *label > 126) continue;
        Glyph g = font.glyphs[*label - 32];
        for (int row = 0; row < g.height; row++) {
            int y = baseline + g.top + row;
            if (y < RESERVED || y >= HEIGHT) continue;
            for (int col = 0; col < g.width; col++) {
                int px = x + g.left + col;
                if (px >= 0 && px < WIDTH)
                    frame[y * WIDTH + px] = 255 - font.pixels[g.offset + row * g.width + col];
            }
        }
        x += g.advance;
    }
}

static void mark(unsigned char *frame, int y, int selected) {
    int x = WIDTH - MARGIN - 36;
    rect(frame, x, y, 36, 36, 0);
    rect(frame, x + 3, y + 3, 30, 30, 255);
    if (selected) rect(frame, x + 8, y + 8, 20, 20, 0);
}

void draw(const Session *s, unsigned char *frame, const char *date, const char *time) {
    static const char *titles[] = {"PaperOS", "Lock It", "Focus", "System"};
    static const char *rows[][3] = {
        {"Lock It", "Focus", "System information"},
        {"Read for 20 minutes", "Review class notes", "Plan tomorrow"},
        {"15 minutes", "25 minutes", "45 minutes"},
        {"Kindle Paperwhite 1", "758 x 1024   /   212 ppi", "ARMv7   /   256 MB RAM"}
    };
    static const char *captions[] = {"", "Sample checklist", "Choose a focus length", "Firmware 5.6.1.1"};
    int page = s->page;
    for (int i = 0; i < WIDTH * HEIGHT; i++) frame[i] = 255;
    if (page < HOME || page >= EXIT) return;
    text(frame, small, MARGIN, 106, date);
    text(frame, body, WIDTH - MARGIN - 103, 109, time);
    text(frame, title, MARGIN, 218, titles[page]);
    if (page != HOME) text(frame, small, MARGIN, 278, captions[page]);
    rect(frame, MARGIN, 316, WIDTH - 2 * MARGIN, 4, 0);
    for (int row = 0; row < 3; row++) {
        int y = FIRST + row * STEP;
        text(frame, body, MARGIN, y + 80, rows[page][row]);
        if (page == HOME) {
            int right = WIDTH - MARGIN;
            for (int i = 0; i < 18; i++) {
                rect(frame, right - 20 + i, y + 49 + i, 5, 5, 0);
                rect(frame, right - 20 + i, y + 83 - i, 5, 5, 0);
            }
        } else if (page == LOCK) mark(frame, y + 50, s->checked & (1 << row));
        else if (page == FOCUS) mark(frame, y + 50, s->minutes == (row == 0 ? 15 : row == 1 ? 25 : 45));
        rect(frame, MARGIN, y + ROW_HEIGHT, WIDTH - 2 * MARGIN, 2, 0);
    }
    rect(frame, MARGIN, FOOTER, WIDTH - 2 * MARGIN, 100, 0);
    rect(frame, MARGIN + 3, FOOTER + 3, WIDTH - 2 * MARGIN - 6, 94, 255);
    text(frame, body, MARGIN + 28, FOOTER + 63, page == HOME ? "Return to Kindle" : "Home");
}
