pragma ComponentBehavior: Bound
import QtQuick

// Runic quick-slot tile: dark glass + gold frame, modern HUD proportions.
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
    property color cAccent: "#f5bf56"
    property color cAccentHi: "#ffe084"
    property color cInk: "#241a0d"
    property color cText: "#f3efe2"
    property color cSub: "#c9bda4"
    property color cMuted: "#96876f"
    property color cCard: "#1c1712"
    property color cCardHover: "#262019"
    property color cBorder: "#3f3324"

    signal clicked()
    signal secondaryClicked()
    signal doubleClicked()

    readonly property bool hovered: hover.containsMouse && !unavailable

    implicitWidth: 96
    implicitHeight: 102
    opacity: unavailable ? 0.42 : 1.0
    radius: 14
    color: active ? "#2b2216" : (hovered ? cCardHover : cCard)
    border.width: 1
    border.color: {
        if (unavailable)
            return "#2a241c"
        if (warn)
            return "#ccffe084"
        if (active)
            return "#d9f5bf56"
        return hovered ? "#99b68064" : cBorder
    }
    scale: 1.0

    Behavior on color { ColorAnimation { duration: 180; easing.type: Easing.OutCubic } }
    Behavior on border.color { ColorAnimation { duration: 220; easing.type: Easing.OutCubic } }
    Behavior on scale {
        NumberAnimation {
            duration: tile.pressed ? 110 : 280
            easing.type: Easing.OutBack
            easing.overshoot: 1.7
        }
    }

    property bool pressed: hover.pressed

    // Soft outer gold halo on active slots
    Rectangle {
        anchors.fill: parent
        anchors.margins: -3
        radius: tile.radius + 3
        color: "transparent"
        border.width: 1
        border.color: "#30f5bf56"
        opacity: tile.active && !tile.unavailable ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
    }

    // Inner warm wash for active / hover
    Rectangle {
        anchors.fill: parent
        radius: tile.radius
        opacity: tile.active ? 1 : (tile.hovered ? 0.5 : 0)
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#3df5bf56" }
            GradientStop { position: 0.55; color: "#12f5bf56" }
            GradientStop { position: 1.0; color: "#00000000" }
        }
        Behavior on opacity { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
    }

    // Press flash
    Rectangle {
        anchors.fill: parent
        radius: tile.radius
        color: "#48fff3d6"
        opacity: 0
        visible: opacity > 0.001
        Behavior on opacity { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
    }

    // Slot ordinal badge
    Rectangle {
        visible: tile.slotIndex > 0
        anchors.left: parent.left
        anchors.top: parent.top
        anchors.leftMargin: 7
        anchors.topMargin: 7
        width: 19
        height: 19
        radius: 4
        color: "#a615100c"
        border.width: 1
        border.color: tile.active ? "#ccf5bf56" : "#664c3826"
        Behavior on border.color { ColorAnimation { duration: 200 } }
        Text {
            anchors.centerIn: parent
            text: String(tile.slotIndex)
            color: tile.active ? tile.cAccentHi : tile.cMuted
            font.family: tile.fontFamily
            font.pixelSize: 9
            font.bold: true
            Behavior on color { ColorAnimation { duration: 200 } }
        }
    }

    // Status diamond
    Rectangle {
        width: 6
        height: 6
        rotation: 45
        anchors.top: parent.top
        anchors.right: parent.right
        anchors.topMargin: 10
        anchors.rightMargin: 10
        color: tile.warn ? tile.cAccentHi : (tile.active ? tile.cAccent : "#594a36")
        opacity: tile.unavailable ? 0.35 : 1
        Behavior on color { ColorAnimation { duration: 200 } }
    }

    // Main glyph
    Text {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: parent.top
        anchors.topMargin: 23
        text: tile.icon
        color: tile.active ? "#fff9ee" : (tile.warn ? tile.cAccentHi : (tile.unavailable ? tile.cMuted : tile.cText))
        font.family: tile.fontFamily
        font.pixelSize: 22
        scale: tile.active ? 1.0 : 0.95
        Behavior on color { ColorAnimation { duration: 200 } }
        Behavior on scale {
            NumberAnimation { duration: 320; easing.type: Easing.OutBack; easing.overshoot: 2.0 }
        }
    }

    Column {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 8
        width: parent.width - 12
        spacing: 1

        Text {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            text: tile.title
            elide: Text.ElideRight
            maximumLineCount: 1
            color: tile.active ? "#fff3d6" : tile.cText
            font.family: tile.fontFamily
            font.pixelSize: 10
            font.bold: true
            Behavior on color { ColorAnimation { duration: 200 } }
        }
        Text {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            visible: tile.subtitle.length > 0
            text: tile.subtitle
            elide: Text.ElideRight
            maximumLineCount: 1
            color: tile.active ? "#d9bb78" : (tile.warn ? tile.cAccentHi : tile.cSub)
            font.family: tile.fontFamily
            font.pixelSize: 8
            opacity: 0.88
            Behavior on color { ColorAnimation { duration: 200 } }
        }
    }

    MouseArea {
        id: hover
        anchors.fill: parent
        hoverEnabled: true
        enabled: !tile.unavailable
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        cursorShape: Qt.PointingHandCursor
        onExited: tile.scale = 1.0
        onReleased: tile.scale = 1.0
        onCanceled: tile.scale = 1.0
        onPressed: tile.scale = 0.955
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
