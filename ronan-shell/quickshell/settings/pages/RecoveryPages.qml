import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components"

Item {
    id: pg
    required property var root
    property string activeTab: "plugins"

    // ==================== 1. PLUGINS ====================
    Flickable {
        anchors.fill: parent
        visible: pg.activeTab === "plugins"
        contentHeight: plCol.implicitHeight + 24
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        ColumnLayout {
            id: plCol
            width: parent.width - 6
            spacing: 12

            Repeater {
                model: root.plugins || []
                delegate: Rectangle {
                    required property var modelData
                    Layout.fillWidth: true
                    implicitHeight: plRow.implicitHeight + 24
                    radius: 14
                    color: root.withAlpha(root.cBgCard, 0.72)
                    border.width: 1
                    border.color: root.cBorder

                    RowLayout {
                        id: plRow
                        anchors.fill: parent
                        anchors.margins: 12
                        spacing: 12

                        Rectangle {
                            width: 38; height: 38; radius: 10
                            color: root.withAlpha(root.cAccent, 0.14)
                            border.width: 1
                            border.color: root.withAlpha(root.cAccent, 0.4)
                            Text {
                                anchors.centerIn: parent
                                text: modelData.icon || "󰐱"
                                color: root.cAccentHi
                                font.family: "JetBrainsMono Nerd Font"
                                font.pixelSize: 18
                            }
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 2
                            RowLayout {
                                spacing: 8
                                Text {
                                    text: modelData.name || modelData.id
                                    color: root.cTextBright
                                    font.family: root.fTitle; font.pixelSize: 13; font.weight: Font.DemiBold
                                }
                                StatusBadge { text: modelData.type || "plugin"; variant: "accent"; accentColor: root.cAccent }
                                Text {
                                    text: "v" + (modelData.version || "1.0") + " · " + (modelData.author || "local")
                                    color: root.cMuted; font.family: root.fMono; font.pixelSize: 10
                                }
                            }
                            Text {
                                text: modelData.description || modelData.dir || ""
                                color: root.cSub
                                font.family: root.fTitle; font.pixelSize: 11
                                elide: Text.ElideRight; Layout.fillWidth: true
                            }
                        }

                        ActionButton {
                            visible: modelData.type === "launcher"
                            text: "Run"
                            variant: "primary"
                            accentColor: root.cAccent; accentTextColor: root.cOnAccent
                            btnHeight: 28; hPad: 12; fontSize: 10
                            onClicked: root.runAction(["plugin-run", modelData.id], "Started " + modelData.name)
                        }

                        ToggleSwitch {
                            visible: modelData.type !== "launcher"
                            checked: Boolean(modelData.enabled)
                            accentColor: root.cAccent; checkedKnobColor: root.cOnAccent
                            onToggled: (v) => root.togglePlugin(modelData.id, v)
                        }

                        ActionButton {
                            icon: "󰉋"; btnHeight: 28; hPad: 9
                            textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.85); borderColor: root.cBorder
                            onClicked: root.runAction(["open-path", modelData.dir], "Opened plugin folder")
                        }

                        ActionButton {
                            text: "✕"; variant: "danger"; dangerColor: root.cRed; btnHeight: 28; hPad: 9; fontSize: 10
                            onClicked: root.askConfirm(
                                "Uninstall Plugin",
                                "Remove plugin '" + (modelData.name || modelData.id) + "'?",
                                "Uninstall",
                                true,
                                function() { root.removePlugin(modelData.id) }
                            )
                        }
                    }
                }
            }

            Text {
                visible: !root.plugins || root.plugins.length === 0
                text: "No plugins installed. Use '+ Install' or '+ New' in the header."
                color: root.cSub
                font.family: root.fMono; font.pixelSize: 12
                Layout.alignment: Qt.AlignHCenter
                Layout.topMargin: 36
            }
        }
    }

    // ==================== 2. BACKUP & RECOVERY ====================
    Flickable {
        anchors.fill: parent
        visible: pg.activeTab === "backup"
        contentHeight: bkCol.implicitHeight + 24
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        ColumnLayout {
            id: bkCol
            width: parent.width - 6
            spacing: 16

            SettingGroup {
                title: "Live Service Diagnostics"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                Repeater {
                    model: root.diagServices || []
                    delegate: SettingRow {
                        required property var modelData
                        required property int index
                        title: modelData.label
                        description: modelData.target
                        isLast: index === root.diagServices.length - 1
                        textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                        StatusBadge {
                            text: modelData.ok ? "Running" : "Stopped"
                            variant: modelData.ok ? "ok" : "warn"
                            okColor: root.cGreen; warnColor: root.cAccent
                        }
                    }
                }
            }

            SettingGroup {
                title: "Snapshots & Maintenance"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                SettingRow {
                    title: "Quick Actions"
                    description: "Snapshot saves shell-settings.json, Niri & GTK configs to theme-backups/"
                    stacked: true; isLast: true
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider

                    ActionButton {
                        text: "Create Snapshot"; icon: "󰆓"; variant: "primary"
                        accentColor: root.cAccent; accentTextColor: root.cOnAccent
                        onClicked: root.createSnapshot()
                    }
                    ActionButton {
                        text: "Restart Quickshell"; icon: "󰑐"
                        textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.85); borderColor: root.cBorder
                        onClicked: root.runAction(["restart-quickshell"], "Restarting Quickshell host...")
                    }
                    ActionButton {
                        text: "Restart Shell"; icon: "󰜉"
                        textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.85); borderColor: root.cBorder
                        onClicked: root.runAction(["restart-shell"], "Restarting ronan-shell.service...")
                    }
                    ActionButton {
                        text: "Validate Niri"; icon: "󰄬"
                        textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.85); borderColor: root.cBorder
                        onClicked: root.validateNiri()
                    }
                    ActionButton {
                        text: "Clear Caches"; icon: "󰃢"
                        textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.85); borderColor: root.cBorder
                        onClicked: root.clearCaches()
                    }
                }
            }

            SettingGroup {
                title: "Available Rollback Scripts"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                SettingRow {
                    visible: !root.diagRollbacks || root.diagRollbacks.length === 0
                    title: "No rollback scripts found"
                    isLast: true
                    textColor: root.cSub; dividerColor: root.cDivider
                }

                Repeater {
                    model: root.diagRollbacks || []
                    delegate: SettingRow {
                        required property var modelData
                        required property int index
                        title: "[" + modelData.kind + "] " + modelData.label
                        description: "Modified " + modelData.mtime + " — " + modelData.path
                        isLast: index === root.diagRollbacks.length - 1
                        textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                        ActionButton {
                            text: "Rollback"; variant: "danger"; dangerColor: root.cRed
                            onClicked: root.askConfirm(
                                "Confirm Rollback",
                                "Run rollback script '" + modelData.label + "'?\nThis will revert configuration files to that snapshot.",
                                "Run Rollback",
                                true,
                                function() { root.runRollback(modelData.path, modelData.label) }
                            )
                        }
                    }
                }
            }
        }
    }

    // ==================== 3. SYSTEM & ABOUT ====================
    Flickable {
        anchors.fill: parent
        visible: pg.activeTab === "about"
        contentHeight: abCol.implicitHeight + 24
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        ColumnLayout {
            id: abCol
            width: parent.width - 6
            spacing: 16

            // Hero card
            Rectangle {
                Layout.fillWidth: true
                implicitHeight: 118
                radius: 18
                color: root.withAlpha(root.cAccent, 0.12)
                border.width: 1
                border.color: root.withAlpha(root.cAccent, 0.48)

                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 20
                    spacing: 18

                    Rectangle {
                        width: 68; height: 68; radius: 18
                        color: root.withAlpha(root.cBgDeep, 0.78)
                        border.width: 2
                        border.color: root.cAccent
                        Text {
                            anchors.centerIn: parent
                            text: "󰒓"
                            color: root.cAccent
                            font.family: "JetBrainsMono Nerd Font"
                            font.pixelSize: 32
                        }
                    }

                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 4
                        Text {
                            text: "Ronan Shell Control Center"
                            color: root.cTextBright
                            font.family: root.fTitle; font.pixelSize: 20; font.weight: Font.Bold
                        }
                        Text {
                            text: "Unified Quickshell Host  ·  Dynamic Niri Blur  ·  Theme: " + root.activeTheme
                            color: root.cAccentHi
                            font.family: root.fMono; font.pixelSize: 11
                        }
                        Text {
                            text: (root.aboutInfo.os || "Arch Linux") + "  ·  " + (root.aboutInfo.hostname || "")
                            color: root.cSub
                            font.family: root.fMono; font.pixelSize: 11
                        }
                    }
                }
            }

            SettingGroup {
                title: "Hardware & OS"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                Repeater {
                    model: [
                        { t: "Operating System", v: root.aboutInfo.os || "—" },
                        { t: "Kernel", v: root.aboutInfo.kernel || "—" },
                        { t: "Compositor", v: root.aboutInfo.niri_version || "Niri" },
                        { t: "Shell Runtime", v: root.aboutInfo.qs_version || "Quickshell" },
                        { t: "CPU", v: root.aboutInfo.cpu || "—" },
                        { t: "GPU", v: root.aboutInfo.gpu || "—" },
                        { t: "Memory", v: root.aboutInfo.ram || "—" },
                        { t: "Uptime", v: root.aboutInfo.uptime || "—" },
                        { t: "Active Wallpaper", v: root.currentWallpaper ? root.currentWallpaper.split("/").pop() : "—" }
                    ]
                    delegate: SettingRow {
                        required property var modelData
                        required property int index
                        title: modelData.t
                        isLast: index === 8
                        textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                        Text {
                            text: modelData.v
                            color: root.cAccentHi
                            font.family: root.fMono; font.pixelSize: 11
                            elide: Text.ElideLeft
                            Layout.maximumWidth: 390
                        }
                    }
                }
            }

            SettingGroup {
                title: "Quick Folders & Configs"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                SettingRow {
                    title: "Open Locations"
                    description: "Jump directly to live config files"
                    isLast: true
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ActionButton {
                        text: "Config Folder"; icon: "󰉋"
                        textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.85); borderColor: root.cBorder
                        onClicked: root.runAction(["open-path", root.homeDir + "/.config/ronan-shell"], "Opened config folder")
                    }
                    ActionButton {
                        text: "Niri Config"; icon: "󰈙"
                        textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.85); borderColor: root.cBorder
                        onClicked: root.runAction(["open-path", root.homeDir + "/.config/niri/config.kdl"], "Opened Niri config")
                    }
                    ActionButton {
                        text: "Wallpapers"; icon: "󰸉"
                        textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.85); borderColor: root.cBorder
                        onClicked: root.runAction(["open-path", root.homeDir + "/Pictures/Wallpapers"], "Opened wallpapers folder")
                    }
                }
            }
        }
    }
}
