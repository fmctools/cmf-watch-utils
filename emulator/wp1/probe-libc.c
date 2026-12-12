#include <stddef.h>
extern void *probe_memcpy(void *,const void *,size_t);
void *memcpy(void *d,const void *s,size_t n){return probe_memcpy(d,s,n);}
size_t strlen(const char *s){size_t n=0;while(s[n])++n;return n;}
size_t strnlen(const char *s,size_t max){size_t n=0;while(n<max&&s[n])++n;return n;}
