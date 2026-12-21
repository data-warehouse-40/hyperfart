#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <spawn.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/time.h>
#include <time.h>
#include <unistd.h>

#ifdef __linux__
#include <linux/perf_event.h>
#include <sys/syscall.h>
#endif

#ifdef __APPLE__
#include <libproc.h>
#include <signal.h>
#include <sys/wait.h>
#endif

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

int hyperfart_stdout_is_tty(void)
{
    return isatty(1) ? 1 : 0;
}

int hyperfart_stdout_width(int *width)
{
    struct winsize ws;

    if (width == NULL) return 0;
    if (ioctl(1, TIOCGWINSZ, &ws) != 0) return 0;
    *width = (int)ws.ws_col;
    return 1;
}

int hyperfart_stderr_is_tty(void)
{
    return isatty(2) ? 1 : 0;
}

int hyperfart_stderr_width(int *width)
{
    struct winsize ws;

    if (width == NULL) return 0;
    if (ioctl(2, TIOCGWINSZ, &ws) != 0) return 0;
    *width = (int)ws.ws_col;
    return 1;
}

int hyperfart_stderr_write(const char *data, size_t length)
{
    size_t offset = 0;

    if (data == NULL && length > 0) return EINVAL;
    while (offset < length) {
        ssize_t written = write(2, data + offset, length - offset);
        if (written < 0) {
            if (errno == EINTR) continue;
            return errno;
        }
        offset += (size_t)written;
    }
    return 0;
}

static struct sigaction progress_saved_action;
static struct itimerval progress_saved_timer;
static int progress_timer_installed = 0;
static volatile sig_atomic_t progress_alarm_pending = 0;

static void progress_alarm_handler(int signo)
{
    (void)signo;
    progress_alarm_pending = 1;
}

int hyperfart_progress_timer_install(void)
{
    struct sigaction action;
    struct itimerval zero;

    if (progress_timer_installed) return 0;
    memset(&action, 0, sizeof(action));
    action.sa_handler = progress_alarm_handler;
    sigemptyset(&action.sa_mask);
    action.sa_flags = 0;
    if (sigaction(SIGALRM, &action, &progress_saved_action) != 0) return 1;
    if (getitimer(ITIMER_REAL, &progress_saved_timer) != 0) {
        sigaction(SIGALRM, &progress_saved_action, NULL);
        return 1;
    }
    memset(&zero, 0, sizeof(zero));
    setitimer(ITIMER_REAL, &zero, NULL);
    progress_alarm_pending = 0;
    progress_timer_installed = 1;
    return 0;
}

void hyperfart_progress_timer_uninstall(void)
{
    struct itimerval zero;

    if (!progress_timer_installed) return;
    memset(&zero, 0, sizeof(zero));
    setitimer(ITIMER_REAL, &zero, NULL);
    sigaction(SIGALRM, &progress_saved_action, NULL);
    setitimer(ITIMER_REAL, &progress_saved_timer, NULL);
    progress_alarm_pending = 0;
    progress_timer_installed = 0;
}

int hyperfart_progress_timer_arm(int interval_us)
{
    struct itimerval timer;

    if (interval_us <= 0) return EINVAL;
    progress_alarm_pending = 0;
    memset(&timer, 0, sizeof(timer));
    timer.it_value.tv_sec = interval_us / 1000000;
    timer.it_value.tv_usec = interval_us % 1000000;
    timer.it_interval = timer.it_value;
    if (setitimer(ITIMER_REAL, &timer, NULL) != 0) return errno;
    return 0;
}

void hyperfart_progress_timer_disarm(void)
{
    struct itimerval zero;

    memset(&zero, 0, sizeof(zero));
    setitimer(ITIMER_REAL, &zero, NULL);
    progress_alarm_pending = 0;
}

