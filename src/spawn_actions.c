#include <errno.h>
#include <fcntl.h>
#include <spawn.h>
#include <stdlib.h>

int hyperfart_spawn_actions_create(void **result, int show_output)
{
    posix_spawn_file_actions_t *actions = malloc(sizeof(*actions));
    int status;

    *result = NULL;
    if (actions == NULL) return ENOMEM;
    status = posix_spawn_file_actions_init(actions);
    if (status != 0) {
        free(actions);
        return status;
    }
    status = posix_spawn_file_actions_addopen(actions, 0, "/dev/null", O_RDONLY, 0);
    if (status == 0 && !show_output)
        status = posix_spawn_file_actions_addopen(actions, 1, "/dev/null", O_WRONLY, 0);
    if (status == 0 && !show_output)
        status = posix_spawn_file_actions_addopen(actions, 2, "/dev/null", O_WRONLY, 0);
    if (status != 0) {
        posix_spawn_file_actions_destroy(actions);
        free(actions);
        return status;
    }
    *result = actions;
    return 0;
}

void hyperfart_spawn_actions_destroy(void *pointer)
{
    posix_spawn_file_actions_t *actions = pointer;
    if (actions == NULL) return;
    posix_spawn_file_actions_destroy(actions);
    free(actions);
}
