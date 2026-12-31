#if defined(__APPLE__) && !defined(_DARWIN_C_SOURCE)
#define _DARWIN_C_SOURCE 1
#endif
#define _POSIX_C_SOURCE 200809L

#include <ctype.h>
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <spawn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

extern char **environ;

#define MCP_BENCH_STDOUT_LIMIT 4194304u
#define MCP_BENCH_STDERR_LIMIT 65536u
#define MCP_BENCH_LOCK_PATH_MAX 4096u

struct capture_buf {
    char *data;
    size_t len;
    size_t cap;
    int overflow;
};

static double monotonic_now(void)
{
    struct timespec ts;

    if (clock_gettime(CLOCK_MONOTONIC, &ts) != 0) return 0.0;
    return (double)ts.tv_sec + (double)ts.tv_nsec * 1.0e-9;
}

static void sleep_milliseconds(int milliseconds)
{
    struct timespec request;

    if (milliseconds <= 0) return;
    request.tv_sec = milliseconds / 1000;
    request.tv_nsec = (long)(milliseconds % 1000) * 1000000L;
    while (nanosleep(&request, &request) != 0 && errno == EINTR) {
        /* retry remaining interval */
    }
}

int hyperfart_mcp_bench_lock_acquire(char *path_out, size_t path_out_size,
                                     int *err_no)
{
    const char *base;
    char path[MCP_BENCH_LOCK_PATH_MAX];
    size_t base_len;
    int written;
    int fd;
    int saved;
    int rc;

    if (err_no != NULL) *err_no = 0;
    if (path_out != NULL && path_out_size > 0) path_out[0] = '\0';
    base = getenv("TMPDIR");
    if (base == NULL || base[0] == '\0') base = "/tmp";
    base_len = strlen(base);
    while (base_len > 1 && base[base_len - 1] == '/') base_len -= 1;
    if (base_len == 1 && base[0] == '/') {
        written = snprintf(path, sizeof(path),
                           "/hyperfart-mcp-%lu-benchmark.lock",
                           (unsigned long)getuid());
    } else {
        written = snprintf(path, sizeof(path),
                           "%.*s/hyperfart-mcp-%lu-benchmark.lock",
                           (int)base_len, base, (unsigned long)getuid());
    }
    if (written < 0 || (size_t)written >= sizeof(path)) {
        if (path_out != NULL && path_out_size > 0) {
            snprintf(path_out, path_out_size, "%.*s/hyperfart-mcp-%lu-benchmark.lock",
                     (int)base_len, base, (unsigned long)getuid());
        }
        if (err_no != NULL) *err_no = ENAMETOOLONG;
        return -2;
    }
    if (path_out != NULL && path_out_size > 0) {
        snprintf(path_out, path_out_size, "%s", path);
    }
    fd = open(path, O_CREAT | O_RDWR | O_CLOEXEC | O_NOFOLLOW, 0600);
    if (fd < 0) {
        saved = errno;
        if (err_no != NULL) *err_no = saved;
        return -2;
    }
    rc = flock(fd, LOCK_EX | LOCK_NB);
    if (rc != 0) {
        saved = errno;
        close(fd);
        if (err_no != NULL) *err_no = saved;
        if (saved == EWOULDBLOCK || saved == EAGAIN) return -1;
        return -2;
    }
    return fd;
}

void hyperfart_mcp_bench_lock_release(int fd)
{
    if (fd >= 0) {
        (void)flock(fd, LOCK_UN);
        (void)close(fd);
    }
}

