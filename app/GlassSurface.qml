pragma ComponentBehavior: Bound
import QtQuick

Rectangle {
    id: glass
    property color tint: "#101114"
    property color accent: "#b5bdc9"
    property color foreground: "#d6d8de"
    property bool lightMode: false
    property bool highlighted: false
    radius: 18
    gradient: Gradient {
        GradientStop { position: 0; color: Qt.rgba(glass.tint.r, glass.tint.g, glass.tint.b, glass.lightMode ? 0.66 : 0.54) }
        GradientStop { position: 0.5; color: Qt.rgba(glass.tint.r, glass.tint.g, glass.tint.b, glass.lightMode ? 0.48 : 0.34) }
        GradientStop { position: 1; color: Qt.rgba(glass.tint.r, glass.tint.g, glass.tint.b, glass.lightMode ? 0.64 : 0.50) }
    }
    border.width: highlighted ? 2 : 1
    border.color: Qt.rgba(accent.r, accent.g, accent.b, highlighted ? 0.95 : 0.42)
    Rectangle {
        anchors.fill: parent
        anchors.margins: 1
        radius: glass.radius - 1
        color: "transparent"
        border.width: 1
        border.color: Qt.rgba(glass.foreground.r, glass.foreground.g, glass.foreground.b, 0.10)
    }
    Rectangle {
        anchors { top: parent.top; horizontalCenter: parent.horizontalCenter; topMargin: 1 }
        width: Math.max(0, parent.width - 2 * glass.radius)
        height: 1
        color: Qt.rgba(glass.foreground.r, glass.foreground.g, glass.foreground.b, 0.22)
    }
}