int hyperfart_progress_timer_take_alarm(void)
{
    int pending = progress_alarm_pending ? 1 : 0;
    progress_alarm_pending = 0;
    return pending;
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


#ifdef __linux__
struct hyperfart_counter_group {
    int fds[5];
};
#endif

void *hyperfart_counters_begin(void)
{
#ifdef __linux__
    static const uint32_t configs[5] = {
        PERF_COUNT_HW_CPU_CYCLES,
        PERF_COUNT_HW_INSTRUCTIONS,
        PERF_COUNT_HW_CACHE_REFERENCES,
        PERF_COUNT_HW_CACHE_MISSES,
        PERF_COUNT_HW_BRANCH_MISSES
    };
    struct hyperfart_counter_group *group = calloc(1, sizeof(*group));
    long group_leader = -1;
    int i;

    if (group == NULL) return NULL;
    for (i = 0; i < 5; ++i) group->fds[i] = -1;
    for (i = 0; i < 5; ++i) {
        struct perf_event_attr attr;
        long fd;

        memset(&attr, 0, sizeof(attr));
        attr.type = PERF_TYPE_HARDWARE;
        attr.size = (uint32_t)sizeof(attr);
        attr.config = (uint64_t)configs[i];
        attr.disabled = 1;
        attr.enable_on_exec = 1;
        attr.inherit = 1;
        attr.exclude_kernel = 1;
        attr.exclude_hv = 1;
        fd = syscall(SYS_perf_event_open, &attr, 0, -1, group_leader,
                     (unsigned long)PERF_FLAG_FD_CLOEXEC);
        if (fd < 0) continue;
        group->fds[i] = (int)fd;
        if (group_leader == -1) group_leader = fd;
    }
    return group;
#else
    return NULL;
#endif
}

void hyperfart_counters_fill_macos(int64_t cycles, int64_t instructions,
                                    int64_t *values, int *present)
{
    int i;

    for (i = 0; i < 5; ++i) {
        values[i] = 0;
        present[i] = 0;
    }
    if (cycles > 0) {
        values[0] = cycles;
        present[0] = 1;
    }
    if (instructions > 0) {
        values[1] = instructions;
        present[1] = 1;
    }
}

void hyperfart_counters_before_reap(int pid, int64_t *values, int *present)
{
    int i;

    for (i = 0; i < 5; ++i) {
        values[i] = 0;
        present[i] = 0;
    }
#ifdef __APPLE__
    {
        siginfo_t info;
        struct rusage_info_v4 usage;
        int rc;

        memset(&info, 0, sizeof(info));
        do {
            rc = waitid(P_PID, (id_t)pid, &info, WEXITED | WNOWAIT);
        } while (rc != 0 && errno == EINTR);
        if (rc != 0) return;
        memset(&usage, 0, sizeof(usage));
        if (proc_pid_rusage(pid, RUSAGE_INFO_V4, (rusage_info_t *)&usage) != 0)
            return;
        hyperfart_counters_fill_macos((int64_t)usage.ri_cycles,
                                      (int64_t)usage.ri_instructions,
                                      values, present);
    }
#else
    (void)pid;
#endif
}

void hyperfart_counters_finish(void *pointer, int64_t *values, int *present)
{
#ifdef __linux__
    struct hyperfart_counter_group *group = pointer;
    int i;

    if (group == NULL) return;
    for (i = 0; i < 5; ++i) {
        uint64_t raw = 0;
        ssize_t got;
        int fd = group->fds[i];

        if (fd < 0) continue;
        do {
            got = read(fd, &raw, sizeof(raw));
        } while (got < 0 && errno == EINTR);
        if (got == (ssize_t)sizeof(raw)) {
            values[i] = raw > (uint64_t)INT64_MAX ? INT64_MAX : (int64_t)raw;
            present[i] = 1;
        }
        close(fd);
        group->fds[i] = -1;
    }
    free(group);
#else
    (void)pointer;
    (void)values;
    (void)present;
#endif
}

void hyperfart_counters_abort(void *pointer)
{
#ifdef __linux__
    struct hyperfart_counter_group *group = pointer;
    int i;

    if (group == NULL) return;
    for (i = 0; i < 5; ++i) {
        if (group->fds[i] >= 0) close(group->fds[i]);
    }
    free(group);
#else
    (void)pointer;
#endif
}
