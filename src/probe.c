#include "platform/linux.h"

int entry(void) {
    /* Linux new_utsname has six 65-byte fields. Skip the hostname. */
    char info[6][65];
    if (call(122, info, 0, 0, 0) < 0) return 1;
    if (say("PaperOS probe 0.1.0\n") || say(info[0]) || say(" ") ||
        say(info[2]) || say(" ") || say(info[4]) || say("\n")) return 2;
    return 0;
}
