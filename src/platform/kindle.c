#include "linux.h"
#include "../ui.h"

#define FBINK "/mnt/us/libkh/bin/fbink"
#define IMAGE "/mnt/us/paperos/frame.png"
#define DEVICE "/dev/input/event0"

static byte frame[WIDTH * HEIGHT];
static Session session;
static int deadline;
int png(int fd, const byte *image);

static int equal(const char *a, const char *b) {
    while (*a && *a == *b) { a++; b++; }
    return *a == *b;
}

static int now(void) {
    long t[2];
    if (call(263, 1, t, 0, 0) < 0) return -1;
    return (t[0] % 1000000) * 1000 + t[1] / 1000000;
}

static int remaining(void) {
    int current = now();
    return current < session.started || current >= deadline ? 0 : deadline - current;
}

static void pause_ms(int ms) {
    long t[] = {ms / 1000, (ms % 1000) * 1000000};
    call(162, t, 0, 0, 0);
}

static int fbink(const char **argv) {
    int parent = call(20, 0, 0, 0, 0);
    int pid = !remaining() ? -1 : call(2, 0, 0, 0, 0);
    if (!pid) {
        /* Kill the renderer if its parent dies, including the fork/prctl race. */
        if (call(172, 1, 9, 0, 0) == 0 && call(64, 0, 0, 0, 0) == parent) {
            const char *env[] = {"PATH=/bin:/usr/bin", "LD_LIBRARY_PATH=/mnt/us/libkh/lib", 0};
            call(11, FBINK, argv, env, 0);
        }
        call(1, 127, 0, 0, 0);
    }
    int result = -1, status;
    int stop = now() + 8000;
    while (pid > 0) {
        int child = call(114, pid, &status, 1, 0);
        if (child == pid) {
            result = status ? -1 : 0;
            break;
        }
        if (child < 0) break;
        if (!remaining() || now() >= stop) {
            call(37, pid, 9, 0, 0);
            call(114, pid, &status, 1, 0);
            break;
        }
        pause_ms(40);
    }
    return result;
}

static int display(const char *date, const char *clock, int initial) {
    draw(&session, frame, date, clock);
    int fd = call(5, IMAGE, 1 | 64 | 128, 0600, 0);
    if (fd < 0) return -1;
    int failed = png(fd, frame);
    if (call(6, fd, 0, 0, 0) < 0) failed = 1;
    const char *image[] = {FBINK, "-q", "-f", "-w", "-g", "file=" IMAGE, 0};
    const char *update[] = {FBINK, "-q", "-w", "-g", "file=" IMAGE, 0};
    const char *refresh[] = {FBINK, "-q", "-f", "-w", "-W", "GC16", "-s", 0};
    if (!failed) failed = fbink(initial ? image : update);
    if (call(10, IMAGE, 0, 0, 0) < 0 || failed) return -1;
    return initial ? fbink(refresh) : 0;
}

/* ARM32 Linux input ABI. Require the kernel's event version and device identity. */
typedef struct { long sec, usec; unsigned short type, code; int value; } Event;
typedef struct { int value, min, max, fuzz, flat; } Axis;
_Static_assert(sizeof(Event) == 16 && sizeof(Axis) == 20, "Linux 2.6 input ABI");
#define READ_IOCTL(n,size) (0x80004500u | (n) | ((size) << 16))

static void number(int value) {
    char buf[12];
    int i = sizeof(buf);
    unsigned v = value;
    if (value < 0) { say("-"); v = 0u - v; }
    do { buf[--i] = '0' + v % 10; v /= 10; } while (v);
    write_all(1, buf + i, sizeof(buf) - i);
}

static int capabilities(int fd, Axis *x, Axis *y) {
    int version;
    char name[64] = {0};
    uint types = 0, axes[2] = {0}, keys[12] = {0};
    if (call(54, fd, READ_IOCTL(1, 4), &version, 0) < 0) { say("EVIOCGVERSION failed\n"); return -1; }
    say("evdev version "); number(version); say("\n");
    if (version != 0x10000 && version != 0x10001) return -1;
    if (call(54, fd, READ_IOCTL(6, 63), name, 0) < 0 ||
        (!equal(name, "cyttsp") && !equal(name, "Cypress cyttsp"))) {
        say("Unexpected input device\n"); return -1;
    }
    if (call(54, fd, READ_IOCTL(0x20, 4), &types, 0) < 0 ||
        call(54, fd, READ_IOCTL(0x23, 8), axes, 0) < 0 ||
        call(54, fd, READ_IOCTL(0x21, 48), keys, 0) < 0) {
        say("EVIOCGBIT failed\n"); return -1;
    }
    say(name); say(" types "); number(types);
    say(" BTN_TOUCH "); number((keys[10] >> 10) & 1); say("\n");
    for (int i = 0; i < 64; i++) {
        if (!(axes[i / 32] & (1u << (i % 32)))) continue;
        Axis axis;
        if (call(54, fd, READ_IOCTL(0x40 + i, sizeof(axis)), &axis, 0) < 0) {
            say("EVIOCGABS failed for axis "); number(i); say("\n"); return -1;
        }
        say("ABS "); number(i); say(" "); number(axis.min); say(" "); number(axis.max); say("\n");
        if (i == 53) *x = axis;
        if (i == 54) *y = axis;
    }
    return (types & 11) == 11 && (axes[1] & 0x2600000) == 0x2600000 && (keys[10] & 1024) ? 1 : 0;
}

