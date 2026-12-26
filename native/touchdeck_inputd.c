/*
 * TouchDeck Native Input Daemon (touchdeck-inputd)
 * Universal Linux evdev + uinput bridge for Wayland and X11.
 *
 * - Passively monitors keyboards for the configured trigger key
 * - Discovers laptop touchpads automatically (MT & single-touch)
 * - Exclusively grabs touchpad ONLY while panel is active (auto-ungrab failsafe)
 * - Emits clean JSON-lines events to stdout
 * - Accepts live control & synthetic uinput key commands via stdin
 */

#define _GNU_SOURCE
#include <ctype.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/input.h>
#include <linux/uinput.h>
#include <poll.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/inotify.h>
#include <sys/ioctl.h>
#include <sys/prctl.h>
#include <unistd.h>

#define MAX_DEVICES 64
#define MAX_SLOTS 10
#define VIRTUAL_DEV_NAME "TouchDeck Virtual Input"

#define BIT_TEST(bit, array) ((array[(bit) / 8] >> ((bit) % 8)) & 1)

typedef enum {
    DEV_KEYBOARD = 1,
    DEV_TOUCHPAD = 2
} DeviceKind;

typedef struct {
    int fd;
    DeviceKind kind;
    char path[64];
    char name[128];
    bool grabbed;
    bool is_mt;
    int min_x, max_x;
    int min_y, max_y;
    int cur_slot;
    int slot_id[MAX_SLOTS];
    int slot_x[MAX_SLOTS];
    int slot_y[MAX_SLOTS];
    int st_x, st_y;
    bool st_down;
    bool dirty;
} InputDevice;

static volatile sig_atomic_t g_running = 1;
static InputDevice g_devices[MAX_DEVICES];
static int g_num_devices = 0;
static int g_uinput_fd = -1;
static int g_inotify_fd = -1;

static int g_trigger_code = KEY_LEFTCTRL;
static bool g_toggle_mode = false;
static bool g_grab_enabled = true;
static bool g_enabled = true;
static bool g_active = false;
static bool g_key_down = false;
static bool g_touched_while_held = false;
static int g_perm_denied_count = 0;

static void handle_signal(int sig) {
    (void)sig;
    g_running = 0;
}

static void json_escape_print(const char *s) {
    putchar('"');
    for (; *s; s++) {
        unsigned char c = (unsigned char)*s;
        if (c == '"' || c == '\\') {
            putchar('\\');
            putchar(c);
        } else if (c >= 0x20) {
            putchar(c);
        }
    }
    putchar('"');
}

static void set_touchpad_grab(bool grab) {
    for (int i = 0; i < g_num_devices; i++) {
        if (g_devices[i].kind != DEV_TOUCHPAD || g_devices[i].fd < 0)
            continue;
        bool want = grab && g_grab_enabled;
        if (want != g_devices[i].grabbed) {
            if (ioctl(g_devices[i].fd, EVIOCGRAB, want ? 1 : 0) == 0) {
                g_devices[i].grabbed = want;
            }
        }
    }
}

static void set_active(bool active) {
    if (g_active == active)
        return;
    g_active = active;
    if (!active) {
        g_touched_while_held = false;
    }
    set_touchpad_grab(active);
    printf("{\"type\":\"active\",\"value\":%s}\n", active ? "true" : "false");
    fflush(stdout);
}

static void close_all_devices(void) {
    set_touchpad_grab(false);
    for (int i = 0; i < g_num_devices; i++) {
        if (g_devices[i].fd >= 0) {
            close(g_devices[i].fd);
            g_devices[i].fd = -1;
        }
    }
    g_num_devices = 0;
}

