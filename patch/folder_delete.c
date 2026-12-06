/* Stock's delete of a folder (Folder view's multi-select Delete; docs/internals.md, "Folder
 * delete"). */
#include "navigation.h"

/* remove_file (0x5039f0) removes a file with remove() but a folder with rm -rf "<path>" for
 * system(), where the shell still expands $ and backticks: a folder named $NOT removed its parent,
 * and a name could run commands as root. That snprintf (FOLDER_RM_CALL) jumps here: the path goes
 * inside single quotes, each ' as '\''. A path that does not fit n removes nothing. */
int ringnav_folder_rm(char *cmd, unsigned n, const char *fmt, const char *path) {
    unsigned at = sh_quoted(cmd, n, fmt, path);
    return at ? (int)at : snprintf(cmd, n, ":");
}

/* cmd gets fmt up to its quoted "%s", then the path in single quotes, each ' as '\'', and a NUL,
 * all inside n bytes: the length, 0 if fmt has no such "%s" or the path does not fit. The iconv
 * commands (playlists.c) use it too. */
unsigned sh_quoted(char *cmd, unsigned n, const char *fmt, const char *path) {
    const char *q = strstr(fmt, "\"%s\"");
    if (!q) return 0;
    unsigned at = (unsigned)(q - fmt);
    memcpy(cmd, fmt, at);
    cmd[at++] = '\'';
    for (; *path; ++path) {
        unsigned k = *path == '\'' ? 4 : 1;
        if (at + k + 2 > n) return 0; /* the closing ' and NUL */
        memcpy(cmd + at, k == 4 ? "'\\''" : path, k);
        at += k;
    }
    cmd[at++] = '\'';
    cmd[at] = 0;
    return at;
}
