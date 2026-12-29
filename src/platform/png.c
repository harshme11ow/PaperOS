#include "linux.h"
#include "../ui.h"

/* One grayscale IDAT. Stored DEFLATE blocks avoid a zlib dependency. */
static byte block[65535];
static uint crc, adler_a, adler_b;

static void big_endian(byte *out, uint value) {
    for (int i = 0; i < 4; i++) out[i] = value >> (24 - 8 * i);
}

static int chunk_data(int fd, const byte *data, int size) {
    for (int i = 0; i < size; i++) {
        crc ^= data[i];
        for (int bit = 0; bit < 8; bit++)
            crc = (crc >> 1) ^ (0xedb88320u & -(crc & 1));
    }
    return write_all(fd, data, size);
}

static int begin(int fd, const char *type, uint size) {
    byte length_bytes[4];
    big_endian(length_bytes, size);
    crc = ~0u;
    return write_all(fd, length_bytes, 4) || chunk_data(fd, (const byte *)type, 4);
}

static int finish(int fd) {
    byte checksum[4];
    big_endian(checksum, ~crc);
    return write_all(fd, checksum, 4);
}

int png(int fd, const byte *frame) {
    static const byte signature[] = {137,80,78,71,13,10,26,10};
    byte header[13] = {0,0,0,0,0,0,0,0,8,0,0,0,0};
    big_endian(header, WIDTH);
    big_endian(header + 4, HEIGHT);
    enum { RAW = (WIDTH + 1) * HEIGHT, BLOCKS = (RAW + 65534) / 65535 };
    if (write_all(fd, signature, 8) || begin(fd, "IHDR", 13) ||
        chunk_data(fd, header, 13) || finish(fd) ||
        begin(fd, "IDAT", RAW + 5 * BLOCKS + 6) ||
        chunk_data(fd, (const byte *)"\x78\x01", 2)) return -1;
    adler_a = 1;
    adler_b = 0;
    int column = 0;
    for (int remaining = RAW; remaining;) {
        int size = remaining > 65535 ? 65535 : remaining;
        remaining -= size;
        byte prefix[] = {!remaining, size, size >> 8, ~size, ~size >> 8};
        for (int i = 0; i < size; i++) {
            block[i] = column ? *frame++ : 0;
            if (++column > WIDTH) column = 0;
            adler_a += block[i];
            if (adler_a >= 65521) adler_a -= 65521;
            adler_b += adler_a;
            if (adler_b >= 65521) adler_b -= 65521;
        }
        if (chunk_data(fd, prefix, 5) || chunk_data(fd, block, size)) return -1;
    }
    byte checksum[4];
    big_endian(checksum, (adler_b << 16) | adler_a);
    return chunk_data(fd, checksum, 4) || finish(fd) || begin(fd, "IEND", 0) || finish(fd);
}