int hyperfart_mcp_read_loadavg(double *load1, double *load5, double *load15,
                               long *running, long *total, long *last_pid)
{
    int fd;
    char buffer[256];
    size_t length;
    ssize_t count;
    int consumed;
    int fields;
    double a;
    double b;
    double c;
    long r;
    long t;
    long p;
    size_t i;

    if (load1 == NULL || load5 == NULL || load15 == NULL ||
        running == NULL || total == NULL || last_pid == NULL) {
        return -1;
    }
    fd = open("/proc/loadavg", O_RDONLY | O_CLOEXEC);
    if (fd < 0) return -1;
    length = 0;
    while (length + 1 < sizeof(buffer)) {
        count = read(fd, buffer + length, sizeof(buffer) - 1 - length);
        if (count > 0) {
            length += (size_t)count;
            continue;
        }
        if (count == 0) break;
        if (errno == EINTR) continue;
        close(fd);
        return -1;
    }
    close(fd);
    if (length == 0) return -1;
    buffer[length] = '\0';
    consumed = 0;
    fields = sscanf(buffer, "%lf %lf %lf %ld/%ld %ld %n",
                    &a, &b, &c, &r, &t, &p, &consumed);
    if (fields != 6) return -1;
    for (i = (size_t)consumed; i < length; i += 1) {
        if (!isspace((unsigned char)buffer[i])) return -1;
    }
    if (!(a == a) || !(b == b) || !(c == c)) return -1;
    if (a > 1.0e300 || a < -1.0e300 ||
        b > 1.0e300 || b < -1.0e300 ||
        c > 1.0e300 || c < -1.0e300) {
        return -1;
    }
    if (r < 0 || t < 0 || p < 0) return -1;
    *load1 = a;
    *load5 = b;
    *load15 = c;
    *running = r;
    *total = t;
    *last_pid = p;
    return 0;
}

static int capture_init(struct capture_buf *capture)
{
    capture->data = malloc(256);
    if (capture->data == NULL) {
        capture->len = 0;
        capture->cap = 0;
        capture->overflow = 0;
        return -1;
    }
    capture->cap = 256;
    capture->len = 0;
    capture->overflow = 0;
    capture->data[0] = '\0';
    return 0;
}

static void capture_release(struct capture_buf *capture)
{
    free(capture->data);
    capture->data = NULL;
    capture->len = 0;
    capture->cap = 0;
}

static int capture_append(struct capture_buf *capture, const char *data,
                          size_t length, size_t limit)
{
    size_t need;
    size_t new_cap;
    char *grown;

    if (capture->overflow) return 1;
    if (length > limit - capture->len) {
        capture->overflow = 1;
        return 1;
    }
    need = capture->len + length + 1;
    if (need > capture->cap) {
        new_cap = capture->cap;
        while (new_cap < need) {
            if (new_cap > (limit + 1) / 2) {
                new_cap = limit + 1;
                break;
            }
            new_cap *= 2;
        }
        if (new_cap < need) new_cap = need;
        grown = realloc(capture->data, new_cap);
        if (grown == NULL) return -1;
        capture->data = grown;
        capture->cap = new_cap;
    }
    memcpy(capture->data + capture->len, data, length);
    capture->len += length;
    capture->data[capture->len] = '\0';
    return 0;
}

static int set_cloexec(int fd)
{
    int flags = fcntl(fd, F_GETFD);

    if (flags < 0) return -1;
    return fcntl(fd, F_SETFD, flags | FD_CLOEXEC);
}

static int set_nonblocking(int fd)
{
    int flags = fcntl(fd, F_GETFL);

    if (flags < 0) return -1;
    return fcntl(fd, F_SETFL, flags | O_NONBLOCK);
}

static int group_exists(pid_t pgid)
{
    if (pgid <= 0) return 0;
    if (kill(-pgid, 0) == 0) return 1;
    return errno == EPERM;
}

static void signal_group(pid_t pgid, int signal_number)
{
    if (pgid > 0) (void)kill(-pgid, signal_number);
}

static pid_t wait_retry(pid_t pid, int *status, int options)
{
    pid_t result;

    do {
        result = waitpid(pid, status, options);
    } while (result < 0 && errno == EINTR);
    return result;
}

static void terminate_and_reap_leader(pid_t pid, int *status, int *reaped,
                                      int *wait_error)
{
    double deadline;
    pid_t result;

    signal_group(pid, SIGTERM);
    deadline = monotonic_now() + 0.5;
    while (!*reaped && monotonic_now() < deadline) {
        result = wait_retry(pid, status, WNOHANG);
        if (result == pid) {
            *reaped = 1;
            break;
        }
        if (result < 0) {
            if (wait_error != NULL && *wait_error == 0) *wait_error = errno;
            break;
        }
        sleep_milliseconds(10);
    }
    signal_group(pid, SIGKILL);
    if (!*reaped) {
        result = wait_retry(pid, status, 0);
        if (result == pid) {
            *reaped = 1;
        } else if (result < 0 && wait_error != NULL && *wait_error == 0) {
            *wait_error = errno;
        }
    }
    signal_group(pid, SIGKILL);
}

