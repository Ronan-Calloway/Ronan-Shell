pragma ComponentBehavior: Bound
import QtQuick

// Arcane Glass quick-slot tile: deep navy glass, gilded rune frame and arcane gem.
Rectangle {
    id: tile

    property string icon: ""
    property string title: ""
    property string subtitle: ""
    property bool active: false
    property bool unavailable: false
    property bool warn: false
    property int slotIndex: 0
    property string fontFamily: "JetBrainsMono Nerd Font Mono"
    property color cAccent: "#e9c170"
    property color cAccentHi: "#ffe5a3"
    property color cArcane: "#66d9c8"
    property color cArcaneHi: "#b8f5ec"
    property color cInk: "#09111e"
    property color cText: "#e8eef5"
    property color cSub: "#aab8cb"
    property color cMuted: "#708299"
    property color cCard: "#111a28"
    property color cCardHover: "#1b2a3e"
    property color cBorder: "#26384e"

    signal clicked()
    signal secondaryClicked()
    signal doubleClicked()

    readonly property bool hovered: hover.containsMouse && !unavailable

    implicitWidth: 120
    implicitHeight: 66
    opacity: unavailable ? 0.42 : 1.0
    radius: 11
    color: active
        ? (hovered ? "#1b3248" : "#172b40")
        : (hovered ? cCardHover : cCard)
    border.width: 1
    border.color: {
        if (unavailable)
            return "#1a2636"
        if (warn)
            return "#ccffe5a3"
        if (active)
            return "#d9e9c170"
        return hovered ? "#99e9c170" : cBorder
    }
    property bool pressed: hover.pressed
    scale: hover.pressed ? 0.955 : 1.0

    Behavior on color { ColorAnimation { duration: 160; easing.type: Easing.OutCubic } }
    Behavior on border.color { ColorAnimation { duration: 190; easing.type: Easing.OutCubic } }
    Behavior on scale {
        NumberAnimation { duration: 170; easing.type: Easing.OutBack; easing.overshoot: 1.6 }
    }

    // Arcane outer halo on active slots
    Rectangle {
        anchors.fill: parent
        anchors.margins: -2
        radius: tile.radius + 2
        color: "transparent"
        border.width: 1
        border.color: "#4066d9c8"
        opacity: tile.active && !tile.unavailable ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
    }

    // Gold-to-arcane inner sheen
    Rectangle {
        anchors.fill: parent
        radius: tile.radius
        opacity: tile.active ? 1 : (tile.hovered ? 0.5 : 0)
        gradient: Gradient {
            orientation: Gradient.Vertical
            GradientStop { position: 0.0; color: "#38e9c170" }
            GradientStop { position: 0.5; color: "#1466d9c8" }
            GradientStop { position: 1.0; color: "#00000000" }
        }
        Behavior on opacity { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
    }

    // Arcane bottom hairline on active slots
    Rectangle {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 1
        width: 24
        height: 1
        opacity: tile.active && !tile.unavailable ? 0.95 : 0
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: "#0066d9c8" }
            GradientStop { position: 0.5; color: "#ccb8f5ec" }
            GradientStop { position: 1.0; color: "#0066d9c8" }
        }
        Behavior on opacity { NumberAnimation { duration: 180 } }
    }

    // Runic slot ordinal badge
    Rectangle {
        visible: tile.slotIndex > 0
        anchors.left: parent.left
        anchors.top: parent.top
        anchors.leftMargin: 5
        anchors.topMargin: 5
        width: 15
        height: 15
        radius: 4
        color: "#d90a1320"
        border.width: 1
        border.color: tile.active ? "#cce9c170" : "#55354d67"
        Behavior on border.color { ColorAnimation { duration: 160 } }
        Text {
            anchors.centerIn: parent
            text: String(tile.slotIndex)
            color: tile.active ? tile.cAccentHi : tile.cMuted
            font.family: tile.fontFamily
            font.pixelSize: 7
            font.bold: true
            Behavior on color { ColorAnimation { duration: 160 } }
        }
    }

    // Faceted arcane status gem
    Rectangle {
        width: 6
        height: 6
        rotation: 45
        anchors.top: parent.top
        anchors.right: parent.right
        anchors.topMargin: 6
        anchors.rightMargin: 6
        color: tile.warn
            ? tile.cAccentHi
            : (tile.active ? tile.cArcane : "#3e536b")
        opacity: tile.unavailable ? 0.35 : 1
        Behavior on color { ColorAnimation { duration: 160 } }

        Rectangle {
            anchors.centerIn: parent
            width: 2
            height: 2
            color: "#f2fffc"
            opacity: tile.warn || tile.active ? 0.9 : 0
        }
    }

    // Main glyph
    Text {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: parent.top
        anchors.topMargin: 7
        text: tile.icon
        color: tile.active ? "#fff9ee" : (tile.warn ? tile.cAccentHi : (tile.unavailable ? tile.cMuted : tile.cText))
        font.family: tile.fontFamily
        font.pixelSize: 17
        Behavior on color { ColorAnimation { duration: 160 } }
    }

    Column {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 5
        width: parent.width - 8
        spacing: 0

        Text {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            text: tile.title
            elide: Text.ElideRight
            maximumLineCount: 1
            color: tile.active ? "#fff9ee" : tile.cText
            font.family: tile.fontFamily
            font.pixelSize: 9
            font.bold: true
            Behavior on color { ColorAnimation { duration: 160 } }
        }
        Text {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            visible: tile.subtitle.length > 0
            text: tile.subtitle
            elide: Text.ElideRight
            maximumLineCount: 1
            color: tile.active ? tile.cArcaneHi : (tile.warn ? tile.cAccentHi : tile.cSub)
            font.family: tile.fontFamily
            font.pixelSize: 7
            opacity: 0.9
            Behavior on color { ColorAnimation { duration: 160 } }
        }
    }

    MouseArea {
        id: hover
        anchors.fill: parent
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
