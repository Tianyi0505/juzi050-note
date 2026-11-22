#ifndef GRAMMAR_LAB_H
#define GRAMMAR_LAB_H
#include <stdbool.h>
#include <stdio.h>
#define MAX_SYMBOLS 96
#define MAX_PRODS 256
#define MAX_RHS 32
#define MAX_NAME 32
#define MAX_TOKENS 256
#define END_ID MAX_SYMBOLS
#define EMPTY_CELL (-1)
typedef enum { LAB_OK=0, LAB_INVALID=1, LAB_LIMIT=2, LAB_TODO=3,
               LAB_UNSUPPORTED=4, LAB_CONFLICT=5, LAB_REJECT=6 } Status;
typedef struct { char name[MAX_NAME]; bool nonterminal; } Symbol;
typedef struct { int lhs, len, rhs[MAX_RHS]; } Production;
typedef struct {
    int ns, np, start;
    Symbol symbols[MAX_SYMBOLS]; Production prods[MAX_PRODS];
} Grammar;
typedef struct { unsigned char has[MAX_SYMBOLS+1]; } TokenSet;
typedef struct { TokenSet terminals; bool nullable; } FirstSet;
typedef struct { FirstSet symbol[MAX_SYMBOLS]; } First;
typedef struct { TokenSet symbol[MAX_SYMBOLS]; } Follow;
typedef struct { TokenSet production[MAX_PRODS]; } Select;
typedef struct { int cell[MAX_SYMBOLS][MAX_SYMBOLS+1]; } Table;
typedef struct { int nonterminal, lookahead, old_production, new_production; } Conflict;
typedef struct { int count; Conflict items[MAX_PRODS]; } Conflicts;
typedef struct { int count, ids[MAX_TOKENS]; } Tokens;
typedef struct { bool accepted; int position, errors; } ParseResult;
const char *status_name(Status s);
void grammar_init(Grammar *g);
int symbol_find(const Grammar *g, const char *name);
Status symbol_add(Grammar *g, const char *name, bool nonterminal, int *id);
Status production_add(Grammar *g, int lhs, const int *rhs, int len);
Status grammar_validate(const Grammar *g);
Status grammar_read(const char *path, Grammar *out);
void grammar_write(FILE *file, const Grammar *g);
void print_production(FILE *file, const Grammar *g, int p);
void set_clear(TokenSet *s);
bool set_insert(TokenSet *s, int t);
bool set_union(TokenSet *out, const TokenSet *in);
void set_print(FILE *file, const Grammar *g, const TokenSet *s);
Status tokens_read(const Grammar *g, int argc, char **argv, Tokens *out);
/* Student tasks. Output is usable only on LAB_OK; inputs/outputs must not alias. */
Status eliminate_direct(const Grammar *in, int a, Grammar *out);
Status eliminate_left_recursion(const Grammar *in, Grammar *out);
Status left_factor(const Grammar *in, Grammar *out);
Status compute_first(const Grammar *g, First *out);
Status first_sequence(const Grammar *g, const First *f, const int *rhs,
                      int len, FirstSet *out);
Status compute_follow(const Grammar *g, const First *f, Follow *out);
Status compute_select(const Grammar *g, const First *f, const Follow *fo, Select *out);
/* Conflicts must be reported; never silently overwrite an existing production. */
Status build_table(const Grammar *g, const Select *s, Table *out, Conflicts *conflicts);
/* Tokens excludes END_ID; the parser manages one logical EOF internally. */
Status parse_ll1(const Grammar *g, const Table *table, const Tokens *tokens,
                 ParseResult *out, FILE *trace);
#endif
