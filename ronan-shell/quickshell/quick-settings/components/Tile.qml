pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts

// Material You style quick tile with spring press, colour cross-fade and ripple.
Rectangle {
    id: tile

    property string icon: ""
    property string title: ""
    property string subtitle: ""
    property bool active: false
    property bool unavailable: false
    property bool warn: false
    property string fontFamily: "JetBrainsMono Nerd Font Mono"
    property color cAccent: "#f5bf56"
    property color cAccentHi: "#ffe084"
    property color cInk: "#241a0d"
    property color cText: "#f3efe2"
    property color cSub: "#c9bda4"
    property color cCard: "#2a2219"
    property color cCardHover: "#372d22"
    property color cBorder: "#3d3226"

    signal clicked()
    signal secondaryClicked()
    signal doubleClicked()

    readonly property bool hovered: hover.hovered && !unavailable

    implicitHeight: 62
    radius: 20
    clip: true
    opacity: unavailable ? 0.46 : 1
    scale: 1.0
    color: hovered ? cCardHover : cCard
    border.width: 1
    border.color: {
        if (unavailable) return "#2a241c"
        if (warn) return "#a6ffe084"
        if (active) return cAccent
        return hovered ? "#7a5a3a" : cBorder
    }

    Behavior on color { ColorAnimation { duration: 180; easing.type: Easing.OutCubic } }
    Behavior on border.color { ColorAnimation { duration: 220; easing.type: Easing.OutCubic } }
    Behavior on scale {
        NumberAnimation {
            duration: tile.pressed ? 110 : 320
            easing.type: Easing.OutBack
            easing.overshoot: 1.8
        }
    }

    property bool pressed: hover.pressed

    // Material filled overlay for active tiles
    Rectangle {
        anchors.fill: parent
        radius: tile.radius
        opacity: tile.active ? 1 : 0
        gradient: Gradient {
            GradientStop { position: 0.0; color: tile.cAccentHi }
            GradientStop { position: 1.0; color: tile.cAccent }
        }
        Behavior on opacity { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
    }

    // Ripple burst
    Rectangle {
        id: ripple
        radius: width / 2
        color: "#fff9ea"
        opacity: 0
        visible: opacity > 0.001
        function burst(cx, cy) {
            const d = Math.max(tile.width, tile.height) * 1.9
            x = cx - d / 2
            y = cy - d / 2
            width = d
            height = d
            opacity = 0.32
            rippleAnim.restart()
        }
        ParallelAnimation {
            id: rippleAnim
            NumberAnimation { target: ripple; property: "opacity"; from: 0.32; to: 0; duration: 420; easing.type: Easing.OutCubic }
        }
    }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 11
        anchors.rightMargin: 11
        spacing: 9

        Rectangle {
            Layout.preferredWidth: 34
            Layout.preferredHeight: 34
            Layout.alignment: Qt.AlignVCenter
            radius: 17
            color: tile.active ? "#33261a" : (tile.warn ? "#4d3c1d" : "#3a3025")
            scale: tile.active ? 1.0 : 0.94
            Behavior on color { ColorAnimation { duration: 220; easing.type: Easing.OutCubic } }
            Behavior on scale {
                NumberAnimation { duration: 380; easing.type: Easing.OutBack; easing.overshoot: 2.2 }
            }
            Text {
                anchors.centerIn: parent
                text: tile.icon
                color: tile.active ? "#fff9ee" : (tile.warn ? tile.cAccentHi : tile.cText)
                font.family: tile.fontFamily
                font.pixelSize: 16
                Behavior on color { ColorAnimation { duration: 200 } }
            }
        }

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
                font.family: tile.fontFamily
                font.pixelSize: 12
                font.bold: true
                Behavior on color { ColorAnimation { duration: 200 } }
            }
            Text {
                Layout.fillWidth: true
                text: tile.subtitle
                elide: Text.ElideRight
                maximumLineCount: 1
                color: tile.active ? "#4a3818" : (tile.warn ? tile.cAccentHi : tile.cSub)
                font.family: tile.fontFamily
                font.pixelSize: 10
                opacity: 0.9
                Behavior on color { ColorAnimation { duration: 200 } }
            }
        }
    }

    MouseArea {
        id: hover
        property bool hovered: false
        anchors.fill: parent
        hoverEnabled: true
        enabled: !tile.unavailable
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        cursorShape: Qt.PointingHandCursor
        onEntered: hovered = true
        onExited: hovered = false
        onReleased: tile.scale = 1.0
        onCanceled: tile.scale = 1.0
        onPressed: (mouse) => {
            tile.scale = 0.955
            if (mouse.button === Qt.LeftButton)
                ripple.burst(mouse.x, mouse.y)
        }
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
