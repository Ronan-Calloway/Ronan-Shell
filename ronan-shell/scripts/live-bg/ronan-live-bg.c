#define _POSIX_C_SOURCE 200809L

#include <EGL/egl.h>
#include <GLES3/gl3.h>
#include <errno.h>
#include <fcntl.h>
#include <math.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <wayland-client.h>
#include <wayland-egl.h>

#include "wlr-layer-shell-unstable-v1-client-protocol.h"

static const char *VERT_SRC =
    "#version 300 es\n"
    "out vec2 v_uv;\n"
    "void main() {\n"
    "    vec2 pos = vec2(float((gl_VertexID & 1) << 2) - 1.0,\n"
    "                    float((gl_VertexID & 2) << 1) - 1.0);\n"
    "    gl_Position = vec4(pos, 0.0, 1.0);\n"
    "    vec2 uv = pos * 0.5 + 0.5;\n"
    "    v_uv = vec2(uv.x, 1.0 - uv.y);\n"
    "}\n";

static const char *FRAG_SRC =
    "#version 300 es\n"
    "precision highp float;\n"
    "in vec2 v_uv;\n"
    "out vec4 frag_color;\n"
    "\n"
    "uniform vec2 u_res;\n"
    "uniform float u_time;\n"
    "uniform float u_audio;\n"
    "uniform float u_parallax;\n"
    "\n"
    "float hash21(vec2 p) {\n"
    "    p = fract(p * vec2(127.1, 311.7));\n"
    "    p += dot(p, p + 34.23);\n"
    "    return fract(p.x * p.y);\n"
    "}\n"
    "\n"
    "float vnoise(vec2 p) {\n"
    "    vec2 i = floor(p);\n"
    "    vec2 f = fract(p);\n"
    "    f = f * f * (3.0 - 2.0 * f);\n"
    "    float a = hash21(i);\n"
    "    float b = hash21(i + vec2(1.0, 0.0));\n"
    "    float c = hash21(i + vec2(0.0, 1.0));\n"
    "    float d = hash21(i + vec2(1.0, 1.0));\n"
    "    return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);\n"
    "}\n"
    "\n"
    "float fbm3(vec2 p) {\n"
    "    float v = 0.55 * vnoise(p);\n"
    "    v += 0.30 * vnoise(p * 2.03 + vec2(7.1, 3.7));\n"
    "    v += 0.15 * vnoise(p * 4.07 - vec2(2.3, 5.9));\n"
    "    return v;\n"
    "}\n"
    "\n"
    "float ember_layer(vec2 uv, float scale, float speed, float seed) {\n"
    "    vec2 q = uv * scale;\n"
    "    q.y += u_time * speed;\n"
    "    q.x += sin(u_time * 0.45 + q.y * 0.55 + seed) * 0.32;\n"
    "    vec2 id = floor(q);\n"
    "    vec2 f = fract(q) - 0.5;\n"
    "    float h = hash21(id + seed * 17.0);\n"
    "    if (h < 0.72) {\n"
    "        return 0.0;\n"
    "    }\n"
    "    vec2 off = vec2(hash21(id + 13.7), hash21(id + 29.1)) - 0.5;\n"
    "    float d = length(f - off * 0.58);\n"
    "    float twinkle = 0.55 + 0.45 * sin(u_time * (2.2 + h * 2.4) + h * 25.0);\n"
    "    float core = smoothstep(0.11, 0.015, d);\n"
    "    float halo = exp(-d * 10.5) * 0.48;\n"
    "    return (core + halo) * twinkle;\n"
    "}\n"
    "\n"
    "void main() {\n"
    "    float aspect = u_res.x / max(u_res.y, 1.0);\n"
    "    vec2 uv = v_uv;\n"
    "\n"
    "    vec3 col_pre = vec3(0.0);\n"
    "    float a_sum = 0.0;\n"
    "\n"
    "    // 1. Lunar Rim Halo + Audio-Reactive Pulse locked on exact moon center\n"
    "    vec2 mp = vec2((uv.x - 0.5597) * aspect, uv.y - 0.1759);\n"
    "    float d_moon = length(mp);\n"
    "    float r_moon = 0.2443;\n"
    "    float breath = 0.5 + 0.5 * sin(u_time * 0.85);\n"
    "    float pulse = clamp(0.14 * breath + 0.86 * u_audio, 0.0, 1.0);\n"
    "    float upper_fade = smoothstep(0.45, 0.10, uv.y);\n"
    "\n"
    "    float rim = exp(-abs(d_moon - (r_moon + 0.004)) * mix(22.0, 14.0, pulse));\n"
    "    float corona = smoothstep(r_moon + 0.16, r_moon, d_moon) * smoothstep(r_moon - 0.04, r_moon + 0.02, d_moon);\n"
    "    float halo_a = (rim * (0.09 + 0.14 * pulse) + corona * (0.04 + 0.07 * pulse)) * upper_fade;\n"
    "    vec3 halo_col = mix(vec3(0.00, 0.90, 1.00), vec3(0.96, 0.90, 0.84), 0.35 + 0.35 * pulse);\n"
    "    col_pre += halo_col * halo_a;\n"
    "    a_sum += halo_a;\n"
    "\n"
    "    // 2. Dual Rotating Cyber Orbital HUD Rings + Cardinal Ticks\n"
    "    float ang = atan(mp.y, mp.x);\n"
    "    float r1 = r_moon + 0.013;\n"
    "    float arc1 = smoothstep(0.0026, 0.0007, abs(d_moon - r1));\n"
    "    float seg1 = smoothstep(0.08, 0.22, sin(ang * 4.0 + u_time * 0.22));\n"
    "    float tick_ang = abs(fract((ang + u_time * 0.05) * (2.0 / 3.14159265)) - 0.5);\n"
    "    float ticks = smoothstep(0.012, 0.003, tick_ang) * smoothstep(0.014, 0.003, abs(d_moon - (r1 + 0.004)));\n"
    "\n"
    "    float r2 = r_moon + 0.026;\n"
    "    float arc2 = smoothstep(0.0017, 0.0005, abs(d_moon - r2));\n"
    "    float seg2 = smoothstep(-0.15, 0.06, cos(ang * 6.0 - u_time * 0.15));\n"
    "\n"
    "    float ring_a = ((arc1 * seg1 + ticks * 0.9) * (0.22 + 0.16 * pulse) + arc2 * seg2 * 0.14) * upper_fade;\n"
    "    vec3 ring_col = mix(vec3(0.00, 0.94, 1.00), vec3(0.96, 0.90, 0.85), ticks * 0.75);\n"
    "    col_pre += ring_col * ring_a;\n"
    "    a_sum += ring_a;\n"
    "\n"
    "    // 3. Drifting Night Mist across bottom third near dock\n"
    "    float mist_mask = smoothstep(0.60, 0.97, uv.y) * smoothstep(1.0, 0.85, uv.y * 0.92);\n"
    "    vec2 m_uv = vec2(uv.x * aspect * 1.9 - u_time * 0.032 + u_parallax * 0.10,\n"
    "                     uv.y * 3.4 - u_time * 0.014);\n"
    "    float n1 = fbm3(m_uv);\n"
    "    float n2 = fbm3(m_uv * 1.55 + vec2(u_time * 0.021, 1.4));\n"
    "    float mist = smoothstep(0.42, 0.86, n1 * 0.65 + n2 * 0.35) * mist_mask;\n"
    "    float mist_a = mist * (0.14 + 0.06 * u_audio);\n"
    "    vec3 mist_col = mix(vec3(0.04, 0.38, 0.58), vec3(0.00, 0.82, 0.96), 0.30 + 0.25 * n2);\n"
    "    col_pre += mist_col * mist_a;\n"
    "    a_sum += mist_a;\n"
    "\n"
    "    // 4. Floating Cyan & Lunar Ivory Embers with subtle parallax\n"
    "    vec2 p_uv = vec2(uv.x * aspect, uv.y) + vec2(u_parallax * 0.04, 0.0);\n"
    "    float e_cyan = ember_layer(p_uv, 10.5, 0.25, 1.0);\n"
    "    float e_ivory = ember_layer(p_uv + vec2(0.37, 0.19), 15.0, 0.35, 3.0);\n"
    "    float vert_mask = smoothstep(0.04, 0.22, uv.y) * smoothstep(0.99, 0.80, uv.y);\n"
    "    float e1_a = e_cyan * 0.38 * vert_mask;\n"
    "    float e2_a = e_ivory * 0.30 * vert_mask;\n"
    "    col_pre += vec3(0.00, 0.94, 1.00) * e1_a + vec3(0.96, 0.90, 0.84) * e2_a;\n"
    "    a_sum += e1_a + e2_a;\n"
    "\n"
    "    float out_a = clamp(a_sum, 0.0, 0.92);\n"
    "    vec3 out_col = min(col_pre, vec3(out_a));\n"
    "    frag_color = vec4(out_col, out_a);\n"
    "}\n";

