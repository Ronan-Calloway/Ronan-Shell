/* Native zero-overhead IPC trigger for Ronan Shell popups and daemons. */
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <libgen.h>
#include <pwd.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <sys/types.h>
#include <sys/un.h>
#include <unistd.h>

static void build_runtime_sock(char *out, size_t sz, const char *name) {
    const char *rt = getenv("XDG_RUNTIME_DIR");
    if (rt && rt[0] != '\0') {
        snprintf(out, sz, "%s/ronan-shell/%s", rt, name);
    } else {
        snprintf(out, sz, "/run/user/%lu/ronan-shell/%s", (unsigned long)getuid(), name);
    }
}

static void get_scripts_dir(char *out, size_t sz) {
    char exe_buf[4096];
    ssize_t n = readlink("/proc/self/exe", exe_buf, sizeof(exe_buf) - 1);
    if (n > 0) {
        exe_buf[n] = '\0';
        char *dir = dirname(exe_buf);
        snprintf(out, sz, "%s", dir);
        return;
    }
    const char *home = getenv("HOME");
    if (!home || !home[0]) {
        struct passwd *pw = getpwuid(getuid());
        home = (pw && pw->pw_dir) ? pw->pw_dir : "/tmp";
    }
    snprintf(out, sz, "%s/.config/ronan-shell/scripts", home);
}

static int send_sock_cmd(const char *sock_path, const char *cmd, char *reply, size_t reply_sz) {
    if (strlen(sock_path) >= sizeof(((struct sockaddr_un *)0)->sun_path)) {
        return -1;
    }
    int fd = socket(AF_UNIX, SOCK_STREAM, 0);
    if (fd < 0) {
        return -1;
    }

    struct timeval tv = {.tv_sec = 1, .tv_usec = 500000};
    setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));
    setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &tv, sizeof(tv));

    struct sockaddr_un addr;
    memset(&addr, 0, sizeof(addr));
    addr.sun_family = AF_UNIX;
    snprintf(addr.sun_path, sizeof(addr.sun_path), "%s", sock_path);

    if (connect(fd, (struct sockaddr *)&addr, sizeof(addr)) != 0) {
        close(fd);
        return -1;
    }

    size_t len = strlen(cmd);
    size_t sent = 0;
    while (sent < len) {
        ssize_t w = write(fd, cmd + sent, len - sent);
        if (w < 0) {
            if (errno == EINTR) {
                continue;
            }
            close(fd);
            return -1;
        }
        sent += (size_t)w;
    }

    size_t total = 0;
    while (total + 1 < reply_sz) {
        ssize_t r = read(fd, reply + total, reply_sz - 1 - total);
        if (r < 0) {
            if (errno == EINTR) {
                continue;
            }
            break;
        }
        if (r == 0) {
            break;
        }
        total += (size_t)r;
        if (reply[total - 1] == '\n') {
            break;
        }
    }
    reply[total] = '\0';
    close(fd);
    return (total > 0) ? 0 : -1;
}

static const char *script_for_kind(const char *kind) {
    if (strcmp(kind, "launcher") == 0) return "launcher.py";
    if (strcmp(kind, "app-grid") == 0) return "app-grid.py";
    if (strcmp(kind, "kali-launcher") == 0) return "kali-launcher.py";
    if (strcmp(kind, "db-launcher") == 0) return "db-launcher.py";
    if (strcmp(kind, "nix-launcher") == 0) return "nix-launcher.py";
    if (strcmp(kind, "bsd-launcher") == 0) return "bsd-launcher.py";
    if (strcmp(kind, "quick-settings") == 0) return "quick-settings.py";
    if (strcmp(kind, "center") == 0) return "center-popup.py";
    if (strcmp(kind, "wifi-popup") == 0) return "wifi-popup.py";
    if (strcmp(kind, "bluetooth-popup") == 0) return "bluetooth-popup.py";
    if (strcmp(kind, "ronan-settings") == 0) return "ronan-settings.py";
    if (strcmp(kind, "cyber-launcher") == 0) return "cyber-launcher.py";
    return NULL;
}

static int try_quickshell_toggle(const char *kind, const char *arg) {
    char dir[4096];
    char sh_path[4200];
    get_scripts_dir(dir, sizeof(dir));

    const char *sh_name = NULL;
    const char *fixed_arg = NULL;
    if (strcmp(kind, "center") == 0) {
        sh_name = "quickshell-dashboard-toggle.sh";
    } else if (strcmp(kind, "quick-settings") == 0) {
        sh_name = "quickshell-quick-settings-toggle.sh";
    } else if (strcmp(kind, "ronan-settings") == 0) {
        sh_name = "quickshell-settings-toggle.sh";
    } else if (strcmp(kind, "app-grid") == 0) {
        sh_name = "quickshell-app-grid-toggle.sh";
        if (!arg || arg[0] == '\0') fixed_arg = "home";
    } else if (strcmp(kind, "cyber-launcher") == 0) {
        sh_name = "quickshell-mini-launcher-toggle.sh";
    } else if (strcmp(kind, "wifi-popup") == 0) {
        sh_name = "quickshell-bar-popup.sh";
        fixed_arg = "wifi";
    } else if (strcmp(kind, "launcher") == 0 || strcmp(kind, "db-launcher") == 0 ||
               strcmp(kind, "nix-launcher") == 0 || strcmp(kind, "bsd-launcher") == 0 ||
               strcmp(kind, "kali-launcher") == 0) {
        sh_name = "quickshell-menu-toggle.sh";
        fixed_arg = kind;
    }

    if (!sh_name) return -1;
    snprintf(sh_path, sizeof(sh_path), "%s/%s", dir, sh_name);
    if (access(sh_path, R_OK) != 0) return -1;

    char *argv[5];
    int idx = 0;
    argv[idx++] = "/bin/sh";
    argv[idx++] = sh_path;
    if (fixed_arg && fixed_arg[0] != '\0') {
        argv[idx++] = (char *)fixed_arg;
    } else if (arg && arg[0] != '\0') {
        argv[idx++] = (char *)arg;
    }
    argv[idx] = NULL;
    execv("/bin/sh", argv);
    return -1;
}

