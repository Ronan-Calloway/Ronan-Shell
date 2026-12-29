import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components"

Item {
    id: pg
    required property var root
    property string activeTab: "bar"
    property bool showPinPicker: false
    property string pinSearch: ""
    property string notesDraft: ""
    property string todosDraft: ""
    property bool draftsLoaded: false

    function syncDrafts() {
        notesDraft = String(root.cfgWidgets("notes", "") || "")
        const arr = root.cfgWidgets("todos", []) || []
        todosDraft = Array.isArray(arr) ? arr.join("\n") : String(arr)
        draftsLoaded = true
    }

    onActiveTabChanged: {
        if (activeTab === "widgets") syncDrafts()
    }

    readonly property var filteredAvailApps: {
        const list = root.availablePinApps || []
        const q = pinSearch.trim().toLowerCase()
        if (!q) return list.slice(0, 40)
        return list.filter(a => a.name.toLowerCase().indexOf(q) !== -1 || a.id.toLowerCase().indexOf(q) !== -1).slice(0, 40)
    }

    // ==================== 1. BAR LAYOUT ====================
    Flickable {
        anchors.fill: parent
        visible: pg.activeTab === "bar"
        contentHeight: barCol.implicitHeight + 24
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        ColumnLayout {
            id: barCol
            width: parent.width - 6
            spacing: 16

            SettingGroup {
                title: "Placement & Geometry"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                SettingRow {
                    title: "Enable System Bar"
                    description: "Show Waybar on screen edge"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ToggleSwitch {
                        checked: Boolean(root.cfgBar("enabled", true))
                        accentColor: root.cAccent; checkedKnobColor: root.cOnAccent
                        onToggled: (v) => root.setSetting("bar", "enabled", v)
                    }
                }
                SettingRow {
                    title: "Edge Position"
                    description: "Adapts horizontal or vertical layout automatically"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    SegmentedControl {
                        options: [
                            { value: "top", label: "Top" },
                            { value: "bottom", label: "Bottom" },
                            { value: "left", label: "Left" },
                            { value: "right", label: "Right" }
                        ]
                        currentValue: root.cfgBar("position", "top")
                        activeColor: root.cAccent; activeTextColor: root.cOnAccent; textColor: root.cSub
                        onSelected: (v) => root.setSetting("bar", "position", String(v))
                    }
                }
                SettingRow {
                    title: "Bar Thickness"
                    description: "Height on top/bottom or width on left/right"
                    isLast: true
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ValueSlider {
                        minimumValue: 28; maximumValue: 52; stepSize: 1; unit: "px"
                        value: Number(root.cfgBar("size", 34))
                        accentColor: root.cAccent; textColor: root.cText
                        onCommitted: (v) => root.setSetting("bar", "size", Math.round(v))
                    }
                }
            }

            SettingGroup {
                title: "Modules"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                Repeater {
                    model: [
                        { k: "show_workspaces", t: "Workspaces", d: "Niri workspace indicator strip" },
                        { k: "show_clock", t: "Clock", d: "Center date & time readout" },
                        { k: "show_sysmon", t: "System Telemetry", d: "CPU, GPU, RAM and thermal readout" },
                        { k: "show_hermes", t: "Hermes Status", d: "Companion daemon status pill" },
                        { k: "show_db_apps", t: "DB Apps", d: "Distrobox container switcher" },
                        { k: "show_nix_apps", t: "NixApps", d: "NixOS systemd-nspawn launcher" },
                        { k: "show_bsd_apps", t: "BSD Apps", d: "FreeBSD WSL2 VM hierarchical X11 app menu" },
                        { k: "show_kali_apps", t: "Kali Apps", d: "Standalone Kali Linux pentest app menu pill" }
                    ]
                    delegate: SettingRow {
                        required property var modelData
                        required property int index
                        title: modelData.t
                        description: modelData.d
                        isLast: index === 7
                        textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                        ToggleSwitch {
                            checked: Boolean(root.cfgBar(modelData.k, true))
                            accentColor: root.cAccent; checkedKnobColor: root.cOnAccent
                            onToggled: (v) => root.setSetting("bar", modelData.k, v)
                        }
                    }
                }
            }
        }
    }

    // ==================== 2. DOCK ====================
    Flickable {
        anchors.fill: parent
        visible: pg.activeTab === "dock"
        contentHeight: dockCol.implicitHeight + 24
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        ColumnLayout {
            id: dockCol
            width: parent.width - 6
            spacing: 16

            SettingGroup {
                title: "Dock Behavior"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                SettingRow {
                    title: "Enable Floating Dock"
                    description: "Reserves working area automatically"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ToggleSwitch {
                        checked: Boolean(root.cfgDock("enabled", true))
                        accentColor: root.cAccent; checkedKnobColor: root.cOnAccent
                        onToggled: (v) => root.setSetting("dock", "enabled", v)
                    }
                }
                SettingRow {
                    title: "Dock Edge"
                    description: "Switch between bottom shelf and vertical side rail"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    SegmentedControl {
                        options: [
                            { value: "bottom", label: "Bottom" },
                            { value: "left", label: "Left" },
                            { value: "right", label: "Right" }
                        ]
                        currentValue: root.cfgDock("position", "bottom")
                        activeColor: root.cAccent; activeTextColor: root.cOnAccent; textColor: root.cSub
                        onSelected: (v) => root.setSetting("dock", "position", String(v))
                    }
                }
                SettingRow {
                    title: "Base Icon Size"
                    description: "Resting icon size inside the floating pill"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ValueSlider {
                        minimumValue: 24; maximumValue: 42; stepSize: 1; unit: "px"
                        value: Number(root.cfgDock("icon_size", 30))
                        accentColor: root.cAccent; textColor: root.cText
                        onCommitted: (v) => root.setSetting("dock", "icon_size", Math.round(v))
                    }
                }
                SettingRow {
                    title: "Hover Magnification"
                    description: "Smooth wave zoom when hovering icons"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ToggleSwitch {
                        checked: Boolean(root.cfgDock("magnification", true))
                        accentColor: root.cAccent; checkedKnobColor: root.cOnAccent
                        onToggled: (v) => root.setSetting("dock", "magnification", v)
                    }
                }
                SettingRow {
                    title: "Zoom Peak Size"
                    description: "Maximum hovered icon size"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ValueSlider {
                        minimumValue: 32; maximumValue: 56; stepSize: 1; unit: "px"
                        value: Number(root.cfgDock("zoom_max", 42))
                        accentColor: root.cAccent; textColor: root.cText
                        onCommitted: (v) => root.setSetting("dock", "zoom_max", Math.round(v))
                    }
                }
                SettingRow {
                    title: "Navigation Strip"
                    description: "Back, Home, and Overview buttons at dock tail"
                    isLast: true
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ToggleSwitch {
                        checked: Boolean(root.cfgDock("show_nav_pill", true))
                        accentColor: root.cAccent; checkedKnobColor: root.cOnAccent
                        onToggled: (v) => root.setSetting("dock", "show_nav_pill", v)
                    }
                }
            }

            SettingGroup {
                title: "Pinned Applications (" + (root.dockPins ? root.dockPins.length : 0) + ")"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                SettingRow {
                    title: "Add New Pin"
                    description: "Browse installed applications to pin directly onto the dock"
                    stacked: pg.showPinPicker
                    isLast: (root.dockPins || []).length === 0 && !pg.showPinPicker
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider

                    ActionButton {
                        text: pg.showPinPicker ? "Close Picker" : "+ Pin App"
                        variant: pg.showPinPicker ? "default" : "primary"
                        accentColor: root.cAccent; accentTextColor: root.cOnAccent
                        textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.85); borderColor: root.cBorder
                        onClicked: pg.showPinPicker = !pg.showPinPicker
                    }
                }

                Item {
                    visible: pg.showPinPicker
                    Layout.fillWidth: true
                    implicitHeight: pickerCol.implicitHeight + 20

                    ColumnLayout {
                        id: pickerCol
                        anchors.fill: parent
                        anchors.margins: 14
                        spacing: 8

                        Rectangle {
                            Layout.fillWidth: true; Layout.preferredHeight: 32; radius: 8
                            color: root.withAlpha(root.cBgDeep, 0.75); border.width: 1; border.color: root.cBorder
                            TextInput {
                                anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10
                                verticalAlignment: TextInput.AlignVCenter
                                color: root.cText; font.family: root.fMono; font.pixelSize: 11; clip: true
                                onTextChanged: pg.pinSearch = text
                                Text { visible: !parent.text; text: "Search installed apps to pin..."; color: root.cMuted; font: parent.font; anchors.verticalCenter: parent.verticalCenter }
                            }
                        }

                        Flow {
                            Layout.fillWidth: true
                            spacing: 6
                            Repeater {
                                model: pg.filteredAvailApps
                                delegate: ActionButton {
                                    required property var modelData
                                    text: "+ " + modelData.name
                                    accentColor: root.cAccent; accentTextColor: root.cOnAccent
                                    textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.8); borderColor: root.cBorder
                                    btnHeight: 28; hPad: 10; fontSize: 10
                                    onClicked: root.pinAdd(modelData.id)
                                }
                            }
                        }
                    }
                }

                Repeater {
                    model: root.dockPins || []
                    delegate: SettingRow {
                        required property var modelData
                        required property int index
                        title: modelData.name
                        description: modelData.id
                        isLast: index === (root.dockPins.length - 1)
                        textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider

                        ActionButton {
                            text: "↑"; enabled: index > 0; btnHeight: 28; hPad: 9
                            textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.85); borderColor: root.cBorder
                            onClicked: root.pinMove(index, -1)
                        }
                        ActionButton {
                            text: "↓"; enabled: index < root.dockPins.length - 1; btnHeight: 28; hPad: 9
                            textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.85); borderColor: root.cBorder
                            onClicked: root.pinMove(index, 1)
                        }
                        ActionButton {
                            text: "Unpin"; variant: "danger"; dangerColor: root.cRed; btnHeight: 28; hPad: 10; fontSize: 10
                            onClicked: root.pinRemove(modelData.id)
                        }
                    }
                }
            }
        }
    }

    // ==================== 3. DESKTOP WIDGETS ====================
    Flickable {
        anchors.fill: parent
        visible: pg.activeTab === "widgets"
        contentHeight: wCol.implicitHeight + 24
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        ColumnLayout {
            id: wCol
            width: parent.width - 6
            spacing: 16

            SettingGroup {
                title: "Widget Layer"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                SettingRow {
                    title: "Enable Desktop Widgets"
                    description: "Transparent dashboard pinned directly above wallpaper"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ToggleSwitch {
                        checked: Boolean(root.cfgWidgets("enabled", true))
                        accentColor: root.cAccent; checkedKnobColor: root.cOnAccent
                        onToggled: (v) => root.setSetting("widgets", "enabled", v)
                    }
                }
                SettingRow {
                    title: "Widget Style"
                    description: "Theme Default follows HUD style · Cloud Glass uses soft translucent cards"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    SegmentedControl {
                        options: [
                            { value: "default", label: "Theme Default" },
                            { value: "cloud-glass", label: "Cloud Glass" }
                        ]
                        currentValue: root.cfgWidgets("style", "default")
                        activeColor: root.cAccent; activeTextColor: root.cOnAccent; textColor: root.cSub
                        onSelected: (v) => root.setSetting("widgets", "style", String(v))
                    }
                }
                SettingRow {
                    title: "Widget Opacity"
                    description: "Card translucency for desktop widgets"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ValueSlider {
                        minimumValue: 12; maximumValue: 92; stepSize: 2; unit: "%"
                        value: Math.round(Number(root.cfgAppearance("widget_opacity", 0.44)) * 100)
                        accentColor: root.cAccent; textColor: root.cText
                        onCommitted: (v) => root.setSetting("appearance", "widget_opacity", Number((v / 100.0).toFixed(2)))
                    }
                }
                SettingRow {
                    title: "Widget Layout"
                    description: "Compact hides extra cards · Full shows everything"
                    isLast: true
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    SegmentedControl {
                        options: [
                            { value: "compact", label: "Compact" },
                            { value: "balanced", label: "Balanced" },
                            { value: "full", label: "Full" }
                        ]
                        currentValue: root.cfgWidgets("layout", "full")
                        activeColor: root.cAccent; activeTextColor: root.cOnAccent; textColor: root.cSub
                        onSelected: (v) => root.setSetting("widgets", "layout", String(v))
                    }
                }
            }

            SettingGroup {
                title: "Left Column Cards"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                Repeater {
                    model: [
                        { k: "show_clock", t: "Clock & Greeting", d: "Large clock, date, and kernel summary" },
                        { k: "show_calendar", t: "Monthly Calendar", d: "Calendar grid with current-day highlight" },
                        { k: "show_storage", t: "Storage & Network", d: "Disk bar, active Wi-Fi, and live RX/TX speeds" },
                        { k: "show_containers", t: "Containers", d: "Running Distrobox & NixOS status badges" },
                        { k: "show_weather", t: "Weather", d: "Compact weather card from wttr.in cache" },
                        { k: "show_holiday", t: "Upcoming Holiday", d: "Next Indonesian public holiday countdown" },
                        { k: "show_notes", t: "Quick Notes", d: "Scratchpad text shown on the desktop" },
                        { k: "show_todo", t: "Todo List", d: "Simple checklist shown on the desktop" }
                    ]
                    delegate: SettingRow {
                        required property var modelData
                        required property int index
                        title: modelData.t; description: modelData.d; isLast: index === 7
                        textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                        ToggleSwitch {
                            checked: Boolean(root.cfgWidgets(modelData.k, true))
                            accentColor: root.cAccent; checkedKnobColor: root.cOnAccent
                            onToggled: (v) => root.setSetting("widgets", modelData.k, v)
                        }
                    }
                }
            }

            SettingGroup {
                title: "Right Column & Media"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                Repeater {
                    model: [
                        { k: "show_sysmon", t: "System Monitor", d: "CPU, GPU, RAM, Battery gauges and sparkline" },
                        { k: "show_media", t: "Music Player", d: "Active MPRIS player card with cover art" },
                        { k: "show_visualizer", t: "Audio Visualizer", d: "Real-time Cava spectrum inside music card" },
                        { k: "show_lyrics", t: "Synced Lyrics", d: "Time-synced LRC lyrics from lrclib.net" },
                        { k: "show_processes", t: "Top Processes", d: "Live top CPU/MEM consumers" },
                        { k: "show_actions", t: "Quick Actions", d: "Bottom desktop shortcut strip" }
                    ]
                    delegate: SettingRow {
                        required property var modelData
                        required property int index
                        title: modelData.t; description: modelData.d; isLast: index === 5
                        textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                        ToggleSwitch {
                            checked: Boolean(root.cfgWidgets(modelData.k, true))
                            accentColor: root.cAccent; checkedKnobColor: root.cOnAccent
                            onToggled: (v) => root.setSetting("widgets", modelData.k, v)
                        }
                    }
                }
            }

            SettingGroup {
                title: "Notes & Todo Content"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                SettingRow {
                    title: "Quick Note"
                    description: "Displayed inside the desktop Notes widget"
                    stacked: true
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider

                    Rectangle {
                        Layout.fillWidth: true; Layout.preferredHeight: 34; radius: 9
                        color: root.withAlpha(root.cBgDeep, 0.72); border.width: 1; border.color: root.cBorder
                        TextInput {
                            id: notesInput
                            anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10
                            verticalAlignment: TextInput.AlignVCenter
                            color: root.cText; font.family: root.fTitle; font.pixelSize: 12; clip: true
                            text: pg.notesDraft
                            onTextEdited: pg.notesDraft = text
                            Text { visible: !parent.text; text: "Write a quick note..."; color: root.cMuted; font: parent.font; anchors.verticalCenter: parent.verticalCenter }
                        }
                    }
                    ActionButton {
                        text: "Save Note"
                        variant: "primary"
                        accentColor: root.cAccent; accentTextColor: root.cOnAccent
                        onClicked: root.setSetting("widgets", "notes", pg.notesDraft)
                    }
                }

                SettingRow {
                    title: "Todo Items"
                    description: "One item per line · prefix [x] for done"
                    stacked: true; isLast: true
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider

                    Rectangle {
                        Layout.fillWidth: true; Layout.preferredHeight: 86; radius: 9
                        color: root.withAlpha(root.cBgDeep, 0.72); border.width: 1; border.color: root.cBorder
                        Flickable {
                            anchors.fill: parent; anchors.margins: 8
                            contentHeight: todoEdit.paintedHeight + 8; clip: true
                            TextEdit {
                                id: todoEdit
                                width: parent.width
                                color: root.cText; font.family: root.fMono; font.pixelSize: 11
                                wrapMode: TextEdit.Wrap
                                text: pg.todosDraft
                                onTextChanged: { if (activeFocus) pg.todosDraft = text }
                            }
                        }
                    }
                    ActionButton {
                        text: "Save Todos"
                        variant: "primary"
                        accentColor: root.cAccent; accentTextColor: root.cOnAccent
                        onClicked: {
                            const lines = pg.todosDraft.split("\n").map(s => s.trim()).filter(s => s.length > 0)
                            root.setSetting("widgets", "todos", lines)
                        }
                    }
                }
            }

            SettingGroup {
                title: "Quick Actions Strip (All 11 Actions)"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub
                cardPadding: 14

                Flow {
                    Layout.fillWidth: true
                    spacing: 8

                    Repeater {
                        model: [
                            { k: "terminal", l: "Terminal" },
                            { k: "screenshot", l: "Screenshot" },
                            { k: "dnd", l: "DND" },
                            { k: "lock", l: "Lock" },
                            { k: "suspend", l: "Suspend" },
                            { k: "settings", l: "Settings" },
                            { k: "theme", l: "Next Theme" },
                            { k: "media", l: "Play/Pause" },
                            { k: "wifi", l: "Wi-Fi" },
                            { k: "quick", l: "Quick Settings" },
                            { k: "center", l: "Dashboard" }
                        ]
                        delegate: ActionButton {
                            required property var modelData
                            readonly property var curActs: root.cfgWidgets("actions", ["terminal", "screenshot", "dnd", "lock", "suspend"]) || []
                            readonly property bool isOn: curActs.indexOf(modelData.k) !== -1
                            text: (isOn ? "✓ " : "") + modelData.l
                            variant: isOn ? "primary" : "default"
                            accentColor: root.cAccent; accentTextColor: root.cOnAccent
                            textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.8); borderColor: root.cBorder
                            btnHeight: 30; hPad: 12; fontSize: 11
                            onClicked: {
                                const next = curActs.slice()
                                const idx = next.indexOf(modelData.k)
                                if (idx === -1) next.push(modelData.k)
                                else next.splice(idx, 1)
                                root.setSetting("widgets", "actions", next)
                            }
                        }
                    }
                }
            }
        }
    }

    // ==================== 4. LAUNCHERS ====================
    Flickable {
        anchors.fill: parent
        visible: pg.activeTab === "launcher"
        contentHeight: lnCol.implicitHeight + 24
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        ColumnLayout {
            id: lnCol
            width: parent.width - 6
            spacing: 16

            SettingGroup {
                title: "Bar Launcher Integrations"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                Repeater {
                    model: [
                        { k: "show_db_apps", t: "Distrobox Bar Pill", d: "Show multi-distro icon badges on top bar" },
                        { k: "show_nix_apps", t: "Nix Bar Pill", d: "Show Nix applications launcher on top bar" },
                        { k: "show_bsd_apps", t: "FreeBSD Bar Pill", d: "Show bsdctl FreeBSD VM launcher on top bar" },
                        { k: "show_kali_apps", t: "Kali Linux Bar Pill", d: "Show standalone Kali Linux pentest tools pill on top bar" }
                    ]
                    delegate: SettingRow {
                        required property var modelData
                        required property int index
                        title: modelData.t; description: modelData.d; isLast: index === 3
                        textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                        ToggleSwitch {
                            checked: Boolean(root.cfgBar(modelData.k, true))
                            accentColor: root.cAccent; checkedKnobColor: root.cOnAccent
                            onToggled: (v) => root.setSetting("bar", modelData.k, v)
                        }
                    }
                }
            }

            SettingGroup {
                title: "Quickshell & Environment Menus"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                Repeater {
                    model: [
                        { id: "app-grid", t: "App Grid (Quickshell Bento)", d: "Full-screen categorized grid (Mod+A)", b: "Open Grid", pri: true },
                        { id: "menus", t: "Ronan App Menu (Quickshell)", d: "Structured launcher drawer (Mod+D)", b: "Open Menu", pri: false },
                        { id: "mini-launcher", t: "Mini / Cyber Launcher", d: "Fast fuzzy command palette (Mod+Space)", b: "Open Palette", pri: false },
                        { id: "dashboard", t: "Control Center / Dashboard", d: "Media, lyrics, perf & weather drawer (Mod+N)", b: "Open Dashboard", pri: false },
                        { id: "quick-settings", t: "Quick Settings Panel", d: "Audio, Wi-Fi, Bluetooth, DND & power (Mod+S)", b: "Open Panel", pri: false },
                        { id: "kali-launcher", t: "Kali Tools Menu", d: "Hierarchical 01-15 Kali Linux pentest app menu", b: "Open Kali", pri: false },
                        { id: "db-launcher", t: "Distrobox Apps", d: "Launch isolated apps across containers", b: "Open DB", pri: false },
                        { id: "nix-launcher", t: "Nix Apps", d: "Browse software installed in your Nix profile", b: "Open Nix", pri: false },
                        { id: "bsd-launcher", t: "FreeBSD VM Apps", d: "Browse X11 GUI apps from bsdctl FreeBSD VM", b: "Open BSD", pri: false },
                        { id: "fly-pie-settings", t: "Fly-Pie Radial Editor", d: "Configure radial categories, rings & shortcuts", b: "Open Editor", pri: false }
                    ]
                    delegate: SettingRow {
                        required property var modelData
                        required property int index
                        title: modelData.t; description: modelData.d; isLast: index === 9
                        textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                        ActionButton {
                            text: modelData.b
                            variant: modelData.pri ? "primary" : "default"
                            accentColor: root.cAccent; accentTextColor: root.cOnAccent
                            textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.85); borderColor: root.cBorder
                            onClicked: root.runAction(["launch", modelData.id], "Launched " + modelData.t)
                        }
                    }
                }
            }
        }
    }
}