static void setup_uinput(void) {
    int fd = open("/dev/uinput", O_WRONLY | O_NONBLOCK | O_CLOEXEC);
    if (fd < 0) {
        g_uinput_fd = -1;
        return;
    }

    ioctl(fd, UI_SET_EVBIT, EV_KEY);
    ioctl(fd, UI_SET_EVBIT, EV_REL);
    ioctl(fd, UI_SET_EVBIT, EV_SYN);

    ioctl(fd, UI_SET_RELBIT, REL_WHEEL);
    ioctl(fd, UI_SET_RELBIT, REL_HWHEEL);

    for (int k = 1; k < 248; k++) {
        ioctl(fd, UI_SET_KEYBIT, k);
    }

    struct uinput_setup usetup;
    memset(&usetup, 0, sizeof(usetup));
    usetup.id.bustype = BUS_VIRTUAL;
    usetup.id.vendor = 0x1D6B;
    usetup.id.product = 0x5444;
    strncpy(usetup.name, VIRTUAL_DEV_NAME, UINPUT_MAX_NAME_SIZE - 1);

    if (ioctl(fd, UI_DEV_SETUP, &usetup) < 0 || ioctl(fd, UI_DEV_CREATE) < 0) {
        close(fd);
        g_uinput_fd = -1;
        return;
    }
    g_uinput_fd = fd;
}

static void destroy_uinput(void) {
    if (g_uinput_fd >= 0) {
        ioctl(g_uinput_fd, UI_DEV_DESTROY);
        close(g_uinput_fd);
        g_uinput_fd = -1;
    }
}

static void uinput_write_event(uint16_t type, uint16_t code, int32_t value) {
    if (g_uinput_fd < 0)
        return;
    struct input_event ev;
    memset(&ev, 0, sizeof(ev));
    ev.type = type;
    ev.code = code;
    ev.value = value;
    ssize_t _unused = write(g_uinput_fd, &ev, sizeof(ev));
    (void)_unused;
}

static void emit_key_combo(const int *codes, int count) {
    if (g_uinput_fd < 0 || count <= 0)
        return;
    for (int i = 0; i < count; i++) {
        uinput_write_event(EV_KEY, (uint16_t)codes[i], 1);
    }
    uinput_write_event(EV_SYN, SYN_REPORT, 0);
    usleep(12000);
    for (int i = count - 1; i >= 0; i--) {
        uinput_write_event(EV_KEY, (uint16_t)codes[i], 0);
    }
    uinput_write_event(EV_SYN, SYN_REPORT, 0);
}

static void emit_scroll(int delta) {
    if (g_uinput_fd < 0 || delta == 0)
        return;
    uinput_write_event(EV_REL, REL_WHEEL, delta);
    uinput_write_event(EV_SYN, SYN_REPORT, 0);
}

static void report_devices(void) {
    printf("{\"type\":\"devices\",\"touchpads\":[");
    bool first = true;
    for (int i = 0; i < g_num_devices; i++) {
        if (g_devices[i].kind == DEV_TOUCHPAD) {
            if (!first) putchar(',');
            json_escape_print(g_devices[i].name);
            first = false;
        }
    }
    printf("],\"keyboards\":[");
    first = true;
    for (int i = 0; i < g_num_devices; i++) {
        if (g_devices[i].kind == DEV_KEYBOARD) {
            if (!first) putchar(',');
            json_escape_print(g_devices[i].name);
            first = false;
        }
    }
    printf("],\"uinput\":%s,\"permission_denied\":%d}\n",
           g_uinput_fd >= 0 ? "true" : "false",
           g_perm_denied_count);
    fflush(stdout);
}

