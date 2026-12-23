pragma ComponentBehavior: Bound
import QtQuick

// Minimalist slider: thick soft track, round thumb, flat accent fill.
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
    property bool showTicks: false
    property bool dragging: false
    property real localValue: value

    property color cAccent: "#f5bf56"
    property color cAccentHi: "#ffe084"
    property color cArcane: "#b68064"
    property color cDanger: "#ef7480"
    property color cText: "#f3efe2"
    property color cSub: "#c9bda4"
    property color cTrack: "#2b231b"
    property string fontFamily: "JetBrainsMono Nerd Font Mono"
    property string labelFont: "Adwaita Sans, Noto Sans"

    signal moved(real v)
    signal committed(real v)
    signal iconClicked()
    signal expandClicked()

    readonly property real shown: dragging ? localValue : value
    readonly property real ratio: Math.max(0, Math.min(1, (shown - from) / Math.max(1, to - from)))

    implicitHeight: 38
    implicitWidth: 260
    opacity: available ? 1 : 0.42

    function clampValue(v) {
        const stepped = Math.round(v / step) * step
        return Math.max(from, Math.min(to, stepped))
    }

    function valueAt(mx, trackWidth) {
        const pad = 8
        const usable = Math.max(1, trackWidth - pad * 2)
        const r = Math.max(0, Math.min(1, (mx - pad) / usable))
        return clampValue(from + r * (to - from))
    }

    // ---- Leading icon + optional label ----
    Item {
        id: lead
        anchors.left: parent.left
        anchors.verticalCenter: parent.verticalCenter
        width: 26 + (slider.label.length > 0 ? 6 + labelTxt.implicitWidth : 0)
        height: 26

        Rectangle {
            id: iconBtn
            width: 26
            height: 26
            radius: 13
            color: iconMouse.containsMouse && slider.interactiveIcon ? "#332b21" : "transparent"
            scale: iconMouse.pressed ? 0.9 : 1.0
            Behavior on color { ColorAnimation { duration: 140 } }
            Behavior on scale { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }

            Text {
                anchors.centerIn: parent
                text: slider.icon
                color: slider.muted ? slider.cDanger : (iconMouse.containsMouse && slider.interactiveIcon ? slider.cAccentHi : slider.cText)
                font.family: slider.fontFamily
                font.pixelSize: 14
                Behavior on color { ColorAnimation { duration: 150 } }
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
            anchors.leftMargin: 4
            anchors.verticalCenter: parent.verticalCenter
            text: slider.label
            color: slider.cSub
            font.family: slider.labelFont
            font.pixelSize: 11
            font.bold: true
        }
    }

    // ---- Expand button (optional) ----
    Rectangle {
        id: expandBtn
        visible: slider.showExpand
        width: 22
        height: 22
        radius: 11
        anchors.verticalCenter: parent.verticalCenter
        anchors.right: parent.right
        color: expandMouse.containsMouse ? "#332b21" : "transparent"
        scale: expandMouse.pressed ? 0.88 : 1.0
        Behavior on color { ColorAnimation { duration: 140 } }
        Behavior on scale { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }

        Text {
            anchors.centerIn: parent
            anchors.verticalCenterOffset: -1
            text: "›"
            color: expandMouse.containsMouse ? slider.cAccentHi : slider.cSub
            font.family: slider.labelFont
            font.pixelSize: 14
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
        anchors.rightMargin: 4
        width: 38
        horizontalAlignment: Text.AlignRight
        text: Math.round(slider.shown) + "%"
        color: slider.boosted || slider.muted ? slider.cDanger : slider.cText
        font.family: slider.labelFont
        font.pixelSize: 11
        font.bold: slider.boosted || slider.muted
        Behavior on color { ColorAnimation { duration: 150 } }
    }

    // ---- Thick track + round thumb ----
    Item {
        id: track
        anchors.left: lead.right
        anchors.leftMargin: 6
        anchors.right: pctLabel.left
        anchors.rightMargin: 6
        anchors.verticalCenter: parent.verticalCenter
        height: 26

        Rectangle {
            id: rail
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            height: 6
            radius: 3
            color: slider.cTrack
        }

        Rectangle {
            id: fill
            x: 0
            anchors.verticalCenter: parent.verticalCenter
            height: rail.height
            radius: 3
            width: Math.max(height, thumb.x + thumb.width / 2)
            color: slider.boosted ? slider.cDanger : slider.cAccent
            Behavior on color { ColorAnimation { duration: 160 } }
        }

        Rectangle {
            id: thumb
            width: 16
            height: 16
            radius: 8
            anchors.verticalCenter: parent.verticalCenter
            x: (track.width - width) * slider.ratio
            color: slider.boosted ? "#ffe0d8" : "#f3efe2"
            border.width: 2
            border.color: slider.boosted ? slider.cDanger : slider.cAccent
            scale: slider.dragging ? 1.25 : (trackMouse.containsMouse ? 1.1 : 1.0)
            Behavior on x {
                enabled: !slider.dragging
                NumberAnimation { duration: 180; easing.type: Easing.OutCubic }
            }
            Behavior on scale {
                NumberAnimation { duration: 150; easing.type: Easing.OutCubic }
            }
            Behavior on border.color { ColorAnimation { duration: 150 } }
        }

        MouseArea {
            id: trackMouse
            anchors.fill: parent
            anchors.topMargin: -4
            anchors.bottomMargin: -4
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
