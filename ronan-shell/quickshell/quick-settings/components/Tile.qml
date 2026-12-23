pragma ComponentBehavior: Bound
import QtQuick

// Golden Glass quick-slot tile: deep espresso glass, gilded rune frame and amber gem.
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
    property color cArcane: "#c8955a"
    property color cArcaneHi: "#f4d49b"
    property color cInk: "#15110b"
    property color cText: "#f3efe2"
    property color cSub: "#cbbd9f"
    property color cMuted: "#94835f"
    property color cCard: "#241d14"
    property color cCardHover: "#2e2518"
    property color cBorder: "#443622"

    signal clicked()
    signal secondaryClicked()
    signal doubleClicked()

    readonly property bool hovered: hover.containsMouse && !unavailable

    implicitWidth: 120
    implicitHeight: 66
    opacity: unavailable ? 0.42 : 1.0
    radius: 11
    color: active
        ? (hovered ? "#342a1a" : "#2f2619")
        : (hovered ? cCardHover : cCard)
    border.width: 1
    border.color: {
        if (unavailable)
            return "#33291a"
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

    // Golden outer halo on active slots
    Rectangle {
        anchors.fill: parent
        anchors.margins: -2
        radius: tile.radius + 2
        color: "transparent"
        border.width: 1
        border.color: "#40c8955a"
        opacity: tile.active && !tile.unavailable ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
    }

    // Gold-to-amber inner sheen
    Rectangle {
        anchors.fill: parent
        radius: tile.radius
        opacity: tile.active ? 1 : (tile.hovered ? 0.5 : 0)
        gradient: Gradient {
            orientation: Gradient.Vertical
            GradientStop { position: 0.0; color: "#38e9c170" }
            GradientStop { position: 0.5; color: "#14c8955a" }
            GradientStop { position: 1.0; color: "#00000000" }
        }
        Behavior on opacity { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
    }

    // Gilded bottom hairline on active slots
    Rectangle {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 1
        width: 24
        height: 1
        opacity: tile.active && !tile.unavailable ? 0.95 : 0
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: "#00c8955a" }
            GradientStop { position: 0.5; color: "#ccf4d49b" }
            GradientStop { position: 1.0; color: "#00c8955a" }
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
        color: "#d90f0c07"
        border.width: 1
        border.color: tile.active ? "#cce9c170" : "#554d3d28"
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

    // Faceted amber status gem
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
            : (tile.active ? tile.cArcane : "#71603f")
        opacity: tile.unavailable ? 0.35 : 1
        Behavior on color { ColorAnimation { duration: 160 } }

        Rectangle {
            anchors.centerIn: parent
            width: 2
            height: 2
            color: "#fffaf0"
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