static void scan_devices(void) {
    bool was_active = g_active;
    if (was_active) {
        set_active(false);
    }
    close_all_devices();
    g_perm_denied_count = 0;

    DIR *dir = opendir("/dev/input");
    if (!dir) {
        report_devices();
        return;
    }

    struct dirent *ent;
    while ((ent = readdir(dir)) != NULL && g_num_devices < MAX_DEVICES) {
        if (strncmp(ent->d_name, "event", 5) != 0)
            continue;
        if (!isdigit((unsigned char)ent->d_name[5]))
            continue;

        char path[300];
        snprintf(path, sizeof(path), "/dev/input/%.240s", ent->d_name);

        int fd = open(path, O_RDONLY | O_NONBLOCK | O_CLOEXEC);
        if (fd < 0) {
            if (errno == EACCES || errno == EPERM) {
                g_perm_denied_count++;
            }
            continue;
        }

        char name[128] = "Unknown";
        ioctl(fd, EVIOCGNAME(sizeof(name)), name);
        if (strcmp(name, VIRTUAL_DEV_NAME) == 0) {
            close(fd);
            continue;
        }

        unsigned char ev_bits[(EV_MAX / 8) + 1] = {0};
        unsigned char key_bits[(KEY_MAX / 8) + 1] = {0};
        unsigned char abs_bits[(ABS_MAX / 8) + 1] = {0};
        unsigned char prop_bits[(INPUT_PROP_MAX / 8) + 1] = {0};

        ioctl(fd, EVIOCGBIT(0, sizeof(ev_bits)), ev_bits);
        if (BIT_TEST(EV_KEY, ev_bits))
            ioctl(fd, EVIOCGBIT(EV_KEY, sizeof(key_bits)), key_bits);
        if (BIT_TEST(EV_ABS, ev_bits))
            ioctl(fd, EVIOCGBIT(EV_ABS, sizeof(abs_bits)), abs_bits);
        ioctl(fd, EVIOCGPROP(sizeof(prop_bits)), prop_bits);

        bool has_mt = BIT_TEST(EV_ABS, ev_bits) &&
                      BIT_TEST(ABS_MT_POSITION_X, abs_bits) &&
                      BIT_TEST(ABS_MT_POSITION_Y, abs_bits);
        bool has_st = BIT_TEST(EV_ABS, ev_bits) &&
                      BIT_TEST(ABS_X, abs_bits) &&
                      BIT_TEST(ABS_Y, abs_bits);
        bool is_direct = BIT_TEST(INPUT_PROP_DIRECT, prop_bits);
        bool has_finger = BIT_TEST(BTN_TOOL_FINGER, key_bits) ||
                          BIT_TEST(INPUT_PROP_POINTER, prop_bits);

        bool is_touchpad = (has_mt || has_st) && has_finger && !is_direct;
        bool is_keyboard = BIT_TEST(EV_KEY, ev_bits) &&
                           BIT_TEST(KEY_LEFTCTRL, key_bits) &&
                           BIT_TEST(KEY_A, key_bits) &&
                           !is_touchpad;

        if (is_touchpad) {
            struct input_absinfo abs_x, abs_y;
            memset(&abs_x, 0, sizeof(abs_x));
            memset(&abs_y, 0, sizeof(abs_y));
            int code_x = has_mt ? ABS_MT_POSITION_X : ABS_X;
            int code_y = has_mt ? ABS_MT_POSITION_Y : ABS_Y;
            if (ioctl(fd, EVIOCGABS(code_x), &abs_x) == 0 &&
                ioctl(fd, EVIOCGABS(code_y), &abs_y) == 0 &&
                abs_x.maximum > abs_x.minimum &&
                abs_y.maximum > abs_y.minimum) {
                InputDevice *d = &g_devices[g_num_devices++];
                memset(d, 0, sizeof(*d));
                d->fd = fd;
                d->kind = DEV_TOUCHPAD;
                snprintf(d->path, sizeof(d->path), "%.63s", path);
                snprintf(d->name, sizeof(d->name), "%.127s", name);
                d->is_mt = has_mt;
                d->min_x = abs_x.minimum;
                d->max_x = abs_x.maximum;
                d->min_y = abs_y.minimum;
                d->max_y = abs_y.maximum;
                for (int s = 0; s < MAX_SLOTS; s++) d->slot_id[s] = -1;
                continue;
            }
        } else if (is_keyboard) {
            InputDevice *d = &g_devices[g_num_devices++];
            memset(d, 0, sizeof(*d));
            d->fd = fd;
            d->kind = DEV_KEYBOARD;
            snprintf(d->path, sizeof(d->path), "%.63s", path);
            snprintf(d->name, sizeof(d->name), "%.127s", name);
            continue;
        }

        close(fd);
    }

    closedir(dir);
    report_devices();
}

static void process_keyboard_event(const struct input_event *ev) {
    if (!g_enabled || ev->type != EV_KEY)
        return;

    if (ev->code == g_trigger_code) {
        if (ev->value == 1) {
            g_key_down = true;
            if (g_toggle_mode) {
                set_active(!g_active);
            } else {
                g_touched_while_held = false;
                set_active(true);
            }
        } else if (ev->value == 0) {
            g_key_down = false;
            if (!g_toggle_mode) {
                set_active(false);
            }
        }
    } else if (ev->value == 1 && !g_toggle_mode && g_active && !g_touched_while_held) {
        /* User pressed a regular keyboard combo (e.g. Ctrl+C) — release panel cleanly */
        set_active(false);
        printf("{\"type\":\"combo_cancel\"}\n");
        fflush(stdout);
    }
}

