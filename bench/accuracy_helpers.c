#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <spawn.h>
#include <stdint.h>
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
            "usage:\n"
            "  %s bracket <warmup> <runs> <prog> [args...]\n"
            "  %s sleep_span <seconds> <truth-file>\n"
            "  %s burn <seconds> <truth-file>\n"
            "  %s alloc <bytes> <truth-file>\n"
            "  %s clock_res\n",
            prog, prog, prog, prog, prog);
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

static int parse_double(const char *text, double *value) {
    char *end = NULL;
    double parsed;

    if (text == NULL || text[0] == '\0') {
        return -1;
    }
    errno = 0;
    parsed = strtod(text, &end);
    if (errno != 0 || end == text || *end != '\0') {
        return -1;
    }
    if (!(parsed >= 0.0)) {
        return -1;
    }
    *value = parsed;
    return 0;
}

static int parse_u64(const char *text, unsigned long long *value) {
    char *end = NULL;
    unsigned long long parsed;

    if (text == NULL || text[0] == '\0') {
        return -1;
    }
    errno = 0;
    if (text[0] == '-') {
        return -1;
    }
    parsed = strtoull(text, &end, 10);
    if (errno != 0 || end == text || *end != '\0') {
        return -1;
    }
    *value = parsed;
    return 0;
}

static int append_line(const char *path, const char *line) {
    int fd;
    size_t length;
    size_t written = 0;

    fd = open(path, O_WRONLY | O_CREAT | O_APPEND, 0644);
    if (fd < 0) {
        return -1;
    }
    length = strlen(line);
    while (written < length) {
        ssize_t count = write(fd, line + written, length - written);
        if (count < 0) {
            if (errno == EINTR) {
                continue;
            }
            close(fd);
            return -1;
        }
        written += (size_t)count;
    }
    close(fd);
    return 0;
}

static int64_t timespec_diff_ns(struct timespec start, struct timespec stop) {
    int64_t seconds = (int64_t)stop.tv_sec - (int64_t)start.tv_sec;
    int64_t nanoseconds = (int64_t)stop.tv_nsec - (int64_t)start.tv_nsec;
    return seconds * 1000000000LL + nanoseconds;
}

static int run_bracket(int argc, char **argv) {
    int warmup;
    int runs;
    int child_argc;
    char **child_argv;
    const char *prog;
    int run;

    if (argc < 5) {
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
        fprintf(stderr, "accuracy_helpers: malloc failed\n");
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
        int64_t elapsed_ns;

        if (timed) {
            if (clock_gettime(CLOCK_MONOTONIC, &start) != 0) {
                fprintf(stderr, "accuracy_helpers: clock_gettime failed: %s\n",
                        strerror(errno));
                free(child_argv);
                return 1;
            }
        }

        spawn_rc = posix_spawnp(&pid, prog, NULL, NULL, child_argv, environ);
        if (spawn_rc != 0) {
            fprintf(stderr,
                    "accuracy_helpers: posix_spawnp failed with errno %d\n",
                    spawn_rc);
            free(child_argv);
            return 1;
        }

        memset(&usage, 0, sizeof(usage));
        waited = wait4(pid, &status, 0, &usage);
        if (waited == -1) {
            fprintf(stderr, "accuracy_helpers: wait4 failed: %s\n",
                    strerror(errno));
            free(child_argv);
            return 1;
        }

        if (timed) {
            if (clock_gettime(CLOCK_MONOTONIC, &stop) != 0) {
                fprintf(stderr, "accuracy_helpers: clock_gettime failed: %s\n",
                        strerror(errno));
                free(child_argv);
                return 1;
            }
        }

        if (!WIFEXITED(status) || WEXITSTATUS(status) != 0) {
            fprintf(stderr,
                    "accuracy_helpers: child did not exit with status 0 "
                    "(status %d)\n",
                    status);
            free(child_argv);
            return 1;
        }

        if (!timed) {
            continue;
        }
        elapsed_ns = timespec_diff_ns(start, stop);
        printf("mode=bracket run=%d warmup=0 elapsed_ns=%lld "
               "elapsed_seconds=%.9f\n",
               run - warmup, (long long)elapsed_ns,
               (double)elapsed_ns / 1000000000.0);
        fflush(stdout);
    }

    free(child_argv);
    return 0;
}

