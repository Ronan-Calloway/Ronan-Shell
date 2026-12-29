import QtQuick

Rectangle {
    id: badge
    property string text: ""
    property string variant: "neutral" // ok | warn | danger | accent | neutral
    property color okColor: "#88c9a1"
    property color warnColor: "#f5bf56"
    property color dangerColor: "#e05a58"
    property color accentColor: "#f5bf56"
    property color textColor: "#c4bba8"
    property string fontFamily: "Departure Mono"

    readonly property color tone: {
        if (variant === "ok") return okColor
        if (variant === "warn") return warnColor
        if (variant === "danger") return dangerColor
        if (variant === "accent") return accentColor
        return textColor
    }

    implicitWidth: Math.max(44, lbl.implicitWidth + 16)
    implicitHeight: 22
    radius: 11
    color: Qt.rgba(tone.r, tone.g, tone.b, 0.16)
    border.width: 1
    border.color: Qt.rgba(tone.r, tone.g, tone.b, 0.42)

    Text {
        id: lbl
        anchors.centerIn: parent
        text: badge.text
        color: badge.tone
        font.family: badge.fontFamily
        font.pixelSize: 10
        font.weight: Font.Bold
    }
}
