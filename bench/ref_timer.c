#define _GNU_SOURCE
#include <errno.h>
#include <limits.h>
#include <spawn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

extern char **environ;

static void print_usage(const char *prog) {
    fprintf(stderr,
            "usage: %s <waitpid|wait4> <warmup> <runs> <prog> [args...]\n",
            prog);
}

static int parse_count(const char *text, int *value) {
    char *end = NULL;
    long parsed;

    if (text == NULL || text[0] == '\0') {
        return -1;
    }
    errno = 0;
    parsed = strtol(text, &end, 10);
    if (errno != 0 || end == text || *end != '\0') {
        return -1;
    }
    if (parsed < 0 || parsed > INT_MAX) {
        return -1;
    }
    *value = (int)parsed;
    return 0;
}

int main(int argc, char **argv) {
    int use_wait4;
    int warmup;
    int runs;
    int child_argc;
    char **child_argv;
    const char *prog;
    double total = 0.0;
    double minimum = 0.0;
    double maximum = 0.0;
    int run;

    if (argc < 5) {
        print_usage(argv[0]);
        return 2;
    }
    if (strcmp(argv[1], "waitpid") == 0) {
        use_wait4 = 0;
    } else if (strcmp(argv[1], "wait4") == 0) {
        use_wait4 = 1;
    } else {
        print_usage(argv[0]);
        return 2;
    }
    if (parse_count(argv[2], &warmup) != 0 ||
        parse_count(argv[3], &runs) != 0 || runs < 1) {
        print_usage(argv[0]);
        return 2;
    }

    child_argc = argc - 4;
    child_argv = malloc((size_t)(child_argc + 1) * sizeof(char *));
    if (child_argv == NULL) {
        fprintf(stderr, "ref_timer: malloc failed\n");
        return 1;
    }
    for (run = 0; run < child_argc; ++run) {
        child_argv[run] = argv[4 + run];
    }
    child_argv[child_argc] = NULL;
    prog = child_argv[0];

    for (run = 0; run < warmup + runs; ++run) {
        struct timespec start = {0, 0};
        struct timespec stop = {0, 0};
        struct rusage usage;
        pid_t pid = 0;
        pid_t waited;
        int status = 0;
        int spawn_rc;
        int timed = run >= warmup;

        if (timed) {
            if (clock_gettime(CLOCK_MONOTONIC, &start) != 0) {
                fprintf(stderr, "ref_timer: clock_gettime failed: %s\n",
                        strerror(errno));
                free(child_argv);
                return 1;
            }
        }

        spawn_rc = posix_spawnp(&pid, prog, NULL, NULL, child_argv, environ);
        if (spawn_rc != 0) {
            fprintf(stderr, "ref_timer: posix_spawnp failed with errno %d\n",
                    spawn_rc);
            free(child_argv);
            return 1;
        }

        if (use_wait4) {
            memset(&usage, 0, sizeof(usage));
            waited = wait4(pid, &status, 0, &usage);
        } else {
            waited = waitpid(pid, &status, 0);
        }

        if (timed) {
            if (clock_gettime(CLOCK_MONOTONIC, &stop) != 0) {
                fprintf(stderr, "ref_timer: clock_gettime failed: %s\n",
                        strerror(errno));
                free(child_argv);
                return 1;
            }
        }

        if (waited == -1) {
            fprintf(stderr, "ref_timer: wait failed: %s\n", strerror(errno));
            free(child_argv);
            return 1;
        }
        if (!WIFEXITED(status) || WEXITSTATUS(status) != 0) {
            fprintf(stderr,
                    "ref_timer: child did not exit with status 0 (status %d)\n",
                    status);
            free(child_argv);
            return 1;
        }

        if (timed) {
            double elapsed = (double)(stop.tv_sec - start.tv_sec) +
                             (double)(stop.tv_nsec - start.tv_nsec) * 1.0e-9;
            total += elapsed;
            if (run == warmup || elapsed < minimum) {
                minimum = elapsed;
            }
            if (run == warmup || elapsed > maximum) {
                maximum = elapsed;
            }
        }
    }

    printf("ref_timer mode=%s warmup=%d runs=%d command=", argv[1], warmup,
           runs);
    for (run = 0; run < child_argc; ++run) {
        if (run > 0) {
            putchar(' ');
        }
        fputs(child_argv[run], stdout);
    }
    printf(" mean=%.9f min=%.9f max=%.9f\n", total / (double)runs, minimum,
           maximum);

    free(child_argv);
    return 0;
}
