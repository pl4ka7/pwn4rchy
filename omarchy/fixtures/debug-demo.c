/* Harmless fixture for local debugger and static-analysis practice. */
#include <stdio.h>

static int checksum(const unsigned char *text)
{
    int total = 0;
    while (*text != 0) {
        total += *text++;
    }
    return total;
}

int main(void)
{
    const unsigned char message[] = "PWN4RCHY_SAMPLE";
    printf("Fixture checksum: %d\n", checksum(message));
    return 0;
}
