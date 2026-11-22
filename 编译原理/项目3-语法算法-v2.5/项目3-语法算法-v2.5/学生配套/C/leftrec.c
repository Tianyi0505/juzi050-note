#include "lab.h"
Status eliminate_direct(const Grammar *in,int a,Grammar *out) {
    (void)in;(void)a;grammar_init(out);
    /* TODO: distinguish self-loop, recursive tails, beta branches and no-beta case. */
    return LAB_TODO;
}
Status eliminate_left_recursion(const Grammar *in,Grammar *out) {
    (void)in;grammar_init(out);
    /* TODO: check scope, ordered leading substitutions, direct elimination, postcheck. */
    return LAB_TODO;
}