struct app_state {
    struct wl_display *display;
    struct wl_registry *registry;
    struct wl_compositor *compositor;
    struct zwlr_layer_shell_v1 *layer_shell;
    struct wl_surface *surface;
    struct zwlr_layer_surface_v1 *layer_surface;

    struct wl_egl_window *egl_win;
    EGLDisplay egl_dpy;
    EGLContext egl_ctx;
    EGLSurface egl_surf;

    GLuint prog;
    GLuint vao;
    GLint loc_res;
    GLint loc_time;
    GLint loc_audio;
    GLint loc_parallax;

    int width;
    int height;
    int configured;
    int running;
    int paused;
    int need_redraw;

    double anim_time;
    float target_audio;
    float smooth_audio;
    float target_parallax;
    float smooth_parallax;

    char in_buf[512];
    size_t in_len;
};

static volatile sig_atomic_t g_stop = 0;

static void handle_sig(int sig) {
    (void)sig;
    g_stop = 1;
}

static int64_t monotonic_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (int64_t)ts.tv_sec * 1000LL + (int64_t)(ts.tv_nsec / 1000000LL);
}

static GLuint compile_shader(const char *src, GLenum type) {
    GLuint sh = glCreateShader(type);
    glShaderSource(sh, 1, &src, NULL);
    glCompileShader(sh);
    GLint ok = 0;
    glGetShaderiv(sh, GL_COMPILE_STATUS, &ok);
    if (!ok) {
        char log[1024];
        glGetShaderInfoLog(sh, sizeof(log), NULL, log);
        fprintf(stderr, "[ronan-live-bg] shader compile error: %s\n", log);
        glDeleteShader(sh);
        return 0;
    }
    return sh;
}

