pragma ComponentBehavior: Bound
import QtQuick

// Golden Glass line slider: recessed rail, gilded rune ticks and diamond focus.
Item {
    id: slider

    property string icon: ""
    property string label: ""
    property real from: 0
    property real to: 100
    property real step: 1
    property real value: 50
    property bool muted: false
    property bool boosted: false
    property bool available: true
    property bool interactiveIcon: true
    property bool showExpand: false
    property bool showTicks: true
    property bool dragging: false
    property real localValue: value

    property color cAccent: "#e9c170"
    property color cAccentHi: "#ffe5a3"
    property color cArcane: "#c8955a"
    property color cDanger: "#ef7480"
    property color cText: "#f3efe2"
    property color cSub: "#cbbd9f"
    property color cTrack: "#16120c"
    property string fontFamily: "JetBrainsMono Nerd Font Mono"

    signal moved(real v)
    signal committed(real v)
    signal iconClicked()
    signal expandClicked()

    readonly property real shown: dragging ? localValue : value
    readonly property real ratio: Math.max(0, Math.min(1, (shown - from) / Math.max(1, to - from)))

    implicitHeight: 34
    implicitWidth: 260
    opacity: available ? 1 : 0.42

    function clampValue(v) {
        const stepped = Math.round(v / step) * step
        return Math.max(from, Math.min(to, stepped))
    }

    function valueAt(mx, trackWidth) {
        const pad = 5.5
        const usable = Math.max(1, trackWidth - pad * 2)
        const r = Math.max(0, Math.min(1, (mx - pad) / usable))
        return clampValue(from + r * (to - from))
    }

    // ---- Leading icon + optional label ----
    Item {
        id: lead
        anchors.left: parent.left
        anchors.verticalCenter: parent.verticalCenter
        width: 22 + (slider.label.length > 0 ? 6 + labelTxt.implicitWidth : 0)
        height: 22

        Rectangle {
            id: iconBtn
            width: 22
            height: 22
            radius: 7
            color: iconMouse.containsMouse && slider.interactiveIcon ? "#24c8955a" : "#1a241d12"
            border.width: 1
            border.color: iconMouse.containsMouse && slider.interactiveIcon ? "#99e9c170" : "#334f3e28"
            scale: iconMouse.pressed ? 0.9 : 1.0
            Behavior on color { ColorAnimation { duration: 140 } }
            Behavior on border.color { ColorAnimation { duration: 140 } }
            Behavior on scale { NumberAnimation { duration: 170; easing.type: Easing.OutBack; easing.overshoot: 2.0 } }

            Text {
                anchors.centerIn: parent
                text: slider.icon
                color: slider.muted ? slider.cDanger : (iconMouse.containsMouse && slider.interactiveIcon ? slider.cAccentHi : slider.cText)
                font.family: slider.fontFamily
                font.pixelSize: 13
                Behavior on color { ColorAnimation { duration: 160 } }
            }
            MouseArea {
                id: iconMouse
                anchors.fill: parent
                hoverEnabled: true
                enabled: slider.interactiveIcon && slider.available
                cursorShape: Qt.PointingHandCursor
                onClicked: slider.iconClicked()
            }
        }

        Text {
            id: labelTxt
            visible: slider.label.length > 0
            anchors.left: iconBtn.right
            anchors.leftMargin: 6
            anchors.verticalCenter: parent.verticalCenter
            text: slider.label
            color: slider.cSub
            font.family: slider.fontFamily
            font.pixelSize: 8
            font.bold: true
            font.letterSpacing: 1.0
        }
    }

    // ---- Expand button (optional) ----
    Rectangle {
        id: expandBtn
        visible: slider.showExpand
        width: 20
        height: 20
        radius: 7
        anchors.verticalCenter: parent.verticalCenter
        anchors.right: parent.right
        color: expandMouse.containsMouse ? "#24c8955a" : "#1a241d12"
        border.width: 1
        border.color: expandMouse.containsMouse ? "#99e9c170" : "#334f3e28"
        scale: expandMouse.pressed ? 0.88 : 1.0
        Behavior on color { ColorAnimation { duration: 140 } }
        Behavior on border.color { ColorAnimation { duration: 140 } }
        Behavior on scale { NumberAnimation { duration: 170; easing.type: Easing.OutBack; easing.overshoot: 2.1 } }

        Text {
            anchors.centerIn: parent
            anchors.verticalCenterOffset: -1
            text: "›"
            color: expandMouse.containsMouse ? slider.cAccentHi : slider.cSub
            font.family: slider.fontFamily
            font.pixelSize: 12
            font.bold: true
        }
        MouseArea {
            id: expandMouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: slider.expandClicked()
        }
    }

    // ---- Percentage readout ----
    Text {
        id: pctLabel
        anchors.verticalCenter: parent.verticalCenter
        anchors.right: expandBtn.visible ? expandBtn.left : parent.right
        anchors.rightMargin: 5
        width: 34
        horizontalAlignment: Text.AlignRight
        text: Math.round(slider.shown) + "%"
        color: slider.boosted || slider.muted ? slider.cDanger : slider.cText
        font.family: slider.fontFamily
        font.pixelSize: 9
        font.bold: slider.boosted || slider.muted
        Behavior on color { ColorAnimation { duration: 160 } }
    }

    // ---- Recessed rail + gilded ticks + diamond thumb ----
    Item {
        id: track
        anchors.left: lead.right
        anchors.leftMargin: 7
        anchors.right: pctLabel.left
        anchors.rightMargin: 6
        anchors.verticalCenter: parent.verticalCenter
        height: 22

        Rectangle {
            id: rail
            anchors.left: parent.left
            anchors.right: parent.right
            y: 5
            height: 4
            radius: 2
            color: slider.cTrack
            border.width: 1
            border.color: "#4a3a26"
        }

        Rectangle {
            id: fill
            x: 0
            y: rail.y
            height: rail.height
            radius: 2
            width: Math.max(0, thumb.x + thumb.width / 2)
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0.0; color: slider.boosted ? slider.cDanger : "#8f6e45" }
                GradientStop { position: 0.55; color: slider.boosted ? "#ff9d8e" : slider.cAccent }
                GradientStop { position: 1.0; color: slider.boosted ? "#ffc1b8" : slider.cAccentHi }
            }
        }

        Repeater {
            model: slider.showTicks ? 11 : 0
            delegate: Rectangle {
                required property int index
                x: index * (track.width - 1) / 10
                y: 13
                width: 1
                height: index % 5 === 0 ? 4 : 2
                color: (index / 10.0) <= slider.ratio ? slider.cAccent : "#6b5838"
                opacity: index % 5 === 0 ? 0.85 : 0.62
            }
        }

        // Golden glow dot under the thumb
        Rectangle {
            width: 18
            height: 18
            radius: 9
            anchors.verticalCenter: thumb.verticalCenter
            x: thumb.x + thumb.width / 2 - width / 2
            color: slider.boosted ? "#26ef7480" : "#22c8955a"
            opacity: slider.dragging ? 0.95 : (trackMouse.containsMouse ? 0.65 : 0.35)
            Behavior on opacity { NumberAnimation { duration: 160 } }
        }

        Rectangle {
            id: thumb
            width: 11
            height: 11
            radius: 2
            y: rail.y + rail.height / 2 - height / 2
            x: (track.width - width) * slider.ratio
            rotation: 45
            color: slider.boosted ? "#ffe0d8" : "#fff6df"
            border.width: 2
            border.color: slider.boosted ? slider.cDanger : slider.cAccent
            scale: slider.dragging ? 1.16 : (trackMouse.containsMouse ? 1.07 : 1.0)
            Behavior on x {
                enabled: !slider.dragging
                NumberAnimation { duration: 190; easing.type: Easing.OutCubic }
            }
            Behavior on scale {
                NumberAnimation { duration: 160; easing.type: Easing.OutBack; easing.overshoot: 2.1 }
            }
            Behavior on border.color { ColorAnimation { duration: 160 } }
        }

        MouseArea {
            id: trackMouse
            anchors.fill: parent
            anchors.topMargin: -6
            anchors.bottomMargin: -6
            enabled: slider.available
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onPressed: (mouse) => {
                slider.dragging = true
                slider.localValue = slider.valueAt(mouse.x, track.width)
                slider.moved(slider.localValue)
            }
            onPositionChanged: (mouse) => {
                if (!pressed) return
                const v = slider.valueAt(mouse.x, track.width)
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
            onCanceled: slider.dragging = false
        }

        WheelHandler {
            enabled: slider.available
            acceptedModifiers: Qt.NoModifier
            onWheel: (event) => {
                const dir = event.angleDelta.y >= 0 ? 1 : -1
                const nv = slider.clampValue(slider.shown + 5 * dir)
                slider.dragging = false
                slider.committed(nv)
            }
        }
    }
}
