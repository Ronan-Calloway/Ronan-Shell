pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts

// Compact audio mixer row: title/subtitle above the Golden Glass line slider.
ColumnLayout {
    id: row

    property string title: ""
    property string subtitle: ""
    property string icon: "󰕾"
    property real value: 100
    property real from: 0
    property real to: 200
    property bool muted: false
    property string fontFamily: "JetBrainsMono Nerd Font Mono"
    property color cAccent: "#e9c170"
    property color cAccentHi: "#ffe5a3"
    property color cArcane: "#c8955a"
    property color cDanger: "#ef7480"
    property color cText: "#f3efe2"
    property color cSub: "#cbbd9f"

    signal moved(real v)
    signal committed(real v)
    signal muteToggled()

    spacing: 1

    RowLayout {
        Layout.fillWidth: true
        spacing: 5

        Rectangle {
            Layout.preferredWidth: 4
            Layout.preferredHeight: 4
            rotation: 45
            Layout.alignment: Qt.AlignVCenter
            color: row.muted ? row.cDanger : row.cAccent
            opacity: 0.9
        }
        Text {
            Layout.fillWidth: true
            text: row.title
            elide: Text.ElideRight
            maximumLineCount: 1
            color: row.cText
            font.family: row.fontFamily
            font.pixelSize: 10
            font.bold: true
        }
    }
    Text {
        Layout.fillWidth: true
        visible: row.subtitle.length > 0 && row.subtitle !== row.title
        text: row.subtitle
        elide: Text.ElideRight
        maximumLineCount: 1
        color: row.cSub
        font.family: row.fontFamily
        font.pixelSize: 8
        opacity: 0.85
    }

    PillSlider {
        Layout.fillWidth: true
        Layout.preferredHeight: 34
        icon: row.icon
        from: row.from
        to: row.to
        value: row.value
        muted: row.muted
        boosted: row.value > 100
        interactiveIcon: true
        showTicks: true
        cAccent: row.cAccent
        cAccentHi: row.cAccentHi
        cArcane: row.cArcane
        cDanger: row.cDanger
        cText: row.cText
        cSub: row.cSub
        fontFamily: row.fontFamily
        onMoved: (v) => row.moved(v)
        onCommitted: (v) => row.committed(v)
        onIconClicked: row.muteToggled()
    }
}
