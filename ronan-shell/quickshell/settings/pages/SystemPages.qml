import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components"

Item {
    id: pg
    required property var root
    property string activeTab: "niri"
    property string bindSearch: ""

    readonly property var filteredBinds: {
        const list = root.keybinds || []
        const q = bindSearch.trim().toLowerCase()
        if (!q) return list
        return list.filter(b =>
            b.combo.toLowerCase().indexOf(q) !== -1 ||
            b.title.toLowerCase().indexOf(q) !== -1 ||
            b.section.toLowerCase().indexOf(q) !== -1
        )
    }

    // ==================== 1. COMPOSITOR & BLUR (NIRI) ====================
    Flickable {
        anchors.fill: parent
        visible: pg.activeTab === "niri"
        contentHeight: nrCol.implicitHeight + 24
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        ColumnLayout {
            id: nrCol
            width: parent.width - 6
            spacing: 16

            SettingGroup {
                title: "Window Layout & Geometry"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                SettingRow {
                    title: "Window Gaps"
                    description: "Spacing between tiled columns and windows"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ValueSlider {
                        minimumValue: 0; maximumValue: 32; stepSize: 1; unit: "px"
                        value: Number(root.niriCfg.gaps !== undefined ? root.niriCfg.gaps : 10)
                        accentColor: root.cAccent; textColor: root.cText
                        onCommitted: (v) => root.setNiri("gaps", Math.round(v))
                    }
                }
                SettingRow {
                    title: "Corner Radius"
                    description: "Global macOS-style rounded window corners"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ValueSlider {
                        minimumValue: 0; maximumValue: 28; stepSize: 1; unit: "px"
                        value: Number(root.niriCfg.corner_radius !== undefined ? root.niriCfg.corner_radius : 14)
                        accentColor: root.cAccent; textColor: root.cText
                        onCommitted: (v) => root.setNiri("corner_radius", Math.round(v))
                    }
                }
                SettingRow {
                    title: "Focus Ring Width"
                    description: "Thickness of the active window gradient ring (0 = hidden)"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ValueSlider {
                        minimumValue: 0; maximumValue: 8; stepSize: 1; unit: "px"
                        value: Number(root.niriCfg.focus_ring_width !== undefined ? root.niriCfg.focus_ring_width : 2)
                        accentColor: root.cAccent; textColor: root.cText
                        onCommitted: (v) => root.setNiri("focus_ring_width", Math.round(v))
                    }
                }
                SettingRow {
                    title: "Window Opacity"
                    description: "Default translucency applied to application windows"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ValueSlider {
                        minimumValue: 60; maximumValue: 100; stepSize: 2; unit: "%"
                        value: Math.round(Number(root.niriCfg.window_opacity !== undefined ? root.niriCfg.window_opacity : 0.92) * 100)
                        accentColor: root.cAccent; textColor: root.cText
                        onCommitted: (v) => root.setNiri("window_opacity", (v / 100.0).toFixed(2))
                    }
                }
                SettingRow {
                    title: "Window Shadows"
                    description: "Soft drop shadows behind floating and tiled windows"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ToggleSwitch {
                        checked: Boolean(root.niriCfg.shadow_on)
                        accentColor: root.cAccent; checkedKnobColor: root.cOnAccent
                        onToggled: (v) => root.setNiri("shadow_on", v ? "1" : "0")
                    }
                }
                SettingRow {
                    title: "Center Focused Column"
                    description: "Horizontal scrolling column centering behavior"
                    isLast: true
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    SegmentedControl {
                        options: [
                            { value: "never", label: "Never" },
                            { value: "on-overflow", label: "Overflow" },
                            { value: "always", label: "Always" }
                        ]
                        currentValue: root.niriCfg.center_focused_column || "never"
                        activeColor: root.cAccent; activeTextColor: root.cOnAccent; textColor: root.cSub
                        onSelected: (v) => root.setNiri("center_focused_column", String(v))
                    }
                }
            }

            SettingGroup {
                title: "Compositor Animations"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                SettingRow {
                    title: "Enable Niri Animations"
                    description: "Smooth spring transitions for workspaces, windows & overview"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ToggleSwitch {
                        checked: Boolean(root.niriCfg.animations_on)
                        accentColor: root.cAccent; checkedKnobColor: root.cOnAccent
                        onToggled: (v) => root.setNiri("animations_on", v ? "1" : "0")
                    }
                }
                SettingRow {
                    title: "Animation Slowdown"
                    description: "Lower = snappier (< 1.0x), higher = softer (> 1.0x)"
                    isLast: true
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ValueSlider {
                        minimumValue: 0.4; maximumValue: 2.0; stepSize: 0.1; decimals: 1; unit: "x"
                        value: Number(root.niriCfg.anim_slowdown !== undefined ? root.niriCfg.anim_slowdown : 0.9)
                        accentColor: root.cAccent; textColor: root.cText
                        onCommitted: (v) => root.setNiri("anim_slowdown", v.toFixed(1))
                    }
                }
            }

            SettingGroup {
                title: "Per-Layer Native Frosted Blur"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                Repeater {
                    model: root.niriCfg.layer_blurs || []
                    delegate: SettingRow {
                        required property var modelData
                        required property int index
                        title: modelData.label
                        description: "namespace: " + modelData.namespace
                        isLast: index === root.niriCfg.layer_blurs.length - 1
                        textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                        ToggleSwitch {
                            checked: Boolean(modelData.enabled)
                            accentColor: root.cAccent; checkedKnobColor: root.cOnAccent
                            onToggled: (v) => root.setNiri("layer_blur:" + modelData.namespace, v ? "1" : "0")
                        }
                    }
                }
            }

            SettingGroup {
                title: "Config Health"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                SettingRow {
                    title: "Niri Validation Guard"
                    description: "Every edit is validated with `niri validate` and auto-rolled back on error"
                    isLast: true
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    StatusBadge {
                        text: root.niriValidateOk ? "Valid" : "Error"
                        variant: root.niriValidateOk ? "ok" : "danger"
                        okColor: root.cGreen; dangerColor: root.cRed
                    }
                    ActionButton {
                        text: "Validate Now"
                        variant: "primary"
                        accentColor: root.cAccent; accentTextColor: root.cOnAccent
                        onClicked: root.validateNiri()
                    }
                }
            }
        }
    }

    // ==================== 2. DISPLAY & MONITOR ====================
    Flickable {
        anchors.fill: parent
        visible: pg.activeTab === "display"
        contentHeight: dpCol.implicitHeight + 24
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        ColumnLayout {
            id: dpCol
            width: parent.width - 6
            spacing: 16

            SettingGroup {
                title: "Connected Displays"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub
                cardPadding: 14

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 12

                    Repeater {
                        model: root.displays || []
                        delegate: Rectangle {
                            required property var modelData
                            Layout.fillWidth: true
                            implicitHeight: dispInner.implicitHeight + 24
                            radius: 14
                            color: root.withAlpha(root.cBgCardSoft, 0.72)
                            border.width: 1
                            border.color: root.withAlpha(root.cAccent, 0.4)

                            ColumnLayout {
                                id: dispInner
                                anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                                anchors.margins: 12
                                spacing: 10

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 10
                                    Text {
                                        text: "󰍹"
                                        color: root.cAccent
                                        font.family: "JetBrainsMono Nerd Font"
                                        font.pixelSize: 22
                                    }
                                    ColumnLayout {
                                        Layout.fillWidth: true; spacing: 2
                                        Text {
                                            text: modelData.name + (modelData.model ? (" · " + modelData.model) : "")
                                            color: root.cTextBright
                                            font.family: root.fTitle; font.pixelSize: 14; font.weight: Font.DemiBold
                                        }
                                        Text {
                                            text: modelData.width + "×" + modelData.height + " @ " + modelData.refresh_hz + " Hz  ·  " + (modelData.make || "Display")
                                            color: root.cSub
                                            font.family: root.fMono; font.pixelSize: 11
                                        }
                                    }
                                    StatusBadge {
                                        text: modelData.vrr ? "VRR ON" : (modelData.vrr_supported ? "VRR Ready" : "Standard")
                                        variant: modelData.vrr ? "ok" : "neutral"
                                        okColor: root.cGreen
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    Text {
                                        text: "Display Scale"
                                        color: root.cText
                                        font.family: root.fTitle; font.pixelSize: 12; font.weight: Font.Medium
                                        Layout.fillWidth: true
                                    }
                                    SegmentedControl {
                                        options: [
                                            { value: "1", label: "1.0x" },
                                            { value: "1.25", label: "1.25x" },
                                            { value: "1.5", label: "1.5x" },
                                            { value: "1.75", label: "1.75x" },
                                            { value: "2", label: "2.0x" }
                                        ]
                                        currentValue: String(modelData.scale)
                                        activeColor: root.cAccent; activeTextColor: root.cOnAccent; textColor: root.cSub
                                        onSelected: (v) => root.setDisplayScale(modelData.name, String(v))
                                    }
                                }
                            }
                        }
                    }

                    Text {
                        visible: !root.displays || root.displays.length === 0
                        text: "No displays reported by Niri."
                        color: root.cSub; font.family: root.fMono; font.pixelSize: 12
                    }
                }
            }

            SettingGroup {
                title: "Display Actions"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                SettingRow {
                    title: "Turn Off Monitors (DPMS)"
                    description: "Immediately powers off display panels via Niri"
                    isLast: true
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ActionButton {
                        text: "Power Off Displays"
                        icon: "󰍹"
                        accentColor: root.cAccent; accentTextColor: root.cOnAccent
                        textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.85); borderColor: root.cBorder
                        onClicked: root.runAction(["dpms-off"], "Monitors powered off")
                    }
                }
            }
        }
    }

    // ==================== 3. IDLE, LOCK & DND ====================
    Flickable {
        anchors.fill: parent
        visible: pg.activeTab === "idle_dnd"
        contentHeight: idCol.implicitHeight + 24
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        ColumnLayout {
            id: idCol
            width: parent.width - 6
            spacing: 16

            SettingGroup {
                title: "Idle & Screen Lock Timers (swayidle)"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                SettingRow {
                    title: "Auto-Lock Timeout"
                    description: "Triggers hyprlock automatically when idle"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    SegmentedControl {
                        options: [
                            { value: 120, label: "2m" },
                            { value: 300, label: "5m" },
                            { value: 600, label: "10m" },
                            { value: 900, label: "15m" },
                            { value: 1800, label: "30m" }
                        ]
                        currentValue: Number(root.cfgIdle("lock_timeout", 300))
                        activeColor: root.cAccent; activeTextColor: root.cOnAccent; textColor: root.cSub
                        onSelected: (v) => root.setSetting("idle", "lock_timeout", Number(v))
                    }
                }
                SettingRow {
                    title: "Monitor Power-Off Timeout"
                    description: "Turns off display panels via Niri DPMS after idle"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    SegmentedControl {
                        options: [
                            { value: 300, label: "5m" },
                            { value: 600, label: "10m" },
                            { value: 900, label: "15m" },
                            { value: 1800, label: "30m" },
                            { value: 3600, label: "60m" }
                        ]
                        currentValue: Number(root.cfgIdle("dpms_timeout", 600))
                        activeColor: root.cAccent; activeTextColor: root.cOnAccent; textColor: root.cSub
                        onSelected: (v) => root.setSetting("idle", "dpms_timeout", Number(v))
                    }
                }
                SettingRow {
                    title: "Lock Before System Sleep"
                    description: "Secures session automatically prior to suspend"
                    isLast: true
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ToggleSwitch {
                        checked: Boolean(root.cfgIdle("lock_before_sleep", true))
                        accentColor: root.cAccent; checkedKnobColor: root.cOnAccent
                        onToggled: (v) => root.setSetting("idle", "lock_before_sleep", v)
                    }
                }
            }

            SettingGroup {
                title: "Notifications & Focus"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                SettingRow {
                    title: "Notification Status"
                    description: "Synced live with ronan-notify & Quick Settings"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    StatusBadge {
                        text: root.dndOn ? "Silent (DND Active)" : "Normal"
                        variant: root.dndOn ? "warn" : "ok"
                        okColor: root.cGreen; warnColor: root.cAccent
                    }
                }
                SettingRow {
                    title: "Do Not Disturb"
                    description: "Suppresses incoming desktop popup notifications"
                    isLast: true
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ToggleSwitch {
                        checked: root.dndOn
                        accentColor: root.cAccent; checkedKnobColor: root.cOnAccent
                        onToggled: (v) => root.setDnd(v)
                    }
                }
            }

            SettingGroup {
                title: "Quick Session Actions"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                SettingRow {
                    title: "Session & Display"
                    description: "Immediate screen lock or DPMS sleep"
                    isLast: true
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ActionButton {
                        text: "Lock Screen Now"
                        icon: "󰌾"
                        variant: "primary"
                        accentColor: root.cAccent; accentTextColor: root.cOnAccent
                        onClicked: { root.closeSettings(); root.runAction(["lock-now"], "") }
                    }
                    ActionButton {
                        text: "Turn Off Monitors"
                        icon: "󰍹"
                        accentColor: root.cAccent; accentTextColor: root.cOnAccent
                        textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.85); borderColor: root.cBorder
                        onClicked: root.runAction(["dpms-off"], "Monitors powered off")
                    }
                }
            }
        }
    }

    // ==================== 4. POWER & PERFORMANCE ====================
    Flickable {
        anchors.fill: parent
        visible: pg.activeTab === "power"
        contentHeight: pwCol.implicitHeight + 24
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        ColumnLayout {
            id: pwCol
            width: parent.width - 6
            spacing: 16

            SettingGroup {
                title: "System Power Profile & Telemetry"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                SettingRow {
                    visible: Boolean(root.powerBundle.power_profile)
                    title: "Power Profile"
                    description: "System power-profiles-daemon mode"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    SegmentedControl {
                        options: [
                            { value: "power-saver", label: "Saver" },
                            { value: "balanced", label: "Balanced" },
                            { value: "performance", label: "Performance" }
                        ]
                        currentValue: root.powerBundle.power_profile || "balanced"
                        activeColor: root.cAccent; activeTextColor: root.cOnAccent; textColor: root.cSub
                        onSelected: (v) => root.setPowerProfile(String(v))
                    }
                }

                SettingRow {
                    title: "Hardware Power Daemon (ronan-power.service)"
                    description: "Restores native defaults & applies optional 15W limit"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    StatusBadge {
                        text: (root.powerBundle.power_status && root.powerBundle.power_status.service_running) ? "Active" : "Not Installed"
                        variant: (root.powerBundle.power_status && root.powerBundle.power_status.service_running) ? "ok" : "warn"
                        okColor: root.cGreen; warnColor: root.cAccent
                    }
                    ActionButton {
                        text: (root.powerBundle.power_status && root.powerBundle.power_status.service_running) ? "Reinstall" : "Install"
                        variant: "primary"
                        accentColor: root.cAccent; accentTextColor: root.cOnAccent
                        onClicked: root.installPowerService()
                    }
                }

                SettingRow {
                    title: "Active Mode"
                    description: "Current power daemon mode"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    Text {
                        text: (root.powerBundle.power_status && root.powerBundle.power_status.tdp_label) || (root.powerBundle.power_status && root.powerBundle.power_status.mode) || "—"
                        color: root.cAccentHi; font.family: root.fMono; font.pixelSize: 11
                    }
                }
                SettingRow {
                    title: "iGPU Clock & DPM"
                    description: "Live AMDGPU SCLK & performance level"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    Text {
                        text: (root.powerBundle.power_status ? (root.powerBundle.power_status.gpu_sclk + " · " + root.powerBundle.power_status.gpu_level) : "—")
                        color: root.cText; font.family: root.fMono; font.pixelSize: 11
                    }
                }
                SettingRow {
                    title: "CPU Frequency Bounds"
                    description: "Live scaling min / current / max MHz"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    Text {
                        text: (root.powerBundle.power_status ? (root.powerBundle.power_status.cpu_min_mhz + " / " + root.powerBundle.power_status.cpu_cur_mhz + " / " + root.powerBundle.power_status.cpu_max_mhz + " MHz") : "—")
                        color: root.cText; font.family: root.fMono; font.pixelSize: 11
                    }
                }
                SettingRow {
                    title: "CPU Temperature"
                    description: "Live hwmon package sensor reading"
                    isLast: true
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    StatusBadge { text: root.powerBundle.cpu_temp || "--°C"; variant: "accent"; accentColor: root.cAccent }
                }
            }

            SettingGroup {
                title: "Ryzen 15W TDP Limit"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                SettingRow {
                    title: "Enforce 15W TDP Limit (limit15)"
                    description: "STAPM 15W · Fast 20W · Slow 15W (releases focus briefly for polkit)"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ToggleSwitch {
                        checked: Boolean(root.powerBundle.tdp_status && root.powerBundle.tdp_status.running)
                        accentColor: root.cAccent; checkedKnobColor: root.cOnAccent
                        onToggled: (v) => root.toggleTdp(v)
                    }
                }
                SettingRow {
                    title: "Limit Status"
                    description: "/usr/local/bin/limit15"
                    isLast: true
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    StatusBadge {
                        text: (root.powerBundle.tdp_status && root.powerBundle.tdp_status.running) ? "Enforced" : "Inactive"
                        variant: (root.powerBundle.tdp_status && root.powerBundle.tdp_status.running) ? "ok" : "neutral"
                        okColor: root.cGreen
                    }
                }
            }
        }
    }

    // ==================== 5. SHORTCUTS CHEAT SHEET ====================
    Flickable {
        anchors.fill: parent
        visible: pg.activeTab === "shortcuts"
        contentHeight: scCol.implicitHeight + 24
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        ColumnLayout {
            id: scCol
            width: parent.width - 6
            spacing: 14

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 36
                radius: 10
                color: root.withAlpha(root.cBgCardSoft, 0.76)
                border.width: 1
                border.color: scSearch.activeFocus ? root.cAccent : root.cBorder
                TextInput {
                    id: scSearch
                    anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 12
                    verticalAlignment: TextInput.AlignVCenter
                    color: root.cText; font.family: root.fMono; font.pixelSize: 12; clip: true
                    onTextChanged: pg.bindSearch = text
                    Text {
                        visible: !scSearch.text
                        text: "Search shortcuts (e.g. Mod+Space, screenshot, workspace)..."
                        color: root.cMuted; font: scSearch.font
                        anchors.verticalCenter: parent.verticalCenter
                    }
                }
            }

            SettingGroup {
                title: "Niri Keybindings (" + pg.filteredBinds.length + ")"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                Repeater {
                    model: pg.filteredBinds
                    delegate: SettingRow {
                        required property var modelData
                        required property int index
                        title: modelData.title
                        description: modelData.section
                        isLast: index === pg.filteredBinds.length - 1
                        textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider

                        Rectangle {
                            height: 26
                            width: keyTxt.implicitWidth + 18
                            radius: 7
                            color: root.withAlpha(root.cAccent, 0.16)
                            border.width: 1
                            border.color: root.withAlpha(root.cAccent, 0.48)
                            Text {
                                id: keyTxt
                                anchors.centerIn: parent
                                text: modelData.combo
                                color: root.cAccentHi
                                font.family: root.fMono
                                font.pixelSize: 11
                                font.weight: Font.Bold
                            }
                        }
                    }
                }
            }
        }
    }
}