static int input(int fd, const Calibration *cal, const char *date, const char *clock) {
    struct { int fd; short events, revents; } pollfd = {fd, 1, 0};
    int x = -1, y = -1, contact = 0, sent = 0, count = 0;
    while (remaining() && session.page != EXIT) {
        int ready = call(168, &pollfd, 1, remaining(), 0);
        if (ready < 0) return -1;
        if (!ready) break;
        Event event;
        if (call(3, fd, &event, sizeof(event), 0) != sizeof(event)) return -1;
        if (!cal) {
            if ((event.type == 3 && (event.code <= 1 || event.code == 53 || event.code == 54 ||
                                      event.code == 57)) ||
                (event.type == 1 && event.code == 330) || (event.type == 0 && event.code <= 3)) {
                number(event.type); say(" "); number(event.code); say(" "); number(event.value); say("\n");
                if (++count == 160) break;
            }
            continue;
        }
        if (event.type == 0 && event.code == 3) return -1;
        if (event.type == 3 && event.code == 47 && event.value != 0) return -1;
        if (event.type == 3 && event.code == 53) x = event.value;
        if (event.type == 3 && event.code == 54) y = event.value;
        if (event.type == 1 && event.code == 330) contact = event.value == 1;
        if (event.type || event.code || sent == contact) continue;
        int px = -1, py = -1;
        map_point(cal, x, y, &px, &py);
        sent = contact;
        if (touch(&session, px, py, contact, now()) && session.page != EXIT &&
            display(date, clock, 0)) return -1;
        if (!contact) x = y = -1;
    }
    return 0;
}

static int parse(const char *s) {
    int value = 0;
    if (!*s) return -1;
    for (; *s; s++) {
        if (*s < '0' || *s > '9' || value > 6553) return -1;
        value = value * 10 + (*s - '0');
    }
    return value;
}

int entry(long *stack) {
    int argc = stack[0];
    const char **argv = (const char **)(stack + 1);
    int sample = argc == 2 && equal(argv[1], "sample");
    int info = argc == 2 && equal(argv[1], "info");
    int interactive = argc == 7 && equal(argv[1], "shell");
    if (!sample && !info && !interactive && !(argc == 4 && equal(argv[1], "display"))) return 2;
    if (!sample && !info && (length(argv[2]) > 26 || length(argv[3]) != 5)) return 2;
    int lock = call(5, "/mnt/us/paperos/current/paperos", 0, 0, 0);
    if (lock < 0 || call(143, lock, 6, 0, 0) < 0) return 3;
    start(&session, now());
    if (session.started < 0) return 4;
    /* Leave one second for renderer teardown before the hard alarm. */
    deadline = session.started + (sample ? 15000 : (SESSION - 1) * 1000);
    long timer[] = {0, 0, SESSION, 0};
    if (call(104, 0, timer, 0, 0) < 0) return 4;
    if (!interactive && !sample && !info) return display(argv[2], argv[3], 1) ? 5 : 0;
    int fd = call(5, DEVICE, 2048, 0, 0);
    if (fd < 0) { say("event0 open failed "); number(fd); say("\n"); return 6; }
    Axis x, y;
    int supported = fd < 0 ? -1 : capabilities(fd, &x, &y);
    if (supported < 0) return 6;
    if (info) return 0;
    if (sample) return input(fd, 0, 0, 0) ? 7 : 0;
    if (!supported) return 6;
    Calibration cal = {x.min, x.max, y.min, y.max, parse(argv[4]), parse(argv[5]), parse(argv[6])};
    int px, py;
    if (!map_point(&cal, x.min, y.min, &px, &py)) return 2;
    if (display(argv[2], argv[3], 1) || input(fd, &cal, argv[2], argv[3])) return 7;
    say(session.page == EXIT ? "exit\n" : "expired\n");
    return 0;
}
