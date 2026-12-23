pragma ComponentBehavior: Bound
import QtQuick

// Minimalist quick-settings tile: rounded surface, filled accent when active.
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
    property string labelFont: "Adwaita Sans, Noto Sans"
    property color cAccent: "#f5bf56"
    property color cAccentHi: "#ffe084"
    property color cArcane: "#b68064"
    property color cArcaneHi: "#ffe084"
    property color cInk: "#1c1509"
    property color cText: "#f3efe2"
    property color cSub: "#c9bda4"
    property color cMuted: "#96876f"
    property color cCard: "#2b231b"
    property color cCardHover: "#342b21"
    property color cBorder: "#3d3327"

    signal clicked()
    signal secondaryClicked()
    signal doubleClicked()

    readonly property bool hovered: hover.containsMouse && !unavailable

    implicitWidth: 120
    implicitHeight: 66
    opacity: unavailable ? 0.42 : 1.0
    radius: 14
    color: active
        ? (hovered ? Qt.lighter(cAccent, 1.06) : cAccent)
        : (hovered ? cCardHover : cCard)
    border.width: 1
    border.color: {
        if (active)
            return "transparent"
        if (unavailable)
            return "#2e261d"
        if (warn)
            return cAccentHi
        return hovered ? "#5a4b38" : cBorder
    }
    scale: hover.pressed ? 0.96 : 1.0

    Behavior on color { ColorAnimation { duration: 160; easing.type: Easing.OutCubic } }
    Behavior on border.color { ColorAnimation { duration: 180; easing.type: Easing.OutCubic } }
    Behavior on scale {
        NumberAnimation { duration: 160; easing.type: Easing.OutCubic }
    }

    // Main glyph
    Text {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: parent.top
        anchors.topMargin: 10
        text: tile.icon
        color: tile.active ? tile.cInk : (tile.warn ? tile.cAccentHi : (tile.unavailable ? tile.cMuted : tile.cText))
        font.family: tile.fontFamily
        font.pixelSize: 19
        Behavior on color { ColorAnimation { duration: 160 } }
    }

    Column {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 8
        width: parent.width - 8
        spacing: 1

        Text {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            text: tile.title
            elide: Text.ElideRight
            maximumLineCount: 1
            color: tile.active ? tile.cInk : tile.cText
            font.family: tile.labelFont
            font.pixelSize: 11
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
            color: tile.active ? "#4a3810" : (tile.warn ? tile.cAccentHi : tile.cSub)
            font.family: tile.labelFont
            font.pixelSize: 9
            opacity: 0.92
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