static int fallback_exec(const char *kind, const char *arg) {
    try_quickshell_toggle(kind, arg);
    const char *script = script_for_kind(kind);
    if (!script) {
        fprintf(stderr, "ronan-ctl: unknown popup kind '%s'\n", kind);
        return 1;
    }
    char dir[4096];
    char script_path[4200];
    get_scripts_dir(dir, sizeof(dir));
    snprintf(script_path, sizeof(script_path), "%s/%s", dir, script);

    char *argv[7];
    int idx = 0;
    argv[idx++] = "/usr/bin/python3";
    argv[idx++] = script_path;
    argv[idx++] = "--standalone";
    if (arg && arg[0] != '\0') {
        if (strcmp(kind, "quick-settings") == 0 && strcmp(arg, "mixer") == 0) {
            argv[idx++] = "--mixer";
        } else if (strcmp(kind, "center") == 0) {
            argv[idx++] = "--page";
            argv[idx++] = (char *)arg;
        } else if (strcmp(kind, "ronan-settings") == 0) {
            argv[idx++] = "--tab";
            argv[idx++] = (char *)arg;
        }
    }
    argv[idx] = NULL;
    execv("/usr/bin/python3", argv);
    perror("ronan-ctl: execv");
    return 127;
}

static int handle_raw_socket(const char *sock_name, int argc, char **argv) {
    if (argc < 1) {
        fprintf(stderr, "Usage: ronan-ctl %s <command>\n",
                strcmp(sock_name, "popups.sock") == 0 ? "popups" : "daemon");
        return 1;
    }
    char cmd[512];
    size_t pos = 0;
    for (int i = 0; i < argc && pos + 2 < sizeof(cmd); i++) {
        if (i > 0) {
            cmd[pos++] = ' ';
        }
        size_t alen = strlen(argv[i]);
        if (pos + alen + 2 >= sizeof(cmd)) {
            alen = sizeof(cmd) - pos - 2;
        }
        memcpy(cmd + pos, argv[i], alen);
        pos += alen;
    }
    cmd[pos++] = '\n';
    cmd[pos] = '\0';

    char sock_path[256];
    char reply[4096];
    build_runtime_sock(sock_path, sizeof(sock_path), sock_name);
    if (send_sock_cmd(sock_path, cmd, reply, sizeof(reply)) != 0) {
        fprintf(stderr, "ronan-ctl: failed to reach %s\n", sock_path);
        return 2;
    }
    fputs(reply, stdout);
    if (reply[strlen(reply) - 1] != '\n') {
        putchar('\n');
    }
    return (strncmp(reply, "ok", 2) == 0) ? 0 : 1;
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "Usage: ronan-ctl toggle <kind> [arg] | popups <cmd> | daemon <cmd>\n");
        return 1;
    }

    if (strcmp(argv[1], "toggle") == 0) {
        if (argc < 3) {
            fprintf(stderr, "Usage: ronan-ctl toggle <kind> [arg]\n");
            return 1;
        }
        const char *kind = argv[2];
        const char *arg = (argc >= 4) ? argv[3] : "";
        if (!script_for_kind(kind)) {
            fprintf(stderr, "ronan-ctl: unknown popup '%s'\n", kind);
            return 1;
        }

        char cmd[256];
        if (arg[0] != '\0') {
            snprintf(cmd, sizeof(cmd), "toggle %s:%s\n", kind, arg);
        } else {
            snprintf(cmd, sizeof(cmd), "toggle %s\n", kind);
        }

        char sock_path[256];
        char reply[256];
        build_runtime_sock(sock_path, sizeof(sock_path), "popups.sock");
        if (send_sock_cmd(sock_path, cmd, reply, sizeof(reply)) == 0 &&
            strncmp(reply, "ok", 2) == 0) {
            return 0;
        }
        return fallback_exec(kind, arg);
    }

    if (strcmp(argv[1], "popups") == 0) {
        return handle_raw_socket("popups.sock", argc - 2, argv + 2);
    }
    if (strcmp(argv[1], "daemon") == 0) {
        return handle_raw_socket("daemon.sock", argc - 2, argv + 2);
    }

    fprintf(stderr, "ronan-ctl: unknown subcommand '%s'\n", argv[1]);
    return 1;
}

