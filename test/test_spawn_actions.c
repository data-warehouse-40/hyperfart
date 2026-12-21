#include <errno.h>
#include <fcntl.h>
#include <spawn.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

int hyperfart_child_io_create(void **result, int input_kind, const char *input_path,
                              int output_kind, const char *output_path);
void *hyperfart_child_io_actions(void *pointer);
int hyperfart_child_io_read_fd(void *pointer);
void hyperfart_child_io_after_spawn(void *pointer, int spawn_rc);
int hyperfart_child_io_drain(void *pointer);
void hyperfart_child_io_destroy(void *pointer);
void hyperfart_counters_fill_macos(int64_t cycles, int64_t instructions,
                                    int64_t *values, int *present);

#define FD_TRACK_LIMIT 1024

static void snapshot_fds(unsigned char *open_flags)
{
    int i;

    for (i = 0; i < FD_TRACK_LIMIT; ++i)
        open_flags[i] = fcntl(i, F_GETFD) != -1;
}

static int fds_match(const unsigned char *expected)
{
    int i;

    for (i = 0; i < FD_TRACK_LIMIT; ++i)
        if ((fcntl(i, F_GETFD) != -1) != (expected[i] != 0)) return 0;
    return 1;
}

static int test_io_cycles(void)
{
    unsigned char before[FD_TRACK_LIMIT];
    char input_path[128], output_path[128];
    void *pointer = NULL;
    FILE *file;
    int i, status;

    snprintf(input_path, sizeof(input_path),
             "/tmp/hyperfart-spawn-input-%ld.txt", (long)getpid());
    snprintf(output_path, sizeof(output_path),
             "/tmp/hyperfart-spawn-output-%ld.txt", (long)getpid());
    file = fopen(input_path, "w");
    if (file == NULL) return 0;
    fputs("spawn-input\n", file);
    fclose(file);

    snapshot_fds(before);
    for (i = 0; i < 100; ++i) {
        if (hyperfart_child_io_create(&pointer, 0, "", 0, "") != 0) return 0;
        if (pointer == NULL || hyperfart_child_io_actions(pointer) == NULL) return 0;
        if (hyperfart_child_io_read_fd(pointer) != -1) return 0;
        hyperfart_child_io_destroy(pointer);

        if (hyperfart_child_io_create(&pointer, 1, input_path, 3, output_path) != 0)
            return 0;
        hyperfart_child_io_destroy(pointer);

        if (hyperfart_child_io_create(&pointer, 0, "", 1, "") != 0) return 0;
        if (hyperfart_child_io_read_fd(pointer) < 0) return 0;
        hyperfart_child_io_destroy(pointer);

        if (hyperfart_child_io_create(&pointer, 1, input_path, 1, "") != 0)
            return 0;
        hyperfart_child_io_destroy(pointer);

        if (!fds_match(before)) return 0;
    }

    for (i = 0; i < 50; ++i) {
        status = hyperfart_child_io_create(&pointer, 1,
                                           "/nonexistent-hyperfart-input", 0, "");
        if (status == 0 || status != ENOENT || pointer != NULL) return 0;
        status = hyperfart_child_io_create(&pointer, 0, "", 3,
                                           "/nonexistent-hyperfart-dir/out.txt");
        if (status == 0 || status != ENOENT || pointer != NULL) return 0;
        if (!fds_match(before)) return 0;
    }

    {
        char *args[] = {"/bin/cat", NULL};
        char *env[] = {NULL};
        char buffer[64];
        pid_t pid;
        void *actions;

        if (hyperfart_child_io_create(&pointer, 1, input_path, 3, output_path) != 0)
            return 0;
        actions = hyperfart_child_io_actions(pointer);
        if (posix_spawnp(&pid, args[0], actions, NULL, args, env) != 0) return 0;
        hyperfart_child_io_after_spawn(pointer, 0);
        if (waitpid(pid, NULL, 0) != pid) return 0;
        hyperfart_child_io_destroy(pointer);
        if (!fds_match(before)) return 0;
        file = fopen(output_path, "r");
        if (file == NULL) return 0;
        if (fgets(buffer, sizeof(buffer), file) == NULL) {
            fclose(file);
            return 0;
        }
        fclose(file);
        if (buffer[0] == '\0') return 0;
    }

    {
        char *args[] = {"/bin/true", NULL};
        char *env[] = {NULL};
        pid_t pid;
        void *actions;

        if (hyperfart_child_io_create(&pointer, 0, "", 1, "") != 0) return 0;
        actions = hyperfart_child_io_actions(pointer);
        if (hyperfart_child_io_read_fd(pointer) < 0) return 0;
        if (posix_spawnp(&pid, args[0], actions, NULL, args, env) != 0) return 0;
        hyperfart_child_io_after_spawn(pointer, 0);
        if (waitpid(pid, NULL, 0) != pid) return 0;
        if (hyperfart_child_io_drain(pointer) != 0) return 0;
        if (hyperfart_child_io_read_fd(pointer) != -1) return 0;
        hyperfart_child_io_destroy(pointer);
        if (!fds_match(before)) return 0;

        if (hyperfart_child_io_create(&pointer, 0, "", 1, "") != 0) return 0;
        hyperfart_child_io_after_spawn(pointer, 1);
        if (hyperfart_child_io_read_fd(pointer) != -1) return 0;
        hyperfart_child_io_destroy(pointer);
        if (!fds_match(before)) return 0;
    }

    remove(input_path);
    remove(output_path);
    return 1;
}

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
    if (!test_io_cycles()) {
        printf("FAIL: child IO release cycles leaked descriptors or failed setup\n");
        return 1;
    }
    printf("ok: child IO create/destroy and spawn release cycles preserve descriptors\n");
    return 0;
}
