import QtQuick

Item {
    id: sw
    property bool checked: false
    property bool enabled: true
    property color accentColor: "#f5bf56"
    property color offColor: "#33ffffff"
    property color knobColor: "#f5f1e6"
    property color checkedKnobColor: "#141210"
    signal toggled(bool checked)

    implicitWidth: 44
    implicitHeight: 24
    opacity: sw.enabled ? 1.0 : 0.45

    Rectangle {
        id: track
        anchors.fill: parent
        radius: 12
        color: sw.checked ? sw.accentColor : sw.offColor
        border.width: 1
        border.color: sw.checked
            ? Qt.rgba(sw.accentColor.r, sw.accentColor.g, sw.accentColor.b, 0.9)
            : (ma.containsMouse ? Qt.rgba(1, 1, 1, 0.28) : Qt.rgba(1, 1, 1, 0.14))

        Behavior on color { ColorAnimation { duration: 180 } }
        Behavior on border.color { ColorAnimation { duration: 150 } }

        Rectangle {
            id: knob
            width: ma.pressed ? 20 : 18
            height: 18
            radius: 9
            anchors.verticalCenter: parent.verticalCenter
            x: sw.checked ? parent.width - width - 3 : 3
            color: sw.checked ? sw.checkedKnobColor : sw.knobColor

            Behavior on x { NumberAnimation { duration: 190; easing.type: Easing.OutCubic } }
            Behavior on width { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
            Behavior on color { ColorAnimation { duration: 160 } }
        }
    }

    MouseArea {
        id: ma
        anchors.fill: parent
        hoverEnabled: true
        enabled: sw.enabled
        cursorShape: sw.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
        onClicked: sw.toggled(!sw.checked)
    }
}
