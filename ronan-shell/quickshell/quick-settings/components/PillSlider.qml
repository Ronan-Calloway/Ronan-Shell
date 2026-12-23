pragma ComponentBehavior: Bound
import QtQuick

// Runic line slider: hairline rail, diamond handle, tick marks and gold fill.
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

    property color cAccent: "#f5bf56"
    property color cAccentHi: "#ffe084"
    property color cDanger: "#d46a5f"
    property color cText: "#f3efe2"
    property color cSub: "#c9bda4"
    property color cTrack: "#241d15"
    property string fontFamily: "JetBrainsMono Nerd Font Mono"

    signal moved(real v)
    signal committed(real v)
    signal iconClicked()
    signal expandClicked()

    readonly property real shown: dragging ? localValue : value
    readonly property real ratio: Math.max(0, Math.min(1, (shown - from) / Math.max(1, to - from)))

    implicitHeight: 46
    implicitWidth: 300
    opacity: available ? 1 : 0.42

    function clampValue(v) {
        const stepped = Math.round(v / step) * step
        return Math.max(from, Math.min(to, stepped))
    }

    function valueAt(mx, trackWidth) {
        const pad = 6.5
        const usable = Math.max(1, trackWidth - pad * 2)
        const r = Math.max(0, Math.min(1, (mx - pad) / usable))
        return clampValue(from + r * (to - from))
    }

    // ---- Leading icon + optional label ----
    Item {
        id: lead
        anchors.left: parent.left
        anchors.verticalCenter: parent.verticalCenter
        width: 28 + (slider.label.length > 0 ? 8 + labelTxt.implicitWidth : 0)
        height: 28

        Rectangle {
            id: iconBtn
            width: 28
            height: 28
            radius: 8
            color: iconMouse.containsMouse && slider.interactiveIcon ? "#2c2418" : "#19140f"
            border.width: 1
            border.color: iconMouse.containsMouse && slider.interactiveIcon ? "#99f5bf56" : "#433526"
            scale: iconMouse.pressed ? 0.9 : 1.0
            Behavior on color { ColorAnimation { duration: 140 } }
            Behavior on border.color { ColorAnimation { duration: 140 } }
            Behavior on scale { NumberAnimation { duration: 180; easing.type: Easing.OutBack; easing.overshoot: 2.0 } }

            Text {
                anchors.centerIn: parent
                text: slider.icon
                color: slider.muted ? slider.cDanger : (iconMouse.containsMouse && slider.interactiveIcon ? slider.cAccentHi : slider.cText)
                font.family: slider.fontFamily
                font.pixelSize: 15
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
            anchors.leftMargin: 8
            anchors.verticalCenter: parent.verticalCenter
            text: slider.label
            color: slider.cSub
            font.family: slider.fontFamily
            font.pixelSize: 9
            font.bold: true
            font.letterSpacing: 1.4
        }
    }

    // ---- Expand button (optional) ----
    Rectangle {
        id: expandBtn
        visible: slider.showExpand
        width: 24
        height: 24
        radius: 8
        anchors.verticalCenter: parent.verticalCenter
        anchors.right: parent.right
        color: expandMouse.containsMouse ? "#2c2418" : "#19140f"
        border.width: 1
        border.color: expandMouse.containsMouse ? "#99f5bf56" : "#433526"
        scale: expandMouse.pressed ? 0.88 : 1.0
        Behavior on color { ColorAnimation { duration: 140 } }
        Behavior on border.color { ColorAnimation { duration: 140 } }
        Behavior on scale { NumberAnimation { duration: 180; easing.type: Easing.OutBack; easing.overshoot: 2.1 } }

        Text {
            anchors.centerIn: parent
            text: "›"
            color: expandMouse.containsMouse ? slider.cAccentHi : slider.cSub
            font.family: slider.fontFamily
            font.pixelSize: 15
            font.bold: true
            anchors.verticalCenterOffset: -1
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
        anchors.rightMargin: 8
        width: 40
        horizontalAlignment: Text.AlignRight
        text: Math.round(slider.shown) + "%"
        color: slider.boosted || slider.muted ? slider.cDanger : slider.cText
        font.family: slider.fontFamily
        font.pixelSize: 11
        font.bold: slider.boosted || slider.muted
        Behavior on color { ColorAnimation { duration: 160 } }
    }

    // ---- Hairline track + ticks + diamond thumb ----
    Item {
        id: track
        anchors.left: lead.right
        anchors.leftMargin: 10
        anchors.right: pctLabel.left
        anchors.rightMargin: 8
        anchors.verticalCenter: parent.verticalCenter
        height: 30

        Rectangle {
            id: rail
            anchors.left: parent.left
            anchors.right: parent.right
            y: 7
            height: 5
            radius: 2.5
            color: slider.cTrack
            border.width: 1
            border.color: "#3c3022"
        }

        Rectangle {
            id: fill
            x: 0
            y: rail.y
            height: rail.height
            radius: 2.5
            width: Math.max(0, thumb.x + thumb.width / 2)
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0.0; color: slider.boosted ? slider.cDanger : slider.cAccent }
                GradientStop { position: 1.0; color: slider.boosted ? "#ff9d8e" : slider.cAccentHi }
            }
        }

        Repeater {
            model: slider.showTicks ? 11 : 0
            delegate: Rectangle {
                required property int index
                x: index * (track.width - 1) / 10
                y: 19
                width: 1
                height: index % 5 === 0 ? 5 : 3
                color: (index / 10.0) <= slider.ratio ? slider.cAccent : "#5c4b37"
                opacity: 0.72
            }
        }

        Rectangle {
            id: thumb
            width: 13
            height: 13
            radius: 2
            y: rail.y + rail.height / 2 - height / 2
            x: (track.width - width) * slider.ratio
            rotation: 45
            color: slider.boosted ? "#ffe4da" : "#fff5d8"
            border.width: 2
            border.color: slider.boosted ? slider.cDanger : slider.cAccent
            scale: slider.dragging ? 1.16 : (trackMouse.containsMouse ? 1.07 : 1.0)
            Behavior on x {
                enabled: !slider.dragging
                NumberAnimation { duration: 220; easing.type: Easing.OutCubic }
            }
            Behavior on scale {
                NumberAnimation { duration: 170; easing.type: Easing.OutBack; easing.overshoot: 2.1 }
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
