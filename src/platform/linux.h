#pragma once
typedef unsigned char byte;
typedef unsigned int uint;
_Static_assert(sizeof(long) == 4 && sizeof(void *) == 4, "ARM32 required");
long syscall4(long number, long a, long b, long c, long d);
#define call(n,a,b,c,d) syscall4(n,(long)(a),(long)(b),(long)(c),(long)(d))

static inline int length(const char *s) {
    int n = 0;
    while (s[n]) n++;
    return n;
}

static inline int write_all(int fd, const void *data, int size) {
    const byte *p = data;
    while (size > 0) {
        int count = call(4, fd, p, size, 0);
        if (count <= 0) return -1;
        size -= count;
        p += count;
    }
    return 0;
}

static inline int say(const char *s) {
    return write_all(1, s, length(s));
}
