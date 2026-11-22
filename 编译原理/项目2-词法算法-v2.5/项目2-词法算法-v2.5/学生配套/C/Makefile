CC = cc
CFLAGS = -std=c11 -Wall -Wextra -Wpedantic -Werror -O0 -g
.PHONY: all check clean
all: demo check_environment
demo: demo.c automata.c regex_parser.c thompson.c subset.c minimize.c lab.h
	$(CC) $(CFLAGS) demo.c automata.c regex_parser.c thompson.c subset.c minimize.c -o $@
check_environment: check_environment.c automata.c regex_parser.c lab.h
	$(CC) $(CFLAGS) check_environment.c automata.c regex_parser.c -o $@
check: check_environment
	./check_environment
clean:
	rm -f demo check_environment