static int init_gl_program(struct app_state *app) {
    GLuint vs = compile_shader(VERT_SRC, GL_VERTEX_SHADER);
    GLuint fs = compile_shader(FRAG_SRC, GL_FRAGMENT_SHADER);
    if (!vs || !fs) {
        if (vs) glDeleteShader(vs);
        if (fs) glDeleteShader(fs);
        return -1;
    }
    GLuint prog = glCreateProgram();
    glAttachShader(prog, vs);
    glAttachShader(prog, fs);
    glLinkProgram(prog);
    glDeleteShader(vs);
    glDeleteShader(fs);

    GLint ok = 0;
    glGetProgramiv(prog, GL_LINK_STATUS, &ok);
    if (!ok) {
        char log[1024];
        glGetProgramInfoLog(prog, sizeof(log), NULL, log);
        fprintf(stderr, "[ronan-live-bg] shader link error: %s\n", log);
        glDeleteProgram(prog);
        return -1;
    }
    app->prog = prog;
    glGenVertexArrays(1, &app->vao);
    app->loc_res = glGetUniformLocation(prog, "u_res");
    app->loc_time = glGetUniformLocation(prog, "u_time");
    app->loc_audio = glGetUniformLocation(prog, "u_audio");
    app->loc_parallax = glGetUniformLocation(prog, "u_parallax");
    return 0;
}