static void process_touchpad_event(InputDevice *d, const struct input_event *ev) {
    if (ev->type == EV_ABS) {
        if (d->is_mt) {
            if (ev->code == ABS_MT_SLOT) {
                if (ev->value >= 0 && ev->value < MAX_SLOTS)
                    d->cur_slot = ev->value;
            } else if (ev->code == ABS_MT_TRACKING_ID) {
                d->slot_id[d->cur_slot] = ev->value;
                d->dirty = true;
            } else if (ev->code == ABS_MT_POSITION_X) {
                d->slot_x[d->cur_slot] = ev->value;
                d->dirty = true;
            } else if (ev->code == ABS_MT_POSITION_Y) {
                d->slot_y[d->cur_slot] = ev->value;
                d->dirty = true;
            }
        } else {
            if (ev->code == ABS_X) {
                d->st_x = ev->value;
                d->dirty = true;
            } else if (ev->code == ABS_Y) {
                d->st_y = ev->value;
                d->dirty = true;
            }
        }
    } else if (ev->type == EV_KEY && ev->code == BTN_TOUCH) {
        d->st_down = (ev->value != 0);
        d->dirty = true;
    } else if (ev->type == EV_SYN && ev->code == SYN_REPORT && d->dirty) {
        d->dirty = false;
        if (!g_active)
            return;

        bool down = false;
        int fingers = 0;
        int raw_x = d->st_x;
        int raw_y = d->st_y;

        if (d->is_mt) {
            int primary = -1;
            for (int s = 0; s < MAX_SLOTS; s++) {
                if (d->slot_id[s] >= 0) {
                    fingers++;
                    if (primary < 0) primary = s;
                }
            }
            if (primary >= 0) {
                down = true;
                raw_x = d->slot_x[primary];
                raw_y = d->slot_y[primary];
            }
        } else {
            down = d->st_down;
            fingers = down ? 1 : 0;
        }

        if (down) {
            g_touched_while_held = true;
        }

        double nx = (double)(raw_x - d->min_x) / (double)(d->max_x - d->min_x);
        double ny = (double)(raw_y - d->min_y) / (double)(d->max_y - d->min_y);
        if (nx < 0.0) nx = 0.0;
        if (nx > 1.0) nx = 1.0;
        if (ny < 0.0) ny = 0.0;
        if (ny > 1.0) ny = 1.0;

        printf("{\"type\":\"touch\",\"x\":%.4f,\"y\":%.4f,\"down\":%s,\"fingers\":%d}\n",
               nx, ny, down ? "true" : "false", fingers);
        fflush(stdout);
    }
}

static void handle_stdin_line(char *line) {
    char *nl = strpbrk(line, "\r\n");
    if (nl) *nl = '\0';
    if (line[0] == '\0') return;

    if (strncmp(line, "KEY ", 4) == 0) {
        int code = atoi(line + 4);
        if (code > 0 && code < KEY_MAX) {
            if (g_active) set_active(false);
            g_trigger_code = code;
        }
    } else if (strncmp(line, "MODE ", 5) == 0) {
        bool new_toggle = (strcmp(line + 5, "toggle") == 0);
        if (new_toggle != g_toggle_mode) {
            if (g_active) set_active(false);
            g_toggle_mode = new_toggle;
        }
    } else if (strncmp(line, "GRAB ", 5) == 0) {
        g_grab_enabled = (atoi(line + 5) != 0);
        set_touchpad_grab(g_active);
    } else if (strncmp(line, "ENABLED ", 8) == 0) {
        g_enabled = (atoi(line + 8) != 0);
        if (!g_enabled && g_active) {
            set_active(false);
        }
    } else if (strncmp(line, "EMIT ", 5) == 0) {
        int codes[8];
        int count = 0;
        char *tok = strtok(line + 5, "+, ");
        while (tok && count < 8) {
            int c = atoi(tok);
            if (c > 0 && c < KEY_MAX) codes[count++] = c;
            tok = strtok(NULL, "+, ");
        }
        emit_key_combo(codes, count);
    } else if (strncmp(line, "SCROLL ", 7) == 0) {
        emit_scroll(atoi(line + 7));
    } else if (strcmp(line, "RESCAN") == 0) {
        scan_devices();
    } else if (strcmp(line, "QUIT") == 0) {
        g_running = 0;
    }
}

