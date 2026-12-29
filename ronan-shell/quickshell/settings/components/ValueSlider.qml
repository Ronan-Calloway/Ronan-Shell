import QtQuick
import QtQuick.Layouts

RowLayout {
    id: sl
    property real minimumValue: 0
    property real maximumValue: 100
    property real stepSize: 1
    property real value: 50
    property int decimals: 0
    property string unit: ""
    property color accentColor: "#f5bf56"
    property color trackColor: "#26ffffff"
    property color pillColor: "#1dffffff"
    property color textColor: "#f5f1e6"
    property string fontFamily: "Departure Mono"
    property real trackWidth: 160
    signal committed(real val)

    property real liveValue: value
    property bool dragging: false
    onValueChanged: {
        if (!dragging) liveValue = value
    }

    function snap(v) {
        const clamped = Math.max(minimumValue, Math.min(maximumValue, v))
        if (stepSize <= 0) return clamped
        const stepped = Math.round((clamped - minimumValue) / stepSize) * stepSize + minimumValue
        return Math.max(minimumValue, Math.min(maximumValue, Number(stepped.toFixed(decimals))))
    }

    spacing: 10

    Item {
        id: trackWrap
        Layout.preferredWidth: sl.trackWidth
        Layout.preferredHeight: 24

        readonly property real ratio: (sl.maximumValue > sl.minimumValue)
            ? Math.max(0, Math.min(1, (sl.liveValue - sl.minimumValue) / (sl.maximumValue - sl.minimumValue)))
            : 0

        Rectangle {
            id: rail
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            height: 6
            radius: 3
            color: sl.trackColor

            Rectangle {
                anchors.left: parent.left
                anchors.top: parent.top
                anchors.bottom: parent.bottom
                width: Math.max(6, rail.width * trackWrap.ratio)
                radius: 3
                color: sl.accentColor
                Behavior on color { ColorAnimation { duration: 180 } }
            }
        }

        Rectangle {
            id: thumb
            width: 16
            height: 16
            radius: 8
            anchors.verticalCenter: parent.verticalCenter
            x: Math.max(0, Math.min(trackWrap.width - width, trackWrap.ratio * (trackWrap.width - width)))
            color: sl.accentColor
            border.width: 2
            border.color: "#f5f1e6"
            scale: (ma.pressed || ma.containsMouse) ? 1.16 : 1.0
            Behavior on scale { NumberAnimation { duration: 110; easing.type: Easing.OutCubic } }
            Behavior on color { ColorAnimation { duration: 180 } }
        }

        MouseArea {
            id: ma
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            function updateFromX(px) {
                const usable = Math.max(1, trackWrap.width - thumb.width)
                const r = Math.max(0, Math.min(1, (px - thumb.width * 0.5) / usable))
                sl.liveValue = sl.snap(sl.minimumValue + r * (sl.maximumValue - sl.minimumValue))
            }
            onPressed: (mouse) => {
                sl.dragging = true
                updateFromX(mouse.x)
            }
            onPositionChanged: (mouse) => {
                if (pressed) updateFromX(mouse.x)
            }
            onReleased: {
                sl.dragging = false
                sl.committed(sl.liveValue)
            }
            onCanceled: {
                sl.dragging = false
                sl.liveValue = sl.value
            }
        }
    }

    Rectangle {
        Layout.preferredWidth: 56
        Layout.preferredHeight: 24
        radius: 8
        color: sl.pillColor

        Text {
            anchors.centerIn: parent
            text: (sl.decimals > 0 ? sl.liveValue.toFixed(sl.decimals) : Math.round(sl.liveValue)) + sl.unit
            color: sl.textColor
            font.family: sl.fontFamily
            font.pixelSize: 11
            font.weight: Font.Medium
        }
    }
}
