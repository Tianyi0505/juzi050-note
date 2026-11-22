#include "lab.h"
#include <string.h>
Status compute_first(const Grammar *g,First *out) {
    (void)g;memset(out,0,sizeof *out); /* TODO: least fixed point. */
    return LAB_TODO;
}
Status first_sequence(const Grammar *g,const First *f,const int *rhs,int len,FirstSet *out) {
    (void)g;(void)f;(void)rhs;(void)len;memset(out,0,sizeof *out);
    /* TODO: empty sequence is nullable; FIRST excludes epsilon from terminal bits. */
    return LAB_TODO;
}
Status compute_follow(const Grammar *g,const First *f,Follow *out) {
    (void)g;(void)f;memset(out,0,sizeof *out); /* TODO: every RHS occurrence, nullable suffix. */
    return LAB_TODO;
}
Status compute_select(const Grammar *g,const First *f,const Follow *fo,Select *out) {
    (void)g;(void)f;(void)fo;memset(out,0,sizeof *out); /* TODO: terminal bits plus FOLLOW if nullable. */
    return LAB_TODO;
}
