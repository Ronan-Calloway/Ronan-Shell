#define _GNU_SOURCE
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <libevdev/libevdev-uinput.h>
#include <libevdev/libevdev.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

static volatile sig_atomic_t running = 1;
static char pause_file[512] = "";

static void handle_sig(int sig) {
    (void)sig;
    running = 0;
}

static int is_paused(void) {
    return pause_file[0] && access(pause_file, F_OK) == 0;
}

static struct libevdev_uinput *create_virtual_desktop_input(void) {
    struct libevdev *dev = libevdev_new();
    if (!dev) return NULL;

    libevdev_set_name(dev, "Ronan Handheld Desktop Mapper");
    libevdev_set_id_bustype(dev, BUS_VIRTUAL);
    libevdev_set_id_vendor(dev, 0x1234);
    libevdev_set_id_product(dev, 0x5678);

    libevdev_enable_event_type(dev, EV_REL);
    libevdev_enable_event_code(dev, EV_REL, REL_X, NULL);
    libevdev_enable_event_code(dev, EV_REL, REL_Y, NULL);
    libevdev_enable_event_code(dev, EV_REL, REL_WHEEL, NULL);

    libevdev_enable_event_type(dev, EV_KEY);
    int keys[] = {
        BTN_LEFT, BTN_RIGHT,
        KEY_ENTER, KEY_ESC, KEY_UP, KEY_DOWN, KEY_LEFT, KEY_RIGHT
    };
    for (size_t i = 0; i < sizeof(keys) / sizeof(keys[0]); i++) {
        libevdev_enable_event_code(dev, EV_KEY, keys[i], NULL);
    }

    struct libevdev_uinput *uidev = NULL;
    int rc = libevdev_uinput_create_from_device(dev, LIBEVDEV_UINPUT_OPEN_MANAGED, &uidev);
    libevdev_free(dev);
    if (rc < 0) {
        fprintf(stderr, "gamepad-desktop uinput error: %s\n", strerror(-rc));
        return NULL;
    }
    return uidev;
}

static int open_best_gamepad(struct libevdev **out_dev) {
    DIR *dir = opendir("/dev/input");
    if (!dir) return -1;

    int best_fd = -1;
    struct libevdev *best_dev = NULL;
    int best_score = 0;

    struct dirent *ent;
    while ((ent = readdir(dir)) != NULL) {
        if (strncmp(ent->d_name, "event", 5) != 0) continue;
        char path[256];
        snprintf(path, sizeof(path), "/dev/input/%s", ent->d_name);
        int fd = open(path, O_RDONLY | O_NONBLOCK);
        if (fd < 0) continue;

        struct libevdev *dev = NULL;
        if (libevdev_new_from_fd(fd, &dev) < 0) {
            close(fd);
            continue;
        }

        const char *name = libevdev_get_name(dev);
        if (name && strcmp(name, "Ronan Handheld Desktop Mapper") == 0) {
            libevdev_free(dev);
            close(fd);
            continue;
        }

        int score = 0;
        if (libevdev_has_event_code(dev, EV_KEY, BTN_SOUTH) &&
            libevdev_has_event_code(dev, EV_ABS, ABS_X) &&
            libevdev_has_event_code(dev, EV_ABS, ABS_Y)) {
            score = 10;
            if (name && strstr(name, "X-Box 360")) score = 20;
        } else if (libevdev_has_event_code(dev, EV_KEY, BTN_TRIGGER) &&
                   libevdev_has_event_code(dev, EV_ABS, ABS_X)) {
            score = 5;
        }

        if (score > best_score) {
            if (best_fd >= 0) {
                libevdev_free(best_dev);
                close(best_fd);
            }
            best_fd = fd;
            best_dev = dev;
            best_score = score;
        } else {
            libevdev_free(dev);
            close(fd);
        }
    }
    closedir(dir);

    if (best_fd >= 0) {
        *out_dev = best_dev;
        return best_fd;
    }
    return -1;
}

static void emit(struct libevdev_uinput *u, unsigned int t, unsigned int c, int v) {
    libevdev_uinput_write_event(u, t, c, v);
    libevdev_uinput_write_event(u, EV_SYN, SYN_REPORT, 0);
}