static int init_egl(struct app_state *app) {
    app->egl_dpy = eglGetDisplay((EGLNativeDisplayType)app->display);
    if (app->egl_dpy == EGL_NO_DISPLAY) {
        fprintf(stderr, "[ronan-live-bg] eglGetDisplay failed\n");
        return -1;
    }
    EGLint major = 0, minor = 0;
    if (!eglInitialize(app->egl_dpy, &major, &minor)) {
        fprintf(stderr, "[ronan-live-bg] eglInitialize failed\n");
        return -1;
    }
    if (!eglBindAPI(EGL_OPENGL_ES_API)) {
        fprintf(stderr, "[ronan-live-bg] eglBindAPI failed\n");
        return -1;
    }

    static const EGLint cfg_attrs[] = {
        EGL_SURFACE_TYPE, EGL_WINDOW_BIT,
        EGL_RENDERABLE_TYPE, EGL_OPENGL_ES2_BIT,
        EGL_RED_SIZE, 8,
        EGL_GREEN_SIZE, 8,
        EGL_BLUE_SIZE, 8,
        EGL_ALPHA_SIZE, 8,
        EGL_NONE,
    };
    EGLConfig configs[32];
    EGLint ncfg = 0;
    if (!eglChooseConfig(app->egl_dpy, cfg_attrs, configs, 32, &ncfg) || ncfg == 0) {
        fprintf(stderr, "[ronan-live-bg] no matching RGBA8 EGL config\n");
        return -1;
    }
    EGLConfig chosen = configs[0];
    for (EGLint i = 0; i < ncfg; i++) {
        EGLint r = 0, a = 0;
        eglGetConfigAttrib(app->egl_dpy, configs[i], EGL_RED_SIZE, &r);
        eglGetConfigAttrib(app->egl_dpy, configs[i], EGL_ALPHA_SIZE, &a);
        if (r == 8 && a == 8) {
            chosen = configs[i];
            break;
        }
    }

    static const EGLint ctx_attrs[] = {
        EGL_CONTEXT_CLIENT_VERSION, 3,
        EGL_NONE,
    };
    app->egl_ctx = eglCreateContext(app->egl_dpy, chosen, EGL_NO_CONTEXT, ctx_attrs);
    if (app->egl_ctx == EGL_NO_CONTEXT) {
        fprintf(stderr, "[ronan-live-bg] eglCreateContext failed\n");
        return -1;
    }

    app->egl_win = wl_egl_window_create(app->surface, app->width, app->height);
    if (!app->egl_win) {
        fprintf(stderr, "[ronan-live-bg] wl_egl_window_create failed\n");
        return -1;
    }
    app->egl_surf = eglCreateWindowSurface(
        app->egl_dpy, chosen, (EGLNativeWindowType)app->egl_win, NULL);
    if (app->egl_surf == EGL_NO_SURFACE) {
        fprintf(stderr, "[ronan-live-bg] eglCreateWindowSurface failed\n");
        return -1;
    }
    if (!eglMakeCurrent(app->egl_dpy, app->egl_surf, app->egl_surf, app->egl_ctx)) {
        fprintf(stderr, "[ronan-live-bg] eglMakeCurrent failed\n");
        return -1;
    }
    eglSwapInterval(app->egl_dpy, 0);
    return init_gl_program(app);
}

static void render_frame(struct app_state *app) {
    if (!app->configured || app->egl_surf == EGL_NO_SURFACE) {
        return;
    }
    glViewport(0, 0, app->width, app->height);
    glDisable(GL_DEPTH_TEST);
    glDisable(GL_BLEND);
    glClearColor(0.0f, 0.0f, 0.0f, 0.0f);
    glClear(GL_COLOR_BUFFER_BIT);

    glUseProgram(app->prog);
    if (app->loc_res >= 0) {
        glUniform2f(app->loc_res, (float)app->width, (float)app->height);
    }
    if (app->loc_time >= 0) {
        glUniform1f(app->loc_time, (float)app->anim_time);
    }
    if (app->loc_audio >= 0) {
        glUniform1f(app->loc_audio, app->smooth_audio);
    }
    if (app->loc_parallax >= 0) {
        glUniform1f(app->loc_parallax, app->smooth_parallax);
    }

    glBindVertexArray(app->vao);
    glDrawArrays(GL_TRIANGLES, 0, 3);
    glBindVertexArray(0);
    glUseProgram(0);
    eglSwapBuffers(app->egl_dpy, app->egl_surf);
    app->need_redraw = 0;
}

static void layer_configure(void *data, struct zwlr_layer_surface_v1 *ls,
                            uint32_t serial, uint32_t w, uint32_t h) {
    struct app_state *app = data;
    zwlr_layer_surface_v1_ack_configure(ls, serial);
    int nw = w > 0 ? (int)w : 1920;
    int nh = h > 0 ? (int)h : 1200;
    if (nw != app->width || nh != app->height) {
        app->width = nw;
        app->height = nh;
        if (app->egl_win) {
            wl_egl_window_resize(app->egl_win, nw, nh, 0, 0);
        }
    }
    app->configured = 1;
    app->need_redraw = 1;
}

static void layer_closed(void *data, struct zwlr_layer_surface_v1 *ls) {
    (void)ls;
    struct app_state *app = data;
    app->running = 0;
}

static const struct zwlr_layer_surface_v1_listener layer_listener = {
    .configure = layer_configure,
    .closed = layer_closed,
};

