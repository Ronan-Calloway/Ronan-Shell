pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts

// Thick pill slider with icon inside the left end of the pill bar (ricing style).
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
    property color cArcane: "#c9944a"
    property color cDanger: "#d46a5f"
    property color cInk: "#1c1509"
    property color cText: "#f5f1e6"
    property color cSub: "#c4bba8"
    property color cTrack: "#242019"
    property color cBorder: "#383024"
    property color cCardHover: "#2e2820"
    property string fontFamily: "JetBrainsMono Nerd Font Mono"
    property string labelFont: "Adwaita Sans, Noto Sans"

    signal moved(real v)
    signal committed(real v)
    signal iconClicked()
    signal expandClicked()

    readonly property real shown: dragging ? localValue : value
    readonly property real ratio: Math.max(0, Math.min(1, (shown - from) / Math.max(1, to - from)))

    implicitHeight: 36
    implicitWidth: 320
    opacity: available ? 1 : 0.45

    function clampValue(v) {
        const stepped = Math.round(v / step) * step
        return Math.max(from, Math.min(to, stepped))
    }

    function valueAt(mx, trackWidth) {
        const pad = 18
        const usable = Math.max(1, trackWidth - pad)
        const r = Math.max(0, Math.min(1, (mx - pad * 0.5) / usable))
        return clampValue(from + r * (to - from))
    }

    RowLayout {
        anchors.fill: parent
        spacing: 8

        // Pill track with icon inside the filled bar
        Item {
            id: trackWrap
            Layout.fillWidth: true
            Layout.preferredHeight: 36
            Layout.alignment: Qt.AlignVCenter

            Rectangle {
                id: trackBg
                anchors.fill: parent
                radius: 18
                color: slider.cTrack
                border.width: 1
                border.color: slider.cBorder
                clip: true

                // Filled pill bar
                Rectangle {
                    id: fillBar
                    anchors.left: parent.left
                    anchors.top: parent.top
                    anchors.bottom: parent.bottom
                    width: Math.max(36, parent.width * slider.ratio)
                    radius: 18
                    color: slider.muted ? slider.cDanger : (slider.boosted ? slider.cAccentHi : slider.cAccent)
                    Behavior on color { ColorAnimation { duration: 150 } }
                    Behavior on width {
                        enabled: !slider.dragging
                        NumberAnimation { duration: 140; easing.type: Easing.OutCubic }
                    }
                }

                // Icon inside left end of pill
                Rectangle {
                    id: iconHit
                    anchors.left: parent.left
                    anchors.verticalCenter: parent.verticalCenter
                    width: 36
                    height: 36
                    radius: 18
                    color: iconMouse.containsMouse && slider.interactiveIcon ? Qt.rgba(0, 0, 0, 0.14) : "transparent"
                    z: 2

                    Text {
                        anchors.centerIn: parent
                        text: slider.icon
                        color: slider.cInk
                        font.family: slider.fontFamily
                        font.pixelSize: 15
                    }

                    MouseArea {
                        id: iconMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        enabled: slider.interactiveIcon && slider.available
                        cursorShape: Qt.PointingHandCursor
                        onClicked: (mouse) => {
                            mouse.accepted = true
                            slider.iconClicked()
                        }
                    }
                }

                // Drag area for the rest of the pill
                MouseArea {
                    id: trackMouse
                    anchors.fill: parent
                    anchors.leftMargin: slider.interactiveIcon ? 34 : 0
                    hoverEnabled: true
                    enabled: slider.available
                    cursorShape: Qt.PointingHandCursor
                    onPressed: (mouse) => {
                        slider.dragging = true
                        const v = slider.valueAt(mouse.x + (slider.interactiveIcon ? 34 : 0), trackBg.width)
                        slider.localValue = v
                        slider.moved(v)
                    }
                    onPositionChanged: (mouse) => {
                        if (!slider.dragging)
                            return
                        const v = slider.valueAt(mouse.x + (slider.interactiveIcon ? 34 : 0), trackBg.width)
                        slider.localValue = v
                        slider.moved(v)
                    }
                    onReleased: {
                        if (!slider.dragging)
                            return
                        slider.dragging = false
                        slider.committed(slider.localValue)
                    }
                    onCanceled: {
                        slider.dragging = false
                    }
                }
            }
        }

        // Percentage readout
        Text {
            Layout.preferredWidth: 38
            Layout.alignment: Qt.AlignVCenter
            horizontalAlignment: Text.AlignRight
            text: slider.muted ? "Mute" : Math.round(slider.shown) + "%"
            color: slider.muted ? slider.cDanger : (slider.boosted ? slider.cAccentHi : slider.cSub)
            font.family: slider.labelFont
            font.pixelSize: 11
            font.bold: true
        }

        // Optional expand chevron
        Rectangle {
            visible: slider.showExpand
            Layout.preferredWidth: 24
            Layout.preferredHeight: 24
            Layout.alignment: Qt.AlignVCenter
            radius: 12
            color: expMouse.containsMouse ? slider.cCardHover : "transparent"

            Text {
                anchors.centerIn: parent
                text: "⌄"
                color: expMouse.containsMouse ? slider.cAccentHi : slider.cSub
                font.family: slider.labelFont
                font.pixelSize: 14
                font.bold: true
            }

            MouseArea {
                id: expMouse
                anchors.fill: parent
                hoverEnabled: true
                enabled: slider.showExpand && slider.available
                cursorShape: Qt.PointingHandCursor
                onClicked: slider.expandClicked()
            }
        }
    }
}
