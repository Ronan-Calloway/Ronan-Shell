pragma ComponentBehavior: Bound
import QtQuick

// Material You pill slider with gradient fill, soft thumb and drag / wheel control.
Item {
    id: slider

    property string icon: ""
    property real from: 0
    property real to: 100
    property real step: 1
    property real value: 50
    property bool muted: false
    property bool boosted: false
    property bool available: true
    property bool interactiveIcon: true
    property bool showExpand: false
    property bool dragging: false
    property real localValue: value

    property color cAccent: "#f5bf56"
    property color cAccentHi: "#ffe084"
    property color cDanger: "#d46a5f"
    property color cText: "#f3efe2"
    property color cSub: "#c9bda4"
    property color cTrack: "#1e1913"
    property string fontFamily: "JetBrainsMono Nerd Font Mono"

    signal moved(real v)
    signal committed(real v)
    signal iconClicked()
    signal expandClicked()

    readonly property real shown: dragging ? localValue : value
    readonly property real ratio: Math.max(0, Math.min(1, (shown - from) / Math.max(1, to - from)))

    implicitHeight: 40
    implicitWidth: 300
    opacity: available ? 1 : 0.42

    function clampValue(v) {
        const stepped = Math.round(v / step) * step
        return Math.max(from, Math.min(to, stepped))
    }

    function valueAt(mx, trackWidth) {
        const thumbPad = 12
        const usable = Math.max(1, trackWidth - thumbPad * 2)
        const r = Math.max(0, Math.min(1, (mx - thumbPad) / usable))
        return clampValue(from + r * (to - from))
    }

    // --- Mute / icon button ---
    Rectangle {
        id: iconBtn
        width: 32
        height: 32
        radius: 16
        anchors.verticalCenter: parent.verticalCenter
        anchors.left: parent.left
        color: iconMouse.hovered && slider.interactiveIcon ? "#3d3124" : "#2c241c"
        border.width: 1
        border.color: iconMouse.hovered && slider.interactiveIcon ? "#a6f5bf56" : "#40342a"
        scale: iconMouse.pressed ? 0.92 : 1.0
        Behavior on color { ColorAnimation { duration: 140 } }
        Behavior on border.color { ColorAnimation { duration: 140 } }
        Behavior on scale { NumberAnimation { duration: 180; easing.type: Easing.OutBack; easing.overshoot: 2.0 } }

        Text {
            anchors.centerIn: parent
            text: slider.icon
            color: slider.muted ? slider.cDanger : slider.cText
            font.family: slider.fontFamily
            font.pixelSize: 15
            Behavior on color { ColorAnimation { duration: 160 } }
        }
        MouseArea {
            id: iconMouse
            property bool hovered: false
            anchors.fill: parent
            hoverEnabled: true
            enabled: slider.interactiveIcon && slider.available
            cursorShape: Qt.PointingHandCursor
            onEntered: hovered = true
            onExited: hovered = false
            onClicked: slider.iconClicked()
        }
    }

    // --- Expand button (optional) ---
    Rectangle {
        id: expandBtn
        visible: slider.showExpand
        width: 26
        height: 26
        radius: 13
        anchors.verticalCenter: parent.verticalCenter
        anchors.right: parent.right
        color: expandMouse.hovered ? "#3d3124" : "#2c241c"
        border.width: 1
        border.color: expandMouse.hovered ? "#a6f5bf56" : "#40342a"
        scale: expandMouse.pressed ? 0.9 : 1.0
        Behavior on color { ColorAnimation { duration: 140 } }
        Behavior on scale { NumberAnimation { duration: 180; easing.type: Easing.OutBack; easing.overshoot: 2.0 } }
        Text {
            anchors.centerIn: parent
            text: "›"
            color: expandMouse.hovered ? slider.cAccent : slider.cText
            font.family: slider.fontFamily
            font.pixelSize: 15
            font.bold: true
            anchors.verticalCenterOffset: -1
        }
        MouseArea {
            id: expandMouse
            property bool hovered: false
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onEntered: hovered = true
            onExited: hovered = false
            onClicked: slider.expandClicked()
        }
    }

    // --- Percentage label ---
    Text {
        id: pctLabel
        anchors.verticalCenter: parent.verticalCenter
        anchors.right: slider.showExpand ? expandBtn.left : parent.right
        anchors.rightMargin: 8
        width: 40
        horizontalAlignment: Text.AlignRight
        text: Math.round(slider.shown) + "%"
        color: slider.boosted ? slider.cDanger : (slider.muted ? slider.cDanger : slider.cText)
        font.family: slider.fontFamily
        font.pixelSize: 12
        font.bold: slider.boosted
        Behavior on color { ColorAnimation { duration: 160 } }
    }

    // --- Track ---
    Item {
        id: track
        anchors.left: iconBtn.right
        anchors.leftMargin: 8
        anchors.right: pctLabel.left
        anchors.rightMargin: 8
        anchors.verticalCenter: parent.verticalCenter
        height: 26

        Rectangle {
            anchors.fill: parent
            radius: height / 2
            color: slider.cTrack
            border.width: 1
            border.color: "#2ef3efe2"
        }

        // Filled portion
        Rectangle {
            id: fill
            x: 0
            y: 2
            height: parent.height - 4
            radius: height / 2
            width: thumb.x + thumb.width / 2
            gradient: Gradient {
                GradientStop { position: 0.0; color: slider.boosted ? slider.cAccentHi : slider.cAccentHi }
                GradientStop { position: 1.0; color: slider.boosted ? slider.cDanger : slider.cAccent }
            }
        }

        // Thumb
        Rectangle {
            id: thumb
            width: 24
            height: 18
            radius: 9
            y: (parent.height - height) / 2
            x: (track.width - width) * slider.ratio
            color: "#fff8e6"
            border.width: 2
            border.color: slider.boosted ? slider.cDanger : slider.cAccent
            scale: slider.dragging ? 1.08 : 1.0
            Behavior on x {
                enabled: !slider.dragging
                NumberAnimation { duration: 220; easing.type: Easing.OutCubic }
            }
            Behavior on scale { NumberAnimation { duration: 180; easing.type: Easing.OutBack; easing.overshoot: 2.2 } }
            Behavior on border.color { ColorAnimation { duration: 160 } }
        }

        MouseArea {
            id: trackMouse
            anchors.fill: parent
            anchors.topMargin: -6
            anchors.bottomMargin: -6
            anchors.leftMargin: -4
            anchors.rightMargin: -4
            enabled: slider.available
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onPressed: (mouse) => {
                slider.dragging = true
                slider.localValue = slider.valueAt(mouse.x - 4, track.width)
                slider.moved(slider.localValue)
            }
            onPositionChanged: (mouse) => {
                if (!pressed) return
                const v = slider.valueAt(mouse.x - 4, track.width)
                if (v !== slider.localValue) {
                    slider.localValue = v
                    slider.moved(v)
                }
            }
            onReleased: {
                if (!slider.dragging) return
                slider.dragging = false
                slider.committed(slider.localValue)
            }
            onCanceled: {
                slider.dragging = false
            }
        }

        WheelHandler {
            enabled: slider.available
            acceptedModifiers: Qt.NoModifier
            onWheel: (event) => {
                const dir = event.angleDelta.y >= 0 ? 1 : -1
                const delta = (slider.to - slider.from > 100 ? 5 : 5) * dir
                const nv = slider.clampValue(slider.shown + delta)
                slider.dragging = false
                slider.committed(nv)
            }
        }
    }
}
