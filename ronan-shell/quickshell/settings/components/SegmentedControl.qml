import QtQuick

Rectangle {
    id: seg
    property var options: []   // [{ value: ..., label: "..." }]
    property var currentValue: ""
    property color bgColor: "#22ffffff"
    property color borderColor: "#26ffffff"
    property color activeColor: "#f5bf56"
    property color activeTextColor: "#141210"
    property color textColor: "#c4bba8"
    property string fontFamily: "Departure Mono"
    property int fontSize: 11
    signal selected(var value)

    implicitHeight: 30
    implicitWidth: optRow.implicitWidth + 6
    radius: 10
    color: seg.bgColor
    border.width: 1
    border.color: seg.borderColor

    Row {
        id: optRow
        anchors.centerIn: parent
        spacing: 2

        Repeater {
            model: seg.options
            delegate: Rectangle {
                required property var modelData
                readonly property bool isActive: String(modelData.value) === String(seg.currentValue)
                width: Math.max(46, lbl.implicitWidth + 18)
                height: 24
                radius: 8
                color: isActive ? seg.activeColor : (ma.containsMouse ? Qt.rgba(1, 1, 1, 0.08) : "transparent")
                scale: ma.pressed ? 0.96 : 1.0

                Behavior on color { ColorAnimation { duration: 150 } }
                Behavior on scale { NumberAnimation { duration: 90 } }

                Text {
                    id: lbl
                    anchors.centerIn: parent
                    text: modelData.label
                    color: isActive ? seg.activeTextColor : seg.textColor
                    font.family: seg.fontFamily
                    font.pixelSize: seg.fontSize
                    font.weight: isActive ? Font.Bold : Font.Normal
                }

                MouseArea {
                    id: ma
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        if (!isActive) seg.selected(modelData.value)
                    }
                }
            }
        }
    }
}
