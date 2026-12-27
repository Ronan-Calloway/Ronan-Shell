pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts

// Modern horizontal quick-settings pill tile (ricing style, Warm Obsidian & Amber Glass).
Rectangle {
    id: tile

    property string icon: ""
    property string title: ""
    property string subtitle: ""
    property bool active: false
    property bool unavailable: false
    property bool warn: false
    property bool hasChevron: false
    property int slotIndex: 0
    property string fontFamily: "JetBrainsMono Nerd Font Mono"
    property string labelFont: "Adwaita Sans, Noto Sans"
    property color cAccent: "#f5bf56"
    property color cAccentHi: "#ffe084"
    property color cArcane: "#c9944a"
    property color cArcaneHi: "#ffe084"
    property color cInk: "#1c1509"
    property color cText: "#f5f1e6"
    property color cSub: "#c4bba8"
    property color cMuted: "#968c7a"
    property color cCard: "#242019"
    property color cCardHover: "#2e2820"
    property color cBorder: "#383024"

    signal clicked()
    signal secondaryClicked()
    signal doubleClicked()
    signal chevronClicked()

    readonly property bool hovered: hover.containsMouse && !unavailable

    implicitWidth: 180
    implicitHeight: 58
    opacity: unavailable ? 0.45 : 1.0
    radius: 16
    color: active
        ? (hovered ? Qt.lighter(cAccent, 1.06) : cAccent)
        : (hovered ? cCardHover : cCard)
    border.width: 1
    border.color: {
        if (active)
            return "transparent"
        if (unavailable)
            return Qt.rgba(cText.r, cText.g, cText.b, 0.08)
        if (warn)
            return cAccentHi
        return hovered ? Qt.lighter(cBorder, 1.35) : cBorder
    }
    scale: hover.pressed ? 0.97 : 1.0

    Behavior on color { ColorAnimation { duration: 160; easing.type: Easing.OutCubic } }
    Behavior on border.color { ColorAnimation { duration: 180; easing.type: Easing.OutCubic } }
    Behavior on scale { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 10
        anchors.rightMargin: 10
        spacing: 10

        // Circular icon badge
        Rectangle {
            Layout.preferredWidth: 36
            Layout.preferredHeight: 36
            Layout.alignment: Qt.AlignVCenter
            radius: 18
            color: tile.active ? Qt.rgba(0.11, 0.08, 0.04, 0.18) : Qt.rgba(1, 1, 1, 0.06)
            Behavior on color { ColorAnimation { duration: 160 } }

            Text {
                anchors.centerIn: parent
                text: tile.icon
                color: tile.active ? tile.cInk : (tile.warn ? tile.cAccentHi : (tile.unavailable ? tile.cMuted : tile.cText))
                font.family: tile.fontFamily
                font.pixelSize: 16
                Behavior on color { ColorAnimation { duration: 160 } }
            }
        }

        // Title + Subtitle
        ColumnLayout {
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignVCenter
            spacing: 1

            Text {
                Layout.fillWidth: true
                text: tile.title
                elide: Text.ElideRight
                maximumLineCount: 1
                color: tile.active ? tile.cInk : tile.cText
                font.family: tile.labelFont
                font.pixelSize: 12
                font.bold: true
                Behavior on color { ColorAnimation { duration: 160 } }
            }
            Text {
                Layout.fillWidth: true
                visible: tile.subtitle.length > 0
                text: tile.subtitle
                elide: Text.ElideRight
                maximumLineCount: 1
                color: tile.active ? Qt.rgba(tile.cInk.r, tile.cInk.g, tile.cInk.b, 0.78) : (tile.warn ? tile.cAccentHi : tile.cSub)
                font.family: tile.labelFont
                font.pixelSize: 10
                Behavior on color { ColorAnimation { duration: 160 } }
            }
        }

        // Optional chevron button for submenu (Network / Bluetooth)
        Rectangle {
            visible: tile.hasChevron
            Layout.preferredWidth: 24
            Layout.preferredHeight: 28
            Layout.alignment: Qt.AlignVCenter
            radius: 12
            color: chevMouse.containsMouse
                ? (tile.active ? Qt.rgba(0, 0, 0, 0.14) : Qt.rgba(1, 1, 1, 0.08))
                : "transparent"
            z: 2

            Text {
                anchors.centerIn: parent
                text: "›"
                color: tile.active ? tile.cInk : tile.cSub
                font.family: tile.labelFont
                font.pixelSize: 16
                font.bold: true
            }

            MouseArea {
                id: chevMouse
                anchors.fill: parent
                hoverEnabled: true
                enabled: tile.hasChevron && !tile.unavailable
                cursorShape: Qt.PointingHandCursor
                onClicked: (mouse) => {
                    mouse.accepted = true
                    tile.chevronClicked()
                }
            }
        }
    }

    MouseArea {
        id: hover
        anchors.fill: parent
        anchors.rightMargin: tile.hasChevron ? 30 : 0
        hoverEnabled: true
        enabled: !tile.unavailable
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        cursorShape: Qt.PointingHandCursor
        onClicked: (mouse) => {
            if (mouse.button === Qt.RightButton)
                tile.secondaryClicked()
            else
                tile.clicked()
        }
        onDoubleClicked: (mouse) => {
            if (mouse.button === Qt.LeftButton)
                tile.doubleClicked()
        }
    }
}
