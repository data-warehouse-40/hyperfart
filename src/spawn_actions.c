#include <errno.h>
#include <fcntl.h>
#include <spawn.h>
#include <stdlib.h>
#include <time.h>
#include <unistd.h>

void hyperfart_child_io_destroy(void *pointer);

struct hyperfart_child_io {
    posix_spawn_file_actions_t actions;
    int actions_initialized;
    int read_fd;
    int write_fd;
    int input_fd;
    int output_fd;
};

static void close_fd(int *fd)
{
    if (*fd >= 0) {
        close(*fd);
        *fd = -1;
    }
}

static int set_cloexec(int fd)
{
    int flags = fcntl(fd, F_GETFD);
    if (flags < 0) return errno;
    if (fcntl(fd, F_SETFD, flags | FD_CLOEXEC) < 0) return errno;
    return 0;
}

static int create_actions(struct hyperfart_child_io *ctx, int input_kind,
                          const char *input_path, int output_kind,
                          const char *output_path)
{
    int status = 0;
    int fd;

    if (input_kind == 0) {
        status = posix_spawn_file_actions_addopen(&ctx->actions, 0, "/dev/null",
                                                  O_RDONLY, 0);
    } else {
        fd = open(input_path, O_RDONLY);
        if (fd < 0) return errno;
        ctx->input_fd = fd;
        status = posix_spawn_file_actions_adddup2(&ctx->actions, fd, 0);
        if (status == 0 && fd != 0)
            status = posix_spawn_file_actions_addclose(&ctx->actions, fd);
    }

    if (status == 0) {
        if (output_kind == 0) {
            status = posix_spawn_file_actions_addopen(&ctx->actions, 1, "/dev/null",
                                                      O_WRONLY, 0);
            if (status == 0)
                status = posix_spawn_file_actions_addopen(&ctx->actions, 2,
                                                          "/dev/null", O_WRONLY, 0);
        } else if (output_kind == 2) {
            /* inherit stdout and stderr */
        } else if (output_kind == 3) {
            fd = open(output_path, O_WRONLY | O_CREAT | O_TRUNC, 0666);
            if (fd < 0) return errno;
            ctx->output_fd = fd;
            status = posix_spawn_file_actions_adddup2(&ctx->actions, fd, 1);
            if (status == 0 && fd != 1)
                status = posix_spawn_file_actions_addclose(&ctx->actions, fd);
            if (status == 0)
                status = posix_spawn_file_actions_addopen(&ctx->actions, 2,
                                                          "/dev/null", O_WRONLY, 0);
        } else {
            int fds[2];
            if (pipe(fds) != 0) return errno;
            status = set_cloexec(fds[0]);
            if (status != 0) {
                close(fds[0]);
                close(fds[1]);
                return status;
            }
            ctx->read_fd = fds[0];
            ctx->write_fd = fds[1];
            status = posix_spawn_file_actions_adddup2(&ctx->actions, fds[1], 1);
            if (status == 0 && fds[1] != 1)
                status = posix_spawn_file_actions_addclose(&ctx->actions, fds[1]);
            if (status == 0)
                status = posix_spawn_file_actions_addopen(&ctx->actions, 2,
                                                          "/dev/null", O_WRONLY, 0);
        }
    }
    return status;
}

int hyperfart_child_io_create(void **result, int input_kind, const char *input_path,
                              int output_kind, const char *output_path)
{
    struct hyperfart_child_io *ctx = calloc(1, sizeof(*ctx));
    int status;

    *result = NULL;
    if (ctx == NULL) return ENOMEM;
    ctx->read_fd = -1;
    ctx->write_fd = -1;
    ctx->input_fd = -1;
    ctx->output_fd = -1;
    status = posix_spawn_file_actions_init(&ctx->actions);
    if (status != 0) {
        free(ctx);
        return status;
    }
    ctx->actions_initialized = 1;
    status = create_actions(ctx, input_kind, input_path, output_kind, output_path);
    if (status != 0) {
        hyperfart_child_io_destroy(ctx);
        return status;
    }
    *result = ctx;
    return 0;
}

void *hyperfart_child_io_actions(void *pointer)
{
    struct hyperfart_child_io *ctx = pointer;
    return ctx == NULL ? NULL : &ctx->actions;
}

int hyperfart_child_io_read_fd(void *pointer)
{
    struct hyperfart_child_io *ctx = pointer;
    return ctx == NULL ? -1 : ctx->read_fd;
}

void hyperfart_child_io_after_spawn(void *pointer, int spawn_rc)
{
    struct hyperfart_child_io *ctx = pointer;
    if (ctx == NULL) return;
    close_fd(&ctx->write_fd);
    close_fd(&ctx->input_fd);
    close_fd(&ctx->output_fd);
    if (spawn_rc != 0) close_fd(&ctx->read_fd);
}

int hyperfart_child_io_drain(void *pointer)
{
    struct hyperfart_child_io *ctx = pointer;
    char buffer[65536];

    if (ctx == NULL || ctx->read_fd < 0) return 0;
    for (;;) {
        ssize_t count = read(ctx->read_fd, buffer, sizeof(buffer));
        if (count > 0) continue;
        if (count == 0) break;
        if (errno == EINTR) continue;
        break;
    }
    close_fd(&ctx->read_fd);
    return 0;
}

void hyperfart_child_io_destroy(void *pointer)
{
    struct hyperfart_child_io *ctx = pointer;
    if (ctx == NULL) return;
    close_fd(&ctx->read_fd);
    close_fd(&ctx->write_fd);
    close_fd(&ctx->input_fd);
    close_fd(&ctx->output_fd);
    if (ctx->actions_initialized) posix_spawn_file_actions_destroy(&ctx->actions);
    free(ctx);
}

int hyperfart_random_offset_length(int *length)
{
    int fd;
    int attempts;
    unsigned char buffer[2];

    if (length == NULL) return EINVAL;
    fd = open("/dev/urandom", O_RDONLY);
    if (fd >= 0) {
        for (attempts = 0; attempts < 1024; ++attempts) {
            ssize_t count = read(fd, buffer, sizeof(buffer));
            unsigned value;
            if (count < 0 && errno == EINTR) {
                --attempts;
                continue;
            }
            if (count != 2) break;
            value = ((unsigned)buffer[0] << 8) | (unsigned)buffer[1];
            if (value < 61440u) {
                close(fd);
                *length = (int)(value % 4096u);
                return 0;
            }
        }
        close(fd);
        if (attempts == 1024) {
            *length = (int)(((unsigned)buffer[0] << 8 | buffer[1]) % 4096u);
            return 0;
        }
    }
    {
        struct timespec ts;
        unsigned long long mix = (unsigned long long)getpid();
        if (clock_gettime(CLOCK_REALTIME, &ts) == 0) {
            mix ^= (unsigned long long)ts.tv_sec * 0x9e3779b97f4a7c15ULL;
            mix ^= (unsigned long long)ts.tv_nsec + 0x9e3779b97f4a7c15ULL +
                   (mix << 6) + (mix >> 2);
        }
        mix ^= mix >> 30;
        mix *= 0xbf58476d1ce4e5b9ULL;
        mix ^= mix >> 27;
        mix *= 0x94d049bb133111ebULL;
        mix ^= mix >> 31;
        *length = (int)(mix % 4096ULL);
        return 0;
    }
}
