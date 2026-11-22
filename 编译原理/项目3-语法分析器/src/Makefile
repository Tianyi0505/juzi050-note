CC = cc
CFLAGS = -std=c11 -Wall -Wextra -Wpedantic -Werror -Wno-misleading-indentation -O0 -g
CORE = leftrec.c leftfactor.c firstfollow.c ll1.c
.PHONY: all check clean
all: lab check_environment
lab: demo.c grammar.c lab.h $(CORE)
	$(CC) $(CFLAGS) demo.c grammar.c $(CORE) -o $@
check_environment: check_environment.c grammar.c lab.h
	$(CC) $(CFLAGS) check_environment.c grammar.c -o $@
check: check_environment
	./check_environment
clean:
	rm -f lab check_environment