static void cleanup_remaining_group(pid_t pgid, int graceful)
{
    double deadline;

    if (!group_exists(pgid)) return;
    if (!graceful) {
        signal_group(pgid, SIGKILL);
        return;
    }
    signal_group(pgid, SIGTERM);
    deadline = monotonic_now() + 0.5;
    while (group_exists(pgid) && monotonic_now() < deadline) {
        sleep_milliseconds(10);
    }
    signal_group(pgid, SIGKILL);
}

static int drain_capture(int fd, struct capture_buf *capture, size_t limit,
                         int *open_flag)
{
    char buffer[65536];
    ssize_t count;
    int rc;

    if (!*open_flag) return 0;
    for (;;) {
        count = read(fd, buffer, sizeof(buffer));
        if (count > 0) {
            rc = capture_append(capture, buffer, (size_t)count, limit);
            if (rc != 0) return rc;
        } else if (count == 0) {
            close(fd);
            *open_flag = 0;
            return 0;
        } else if (errno == EINTR) {
            continue;
        } else if (errno == EAGAIN || errno == EWOULDBLOCK) {
            return 0;
        } else {
            int saved = errno;
            close(fd);
            *open_flag = 0;
            errno = saved;
            return -1;
        }
    }
}

static int make_equals_argument(const char *prefix, const char *value,
                                char **out)
{
    size_t prefix_len = strlen(prefix);
    size_t value_len = strlen(value);
    char *arg = malloc(prefix_len + value_len + 1);

    if (arg == NULL) return -1;
    memcpy(arg, prefix, prefix_len);
    memcpy(arg + prefix_len, value, value_len + 1);
    *out = arg;
    return 0;
}

