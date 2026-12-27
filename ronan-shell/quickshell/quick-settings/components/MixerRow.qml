pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts

// Compact audio mixer row: title/subtitle above the minimalist slider.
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
    property string labelFont: "Adwaita Sans, Noto Sans"
    property color cAccent: "#f5bf56"
    property color cAccentHi: "#ffe084"
    property color cArcane: "#c9944a"
    property color cDanger: "#ef7480"
    property color cText: "#f5f1e6"
    property color cSub: "#c4bba8"
    property color cInk: "#141210"
    property color cCard: "#2a251e"
    property color cCardHover: "#2e2921"
    property color cBorder: "#3d3327"

    signal moved(real v)
    signal committed(real v)
    signal muteToggled()

    spacing: 2

    RowLayout {
        Layout.fillWidth: true
        spacing: 7

        Rectangle {
            Layout.preferredWidth: 6
            Layout.preferredHeight: 6
            radius: 3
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
            font.family: row.labelFont
            font.pixelSize: 12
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
        font.family: row.labelFont
        font.pixelSize: 10
        opacity: 0.85
    }

    PillSlider {
        Layout.fillWidth: true
        Layout.preferredHeight: 38
        icon: row.icon
        from: row.from
        to: row.to
        value: row.value
        muted: row.muted
        boosted: row.value > 100
        interactiveIcon: true
        showTicks: false
        cAccent: row.cAccent
        cAccentHi: row.cAccentHi
        cArcane: row.cArcane
        cDanger: row.cDanger
        cText: row.cText
        cSub: row.cSub
        cInk: row.cInk
        cTrack: row.cCard
        cCardHover: row.cCardHover
        cBorder: row.cBorder
        fontFamily: row.fontFamily
        labelFont: row.labelFont
        onMoved: (v) => row.moved(v)
        onCommitted: (v) => row.committed(v)
        onIconClicked: row.muteToggled()
    }
}
