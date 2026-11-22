#ifndef LAB_H
#define LAB_H
#include <stdbool.h>
#define MAX_AST 256
#define MAX_NFA 256
#define MAX_EDGES 1024
#define MAX_DFA 1024
#define MAX_ALPHA 52
#define EPSILON (-1)
#define NO_STATE (-1)
typedef enum { LAB_OK, LAB_INVALID, LAB_LIMIT, LAB_TODO } Status;
typedef enum { RX_EPS, RX_CHAR, RX_OR, RX_CAT, RX_STAR } RxKind;
typedef struct { RxKind kind; int ch, left, right; } RxNode;
typedef struct {
    RxNode nodes[MAX_AST]; int count, root;
    unsigned char alphabet[MAX_ALPHA]; int alpha_count;
} Regex;
typedef struct { unsigned char has[MAX_NFA]; } StateSet;
typedef struct { int to, symbol, next; } Edge;
typedef struct {
    int count, edge_count, start, accept, head[MAX_NFA];
    Edge edges[MAX_EDGES];
} NFA;
typedef struct {
    int count, start, alpha_count;
    unsigned char alphabet[MAX_ALPHA], final[MAX_DFA];
    int next[MAX_DFA][MAX_ALPHA];
} DFA;
typedef struct { StateSet sets[MAX_DFA]; } Subsets;
/* -1: original state is unreachable or belongs to the removed rejecting class. */
typedef struct { int old_to_new[MAX_DFA]; } Groups;
Status regex_parse(const char *text, Regex *out);
void set_clear(StateSet *s);
bool set_empty(const StateSet *s);
bool set_equal(const StateSet *a, const StateSet *b);
Status set_add(StateSet *s, int state);
void nfa_init(NFA *nfa);
Status nfa_new_state(NFA *nfa, int *id);
Status nfa_add_edge(NFA *nfa, int from, int to, int symbol);
void dfa_init(DFA *dfa);
Status dfa_new_state(DFA *dfa, int *id);
Status dfa_validate(const DFA *dfa);
Status dfa_match(const DFA *dfa, const char *word, bool *accepted);
const char *status_name(Status status);
/* Core tasks: LAB_TODO must be replaced by the student's implementation. */
Status thompson_build(const Regex *tree, NFA *out);
Status nfa_closure(const NFA *nfa, const StateSet *in, StateSet *out);
Status nfa_move(const NFA *nfa, const StateSet *in, int ch, StateSet *out);
Status nfa_match(const NFA *nfa, const char *word, bool *accepted);
Status determinize(const NFA *nfa, const Regex *tree, DFA *out, Subsets *subsets);
Status minimize(const DFA *in, DFA *out, Groups *groups);
/* Output objects must not alias input objects; use outputs only after LAB_OK. */
#endif