int hyperfart_mcp_bench_run(
    const char *exe, int use_path,
    const char *runs, const char *warmup,
    int has_shell, const char *shell,
    int has_env, const char *env,
    int has_metrics, const char *metrics,
    int list_count,
    const char *list_name1, const char *list_values1,
    const char *list_name2, const char *list_values2,
    const char *list_name3, const char *list_values3,
    const char *list_name4, const char *list_values4,
    int has_range,
    const char *range_name, const char *range_min, const char *range_max,
    int has_range_step, const char *range_step,
    int has_ignore_failure, const char *ignore_failure,
    int has_command_name, const char *command_name,
    int has_prepare, const char *prepare,
    int has_setup, const char *setup,
    int has_conclude, const char *conclude,
    int has_cleanup, const char *cleanup,
    const char *command,
    double timeout_seconds,
    char **stdout_out, size_t *stdout_len,
    char **stderr_out, size_t *stderr_len,
    double *elapsed_seconds,
    int *child_exit_code, int *term_signal, int *err_no)
{
    struct capture_buf out_capture;
    struct capture_buf err_capture;
    int out_capture_ready = 0;
    int err_capture_ready = 0;
    int out_pipe[2] = {-1, -1};
    int err_pipe[2] = {-1, -1};
    int stdout_fd = -1;
    int stderr_fd = -1;
    int out_open = 0;
    int err_open = 0;
    posix_spawn_file_actions_t actions;
    int actions_ready = 0;
    posix_spawnattr_t attr;
    int attr_ready = 0;
    char *arg_shell = NULL;
    char *arg_env = NULL;
    char *arg_metrics = NULL;
    char *arg_ignore_failure = NULL;
    char *arg_command_name = NULL;
    char *arg_prepare = NULL;
    char *arg_setup = NULL;
    char *arg_conclude = NULL;
    char *arg_cleanup = NULL;
    const char *list_names[4];
    const char *list_values[4];
    char *argv[64];
    int argc = 0;
    int arg_index;
    pid_t pid = 0;
    int spawn_rc;
    int status = 0;
    int child_reaped = 0;
    int timed_out = 0;
    int overflow_code = 0;
    int wait_error = 0;
    int pipe_error = 0;
    int result_status = 0;
    int have_reap_time = 0;
    double start_time;
    double reap_time = 0.0;
    double deadline;
    double elapsed;
    struct pollfd pfds[2];
    nfds_t nfds;
    int out_index;
    int err_index;
    int poll_rc;
    int timeout_ms;
    double now;
    double remaining;
    pid_t wait_result;
    int rc;

    if (stdout_out != NULL) *stdout_out = NULL;
    if (stdout_len != NULL) *stdout_len = 0;
    if (stderr_out != NULL) *stderr_out = NULL;
    if (stderr_len != NULL) *stderr_len = 0;
    if (elapsed_seconds != NULL) *elapsed_seconds = 0.0;
    if (child_exit_code != NULL) *child_exit_code = 0;
    if (term_signal != NULL) *term_signal = 0;
    if (err_no != NULL) *err_no = 0;

    if (exe == NULL || runs == NULL || warmup == NULL || command == NULL) {
        if (err_no != NULL) *err_no = EINVAL;
        return 3;
    }
    if (list_count < 0 || list_count > 4) {
        if (err_no != NULL) *err_no = EINVAL;
        return 3;
    }
    if (has_range != 0 && has_range != 1) {
        if (err_no != NULL) *err_no = EINVAL;
        return 3;
    }
    if (list_count > 0 && has_range) {
        if (err_no != NULL) *err_no = EINVAL;
        return 3;
    }
    list_names[0] = list_name1;
    list_values[0] = list_values1;
    list_names[1] = list_name2;
    list_values[1] = list_values2;
    list_names[2] = list_name3;
    list_values[2] = list_values3;
    list_names[3] = list_name4;
    list_values[3] = list_values4;
    for (arg_index = 0; arg_index < list_count; arg_index += 1) {
        if (list_names[arg_index] == NULL ||
            list_values[arg_index] == NULL) {
            if (err_no != NULL) *err_no = EINVAL;
            return 3;
        }
    }
    if (has_range) {
        if (range_name == NULL || range_min == NULL || range_max == NULL) {
            if (err_no != NULL) *err_no = EINVAL;
            return 3;
        }
        if (has_range_step && range_step == NULL) {
            if (err_no != NULL) *err_no = EINVAL;
            return 3;
        }
    }
    if (capture_init(&out_capture) != 0) {
        if (err_no != NULL) *err_no = ENOMEM;
        return 3;
    }
    out_capture_ready = 1;
    if (capture_init(&err_capture) != 0) {
        capture_release(&out_capture);
        if (err_no != NULL) *err_no = ENOMEM;
        return 3;
    }
    err_capture_ready = 1;

    if (has_shell) {
        if (shell == NULL ||
            make_equals_argument("--shell=", shell, &arg_shell) != 0) {
            result_status = 3;
            if (err_no != NULL) *err_no = EINVAL;
            goto cleanup;
        }
    }
    if (has_env) {
        if (env == NULL ||
            make_equals_argument("--env=", env, &arg_env) != 0) {
            result_status = 3;
            if (err_no != NULL) *err_no = EINVAL;
            goto cleanup;
        }
    }
    if (has_metrics) {
        if (metrics == NULL ||
            make_equals_argument("--metrics=", metrics, &arg_metrics) != 0) {
            result_status = 3;
            if (err_no != NULL) *err_no = EINVAL;
            goto cleanup;
        }
    }
    if (has_ignore_failure) {
        if (ignore_failure == NULL ||
            make_equals_argument("--ignore-failure=", ignore_failure,
                                 &arg_ignore_failure) != 0) {
            result_status = 3;
            if (err_no != NULL) *err_no = EINVAL;
            goto cleanup;
        }
    }
    if (has_command_name) {
        if (command_name == NULL ||
            make_equals_argument("--command-name=", command_name,
                                 &arg_command_name) != 0) {
            result_status = 3;
            if (err_no != NULL) *err_no = EINVAL;
            goto cleanup;
        }
    }
    if (has_prepare) {
        if (prepare == NULL ||
            make_equals_argument("--prepare=", prepare, &arg_prepare) != 0) {
            result_status = 3;
            if (err_no != NULL) *err_no = EINVAL;
            goto cleanup;
        }
    }
    if (has_setup) {
        if (setup == NULL ||
            make_equals_argument("--setup=", setup, &arg_setup) != 0) {
            result_status = 3;
            if (err_no != NULL) *err_no = EINVAL;
            goto cleanup;
        }
    }
    if (has_conclude) {
        if (conclude == NULL ||
            make_equals_argument("--conclude=", conclude, &arg_conclude) != 0) {
            result_status = 3;
            if (err_no != NULL) *err_no = EINVAL;
            goto cleanup;
        }
    }
    if (has_cleanup) {
        if (cleanup == NULL ||
            make_equals_argument("--cleanup=", cleanup, &arg_cleanup) != 0) {
            result_status = 3;
            if (err_no != NULL) *err_no = EINVAL;
            goto cleanup;
        }
    }

    argv[argc++] = (char *)exe;
    argv[argc++] = (char *)"--style";
    argv[argc++] = (char *)"none";
    argv[argc++] = (char *)"--export-json";
    argv[argc++] = (char *)"-";
    argv[argc++] = (char *)"--runs";
    argv[argc++] = (char *)runs;
    argv[argc++] = (char *)"--warmup";
    argv[argc++] = (char *)warmup;
    if (arg_shell != NULL) argv[argc++] = arg_shell;
    if (arg_env != NULL) argv[argc++] = arg_env;
    if (arg_metrics != NULL) argv[argc++] = arg_metrics;
    for (arg_index = 0; arg_index < list_count; arg_index += 1) {
        argv[argc++] = (char *)"-L";
        argv[argc++] = (char *)list_names[arg_index];
        argv[argc++] = (char *)list_values[arg_index];
    }
    if (has_range) {
        argv[argc++] = (char *)"-P";
        argv[argc++] = (char *)range_name;
        argv[argc++] = (char *)range_min;
        argv[argc++] = (char *)range_max;
        if (has_range_step) {
            argv[argc++] = (char *)"-D";
            argv[argc++] = (char *)range_step;
        }
    }
    if (arg_ignore_failure != NULL) argv[argc++] = arg_ignore_failure;
    if (arg_command_name != NULL) argv[argc++] = arg_command_name;
    if (arg_prepare != NULL) argv[argc++] = arg_prepare;
    if (arg_setup != NULL) argv[argc++] = arg_setup;
    if (arg_conclude != NULL) argv[argc++] = arg_conclude;
    if (arg_cleanup != NULL) argv[argc++] = arg_cleanup;
    argv[argc++] = (char *)"--";
    argv[argc++] = (char *)command;
    argv[argc] = NULL;

    if (pipe(out_pipe) != 0) {
        pipe_error = errno;
        result_status = 3;
        goto cleanup;
    }
    if (pipe(err_pipe) != 0) {
        pipe_error = errno;
        result_status = 3;
        goto cleanup;
    }
    if (set_cloexec(out_pipe[0]) != 0 || set_cloexec(out_pipe[1]) != 0 ||
        set_cloexec(err_pipe[0]) != 0 || set_cloexec(err_pipe[1]) != 0) {
        pipe_error = errno;
        result_status = 3;
        goto cleanup;
    }

    spawn_rc = posix_spawn_file_actions_init(&actions);
    if (spawn_rc != 0) {
        pipe_error = spawn_rc;
        result_status = 3;
        goto cleanup;
    }
    actions_ready = 1;
    spawn_rc = posix_spawn_file_actions_addopen(&actions, 0, "/dev/null",
                                                 O_RDONLY, 0);
    if (spawn_rc == 0) {
        spawn_rc = posix_spawn_file_actions_adddup2(&actions, out_pipe[1], 1);
    }
    if (spawn_rc == 0 && out_pipe[1] != 1) {
        spawn_rc = posix_spawn_file_actions_addclose(&actions, out_pipe[1]);
    }
    if (spawn_rc == 0) {
        spawn_rc = posix_spawn_file_actions_adddup2(&actions, err_pipe[1], 2);
    }
    if (spawn_rc == 0 && err_pipe[1] != 2) {
        spawn_rc = posix_spawn_file_actions_addclose(&actions, err_pipe[1]);
    }
    if (spawn_rc == 0) {
        spawn_rc = posix_spawn_file_actions_addclose(&actions, out_pipe[0]);
    }
    if (spawn_rc == 0) {
        spawn_rc = posix_spawn_file_actions_addclose(&actions, err_pipe[0]);
    }
    if (spawn_rc != 0) {
        pipe_error = spawn_rc;
        result_status = 3;
        goto cleanup;
    }

    spawn_rc = posix_spawnattr_init(&attr);
    if (spawn_rc != 0) {
        pipe_error = spawn_rc;
        result_status = 3;
        goto cleanup;
    }
    attr_ready = 1;
    spawn_rc = posix_spawnattr_setflags(&attr, POSIX_SPAWN_SETPGROUP);
    if (spawn_rc == 0) {
        spawn_rc = posix_spawnattr_setpgroup(&attr, 0);
    }
    if (spawn_rc != 0) {
        pipe_error = spawn_rc;
        result_status = 3;
        goto cleanup;
    }

    start_time = monotonic_now();
    deadline = start_time + timeout_seconds;
    if (use_path) {
        spawn_rc = posix_spawnp(&pid, exe, &actions, &attr, argv, environ);
    } else {
        spawn_rc = posix_spawn(&pid, exe, &actions, &attr, argv, environ);
    }
    if (spawn_rc != 0) {
        if (err_no != NULL) *err_no = spawn_rc;
        result_status = 2;
        goto cleanup;
    }

    close(out_pipe[1]);
    out_pipe[1] = -1;
    close(err_pipe[1]);
    err_pipe[1] = -1;
    stdout_fd = out_pipe[0];
    out_pipe[0] = -1;
    stderr_fd = err_pipe[0];
    err_pipe[0] = -1;
    out_open = 1;
    err_open = 1;
    if (set_nonblocking(stdout_fd) != 0 || set_nonblocking(stderr_fd) != 0) {
        pipe_error = errno;
    }

    while (pipe_error == 0 && !child_reaped && overflow_code == 0) {
        wait_result = wait_retry(pid, &status, WNOHANG);
        if (wait_result == pid) {
            child_reaped = 1;
            reap_time = monotonic_now();
            have_reap_time = 1;
            break;
        }
        if (wait_result < 0) {
            wait_error = errno;
            break;
        }
        now = monotonic_now();
        if (now >= deadline) {
            timed_out = 1;
            break;
        }
        remaining = deadline - now;
        timeout_ms = (int)(remaining * 1000.0);
        if (timeout_ms < 1) timeout_ms = 1;
        if (timeout_ms > 50) timeout_ms = 50;
        nfds = 0;
        out_index = -1;
        err_index = -1;
        if (out_open) {
            pfds[nfds].fd = stdout_fd;
            pfds[nfds].events = POLLIN;
            pfds[nfds].revents = 0;
            out_index = (int)nfds;
            nfds += 1;
        }
        if (err_open) {
            pfds[nfds].fd = stderr_fd;
            pfds[nfds].events = POLLIN;
            pfds[nfds].revents = 0;
            err_index = (int)nfds;
            nfds += 1;
        }
        if (nfds > 0) {
            poll_rc = poll(pfds, nfds, timeout_ms);
        } else {
            sleep_milliseconds(timeout_ms);
            poll_rc = 0;
        }
        if (poll_rc < 0) {
            if (errno == EINTR) continue;
            pipe_error = errno;
            break;
        }
        if (poll_rc > 0) {
            if (out_index >= 0 && pfds[out_index].revents != 0) {
                rc = drain_capture(stdout_fd, &out_capture,
                                   MCP_BENCH_STDOUT_LIMIT, &out_open);
                if (rc == 1) {
                    overflow_code = 4;
                    break;
                }
                if (rc < 0) {
                    pipe_error = errno;
                    break;
                }
            }
            if (err_index >= 0 && pfds[err_index].revents != 0) {
                rc = drain_capture(stderr_fd, &err_capture,
                                   MCP_BENCH_STDERR_LIMIT, &err_open);
                if (rc == 1) {
                    overflow_code = 5;
                    break;
                }
                if (rc < 0) {
                    pipe_error = errno;
                    break;
                }
            }
        }
    }

    if (!child_reaped) {
        terminate_and_reap_leader(pid, &status, &child_reaped, &wait_error);
        if (child_reaped && !have_reap_time) {
            reap_time = monotonic_now();
            have_reap_time = 1;
        }
    }
    if (child_reaped && !timed_out && overflow_code == 0 &&
        pipe_error == 0 && wait_error == 0) {
        if (WIFEXITED(status) && WEXITSTATUS(status) == 0) {
            cleanup_remaining_group(pid, 0);
        } else {
            cleanup_remaining_group(pid, 1);
        }
    } else if (child_reaped) {
        signal_group(pid, SIGKILL);
    }

    if (overflow_code == 0 && pipe_error == 0) {
        if (out_open) {
            rc = drain_capture(stdout_fd, &out_capture,
                               MCP_BENCH_STDOUT_LIMIT, &out_open);
            if (rc == 1) overflow_code = 4;
            else if (rc < 0) pipe_error = errno;
        }
        if (err_open) {
            rc = drain_capture(stderr_fd, &err_capture,
                               MCP_BENCH_STDERR_LIMIT, &err_open);
            if (rc == 1 && overflow_code == 0) overflow_code = 5;
            else if (rc < 0 && pipe_error == 0) pipe_error = errno;
        }
    }
    if (stdout_fd >= 0 && out_open) {
        close(stdout_fd);
        out_open = 0;
    }
    if (stderr_fd >= 0 && err_open) {
        close(stderr_fd);
        err_open = 0;
    }

    if (have_reap_time) {
        elapsed = reap_time - start_time;
    } else {
        elapsed = monotonic_now() - start_time;
    }
    if (!(elapsed >= 0.0) || elapsed > 1.0e300) elapsed = 0.0;
    if (elapsed_seconds != NULL) *elapsed_seconds = elapsed;

    if (timed_out) {
        result_status = 1;
    } else if (overflow_code != 0) {
        result_status = overflow_code;
    } else if (pipe_error != 0) {
        result_status = 3;
        if (err_no != NULL) *err_no = pipe_error;
    } else if (wait_error != 0) {
        result_status = 3;
        if (err_no != NULL) *err_no = wait_error;
    } else if (!child_reaped) {
        result_status = 3;
        if (err_no != NULL) *err_no = ECHILD;
    } else if (WIFEXITED(status)) {
        int exit_code = WEXITSTATUS(status);
        if (exit_code == 0) {
            result_status = 0;
        } else {
            result_status = 6;
            if (child_exit_code != NULL) *child_exit_code = exit_code;
        }
    } else if (WIFSIGNALED(status)) {
        int signal_number = WTERMSIG(status);
        result_status = 7;
        if (term_signal != NULL) *term_signal = signal_number;
        if (child_exit_code != NULL) *child_exit_code = 128 + signal_number;
    } else {
        result_status = 3;
        if (err_no != NULL) *err_no = ECHILD;
    }

cleanup:
    if (out_pipe[0] >= 0) close(out_pipe[0]);
    if (out_pipe[1] >= 0) close(out_pipe[1]);
    if (err_pipe[0] >= 0) close(err_pipe[0]);
    if (err_pipe[1] >= 0) close(err_pipe[1]);
    if (stdout_fd >= 0 && out_open) close(stdout_fd);
    if (stderr_fd >= 0 && err_open) close(stderr_fd);
    if (actions_ready) posix_spawn_file_actions_destroy(&actions);
    if (attr_ready) posix_spawnattr_destroy(&attr);
    free(arg_shell);
    free(arg_env);
    free(arg_metrics);
    free(arg_ignore_failure);
    free(arg_command_name);
    free(arg_prepare);
    free(arg_setup);
    free(arg_conclude);
    free(arg_cleanup);
    if (out_capture_ready) {
        if (stdout_out != NULL) {
            *stdout_out = out_capture.data;
            out_capture.data = NULL;
        }
        if (stdout_len != NULL) *stdout_len = out_capture.len;
        if (out_capture.data != NULL) capture_release(&out_capture);
    }
    if (err_capture_ready) {
        if (stderr_out != NULL) {
            *stderr_out = err_capture.data;
            err_capture.data = NULL;
        }
        if (stderr_len != NULL) *stderr_len = err_capture.len;
        if (err_capture.data != NULL) capture_release(&err_capture);
    }
    if (result_status == 3 && err_no != NULL && *err_no == 0 && pipe_error != 0) {
        *err_no = pipe_error;
    }
    return result_status;
}