int main(void) {
    signal(SIGTERM, handle_sig);
    signal(SIGINT, handle_sig);

    const char *rt = getenv("XDG_RUNTIME_DIR");
    if (rt && *rt) {
        snprintf(pause_file, sizeof(pause_file), "%s/ronan-shell/gamepad-desktop.pause", rt);
    }

    struct libevdev_uinput *uidev = create_virtual_desktop_input();
    if (!uidev) return 1;

    while (running) {
        struct libevdev *src = NULL;
        int fd = open_best_gamepad(&src);
        if (fd < 0) {
            sleep(1);
            continue;
        }

        fprintf(stderr, "gamepad-desktop attached to: %s\n", libevdev_get_name(src));

        double lx = 0.0, ly = 0.0, ry = 0.0;
        int hat_x = 0, hat_y = 0;
        int amin_x = libevdev_get_abs_minimum(src, ABS_X);
        int amax_x = libevdev_get_abs_maximum(src, ABS_X);
        int amin_y = libevdev_get_abs_minimum(src, ABS_Y);
        int amax_y = libevdev_get_abs_maximum(src, ABS_Y);
        int amin_ry = libevdev_has_event_code(src, EV_ABS, ABS_RY) ? libevdev_get_abs_minimum(src, ABS_RY) : -32768;
        int amax_ry = libevdev_has_event_code(src, EV_ABS, ABS_RY) ? libevdev_get_abs_maximum(src, ABS_RY) : 32767;

        struct pollfd pfd = { .fd = fd, .events = POLLIN };
        int scroll_tick = 0;

        while (running) {
            int prc = poll(&pfd, 1, 16); /* ~60Hz smooth cursor tick */
            if (prc < 0) {
                if (errno == EINTR) continue;
                break;
            }
            if (pfd.revents & (POLLERR | POLLHUP | POLLNVAL)) break;

            int paused = is_paused();
            struct input_event ev;
            int rc;
            while ((rc = libevdev_next_event(src, LIBEVDEV_READ_FLAG_NORMAL, &ev)) == LIBEVDEV_READ_STATUS_SUCCESS ||
                   rc == LIBEVDEV_READ_STATUS_SYNC) {
                if (paused) continue;
                if (ev.type == EV_ABS) {
                    if (ev.code == ABS_X) {
                        double mid = (amin_x + amax_x) / 2.0;
                        double half = (amax_x - amin_x) / 2.0;
                        lx = half > 0 ? (ev.value - mid) / half : 0.0;
                        if (lx > -0.18 && lx < 0.18) lx = 0.0;
                    } else if (ev.code == ABS_Y) {
                        double mid = (amin_y + amax_y) / 2.0;
                        double half = (amax_y - amin_y) / 2.0;
                        ly = half > 0 ? (ev.value - mid) / half : 0.0;
                        if (ly > -0.18 && ly < 0.18) ly = 0.0;
                    } else if (ev.code == ABS_RY) {
                        double mid = (amin_ry + amax_ry) / 2.0;
                        double half = (amax_ry - amin_ry) / 2.0;
                        ry = half > 0 ? (ev.value - mid) / half : 0.0;
                        if (ry > -0.22 && ry < 0.22) ry = 0.0;
                    } else if (ev.code == ABS_HAT0X) {
                        if (hat_x != ev.value) {
                            if (hat_x == -1) emit(uidev, EV_KEY, KEY_LEFT, 0);
                            if (hat_x == 1)  emit(uidev, EV_KEY, KEY_RIGHT, 0);
                            hat_x = ev.value;
                            if (hat_x == -1) emit(uidev, EV_KEY, KEY_LEFT, 1);
                            if (hat_x == 1)  emit(uidev, EV_KEY, KEY_RIGHT, 1);
                        }
                    } else if (ev.code == ABS_HAT0Y) {
                        if (hat_y != ev.value) {
                            if (hat_y == -1) emit(uidev, EV_KEY, KEY_UP, 0);
                            if (hat_y == 1)  emit(uidev, EV_KEY, KEY_DOWN, 0);
                            hat_y = ev.value;
                            if (hat_y == -1) emit(uidev, EV_KEY, KEY_UP, 1);
                            if (hat_y == 1)  emit(uidev, EV_KEY, KEY_DOWN, 1);
                        }
                    }
                } else if (ev.type == EV_KEY) {
                    switch (ev.code) {
                        case BTN_SOUTH: emit(uidev, EV_KEY, BTN_LEFT, ev.value); break;
                        case BTN_EAST:  emit(uidev, EV_KEY, BTN_RIGHT, ev.value); break;
                        case BTN_WEST:  emit(uidev, EV_KEY, KEY_ENTER, ev.value); break;
                        case BTN_NORTH: emit(uidev, EV_KEY, KEY_ESC, ev.value); break;
                        default: break;
                    }
                }
            }
            if (rc != -EAGAIN && rc < 0) break;

            if (!paused) {
                int dx = (int)(lx * 14.0);
                int dy = (int)(ly * 14.0);
                if (dx != 0 || dy != 0) {
                    libevdev_uinput_write_event(uidev, EV_REL, REL_X, dx);
                    libevdev_uinput_write_event(uidev, EV_REL, REL_Y, dy);
                    libevdev_uinput_write_event(uidev, EV_SYN, SYN_REPORT, 0);
                }
                if (ry != 0.0) {
                    scroll_tick++;
                    if (scroll_tick >= 4) {
                        scroll_tick = 0;
                        emit(uidev, EV_REL, REL_WHEEL, ry < 0 ? 1 : -1);
                    }
                } else {
                    scroll_tick = 0;
                }
            }
        }

        libevdev_free(src);
        close(fd);
    }

    libevdev_uinput_destroy(uidev);
    return 0;
}

