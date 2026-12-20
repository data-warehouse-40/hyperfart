#include <fcntl.h>
#include <spawn.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/wait.h>

int hyperfart_child_io_create(void **result, int input_kind, const char *input_path,
                              int output_kind, const char *output_path);
void *hyperfart_child_io_actions(void *pointer);
void hyperfart_child_io_after_spawn(void *pointer, int spawn_rc);
void hyperfart_child_io_destroy(void *pointer);
void hyperfart_counters_fill_macos(int64_t cycles, int64_t instructions,
                                    int64_t *values, int *present);

int main(void)
{
    struct rlimit original, limited;
    struct stat before[3], after;
    int flags[3], open_before[1024], status, i;
    char *args[] = {"/bin/true", NULL};
    char *env[] = {NULL};
    void *actions;
    void *pointer = NULL;
    pid_t pid;

    for (i = 0; i < 1024; ++i) open_before[i] = fcntl(i, F_GETFD) != -1;
    for (i = 0; i < 3; ++i) {
        flags[i] = fcntl(i, F_GETFD);
        if (flags[i] == -1 || fstat(i, &before[i]) != 0) return 1;
    }
    if (hyperfart_child_io_create(&pointer, 0, "", 0, "") != 0) return 1;
    actions = hyperfart_child_io_actions(pointer);
    if (getrlimit(RLIMIT_NOFILE, &original) != 0) return 1;
    limited = original;
    limited.rlim_cur = 0;
    if (setrlimit(RLIMIT_NOFILE, &limited) != 0) return 1;
    status = posix_spawnp(&pid, args[0], actions, NULL, args, env);
    if (setrlimit(RLIMIT_NOFILE, &original) != 0) return 1;
    if (status == 0) {
        waitpid(pid, NULL, 0);
        return 1;
    }
    hyperfart_child_io_after_spawn(pointer, status);
    hyperfart_child_io_destroy(pointer);
    for (i = 0; i < 1024; ++i)
        if ((fcntl(i, F_GETFD) != -1) != open_before[i]) return 1;
    for (i = 0; i < 3; ++i) {
        if (fcntl(i, F_GETFD) != flags[i] || fstat(i, &after) != 0 ||
            after.st_dev != before[i].st_dev || after.st_ino != before[i].st_ino ||
            after.st_mode != before[i].st_mode || after.st_rdev != before[i].st_rdev)
            return 1;
    }
    printf("ok: stream setup failure preserves parent descriptors (status %d)\n", status);
    {
        int64_t values[5];
        int present[5];
        int i;

        hyperfart_counters_fill_macos(1000, 2000, values, present);
        if (values[0] != 1000 || values[1] != 2000 || !present[0] || !present[1])
            return 1;
        for (i = 2; i < 5; ++i)
            if (values[i] != 0 || present[i]) return 1;
        hyperfart_counters_fill_macos(0, 0, values, present);
        for (i = 0; i < 5; ++i)
            if (values[i] != 0 || present[i]) return 1;
        hyperfart_counters_fill_macos(0, 3000, values, present);
        if (values[0] != 0 || present[0] || values[1] != 3000 || !present[1])
            return 1;
        for (i = 2; i < 5; ++i)
            if (values[i] != 0 || present[i]) return 1;
        printf("ok: macOS counter mapping omits zeros and cache/branch events\n");
    }
    return 0;
}
