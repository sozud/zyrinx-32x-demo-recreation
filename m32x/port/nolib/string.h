/* For compilers that come without a C library, such as Debian's gcc-sh-elf; the others' own string.h goes first. The
 * functions are in the ROM's own code */
#include <stddef.h>
void *memcpy(void *restrict, const void *restrict, size_t);
void *memmove(void *, const void *, size_t);
void *memset(void *, int, size_t);
int memcmp(const void *, const void *, size_t);