int main(void) {
    /* Auto-exit if parent process dies so touchpad can NEVER remain grabbed */
    prctl(PR_SET_PDEATHSIG, SIGTERM);

    signal(SIGINT, handle_signal);
    signal(SIGTERM, handle_signal);
    signal(SIGHUP, handle_signal);
    signal(SIGPIPE, SIG_IGN);

    int flags = fcntl(STDIN_FILENO, F_GETFL, 0);
    if (flags >= 0) fcntl(STDIN_FILENO, F_SETFL, flags | O_NONBLOCK);

    setup_uinput();

    g_inotify_fd = inotify_init1(IN_NONBLOCK | IN_CLOEXEC);
    if (g_inotify_fd >= 0) {
        inotify_add_watch(g_inotify_fd, "/dev/input", IN_CREATE | IN_DELETE | IN_ATTRIB);
    }

    scan_devices();

    char stdin_buf[1024];
    size_t stdin_len = 0;

    while (g_running) {
        struct pollfd fds[MAX_DEVICES + 2];
        int nfds = 0;

        fds[nfds].fd = STDIN_FILENO;
        fds[nfds].events = POLLIN;
        nfds++;

        int inotify_idx = -1;
        if (g_inotify_fd >= 0) {
            inotify_idx = nfds;
            fds[nfds].fd = g_inotify_fd;
            fds[nfds].events = POLLIN;
            nfds++;
        }

        int dev_start = nfds;
        for (int i = 0; i < g_num_devices; i++) {
            fds[nfds].fd = g_devices[i].fd;
            fds[nfds].events = POLLIN;
            nfds++;
        }

        int ret = poll(fds, nfds, 250);
        if (ret < 0) {
            if (errno == EINTR) continue;
            break;
        }
        if (ret == 0) continue;

        /* Check stdin */
        if (fds[0].revents & (POLLHUP | POLLERR)) {
            break;
        }
        if (fds[0].revents & POLLIN) {
            ssize_t n = read(STDIN_FILENO, stdin_buf + stdin_len, sizeof(stdin_buf) - 1 - stdin_len);
            if (n == 0) {
                break;
            }
            if (n > 0) {
                stdin_len += (size_t)n;
                stdin_buf[stdin_len] = '\0';
                char *start = stdin_buf;
                char *nl;
                while ((nl = strchr(start, '\n')) != NULL) {
                    *nl = '\0';
                    handle_stdin_line(start);
                    start = nl + 1;
                }
                size_t rem = strlen(start);
                memmove(stdin_buf, start, rem);
                stdin_len = rem;
            }
        }

        /* Check hotplug */
        bool need_rescan = false;
        if (inotify_idx >= 0 && (fds[inotify_idx].revents & POLLIN)) {
            char ibuf[4096];
            while (read(g_inotify_fd, ibuf, sizeof(ibuf)) > 0) {}
            need_rescan = true;
        }

        /* Process device events */
        for (int i = 0; i < g_num_devices; i++) {
            short rev = fds[dev_start + i].revents;
            if (rev & (POLLERR | POLLHUP | POLLNVAL)) {
                need_rescan = true;
                continue;
            }
            if (rev & POLLIN) {
                struct input_event evs[32];
                ssize_t n = read(g_devices[i].fd, evs, sizeof(evs));
                if (n < 0) {
                    if (errno != EAGAIN && errno != EINTR) need_rescan = true;
                    continue;
                }
                int count = (int)(n / (ssize_t)sizeof(struct input_event));
                for (int e = 0; e < count; e++) {
                    if (g_devices[i].kind == DEV_KEYBOARD) {
                        process_keyboard_event(&evs[e]);
                    } else {
                        process_touchpad_event(&g_devices[i], &evs[e]);
                    }
                }
            }
        }

        if (need_rescan) {
            usleep(100000);
            scan_devices();
        }
    }

    set_active(false);
    close_all_devices();
    destroy_uinput();
    if (g_inotify_fd >= 0) close(g_inotify_fd);
    return 0;
}
