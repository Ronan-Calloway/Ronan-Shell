#include <nautilus-extension.h>
#include <glib.h>
#include <gio/gio.h>

#define RONAN_TYPE_POWER_PROVIDER (ronan_power_provider_get_type())

typedef struct _RonanPowerProvider {
    GObject parent_instance;
} RonanPowerProvider;

typedef struct _RonanPowerProviderClass {
    GObjectClass parent_class;
} RonanPowerProviderClass;

static GType ronan_power_provider_get_type(void);
static void ronan_power_provider_menu_iface_init(NautilusMenuProviderInterface *iface);

G_DEFINE_DYNAMIC_TYPE_EXTENDED(
    RonanPowerProvider,
    ronan_power_provider,
    G_TYPE_OBJECT,
    0,
    G_IMPLEMENT_INTERFACE_DYNAMIC(NAUTILUS_TYPE_MENU_PROVIDER,
                                  ronan_power_provider_menu_iface_init))

typedef struct {
    const char *rel_script;
    char *selected_uris;
    char *selected_paths;
    char *current_uri;
} ActionPayload;

static void
action_payload_free(gpointer data)
{
    ActionPayload *p = (ActionPayload *)data;
    if (!p) {
        return;
    }
    g_free(p->selected_uris);
    g_free(p->selected_paths);
    g_free(p->current_uri);
    g_free(p);
}

static void
build_lists_from_files(GList *files, char **out_uris, char **out_paths, char **out_current)
{
    GString *uris = g_string_new("");
    GString *paths = g_string_new("");
    char *first_parent = NULL;

    for (GList *l = files; l != NULL; l = l->next) {
        NautilusFileInfo *fi = NAUTILUS_FILE_INFO(l->data);
        char *uri = nautilus_file_info_get_uri(fi);
        if (uri) {
            if (uris->len > 0) {
                g_string_append_c(uris, '\n');
            }
            g_string_append(uris, uri);
        }

        GFile *loc = nautilus_file_info_get_location(fi);
        if (loc) {
            char *path = g_file_get_path(loc);
            if (path) {
                if (paths->len > 0) {
                    g_string_append_c(paths, '\n');
                }
                g_string_append(paths, path);
                g_free(path);
            }
            if (!first_parent) {
                GFile *parent = g_file_get_parent(loc);
                if (parent) {
                    first_parent = g_file_get_uri(parent);
                    g_object_unref(parent);
                }
            }
            g_object_unref(loc);
        }
        g_free(uri);
    }

    *out_uris = g_string_free(uris, FALSE);
    *out_paths = g_string_free(paths, FALSE);
    *out_current = first_parent ? first_parent : g_strdup("");
}

static void
on_menu_item_activate(NautilusMenuItem *item, gpointer user_data)
{
    G_GNUC_UNUSED gpointer unused = user_data;
    ActionPayload *p = (ActionPayload *)g_object_get_data(G_OBJECT(item), "ronan-payload");
    if (!p || !p->rel_script) {
        return;
    }

    char *script_path = g_build_filename(
        g_get_home_dir(), ".local", "share", "nautilus", "scripts", p->rel_script, NULL);
    if (!g_file_test(script_path, G_FILE_TEST_EXISTS)) {
        g_free(script_path);
        return;
    }

    char **envp = g_get_environ();
    envp = g_environ_setenv(envp, "NAUTILUS_SCRIPT_SELECTED_URIS",
                            p->selected_uris ? p->selected_uris : "", TRUE);
    envp = g_environ_setenv(envp, "NAUTILUS_SCRIPT_SELECTED_FILE_PATHS",
                            p->selected_paths ? p->selected_paths : "", TRUE);
    envp = g_environ_setenv(envp, "NAUTILUS_SCRIPT_CURRENT_URI",
                            p->current_uri ? p->current_uri : "", TRUE);

    char *argv[] = { "/usr/bin/bash", script_path, NULL };
    g_spawn_async(NULL, argv, envp, G_SPAWN_DEFAULT, NULL, NULL, NULL, NULL);

    g_strfreev(envp);
    g_free(script_path);
}