static int run_sleep_span(const char *prog, int argc, char **argv) {
    double seconds;
    struct timespec start = {0, 0};
    struct timespec stop = {0, 0};
    struct timespec request;
    struct timespec remaining;
    int64_t span_ns;
    int rc;
    char line[512];

    if (argc != 4) {
        print_usage(prog);
        return 2;
    }
    if (parse_double(argv[2], &seconds) != 0) {
        print_usage(prog);
        return 2;
    }
    request.tv_sec = (time_t)seconds;
    request.tv_nsec =
        (long)((seconds - (double)request.tv_sec) * 1000000000.0 + 0.5);
    if (request.tv_nsec >= 1000000000L) {
        request.tv_sec += 1;
        request.tv_nsec -= 1000000000L;
    }

    if (clock_gettime(CLOCK_MONOTONIC, &start) != 0) {
        fprintf(stderr, "accuracy_helpers: clock_gettime failed: %s\n",
                strerror(errno));
        return 1;
    }
    do {
        rc = clock_nanosleep(CLOCK_MONOTONIC, 0, &request, &remaining);
        request = remaining;
    } while (rc == EINTR);
    if (rc != 0) {
        fprintf(stderr, "accuracy_helpers: clock_nanosleep failed: %s\n",
                strerror(rc));
        return 1;
    }
    if (clock_gettime(CLOCK_MONOTONIC, &stop) != 0) {
        fprintf(stderr, "accuracy_helpers: clock_gettime failed: %s\n",
                strerror(errno));
        return 1;
    }

    span_ns = timespec_diff_ns(start, stop);
    snprintf(line, sizeof(line),
             "mode=sleep_span target_seconds=%.9f span_ns=%lld "
             "span_seconds=%.9f\n",
             seconds, (long long)span_ns, (double)span_ns / 1000000000.0);
    if (append_line(argv[3], line) != 0) {
        fprintf(stderr, "accuracy_helpers: failed to write truth file: %s\n",
                strerror(errno));
        return 1;
    }
    return 0;
}

static int run_burn(const char *prog, int argc, char **argv) {
    double seconds;
    struct timespec cpu_start = {0, 0};
    struct timespec cpu_stop = {0, 0};
    struct timespec cpu_now = {0, 0};
    struct timespec wall_start = {0, 0};
    struct timespec wall_stop = {0, 0};
    struct rusage usage;
    int64_t target_ns;
    int64_t elapsed_ns;
    int64_t wall_ns;
    double ru_utime;
    double ru_stime;
    double process_cpu;
    volatile unsigned long long accumulator = 1;
    char line[512];

    if (argc != 4) {
        print_usage(prog);
        return 2;
    }
    if (parse_double(argv[2], &seconds) != 0 || seconds <= 0.0) {
        print_usage(prog);
        return 2;
    }
    target_ns = (int64_t)(seconds * 1000000000.0 + 0.5);

    if (clock_gettime(CLOCK_MONOTONIC, &wall_start) != 0 ||
        clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &cpu_start) != 0) {
        fprintf(stderr, "accuracy_helpers: clock_gettime failed: %s\n",
                strerror(errno));
        return 1;
    }
    for (;;) {
        int index;
        for (index = 0; index < 1024; ++index) {
            accumulator = accumulator * 6364136223846793005ULL +
                          1442695040888963407ULL;
        }
        if (clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &cpu_now) != 0) {
            fprintf(stderr, "accuracy_helpers: clock_gettime failed: %s\n",
                    strerror(errno));
            return 1;
        }
        elapsed_ns = timespec_diff_ns(cpu_start, cpu_now);
        if (elapsed_ns >= target_ns) {
            break;
        }
    }
    if (clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &cpu_stop) != 0 ||
        clock_gettime(CLOCK_MONOTONIC, &wall_stop) != 0) {
        fprintf(stderr, "accuracy_helpers: clock_gettime failed: %s\n",
                strerror(errno));
        return 1;
    }
    if (getrusage(RUSAGE_SELF, &usage) != 0) {
        fprintf(stderr, "accuracy_helpers: getrusage failed: %s\n",
                strerror(errno));
        return 1;
    }
    process_cpu = (double)timespec_diff_ns(cpu_start, cpu_stop) / 1e9;
    wall_ns = timespec_diff_ns(wall_start, wall_stop);
    ru_utime = (double)usage.ru_utime.tv_sec +
               (double)usage.ru_utime.tv_usec / 1e6;
    ru_stime = (double)usage.ru_stime.tv_sec +
               (double)usage.ru_stime.tv_usec / 1e6;
    snprintf(line, sizeof(line),
             "mode=burn target_seconds=%.9f ru_utime_seconds=%.9f "
             "ru_stime_seconds=%.9f process_cpu_seconds=%.9f "
             "wall_seconds=%.9f accumulator=%llu\n",
             seconds, ru_utime, ru_stime, process_cpu,
             (double)wall_ns / 1e9, accumulator);
    if (append_line(argv[3], line) != 0) {
        fprintf(stderr, "accuracy_helpers: failed to write truth file: %s\n",
                strerror(errno));
        return 1;
    }
    return 0;
}