static void registry_global(void *data, struct wl_registry *reg, uint32_t id,
                            const char *iface, uint32_t ver) {
    struct app_state *app = data;
    if (strcmp(iface, wl_compositor_interface.name) == 0) {
        uint32_t v = ver < 4 ? ver : 4;
        app->compositor = wl_registry_bind(reg, id, &wl_compositor_interface, v);
    } else if (strcmp(iface, zwlr_layer_shell_v1_interface.name) == 0) {
        uint32_t v = ver < 4 ? ver : 4;
        app->layer_shell = wl_registry_bind(reg, id, &zwlr_layer_shell_v1_interface, v);
    }
}

static void registry_remove(void *data, struct wl_registry *reg, uint32_t id) {
    (void)data;
    (void)reg;
    (void)id;
}

static const struct wl_registry_listener reg_listener = {
    .global = registry_global,
    .global_remove = registry_remove,
};

static void process_cmd_line(struct app_state *app, const char *line) {
    if (line[0] == 'p') {
        int val = atoi(line + 1);
        int next_paused = val ? 1 : 0;
        if (app->paused != next_paused) {
            app->paused = next_paused;
            if (!app->paused) {
                app->need_redraw = 1;
            }
        }
    } else if (line[0] == 'u') {
        float a = 0.0f, p = 0.0f;
        if (sscanf(line + 1, "%f %f", &a, &p) == 2) {
            if (a < 0.0f) a = 0.0f;
            if (a > 1.0f) a = 1.0f;
            app->target_audio = a;
            app->target_parallax = p;
        }
    } else if (line[0] == 'q') {
        app->running = 0;
    }
}

static void read_stdin_cmds(struct app_state *app) {
    for (;;) {
        ssize_t avail = (ssize_t)(sizeof(app->in_buf) - 1 - app->in_len);
        if (avail <= 0) {
            app->in_len = 0;
            avail = sizeof(app->in_buf) - 1;
        }
        ssize_t n = read(STDIN_FILENO, app->in_buf + app->in_len, (size_t)avail);
        if (n < 0) {
            if (errno == EAGAIN || errno == EWOULDBLOCK) {
                break;
            }
            app->running = 0;
            break;
        }
        if (n == 0) {
            app->running = 0;
            break;
        }
        app->in_len += (size_t)n;
        app->in_buf[app->in_len] = '\0';

        char *start = app->in_buf;
        char *nl;
        while ((nl = strchr(start, '\n')) != NULL) {
            *nl = '\0';
            process_cmd_line(app, start);
            start = nl + 1;
        }
        size_t rem = strlen(start);
        if (rem > 0 && start != app->in_buf) {
            memmove(app->in_buf, start, rem);
        }
        app->in_len = rem;
    }
}

