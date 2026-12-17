#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <libevdev/libevdev-uinput.h>
#include <libevdev/libevdev.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static const char *DEV_PATH = "/dev/input/by-id/usb-Microntek_USB_Joystick-event-joystick";
static volatile sig_atomic_t running = 1;

static void handle_sig(int sig) {
    (void)sig;
    running = 0;
}

static int scale_stick(int val) {
    /* Map 0..255 (center ~127/128) -> -32768..32767 */
    if (val <= 127) {
        return (val - 127) * 32768 / 127;
    }
    return (val - 128) * 32767 / 127;
}

static struct libevdev_uinput *create_xbox360_uinput(void) {
    struct libevdev *dev = libevdev_new();
    if (!dev) return NULL;

    libevdev_set_name(dev, "Microsoft X-Box 360 pad");
    libevdev_set_id_bustype(dev, BUS_USB);
    libevdev_set_id_vendor(dev, 0x045e);
    libevdev_set_id_product(dev, 0x028e);
    libevdev_set_id_version(dev, 0x0110);

    libevdev_enable_event_type(dev, EV_KEY);
    int btns[] = {
        BTN_SOUTH, BTN_EAST, BTN_NORTH, BTN_WEST,
        BTN_TL, BTN_TR, BTN_SELECT, BTN_START,
        BTN_MODE, BTN_THUMBL, BTN_THUMBR
    };
    for (size_t i = 0; i < sizeof(btns) / sizeof(btns[0]); i++) {
        libevdev_enable_event_code(dev, EV_KEY, btns[i], NULL);
    }

    libevdev_enable_event_type(dev, EV_ABS);
    struct input_absinfo stick_abs = { .value = 0, .minimum = -32768, .maximum = 32767, .fuzz = 16, .flat = 128 };
    libevdev_enable_event_code(dev, EV_ABS, ABS_X, &stick_abs);
    libevdev_enable_event_code(dev, EV_ABS, ABS_Y, &stick_abs);
    libevdev_enable_event_code(dev, EV_ABS, ABS_RX, &stick_abs);
    libevdev_enable_event_code(dev, EV_ABS, ABS_RY, &stick_abs);

    struct input_absinfo trig_abs = { .value = 0, .minimum = 0, .maximum = 255, .fuzz = 0, .flat = 0 };
    libevdev_enable_event_code(dev, EV_ABS, ABS_Z, &trig_abs);
    libevdev_enable_event_code(dev, EV_ABS, ABS_RZ, &trig_abs);

    struct input_absinfo hat_abs = { .value = 0, .minimum = -1, .maximum = 1, .fuzz = 0, .flat = 0 };
    libevdev_enable_event_code(dev, EV_ABS, ABS_HAT0X, &hat_abs);
    libevdev_enable_event_code(dev, EV_ABS, ABS_HAT0Y, &hat_abs);

    struct libevdev_uinput *uidev = NULL;
    int rc = libevdev_uinput_create_from_device(dev, LIBEVDEV_UINPUT_OPEN_MANAGED, &uidev);
    libevdev_free(dev);
    if (rc < 0) {
        fprintf(stderr, "uinput create failed: %s\n", strerror(-rc));
        return NULL;
    }
    return uidev;
}

