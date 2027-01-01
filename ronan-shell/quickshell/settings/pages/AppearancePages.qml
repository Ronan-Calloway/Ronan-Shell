import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../components"

Item {
    id: pg
    required property var root
    property string activeTab: "wallpaper"
    property string wpDirFilter: "ALL"
    property string wpSearch: ""
    property string iconSearch: ""
    property string fontSearch: ""
    property string monoFontSearch: ""

    readonly property var filteredWallpapers: {
        const list = root.wallpapers || []
        const q = wpSearch.trim().toLowerCase()
        const out = []
        for (let i = 0; i < list.length; i++) {
            const it = list[i]
            if (wpDirFilter !== "ALL" && it.dir !== wpDirFilter) continue
            if (q && it.name.toLowerCase().indexOf(q) === -1) continue
            out.push(it)
        }
        return out
    }

    readonly property var filteredIcons: {
        const list = root.iconThemes || []
        const q = iconSearch.trim().toLowerCase()
        if (!q) return list
        return list.filter(n => n.toLowerCase().indexOf(q) !== -1)
    }

    readonly property var filteredFonts: {
        const list = root.fontFamilies || []
        const q = fontSearch.trim().toLowerCase()
        if (!q) return list.slice(0, 60)
        return list.filter(n => n.toLowerCase().indexOf(q) !== -1).slice(0, 60)
    }

    readonly property var filteredMonoFonts: {
        const list = root.fontFamilies || []
        const q = monoFontSearch.trim().toLowerCase()
        if (!q) return list.filter(n => /mono|code|nerdfont|jetbrains|fira|hack|departure|source|consol|inconsol/i.test(n)).slice(0, 40)
        return list.filter(n => n.toLowerCase().indexOf(q) !== -1).slice(0, 40)
    }

    // ==================== 1. WALLPAPER ====================
    Flickable {
        anchors.fill: parent
        visible: pg.activeTab === "wallpaper"
        contentHeight: wpCol.implicitHeight + 24
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        ColumnLayout {
            id: wpCol
            width: parent.width - 6
            spacing: 14

            // Filter bar
            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                Rectangle {
                    Layout.preferredWidth: 220
                    Layout.preferredHeight: 34
                    radius: 10
                    color: root.withAlpha(root.cBgCardSoft, 0.72)
                    border.width: 1
                    border.color: wpSearchInput.activeFocus ? root.cAccent : root.cBorder
                    TextInput {
                        id: wpSearchInput
                        anchors.fill: parent
                        anchors.leftMargin: 12
                        anchors.rightMargin: 12
                        verticalAlignment: TextInput.AlignVCenter
                        color: root.cText
                        font.family: root.fMono
                        font.pixelSize: 12
                        clip: true
                        onTextChanged: pg.wpSearch = text
                        Text {
                            visible: !wpSearchInput.text
                            text: "Filter wallpapers..."
                            color: root.cMuted
                            font: wpSearchInput.font
                            anchors.verticalCenter: parent.verticalCenter
                        }
                    }
                }

                Flickable {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 32
                    contentWidth: dirPillsRow.implicitWidth
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds

                    Row {
                        id: dirPillsRow
                        spacing: 6
                        anchors.verticalCenter: parent.verticalCenter

                        ActionButton {
                            text: "All (" + (root.wallpapers ? root.wallpapers.length : 0) + ")"
                            variant: pg.wpDirFilter === "ALL" ? "primary" : "default"
                            accentColor: root.cAccent; accentTextColor: root.cOnAccent
                            textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCard, 0.72); borderColor: root.cBorder
                            btnHeight: 28; hPad: 11; fontSize: 10
                            onClicked: pg.wpDirFilter = "ALL"
                        }

                        Repeater {
                            model: root.wallpaperDirs || []
                            delegate: ActionButton {
                                required property string modelData
                                readonly property string shortName: modelData.split("/").pop() || modelData
                                text: shortName
                                variant: pg.wpDirFilter === modelData ? "primary" : "default"
                                accentColor: root.cAccent; accentTextColor: root.cOnAccent
                                textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCard, 0.72); borderColor: root.cBorder
                                btnHeight: 28; hPad: 11; fontSize: 10
                                onClicked: pg.wpDirFilter = modelData
                            }
                        }
                    }
                }
            }

            // 3-Column responsive gallery
            GridLayout {
                Layout.fillWidth: true
                columns: Math.max(2, Math.floor((wpCol.width + 12) / 252))
                columnSpacing: 12
                rowSpacing: 12

                Repeater {
                    model: pg.filteredWallpapers
                    delegate: Rectangle {
                        required property var modelData
                        readonly property bool isActive: modelData.path === root.currentWallpaper
                        Layout.fillWidth: true
                        Layout.preferredHeight: 158
                        radius: 14
                        color: root.withAlpha(root.cBgCard, 0.78)
                        border.width: isActive ? 2 : 1
                        border.color: isActive ? root.cAccent : (wpMa.containsMouse ? root.withAlpha(root.cAccent, 0.55) : root.cBorder)
                        scale: wpMa.pressed ? 0.98 : 1.0
                        clip: true

                        Behavior on border.color { ColorAnimation { duration: 150 } }
                        Behavior on scale { NumberAnimation { duration: 90 } }

                        ColumnLayout {
                            anchors.fill: parent
                            anchors.margins: 6
                            spacing: 6

                            Rectangle {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                radius: 9
                                color: root.withAlpha(root.cBgDeep, 0.7)
                                clip: true

                                Image {
                                    anchors.fill: parent
                                    source: "file://" + modelData.path
                                    fillMode: Image.PreserveAspectCrop
                                    asynchronous: true
                                    cache: true
                                    sourceSize.width: 280
                                    sourceSize.height: 158
                                }

                                StatusBadge {
                                    visible: isActive
                                    text: "✓ ACTIVE"
                                    variant: "accent"
                                    accentColor: root.cAccent
                                    anchors.top: parent.top
                                    anchors.right: parent.right
                                    anchors.margins: 6
                                }
                            }

                            Text {
                                text: modelData.name
                                color: isActive ? root.cAccentHi : root.cText
                                font.family: root.fMono
                                font.pixelSize: 10
                                elide: Text.ElideRight
                                Layout.fillWidth: true
                                Layout.leftMargin: 2
                                Layout.rightMargin: 2
                            }
                        }

                        MouseArea {
                            id: wpMa
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.applyWallpaper(modelData.path)
                        }
                    }
                }
            }

            Text {
                visible: pg.filteredWallpapers.length === 0
                text: root.wallpapersLoaded ? "No wallpapers match this filter." : "Loading wallpapers..."
                color: root.cSub
                font.family: root.fMono
                font.pixelSize: 12
                Layout.alignment: Qt.AlignHCenter
                Layout.topMargin: 24
            }
        }
    }

    // ==================== 2. THEMES ====================
    Flickable {
        anchors.fill: parent
        visible: pg.activeTab === "themes"
        contentHeight: thCol.implicitHeight + 24
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        ColumnLayout {
            id: thCol
            width: parent.width - 6
            spacing: 16

            // Live Palette Inspector
            SettingGroup {
                title: "Active Dynamic Palette"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub
                cardPadding: 14

                Flow {
                    Layout.fillWidth: true
                    spacing: 10

                    Repeater {
                        model: [
                            { k: "surface", l: "Surface", c: root.cBgDeep },
                            { k: "surface_container", l: "Card", c: root.cBgCard },
                            { k: "surface_container_high", l: "Card Hi", c: root.cBgCardSoft },
                            { k: "primary", l: "Primary", c: root.cAccent },
                            { k: "secondary", l: "Secondary", c: root.cSecondary },
                            { k: "tertiary", l: "Highlight", c: root.cAccentHi },
                            { k: "on_surface", l: "Text", c: root.cText },
                            { k: "outline", l: "Outline", c: root.cOutline }
                        ]
                        delegate: Rectangle {
                            required property var modelData
                            width: 88
                            height: 54
                            radius: 10
                            color: root.withAlpha(root.cBgDeep, 0.55)
                            border.width: 1
                            border.color: root.withAlpha(root.cOutline, 0.4)

                            Column {
                                anchors.centerIn: parent
                                spacing: 4
                                Rectangle {
                                    width: 68
                                    height: 20
                                    radius: 6
                                    color: modelData.c
                                    border.width: 1
                                    border.color: Qt.rgba(1, 1, 1, 0.16)
                                    anchors.horizontalCenter: parent.horizontalCenter
                                }
                                Text {
                                    text: modelData.l + " " + String(modelData.c).toUpperCase().slice(0, 7)
                                    color: root.cSub
                                    font.family: root.fMono
                                    font.pixelSize: 8
                                    anchors.horizontalCenter: parent.horizontalCenter
                                }
                            }
                        }
                    }
                }
            }

            // Theme Behavior
            SettingGroup {
                title: "Theme Behavior & Shortcuts"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                SettingRow {
                    title: "Sync Wallpaper with Theme"
                    description: "Automatically switch desktop & lockscreen wallpaper when changing themes"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ToggleSwitch {
                        checked: Boolean(root.cfgAppearance("theme_sync_wallpaper", true))
                        accentColor: root.cAccent; checkedKnobColor: root.cOnAccent
                        onToggled: (v) => root.setSetting("appearance", "theme_sync_wallpaper", v)
                    }
                }
                SettingRow {
                    title: "Quick Switch Actions"
                    description: "Mod+Shift+T opens Wallswitch Carousel · Mod+Alt+T opens this page"
                    isLast: true
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ActionButton {
                        text: "Wallswitch"
                        icon: "󰸉"
                        accentColor: root.cAccent; accentTextColor: root.cOnAccent
                        textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.8); borderColor: root.cBorder
                        onClicked: root.runAction(["launch", "wallswitch"], "Opened Wallswitch carousel")
                    }
                    ActionButton {
                        text: "Next Theme"
                        icon: "󰒭"
                        variant: "primary"
                        accentColor: root.cAccent; accentTextColor: root.cOnAccent
                        onClicked: root.nextTheme()
                    }
                }
            }

            // Theme presets gallery
            SettingGroup {
                title: "Shell Theme Presets"
                cardColor: root.withAlpha(root.cBgCard, 0.56)
                borderColor: root.cBorder
                titleColor: root.cSub
                cardPadding: 12

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 10

                    Repeater {
                        model: root.themes || []
                        delegate: Rectangle {
                            required property var modelData
                            readonly property bool isActive: modelData.id === root.activeTheme
                            Layout.fillWidth: true
                            Layout.preferredHeight: 104
                            radius: 14
                            color: isActive ? root.withAlpha(root.cAccent, 0.14) : root.withAlpha(root.cBgCardSoft, 0.72)
                            border.width: isActive ? 2 : 1
                            border.color: isActive ? root.cAccent : (thMa.containsMouse ? root.withAlpha(root.cAccent, 0.55) : root.cBorder)
                            scale: thMa.pressed ? 0.99 : 1.0

                            Behavior on color { ColorAnimation { duration: 180 } }
                            Behavior on border.color { ColorAnimation { duration: 150 } }

                            RowLayout {
                                anchors.fill: parent
                                anchors.margins: 10
                                spacing: 14

                                Rectangle {
                                    Layout.preferredWidth: 152
                                    Layout.preferredHeight: 84
                                    radius: 9
                                    color: modelData.bg_deep || "#141210"
                                    border.width: 1
                                    border.color: Qt.rgba(1, 1, 1, 0.12)
                                    clip: true

                                    Image {
                                        visible: Boolean(modelData.wallpaper)
                                        anchors.fill: parent
                                        source: modelData.wallpaper ? ("file://" + modelData.wallpaper) : ""
                                        fillMode: Image.PreserveAspectCrop
                                        asynchronous: true
                                        sourceSize.width: 240
                                        sourceSize.height: 136
                                    }

                                    Text {
                                        visible: !modelData.wallpaper
                                        anchors.centerIn: parent
                                        text: "󰔎"
                                        color: modelData.accent || root.cAccent
                                        font.family: "JetBrainsMono Nerd Font"
                                        font.pixelSize: 28
                                    }
                                }

                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 4

                                    Text {
                                        text: modelData.name
                                        color: isActive ? root.cAccentHi : root.cTextBright
                                        font.family: root.fTitle
                                        font.pixelSize: 15
                                        font.weight: Font.DemiBold
                                    }

                                    Text {
                                        text: modelData.description || ""
                                        color: root.cSub
                                        font.family: root.fTitle
                                        font.pixelSize: 11
                                        elide: Text.ElideRight
                                        Layout.fillWidth: true
                                    }

                                    Row {
                                        spacing: 6
                                        Repeater {
                                            model: modelData.preview_colors || []
                                            delegate: Rectangle {
                                                required property string modelData
                                                width: 14; height: 14; radius: 7
                                                color: modelData
                                                border.width: 1
                                                border.color: Qt.rgba(1, 1, 1, 0.25)
                                            }
                                        }
                                    }

                                    Text {
                                        text: "󰸉  " + (modelData.wallpaper_name || "")
                                        color: root.cMuted
                                        font.family: root.fMono
                                        font.pixelSize: 10
                                        elide: Text.ElideRight
                                        Layout.fillWidth: true
                                    }
                                }

                                ActionButton {
                                    text: isActive ? "✓ Active" : "Apply"
                                    variant: isActive ? "primary" : "default"
                                    enabled: !root.applyingTheme
                                    accentColor: root.cAccent; accentTextColor: root.cOnAccent
                                    textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCard, 0.85); borderColor: root.cBorder
                                    onClicked: root.applyTheme(modelData.id)
                                }
                            }

                            MouseArea {
                                id: thMa
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    if (!root.applyingTheme) root.applyTheme(modelData.id)
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    // ==================== 3. APPEARANCE & FONTS ====================
    Flickable {
        anchors.fill: parent
        visible: pg.activeTab === "appearance"
        contentHeight: appCol.implicitHeight + 24
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        ColumnLayout {
            id: appCol
            width: parent.width - 6
            spacing: 16

            SettingGroup {
                title: "Color & Surface Glass"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                SettingRow {
                    title: "Accent Token"
                    description: "Primary highlight color for bar, active pills, and focus rings"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    Row {
                        spacing: 8
                        Repeater {
                            model: root.accentPresets || []
                            delegate: Rectangle {
                                required property var modelData
                                readonly property bool isSel: String(root.cfgAppearance("accent", "")).toLowerCase() === String(modelData.hex).toLowerCase()
                                width: 26; height: 26; radius: 13
                                color: modelData.hex
                                border.width: isSel ? 3 : 1
                                border.color: isSel ? root.cTextBright : Qt.rgba(1, 1, 1, 0.24)
                                scale: swMa.containsMouse ? 1.14 : 1.0
                                Behavior on scale { NumberAnimation { duration: 100 } }
                                MouseArea {
                                    id: swMa
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: root.setAccent(modelData.name, modelData.hex)
                                }
                            }
                        }
                    }
                }

                SettingRow {
                    title: "System Color Scheme"
                    description: "Preferred GTK / Libadwaita dark or light appearance"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    SegmentedControl {
                        options: [{ value: "prefer-dark", label: "Dark" }, { value: "default", label: "Light" }]
                        currentValue: root.colorScheme
                        activeColor: root.cAccent; activeTextColor: root.cOnAccent; textColor: root.cSub
                        onSelected: (v) => root.setColorScheme(String(v))
                    }
                }

                SettingRow {
                    title: "Bar Opacity"
                    description: "Background alpha behind the frosted Waybar surface"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ValueSlider {
                        minimumValue: 40; maximumValue: 98; stepSize: 2; unit: "%"
                        value: Math.round(Number(root.cfgAppearance("bar_opacity", 0.78)) * 100)
                        accentColor: root.cAccent; textColor: root.cText
                        onCommitted: (v) => root.setSetting("appearance", "bar_opacity", Number((v / 100.0).toFixed(2)))
                    }
                }

                SettingRow {
                    title: "Dock Opacity"
                    description: "Glass translucency of the bottom floating dock"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ValueSlider {
                        minimumValue: 25; maximumValue: 98; stepSize: 2; unit: "%"
                        value: Math.round(Number(root.cfgAppearance("dock_opacity", 0.76)) * 100)
                        accentColor: root.cAccent; textColor: root.cText
                        onCommitted: (v) => root.setSetting("appearance", "dock_opacity", Number((v / 100.0).toFixed(2)))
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
                    title: "Settings Glass Opacity"
                    description: "Live backdrop transparency for this Quickshell Settings panel"
                    isLast: true
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ValueSlider {
                        minimumValue: 45; maximumValue: 96; stepSize: 2; unit: "%"
                        value: Math.round(root.settingsGlassAlpha * 100)
                        accentColor: root.cAccent; textColor: root.cText
                        onCommitted: (v) => {
                            root.settingsGlassAlpha = Number((v / 100.0).toFixed(2))
                            root.setSetting("appearance", "settings_opacity", root.settingsGlassAlpha)
                        }
                    }
                }
            }

            SettingGroup {
                title: "Typography (GTK / Desktop)"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                SettingRow {
                    title: "UI Interface Font"
                    description: "Active: " + root.fontName
                    stacked: true
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider

                    Rectangle {
                        Layout.preferredWidth: 240; Layout.preferredHeight: 30; radius: 8
                        color: root.withAlpha(root.cBgDeep, 0.65); border.width: 1; border.color: root.cBorder
                        TextInput {
                            anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10
                            verticalAlignment: TextInput.AlignVCenter
                            color: root.cText; font.family: root.fMono; font.pixelSize: 11; clip: true
                            onTextChanged: pg.fontSearch = text
                            Text { visible: !parent.text; text: "Search fonts..."; color: root.cMuted; font: parent.font; anchors.verticalCenter: parent.verticalCenter }
                        }
                    }
                    Flickable {
                        Layout.fillWidth: true; Layout.preferredHeight: 34
                        contentWidth: uiFontRow.implicitWidth; clip: true
                        Row {
                            id: uiFontRow; spacing: 6
                            Repeater {
                                model: pg.filteredFonts
                                delegate: ActionButton {
                                    required property string modelData
                                    text: modelData
                                    variant: root.fontName.indexOf(modelData) === 0 ? "primary" : "default"
                                    accentColor: root.cAccent; accentTextColor: root.cOnAccent
                                    textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.8); borderColor: root.cBorder
                                    btnHeight: 28; hPad: 10; fontSize: 10
                                    onClicked: root.setSystemFont(modelData + " 11")
                                }
                            }
                        }
                    }
                }

                SettingRow {
                    title: "Monospace Font"
                    description: "Active: " + root.monoFontName
                    stacked: true; isLast: true
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider

                    Rectangle {
                        Layout.preferredWidth: 240; Layout.preferredHeight: 30; radius: 8
                        color: root.withAlpha(root.cBgDeep, 0.65); border.width: 1; border.color: root.cBorder
                        TextInput {
                            anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10
                            verticalAlignment: TextInput.AlignVCenter
                            color: root.cText; font.family: root.fMono; font.pixelSize: 11; clip: true
                            onTextChanged: pg.monoFontSearch = text
                            Text { visible: !parent.text; text: "Search mono fonts..."; color: root.cMuted; font: parent.font; anchors.verticalCenter: parent.verticalCenter }
                        }
                    }
                    Flickable {
                        Layout.fillWidth: true; Layout.preferredHeight: 34
                        contentWidth: monoFontRow.implicitWidth; clip: true
                        Row {
                            id: monoFontRow; spacing: 6
                            Repeater {
                                model: pg.filteredMonoFonts
                                delegate: ActionButton {
                                    required property string modelData
                                    text: modelData
                                    variant: root.monoFontName.indexOf(modelData) === 0 ? "primary" : "default"
                                    accentColor: root.cAccent; accentTextColor: root.cOnAccent
                                    textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.8); borderColor: root.cBorder
                                    btnHeight: 28; hPad: 10; fontSize: 10
                                    onClicked: root.setSystemMonoFont(modelData + " 10")
                                }
                            }
                        }
                    }
                }
            }

            SettingGroup {
                title: "Reset & Related Tools"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                SettingRow {
                    title: "Radial Fly-Pie"
                    description: "Configure categories and apps for Mod+P"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ActionButton {
                        text: "Open Fly-Pie"
                        accentColor: root.cAccent; accentTextColor: root.cOnAccent
                        textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.8); borderColor: root.cBorder
                        onClicked: root.runAction(["launch", "fly-pie-settings"], "Opened Fly-Pie settings")
                    }
                }
                SettingRow {
                    title: "Restore Defaults"
                    description: "Restore bar, dock, widgets, and accent defaults"
                    isLast: true
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ActionButton {
                        text: "Restore Defaults"
                        variant: "danger"
                        dangerColor: root.cRed
                        onClicked: root.askConfirm(
                            "Restore Defaults",
                            "Reset bar, dock, widgets, and appearance tokens back to Ronan Shell defaults?",
                            "Reset",
                            true,
                            function() { root.resetDefaults() }
                        )
                    }
                }
            }
        }
    }

    // ==================== 4. CURSOR & ICONS ====================
    Flickable {
        anchors.fill: parent
        visible: pg.activeTab === "cursor"
        contentHeight: curCol.implicitHeight + 24
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        ColumnLayout {
            id: curCol
            width: parent.width - 6
            spacing: 16

            SettingGroup {
                title: "Pointer Scale"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                SettingRow {
                    title: "Active Cursor Theme"
                    description: "Applied globally across Niri, GTK, KDE, X11, and Flatpak"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    StatusBadge { text: root.cursorTheme; variant: "accent"; accentColor: root.cAccent }
                }
                SettingRow {
                    title: "Cursor Size"
                    description: "Adjust pointer scale (16px – 96px)"
                    isLast: true
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ValueSlider {
                        minimumValue: 16; maximumValue: 96; stepSize: 4; unit: "px"
                        value: root.cursorSize
                        accentColor: root.cAccent; textColor: root.cText
                        onCommitted: (v) => root.applyCursor(root.cursorTheme, Math.round(v))
                    }
                }
            }

            SettingGroup {
                title: "Installed XCursor Themes"
                cardColor: root.withAlpha(root.cBgCard, 0.56)
                borderColor: root.cBorder
                titleColor: root.cSub
                cardPadding: 12

                GridLayout {
                    Layout.fillWidth: true
                    columns: Math.max(2, Math.floor((curCol.width - 12) / 210))
                    columnSpacing: 10
                    rowSpacing: 10

                    Repeater {
                        model: root.cursorThemes || []
                        delegate: Rectangle {
                            required property var modelData
                            readonly property bool isActive: modelData.name === root.cursorTheme
                            Layout.fillWidth: true
                            Layout.preferredHeight: 68
                            radius: 12
                            color: isActive ? root.withAlpha(root.cAccent, 0.16) : root.withAlpha(root.cBgCardSoft, 0.72)
                            border.width: isActive ? 2 : 1
                            border.color: isActive ? root.cAccent : (cmMa.containsMouse ? root.withAlpha(root.cAccent, 0.55) : root.cBorder)

                            RowLayout {
                                anchors.fill: parent
                                anchors.margins: 10
                                spacing: 10

                                Rectangle {
                                    width: 44; height: 44; radius: 10
                                    color: root.withAlpha(root.cBgDeep, 0.75)
                                    Image {
                                        visible: Boolean(modelData.preview)
                                        anchors.centerIn: parent
                                        width: 36; height: 36
                                        source: modelData.preview ? ("file://" + modelData.preview) : ""
                                        smooth: false
                                        asynchronous: true
                                    }
                                    Text {
                                        visible: !modelData.preview
                                        anchors.centerIn: parent
                                        text: "󰇀"
                                        color: root.cAccent
                                        font.family: "JetBrainsMono Nerd Font"
                                        font.pixelSize: 20
                                    }
                                }

                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 2
                                    Text {
                                        text: modelData.name
                                        color: isActive ? root.cAccentHi : root.cText
                                        font.family: root.fTitle
                                        font.pixelSize: 12
                                        font.weight: Font.Medium
                                        elide: Text.ElideRight
                                        Layout.fillWidth: true
                                    }
                                    Text {
                                        text: isActive ? "Active" : "Click to apply"
                                        color: isActive ? root.cAccent : root.cMuted
                                        font.family: root.fMono
                                        font.pixelSize: 9
                                    }
                                }
                            }

                            MouseArea {
                                id: cmMa
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: root.applyCursor(modelData.name, root.cursorSize)
                            }
                        }
                    }
                }
            }

            SettingGroup {
                title: "Unified Multi-Color Icons (Papirus-Dark-Ronan)"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub
                cardPadding: 14

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 12

                    SettingRow {
                        title: "Sync Folder Color with Active Theme"
                        description: "Auto-matches Papirus folder accent when switching Ronan Shell themes"
                        textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                        StatusBadge {
                            text: root.papirusColor
                            variant: root.iconTheme === "Papirus-Dark-Ronan" ? "accent" : "neutral"
                            accentColor: root.cAccent
                        }
                        ToggleSwitch {
                            checked: Boolean(root.cfgAppearance("icon_sync_theme", true))
                            accentColor: root.cAccent; checkedKnobColor: root.cOnAccent
                            onToggled: (v) => root.setSetting("appearance", "icon_sync_theme", v)
                        }
                    }

                    Text {
                        text: "Choose Folder Accent Variant (25 colors · applies globally to GNOME Files / Nautilus, GTK & Quickshell)"
                        color: root.cSub
                        font.family: root.fTitle
                        font.pixelSize: 11
                        wrapMode: Text.WordWrap
                        Layout.fillWidth: true
                    }

                    Flow {
                        Layout.fillWidth: true
                        spacing: 8

                        Repeater {
                            model: root.papirusColors || []
                            delegate: Rectangle {
                                required property var modelData
                                readonly property bool isSel: root.iconTheme === "Papirus-Dark-Ronan" && root.papirusColor === modelData.id
                                height: 30
                                width: swRow.implicitWidth + 18
                                radius: 9
                                color: isSel ? root.withAlpha(root.cAccent, 0.20) : root.withAlpha(root.cBgCardSoft, 0.72)
                                border.width: isSel ? 2 : 1
                                border.color: isSel ? root.cAccent : (pMa.containsMouse ? root.withAlpha(root.cAccent, 0.55) : root.cBorder)
                                scale: pMa.pressed ? 0.96 : 1.0
                                Behavior on scale { NumberAnimation { duration: 80 } }

                                Row {
                                    id: swRow
                                    anchors.centerIn: parent
                                    spacing: 6
                                    Rectangle {
                                        width: 13; height: 13; radius: 6.5
                                        color: modelData.hex
                                        border.width: 1
                                        border.color: Qt.rgba(1, 1, 1, 0.30)
                                        anchors.verticalCenter: parent.verticalCenter
                                    }
                                    Text {
                                        text: modelData.label
                                        color: isSel ? root.cAccentHi : root.cText
                                        font.family: root.fMono
                                        font.pixelSize: 10
                                        anchors.verticalCenter: parent.verticalCenter
                                    }
                                }

                                MouseArea {
                                    id: pMa
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: root.setPapirusColor(modelData.id, modelData.label)
                                }
                            }
                        }
                    }
                }
            }

            SettingGroup {
                title: "Desktop Icon Packs"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub
                cardPadding: 14

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 10

                    RowLayout {
                        Layout.fillWidth: true
                        Rectangle {
                            Layout.fillWidth: true; Layout.preferredHeight: 32; radius: 9
                            color: root.withAlpha(root.cBgDeep, 0.65); border.width: 1; border.color: root.cBorder
                            TextInput {
                                anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10
                                verticalAlignment: TextInput.AlignVCenter
                                color: root.cText; font.family: root.fMono; font.pixelSize: 11; clip: true
                                onTextChanged: pg.iconSearch = text
                                Text { visible: !parent.text; text: "Filter icon themes..."; color: root.cMuted; font: parent.font; anchors.verticalCenter: parent.verticalCenter }
                            }
                        }
                        StatusBadge { text: root.iconTheme; variant: "ok"; okColor: root.cGreen }
                    }

                    Flow {
                        Layout.fillWidth: true
                        spacing: 6
                        Repeater {
                            model: pg.filteredIcons
                            delegate: ActionButton {
                                required property string modelData
                                text: modelData
                                variant: modelData === root.iconTheme ? "primary" : "default"
                                accentColor: root.cAccent; accentTextColor: root.cOnAccent
                                textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.8); borderColor: root.cBorder
                                btnHeight: 28; hPad: 10; fontSize: 10
                                onClicked: root.applyIconTheme(modelData)
                            }
                        }
                    }
                }
            }
        }
    }

    // ==================== 5. AVATAR ====================
    Flickable {
        anchors.fill: parent
        visible: pg.activeTab === "avatar"
        contentHeight: avCol.implicitHeight + 24
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        ColumnLayout {
            id: avCol
            width: parent.width - 6
            spacing: 16

            SettingGroup {
                title: "Profile Avatar & PlasmaLogin"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                Item {
                    Layout.fillWidth: true
                    implicitHeight: 136
                    RowLayout {
                        anchors.fill: parent
                        anchors.margins: 16
                        spacing: 18

                        Rectangle {
                            width: root.avatarData.format === "square" ? 104 : 88
                            height: 104
                            radius: 16
                            color: root.withAlpha(root.cBgDeep, 0.75)
                            border.width: 2
                            border.color: root.withAlpha(root.cAccent, 0.65)
                            clip: true
                            Behavior on width { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }

                            Image {
                                anchors.fill: parent
                                source: root.avatarData.preview ? ("file://" + root.avatarData.preview + "?t=" + root.avatarCacheBust) : ""
                                fillMode: Image.PreserveAspectCrop
                                asynchronous: true
                            }
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 6
                            Text {
                                text: "Source Image"
                                color: root.cTextBright
                                font.family: root.fTitle
                                font.pixelSize: 14
                                font.weight: Font.DemiBold
                            }
                            Text {
                                text: root.avatarData.source_path || "~/.face"
                                color: root.cSub
                                font.family: root.fMono
                                font.pixelSize: 11
                                wrapMode: Text.WrapAnywhere
                                Layout.fillWidth: true
                            }
                            ActionButton {
                                text: "Choose Image..."
                                icon: "󰉋"
                                accentColor: root.cAccent; accentTextColor: root.cOnAccent
                                textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.85); borderColor: root.cBorder
                                onClicked: root.pickAvatar()
                            }
                        }
                    }
                }

                Rectangle { Layout.fillWidth: true; height: 1; color: root.cDivider; Layout.leftMargin: 16; Layout.rightMargin: 16 }

                SettingRow {
                    title: "Aspect Format"
                    description: "Portrait 70:88 matches PlasmaLogin's arch frame without side-cropping"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    SegmentedControl {
                        options: [
                            { value: "portrait", label: "Portrait 70:88" },
                            { value: "square", label: "Square 1:1" }
                        ]
                        currentValue: root.avatarData.format || "portrait"
                        activeColor: root.cAccent; activeTextColor: root.cOnAccent; textColor: root.cSub
                        onSelected: (v) => root.setAvatarFormat(String(v), root.avatarData.anchor || "top")
                    }
                }

                SettingRow {
                    title: "Crop Anchor"
                    description: "Framing anchor when cropping to target ratio"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    SegmentedControl {
                        options: [
                            { value: "top", label: "Top" },
                            { value: "center", label: "Center" },
                            { value: "bottom", label: "Bottom" }
                        ]
                        currentValue: root.avatarData.anchor || "top"
                        activeColor: root.cAccent; activeTextColor: root.cOnAccent; textColor: root.cSub
                        onSelected: (v) => root.setAvatarFormat(root.avatarData.format || "portrait", String(v))
                    }
                }

                SettingRow {
                    title: "Sync Avatar"
                    description: "Updates ~/.face and /var/lib/AccountsService/icons (prompts pkexec)"
                    isLast: true
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ActionButton {
                        text: "Apply to ~/.face & PlasmaLogin"
                        icon: "󰄬"
                        variant: "primary"
                        accentColor: root.cAccent; accentTextColor: root.cOnAccent
                        onClicked: root.applyAvatar()
                    }
                }
            }
        }
    }

    // ==================== 6. LIVE WALLPAPER ====================
    Flickable {
        anchors.fill: parent
        visible: pg.activeTab === "live_bg"
        contentHeight: lvCol.implicitHeight + 24
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        ColumnLayout {
            id: lvCol
            width: parent.width - 6
            spacing: 16

            SettingGroup {
                title: "Interactive Wallpaper Effects"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                SettingRow {
                    title: "Live2D Alpine Wallpaper"
                    description: "Layered animated wallpaper (blinking, ear twitch, wind scarf cloth & 3D snow); turning Off falls back to the plain 8K theme wallpaper (12-alpine-mechanic-8K.png) with no extra character overlay"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    StatusBadge {
                        text: Boolean(root.cfgAppearance("live2d_alpine", false)) ? "Active" : "Off"
                        variant: Boolean(root.cfgAppearance("live2d_alpine", false)) ? "ok" : "neutral"
                        okColor: root.cGreen
                    }
                    ToggleSwitch {
                        checked: Boolean(root.cfgAppearance("live2d_alpine", false))
                        accentColor: root.cAccent; checkedKnobColor: root.cOnAccent
                        onToggled: (v) => root.setSetting("appearance", "live2d_alpine", v)
                    }
                }

                SettingRow {
                    title: "Wallpaper Eye-Tracking"
                    description: "Character eyes smoothly follow the desktop cursor on Alpine Mechanic wallpaper (auto-hides on other wallpapers)"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    StatusBadge {
                        text: Boolean(root.cfgAppearance("eye_tracker", false)) ? "Active" : "Off"
                        variant: Boolean(root.cfgAppearance("eye_tracker", false)) ? "ok" : "neutral"
                        okColor: root.cGreen
                    }
                    ToggleSwitch {
                        checked: Boolean(root.cfgAppearance("eye_tracker", false))
                        accentColor: root.cAccent; checkedKnobColor: root.cOnAccent
                        onToggled: (v) => root.setSetting("appearance", "eye_tracker", v)
                    }
                }

                SettingRow {
                    title: "Ambient Snowfall"
                    description: "Gentle alpine snow particles framing the edges of your desktop wallpaper"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    StatusBadge {
                        text: Boolean(root.cfgAppearance("snow_fx", false)) ? "Active" : "Off"
                        variant: Boolean(root.cfgAppearance("snow_fx", false)) ? "ok" : "neutral"
                        okColor: root.cGreen
                    }
                    ToggleSwitch {
                        checked: Boolean(root.cfgAppearance("snow_fx", false))
                        accentColor: root.cAccent; checkedKnobColor: root.cOnAccent
                        onToggled: (v) => root.setSetting("appearance", "snow_fx", v)
                    }
                }

                SettingRow {
                    title: "Snowfall Intensity"
                    description: "Number of active flakes rendered across far, mid, and edge-bokeh depth layers"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    SegmentedControl {
                        options: [
                            { value: "subtle", label: "Subtle" },
                            { value: "balanced", label: "Balanced" },
                            { value: "flurry", label: "Flurry" }
                        ]
                        currentValue: String(root.cfgAppearance("snow_intensity", "balanced"))
                        activeColor: root.cAccent; activeTextColor: root.cOnAccent; textColor: root.cSub
                        onSelected: (v) => root.setSetting("appearance", "snow_intensity", String(v))
                    }
                }

                SettingRow {
                    title: "Keep Center Character Clear"
                    description: "Smooth elliptical safe-zone fades snowflakes away from the character focus area"
                    isLast: true
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ToggleSwitch {
                        checked: Boolean(root.cfgAppearance("snow_avoid_center", true))
                        accentColor: root.cAccent; checkedKnobColor: root.cOnAccent
                        onToggled: (v) => root.setSetting("appearance", "snow_avoid_center", v)
                    }
                }
            }

            SettingGroup {
                title: "Native Wayland-EGL Shader Overlay"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                SettingRow {
                    title: "Enable Live Wallpaper"
                    description: "Runs GLES3 particles / aurora overlay over desktop backdrop"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ToggleSwitch {
                        checked: Boolean(root.cfgAppearance("live_wallpaper", false))
                        accentColor: root.cAccent; checkedKnobColor: root.cOnAccent
                        onToggled: (v) => root.toggleLiveBg(v)
                    }
                }
                SettingRow {
                    title: "Renderer State"
                    description: "Auto-pauses when occluded by large windows, locked, or low battery"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    StatusBadge {
                        text: !root.liveBg.daemon_online ? "Daemon Offline"
                            : (!root.liveBg.enabled ? "Inactive" : (root.liveBg.paused ? "Auto-Paused" : "Active Rendering"))
                        variant: (!root.liveBg.daemon_online || !root.liveBg.enabled) ? "warn"
                            : (root.liveBg.paused ? "warn" : "ok")
                        okColor: root.cGreen; warnColor: root.cAccent
                    }
                }
                SettingRow {
                    title: "Auto-Pause Reason / Workspace"
                    description: "Evaluated live via Niri IPC"
                    isLast: true
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    Text {
                        text: (root.liveBg.reason || "—") + " (WS " + (root.liveBg.workspace_id || "—") + ")"
                        color: root.cAccentHi
                        font.family: root.fMono
                        font.pixelSize: 12
                    }
                }
            }

            SettingGroup {
                title: "Live Resource Footprint"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                SettingRow {
                    title: "ronan-live-bg (GLES3)"
                    description: "Native C Wayland surface on BOTTOM layer"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    StatusBadge { text: root.liveBg.live_stat || "Stopped"; variant: root.liveBg.live_stat === "Stopped" ? "neutral" : "ok"; okColor: root.cGreen }
                }
                SettingRow {
                    title: "swaybg (Backdrop)"
                    description: "Base static image on BACKGROUND layer"
                    isLast: true
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    StatusBadge { text: root.liveBg.sway_stat || "Stopped"; variant: root.liveBg.sway_stat === "Stopped" ? "neutral" : "ok"; okColor: root.cGreen }
                }
            }

            SettingGroup {
                title: "Actions"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                SettingRow {
                    title: "Live Controls"
                    description: "Reload shader renderer or open wallpaper gallery"
                    isLast: true
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    ActionButton {
                        text: "Restart Renderer"
                        icon: "󰑐"
                        variant: "primary"
                        accentColor: root.cAccent; accentTextColor: root.cOnAccent
                        onClicked: root.restartLiveBg()
                    }
                    ActionButton {
                        text: "Choose Wallpaper"
                        icon: "󰸉"
                        accentColor: root.cAccent; accentTextColor: root.cOnAccent
                        textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCardSoft, 0.85); borderColor: root.cBorder
                        onClicked: root.switchTab("wallpaper")
                    }
                }
            }
        }
    }

    // ==================== 7. LOGIN SCREEN (PLASMALOGIN) ====================
    Flickable {
        anchors.fill: parent
        visible: pg.activeTab === "plasmalogin"
        contentHeight: plmCol.implicitHeight + 24
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        ColumnLayout {
            id: plmCol
            width: parent.width - 6
            spacing: 16

            SettingGroup {
                title: "Login Screen & Lockscreen Style"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub

                SettingRow {
                    title: "Active Style"
                    description: "Applies immediately to Lockscreen and next PlasmaLogin screen — roll back to Classic RPG anytime (no sudo)"
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    StatusBadge {
                        text: root.plasmalogin.active === "minimal"
                            ? "Minimal Dragon (Baru)"
                            : (root.plasmalogin.active === "ranger" ? "Ranger — Ronan (RPG)" : "Beast — Rayin (RPG)")
                        variant: "ok"
                        okColor: root.cGreen
                    }
                }
                SettingRow {
                    title: "Storage"
                    description: "Shared with plasmalogin greeter user"
                    isLast: true
                    textColor: root.cText; descColor: root.cSub; dividerColor: root.cDivider
                    StatusBadge {
                        text: root.plasmalogin.writable ? "Writable (no sudo)" : "Read-only"
                        variant: root.plasmalogin.writable ? "ok" : "warn"
                        okColor: root.cGreen; warnColor: root.cAccent
                    }
                }
            }

            SettingGroup {
                title: "Choose Character & Palette"
                cardColor: root.withAlpha(root.cBgCard, 0.72)
                borderColor: root.cBorder
                titleColor: root.cSub
                cardPadding: 12

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 10

                    Repeater {
                        model: root.plasmalogin.presets || []
                        delegate: Rectangle {
                            required property var modelData
                            readonly property bool isActive: modelData.key === root.plasmalogin.active
                            Layout.fillWidth: true
                            Layout.preferredHeight: 112
                            radius: 14
                            color: isActive ? root.withAlpha(root.cAccent, 0.14) : root.withAlpha(root.cBgCardSoft, 0.72)
                            border.width: isActive ? 2 : 1
                            border.color: isActive ? root.cAccent : root.cBorder

                            RowLayout {
                                anchors.fill: parent
                                anchors.margins: 12
                                spacing: 14

                                Rectangle {
                                    width: 78; height: 88; radius: 10
                                    color: root.withAlpha(root.cBgDeep, 0.72)
                                    clip: true
                                    Image {
                                        anchors.fill: parent
                                        source: modelData.thumb ? ("file://" + modelData.thumb) : ""
                                        fillMode: Image.PreserveAspectFit
                                        asynchronous: true
                                    }
                                }

                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 4
                                    RowLayout {
                                        spacing: 8
                                        Text {
                                            text: modelData.title
                                            color: isActive ? root.cAccentHi : root.cTextBright
                                            font.family: root.fTitle
                                            font.pixelSize: 14
                                            font.weight: Font.DemiBold
                                        }
                                        StatusBadge {
                                            text: modelData.badge
                                            variant: isActive ? "ok" : "neutral"
                                            okColor: root.cGreen
                                        }
                                    }
                                    Text {
                                        text: modelData.desc
                                        color: root.cSub
                                        font.family: root.fTitle
                                        font.pixelSize: 11
                                        wrapMode: Text.WordWrap
                                        Layout.fillWidth: true
                                    }
                                }

                                ActionButton {
                                    text: isActive ? "Active" : "Use Preset"
                                    variant: isActive ? "primary" : "default"
                                    enabled: !isActive
                                    accentColor: root.cAccent; accentTextColor: root.cOnAccent
                                    textColor: root.cText; surfaceColor: root.withAlpha(root.cBgCard, 0.85); borderColor: root.cBorder
                                    onClicked: root.setPlasmaloginPreset(modelData.key)
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