int main(int argc, char **argv) {
    struct app_state app;
    memset(&app, 0, sizeof(app));
    app.width = 1920;
    app.height = 1200;
    app.running = 1;
    app.paused = 0;
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--paused") == 0) {
            app.paused = 1;
        }
    }

    signal(SIGTERM, handle_sig);
    signal(SIGINT, handle_sig);

    int flags = fcntl(STDIN_FILENO, F_GETFL, 0);
    if (flags >= 0) {
        fcntl(STDIN_FILENO, F_SETFL, flags | O_NONBLOCK);
    }

    app.display = wl_display_connect(NULL);
    if (!app.display) {
        fprintf(stderr, "[ronan-live-bg] wl_display_connect failed\n");
        return 1;
    }
    app.registry = wl_display_get_registry(app.display);
    wl_registry_add_listener(app.registry, &reg_listener, &app);
    wl_display_roundtrip(app.display);

    if (!app.compositor || !app.layer_shell) {
        fprintf(stderr, "[ronan-live-bg] missing compositor or zwlr_layer_shell_v1\n");
        return 1;
    }

    app.surface = wl_compositor_create_surface(app.compositor);
    struct wl_region *empty = wl_compositor_create_region(app.compositor);
    wl_surface_set_input_region(app.surface, empty);
    wl_region_destroy(empty);

    app.layer_surface = zwlr_layer_shell_v1_get_layer_surface(
        app.layer_shell,
        app.surface,
        NULL,
        ZWLR_LAYER_SHELL_V1_LAYER_BOTTOM,
        "ronan-live-bg");
    zwlr_layer_surface_v1_set_size(app.layer_surface, 0, 0);
    zwlr_layer_surface_v1_set_anchor(
        app.layer_surface,
        ZWLR_LAYER_SURFACE_V1_ANCHOR_TOP |
            ZWLR_LAYER_SURFACE_V1_ANCHOR_BOTTOM |
            ZWLR_LAYER_SURFACE_V1_ANCHOR_LEFT |
            ZWLR_LAYER_SURFACE_V1_ANCHOR_RIGHT);
    zwlr_layer_surface_v1_set_exclusive_zone(app.layer_surface, -1);
    zwlr_layer_surface_v1_set_keyboard_interactivity(
        app.layer_surface, ZWLR_LAYER_SURFACE_V1_KEYBOARD_INTERACTIVITY_NONE);
    zwlr_layer_surface_v1_add_listener(app.layer_surface, &layer_listener, &app);

    wl_surface_commit(app.surface);
    wl_display_roundtrip(app.display);

    if (init_egl(&app) != 0) {
        return 1;
    }
    if (app.configured) {
        render_frame(&app);
    }

    int wl_fd = wl_display_get_fd(app.display);
    int64_t last_ms = monotonic_ms();
    int64_t next_frame_ms = last_ms;

    while (app.running && !g_stop) {
        if (app.need_redraw && app.configured) {
            render_frame(&app);
            next_frame_ms = monotonic_ms() + 33;
        }

        while (wl_display_prepare_read(app.display) != 0) {
            wl_display_dispatch_pending(app.display);
        }
        wl_display_flush(app.display);

        int timeout_ms = -1;
        if (!app.paused) {
            int64_t now = monotonic_ms();
            int64_t wait_ms = next_frame_ms - now;
            timeout_ms = wait_ms > 0 ? (int)wait_ms : 0;
        }

        struct pollfd fds[2];
        fds[0].fd = wl_fd;
        fds[0].events = POLLIN;
        fds[0].revents = 0;
        fds[1].fd = STDIN_FILENO;
        fds[1].events = POLLIN | POLLHUP | POLLERR;
        fds[1].revents = 0;

        int rc = poll(fds, 2, timeout_ms);
        if (rc < 0 && errno != EINTR) {
            wl_display_cancel_read(app.display);
            break;
        }

        if (rc > 0 && (fds[0].revents & POLLIN)) {
            wl_display_read_events(app.display);
            wl_display_dispatch_pending(app.display);
        } else {
            wl_display_cancel_read(app.display);
        }

        if (rc > 0 && (fds[1].revents & (POLLIN | POLLHUP | POLLERR))) {
            read_stdin_cmds(&app);
        }

        int64_t now = monotonic_ms();
        if (!app.paused && app.configured && now >= next_frame_ms) {
            double dt = (double)(now - last_ms) / 1000.0;
            if (dt > 0.08) dt = 0.033;
            if (dt < 0.005) dt = 0.005;
            last_ms = now;
            app.anim_time += dt;
            app.smooth_audio = app.smooth_audio * 0.76f + app.target_audio * 0.24f;
            float p_step = (float)(dt * 6.0);
            if (p_step > 1.0f) p_step = 1.0f;
            app.smooth_parallax += (app.target_parallax - app.smooth_parallax) * p_step;
            render_frame(&app);
            next_frame_ms = now + 33;
        } else if (app.paused) {
            last_ms = now;
            next_frame_ms = now;
        }
    }

    if (app.egl_dpy != EGL_NO_DISPLAY) {
        eglMakeCurrent(app.egl_dpy, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT);
        if (app.prog) glDeleteProgram(app.prog);
        if (app.vao) glDeleteVertexArrays(1, &app.vao);
        if (app.egl_surf != EGL_NO_SURFACE) eglDestroySurface(app.egl_dpy, app.egl_surf);
        if (app.egl_ctx != EGL_NO_CONTEXT) eglDestroyContext(app.egl_dpy, app.egl_ctx);
        eglTerminate(app.egl_dpy);
    }
    if (app.egl_win) wl_egl_window_destroy(app.egl_win);
    if (app.layer_surface) zwlr_layer_surface_v1_destroy(app.layer_surface);
    if (app.surface) wl_surface_destroy(app.surface);
    if (app.layer_shell) zwlr_layer_shell_v1_destroy(app.layer_shell);
    if (app.compositor) wl_compositor_destroy(app.compositor);
    if (app.registry) wl_registry_destroy(app.registry);
    if (app.display) wl_display_disconnect(app.display);
    return 0;
}