static NautilusMenuItem *
make_item(const char *name,
          const char *label,
          const char *tip,
          const char *icon,
          const char *rel_script,
          const char *uris,
          const char *paths,
          const char *current_uri)
{
    NautilusMenuItem *item = nautilus_menu_item_new(name, label, tip, icon);
    ActionPayload *p = g_new0(ActionPayload, 1);
    p->rel_script = rel_script;
    p->selected_uris = g_strdup(uris ? uris : "");
    p->selected_paths = g_strdup(paths ? paths : "");
    p->current_uri = g_strdup(current_uri ? current_uri : "");

    g_object_set_data_full(G_OBJECT(item), "ronan-payload", p, action_payload_free);
    g_signal_connect(item, "activate", G_CALLBACK(on_menu_item_activate), NULL);
    return item;
}

static GList *
build_common_items(const char *prefix,
                   const char *uris,
                   const char *paths,
                   const char *current_uri)
{
    GList *items = NULL;

    typedef struct {
        const char *id_suffix;
        const char *label;
        const char *tip;
        const char *icon;
        const char *rel_script;
    } Spec;

    static const Spec specs[] = {
        { "copy_path", "Copy Path", "Copy full path (or FreeBSD remote path)",
          "edit-copy", "Copy Path" },
        { "open_kitty", "Open Terminal Here (Kitty)", "Launch Kitty in this directory or FreeBSD SSH",
          "utilities-terminal", "Open Terminal Here (Kitty)" },
        { "open_antigravity", "Open in Antigravity IDE", "Open selection in Antigravity IDE",
          "applications-development", "01 · Open & Edit/Open in Antigravity IDE" },
        { "open_vscode", "Open in VS Code", "Open selection in Visual Studio Code",
          "applications-development", "01 · Open & Edit/Open in VS Code" },
        { "open_freebsd", "FreeBSD (/) — Open or Start VM", "Start FreeBSD VM if needed and open in Files",
          "drive-harddisk-system", "07 · FreeBSD & Containers/Start FreeBSD VM & Open in Files" },
    };

    for (gsize i = 0; i < G_N_ELEMENTS(specs); i++) {
        char *id = g_strdup_printf("RonanPower::%s_%s", prefix, specs[i].id_suffix);
        NautilusMenuItem *it = make_item(
            id,
            specs[i].label,
            specs[i].tip,
            specs[i].icon,
            specs[i].rel_script,
            uris,
            paths,
            current_uri);
        g_free(id);
        items = g_list_append(items, it);
    }
    return items;
}

static GList *
ronan_get_file_items(NautilusMenuProvider *provider, GList *files)
{
    G_GNUC_UNUSED NautilusMenuProvider *unused = provider;
    if (!files) {
        return NULL;
    }
    char *uris = NULL;
    char *paths = NULL;
    char *current = NULL;
    build_lists_from_files(files, &uris, &paths, &current);

    GList *items = build_common_items("file", uris, paths, current);
    g_free(uris);
    g_free(paths);
    g_free(current);
    return items;
}

static GList *
ronan_get_background_items(NautilusMenuProvider *provider, NautilusFileInfo *current_folder)
{
    G_GNUC_UNUSED NautilusMenuProvider *unused = provider;
    if (!current_folder) {
        return NULL;
    }
    char *uri = nautilus_file_info_get_uri(current_folder);
    GFile *loc = nautilus_file_info_get_location(current_folder);
    char *path = loc ? g_file_get_path(loc) : NULL;

    GList *items = build_common_items("bg", "", "", uri ? uri : "");
    if (loc) {
        g_object_unref(loc);
    }
    g_free(path);
    g_free(uri);
    return items;
}

static void
ronan_power_provider_menu_iface_init(NautilusMenuProviderInterface *iface)
{
    iface->get_file_items = ronan_get_file_items;
    iface->get_background_items = ronan_get_background_items;
}

static void
ronan_power_provider_init(RonanPowerProvider *self)
{
    G_GNUC_UNUSED RonanPowerProvider *unused = self;
}

static void
ronan_power_provider_class_init(RonanPowerProviderClass *klass)
{
    G_GNUC_UNUSED RonanPowerProviderClass *unused = klass;
}

static void
ronan_power_provider_class_finalize(RonanPowerProviderClass *klass)
{
    G_GNUC_UNUSED RonanPowerProviderClass *unused = klass;
}

static GType type_list[1];

void
nautilus_module_initialize(GTypeModule *module)
{
    ronan_power_provider_register_type(module);
    type_list[0] = RONAN_TYPE_POWER_PROVIDER;
}

void
nautilus_module_shutdown(void)
{
}

void
nautilus_module_list_types(const GType **types, int *num_types)
{
    *types = type_list;
    *num_types = 1;
}