static int run_clock_res(const char *prog, int argc, char **argv) {
    struct timespec mono = {0, 0};
    struct timespec cpu = {0, 0};
    int64_t mono_ns;
    int64_t cpu_ns;

    if (argc != 2) {
        print_usage(prog);
        return 2;
    }
    (void)argv;
    if (clock_getres(CLOCK_MONOTONIC, &mono) != 0) {
        fprintf(stderr, "accuracy_helpers: clock_getres(CLOCK_MONOTONIC) "
                        "failed: %s\n",
                strerror(errno));
        return 1;
    }
    if (clock_getres(CLOCK_PROCESS_CPUTIME_ID, &cpu) != 0) {
        fprintf(stderr, "accuracy_helpers: "
                        "clock_getres(CLOCK_PROCESS_CPUTIME_ID) failed: %s\n",
                strerror(errno));
        return 1;
    }
    mono_ns = (int64_t)mono.tv_sec * 1000000000LL + (int64_t)mono.tv_nsec;
    cpu_ns = (int64_t)cpu.tv_sec * 1000000000LL + (int64_t)cpu.tv_nsec;
    printf("mode=clock_res clock_name=CLOCK_MONOTONIC resolution_ns=%lld "
           "resolution_seconds=%.9f\n",
           (long long)mono_ns, (double)mono_ns / 1000000000.0);
    printf("mode=clock_res clock_name=CLOCK_PROCESS_CPUTIME_ID "
           "resolution_ns=%lld resolution_seconds=%.9f\n",
           (long long)cpu_ns, (double)cpu_ns / 1000000000.0);
    return 0;
}

static int run_alloc(const char *prog, int argc, char **argv) {
    unsigned long long bytes;
    long page_size;
    unsigned long long touched_pages = 0;
    unsigned char *buffer = NULL;
    unsigned long long offset;
    char line[512];

    if (argc != 4) {
        print_usage(prog);
        return 2;
    }
    if (parse_u64(argv[2], &bytes) != 0) {
        print_usage(prog);
        return 2;
    }
    page_size = sysconf(_SC_PAGESIZE);
    if (page_size <= 0) {
        fprintf(stderr, "accuracy_helpers: sysconf(_SC_PAGESIZE) failed\n");
        return 1;
    }
    if (bytes > 0) {
        buffer = malloc((size_t)bytes);
        if (buffer == NULL) {
            fprintf(stderr, "accuracy_helpers: malloc %llu bytes failed\n",
                    bytes);
            return 1;
        }
        for (offset = 0; offset < bytes; offset += (unsigned long long)page_size) {
            buffer[offset] = (unsigned char)((offset >> 12) & 0xffu);
            touched_pages += 1;
        }
    }
    snprintf(line, sizeof(line),
             "mode=alloc requested_bytes=%llu page_size_bytes=%ld "
             "touched_pages=%llu touched_region_bytes=%llu\n",
             bytes, page_size, touched_pages,
             touched_pages * (unsigned long long)page_size);
    if (append_line(argv[3], line) != 0) {
        fprintf(stderr, "accuracy_helpers: failed to write truth file: %s\n",
                strerror(errno));
        free(buffer);
        return 1;
    }
    free(buffer);
    return 0;
}

int main(int argc, char **argv) {
    if (argc >= 2 && strcmp(argv[1], "clock_res") == 0) {
        return run_clock_res(argv[0], argc, argv);
    }
    if (argc < 4) {
        print_usage(argv[0]);
        return 2;
    }
    if (strcmp(argv[1], "bracket") == 0) {
        return run_bracket(argc, argv);
    }
    if (strcmp(argv[1], "sleep_span") == 0) {
        return run_sleep_span(argv[0], argc, argv);
    }
    if (strcmp(argv[1], "burn") == 0) {
        return run_burn(argv[0], argc, argv);
    }
    if (strcmp(argv[1], "alloc") == 0) {
        return run_alloc(argv[0], argc, argv);
    }
    print_usage(argv[0]);
    return 2;
}