static void translate_and_write(struct libevdev_uinput *uidev, const struct input_event *ev) {
    if (ev->type == EV_SYN && ev->code == SYN_REPORT) {
        libevdev_uinput_write_event(uidev, EV_SYN, SYN_REPORT, 0);
        return;
    }
    if (ev->type == EV_KEY) {
        switch (ev->code) {
            case BTN_TRIGGER: libevdev_uinput_write_event(uidev, EV_KEY, BTN_NORTH, ev->value); break;
            case BTN_THUMB:   libevdev_uinput_write_event(uidev, EV_KEY, BTN_EAST, ev->value); break;
            case BTN_THUMB2:  libevdev_uinput_write_event(uidev, EV_KEY, BTN_SOUTH, ev->value); break;
            case BTN_TOP:     libevdev_uinput_write_event(uidev, EV_KEY, BTN_WEST, ev->value); break;
            case BTN_TOP2:    libevdev_uinput_write_event(uidev, EV_KEY, BTN_TL, ev->value); break;
            case BTN_PINKIE:  libevdev_uinput_write_event(uidev, EV_KEY, BTN_TR, ev->value); break;
            case BTN_BASE:    libevdev_uinput_write_event(uidev, EV_ABS, ABS_Z, ev->value ? 255 : 0); break;
            case BTN_BASE2:   libevdev_uinput_write_event(uidev, EV_ABS, ABS_RZ, ev->value ? 255 : 0); break;
            case BTN_BASE3:   libevdev_uinput_write_event(uidev, EV_KEY, BTN_SELECT, ev->value); break;
            case BTN_BASE4:   libevdev_uinput_write_event(uidev, EV_KEY, BTN_START, ev->value); break;
            case BTN_BASE5:   libevdev_uinput_write_event(uidev, EV_KEY, BTN_THUMBL, ev->value); break;
            case BTN_BASE6:   libevdev_uinput_write_event(uidev, EV_KEY, BTN_THUMBR, ev->value); break;
            default: break;
        }
        return;
    }
    if (ev->type == EV_ABS) {
        switch (ev->code) {
            case ABS_X:     libevdev_uinput_write_event(uidev, EV_ABS, ABS_X, scale_stick(ev->value)); break;
            case ABS_Y:     libevdev_uinput_write_event(uidev, EV_ABS, ABS_Y, scale_stick(ev->value)); break;
            case ABS_Z:     libevdev_uinput_write_event(uidev, EV_ABS, ABS_RX, scale_stick(ev->value)); break;
            case ABS_RZ:    libevdev_uinput_write_event(uidev, EV_ABS, ABS_RY, scale_stick(ev->value)); break;
            case ABS_HAT0X: libevdev_uinput_write_event(uidev, EV_ABS, ABS_HAT0X, ev->value); break;
            case ABS_HAT0Y: libevdev_uinput_write_event(uidev, EV_ABS, ABS_HAT0Y, ev->value); break;
            default: break;
        }
    }
}

int main(void) {
    signal(SIGTERM, handle_sig);
    signal(SIGINT, handle_sig);

    while (running) {
        int fd = open(DEV_PATH, O_RDONLY | O_NONBLOCK);
        if (fd < 0) {
            sleep(1);
            continue;
        }

        struct libevdev *src = NULL;
        if (libevdev_new_from_fd(fd, &src) < 0) {
            close(fd);
            sleep(1);
            continue;
        }

        if (libevdev_grab(src, LIBEVDEV_GRAB) < 0) {
            fprintf(stderr, "Failed to grab %s\n", DEV_PATH);
        }

        struct libevdev_uinput *uidev = create_xbox360_uinput();
        if (!uidev) {
            libevdev_free(src);
            close(fd);
            sleep(2);
            continue;
        }

        fprintf(stderr, "Mapped %s -> Microsoft X-Box 360 pad (%s)\n",
                DEV_PATH, libevdev_uinput_get_devnode(uidev));

        struct pollfd pfd = { .fd = fd, .events = POLLIN };
        while (running) {
            int prc = poll(&pfd, 1, 500);
            if (prc < 0) {
                if (errno == EINTR) continue;
                break;
            }
            if (prc == 0) continue;
            if (pfd.revents & (POLLERR | POLLHUP | POLLNVAL)) break;

            struct input_event ev;
            int rc;
            while ((rc = libevdev_next_event(src, LIBEVDEV_READ_FLAG_NORMAL, &ev)) == LIBEVDEV_READ_STATUS_SUCCESS ||
                   rc == LIBEVDEV_READ_STATUS_SYNC) {
                if (rc == LIBEVDEV_READ_STATUS_SYNC) {
                    while (rc == LIBEVDEV_READ_STATUS_SYNC) {
                        translate_and_write(uidev, &ev);
                        rc = libevdev_next_event(src, LIBEVDEV_READ_FLAG_SYNC, &ev);
                    }
                } else {
                    translate_and_write(uidev, &ev);
                }
            }
            if (rc != -EAGAIN && rc < 0) break;
        }

        libevdev_uinput_destroy(uidev);
        libevdev_grab(src, LIBEVDEV_UNGRAB);
        libevdev_free(src);
        close(fd);
    }
    return 0;
}

