import QtQuick

Rectangle {
    id: btn
    property string text: ""
    property string icon: ""
    property string variant: "default" // default | primary | danger | ghost
    property bool enabled: true
    property color accentColor: "#f5bf56"
    property color accentTextColor: "#141210"
    property color surfaceColor: "#24ffffff"
    property color textColor: "#f5f1e6"
    property color borderColor: "#2dffffff"
    property color dangerColor: "#e05a58"
    property string fontFamily: "Departure Mono"
    property int fontSize: 11
    property int hPad: 14
    property int btnHeight: 32
    signal clicked()

    implicitWidth: Math.max(btnHeight, contentRow.implicitWidth + hPad * 2)
    implicitHeight: btnHeight
    radius: 10
    opacity: btn.enabled ? 1.0 : 0.45
    scale: (btn.enabled && ma.pressed) ? 0.96 : 1.0

    color: {
        if (variant === "primary") {
            return ma.containsMouse ? Qt.lighter(accentColor, 1.1) : accentColor
        }
        if (variant === "danger") {
            return ma.containsMouse
                ? Qt.rgba(dangerColor.r, dangerColor.g, dangerColor.b, 0.30)
                : Qt.rgba(dangerColor.r, dangerColor.g, dangerColor.b, 0.16)
        }
        if (variant === "ghost") {
            return ma.containsMouse ? Qt.rgba(1, 1, 1, 0.10) : "transparent"
        }
        return ma.containsMouse ? Qt.rgba(1, 1, 1, 0.14) : surfaceColor
    }
    border.width: variant === "ghost" ? 0 : 1
    border.color: {
        if (variant === "primary") return Qt.rgba(accentColor.r, accentColor.g, accentColor.b, 0.9)
        if (variant === "danger") return Qt.rgba(dangerColor.r, dangerColor.g, dangerColor.b, 0.52)
        return ma.containsMouse ? Qt.rgba(accentColor.r, accentColor.g, accentColor.b, 0.48) : borderColor
    }

    Behavior on color { ColorAnimation { duration: 140 } }
    Behavior on border.color { ColorAnimation { duration: 140 } }
    Behavior on scale { NumberAnimation { duration: 90; easing.type: Easing.OutCubic } }

    Row {
        id: contentRow
        anchors.centerIn: parent
        spacing: 6

        Text {
            visible: btn.icon.length > 0
            text: btn.icon
            anchors.verticalCenter: parent.verticalCenter
            color: variant === "primary" ? btn.accentTextColor : (variant === "danger" ? btn.dangerColor : btn.textColor)
            font.family: "JetBrainsMono Nerd Font"
            font.pixelSize: btn.fontSize + 2
        }

        Text {
            visible: btn.text.length > 0
            text: btn.text
            anchors.verticalCenter: parent.verticalCenter
            color: variant === "primary" ? btn.accentTextColor : (variant === "danger" ? btn.dangerColor : btn.textColor)
            font.family: btn.fontFamily
            font.pixelSize: btn.fontSize
            font.weight: variant === "primary" ? Font.Bold : Font.Medium
        }
    }

    MouseArea {
        id: ma
        anchors.fill: parent
        hoverEnabled: true
        enabled: btn.enabled
        cursorShape: btn.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
        onClicked: btn.clicked()
    }
}
