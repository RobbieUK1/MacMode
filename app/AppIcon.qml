pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls

Item {
    id: tile
    property color backgroundTint: "#101114"
    property color foreground: "#d6d8de"
    property color accent: "#b5bdc9"
    property color muted: "#666c77"
    property color warning: "#b9ab88"
    property string appId: ""
    property string title: ""
    property url iconSource: ""
    property string fallback: "?"
    property bool pinned: false
    property bool focused: false
    property int windowCount: 0
    property bool minimized: false
    property bool showLabel: false
    property bool draggable: appId !== ""
    readonly property bool hovered: mouse.containsMouse
    signal activated(int button)
    signal contextRequested()
    signal dragBegan()
    signal dragEnded()
    signal dragMoved(real sceneX, real sceneY)
    implicitWidth: showLabel ? 104 : 54
    implicitHeight: showLabel ? 94 : 60
    Rectangle {
        anchors.fill: parent
        anchors.margins: 2
        radius: 12
        color: Qt.rgba(tile.accent.r, tile.accent.g, tile.accent.b, tile.hovered ? 0.22 : (tile.focused ? 0.14 : 0))
        border.width: tile.focused ? 1 : 0
        border.color: Qt.rgba(tile.accent.r, tile.accent.g, tile.accent.b, 0.65)
    }
    Image {
        id: icon
        anchors.horizontalCenter: parent.horizontalCenter
        y: tile.showLabel ? 10 : 8
        width: tile.showLabel ? 40 : 36
        height: width
        source: tile.iconSource
        sourceSize.width: 64
        sourceSize.height: 64
        fillMode: Image.PreserveAspectFit
        opacity: tile.pinned && tile.windowCount === 0 ? 0.65 : 1
        scale: tile.hovered ? 1.12 : 1
        Behavior on scale { NumberAnimation { duration: 100 } }
    }
    Text {
        anchors.centerIn: icon
        visible: icon.status !== Image.Ready
        text: tile.fallback
        font.pixelSize: 24
        color: tile.foreground
    }
    Row {
        anchors.horizontalCenter: parent.horizontalCenter
        y: 50
        spacing: 3
        visible: !tile.showLabel
        Repeater {
            model: Math.min(tile.windowCount, 3)
            Rectangle {
                width: 4; height: 4; radius: 2
                color: tile.minimized ? tile.warning : (tile.focused ? tile.accent : tile.muted)
            }
        }
    }
    Text {
        visible: tile.showLabel
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; bottomMargin: 8 }
        text: tile.title
        color: tile.foreground
        font.pixelSize: 12
        horizontalAlignment: Text.AlignHCenter
        elide: Text.ElideRight
        maximumLineCount: 2
        wrapMode: Text.Wrap
    }
    ToolTip {
        parent: tile
        visible: mouse.containsMouse && !mouse.pressed && !mouse.drag.active
        delay: 550
        text: tile.title
        popupType: Popup.Window
        palette.window: tile.backgroundTint
        palette.toolTipBase: tile.backgroundTint
        palette.toolTipText: tile.foreground
        x: (tile.width - width) / 2
        y: -implicitHeight - 10
    }
    Item {
        id: proxy
        x: tile.width / 2
        y: tile.height / 2
        width: 1; height: 1
        Drag.active: mouse.drag.active && tile.draggable
        Drag.dragType: Drag.Internal
        Drag.source: tile
        Drag.mimeData: ({"application/x-macmode-app": tile.appId, "text/plain": tile.appId})
        Drag.supportedActions: Qt.CopyAction | Qt.MoveAction
        Drag.proposedAction: tile.pinned ? Qt.MoveAction : Qt.CopyAction
        Drag.imageSource: tile.iconSource
        Drag.hotSpot.x: 0
        Drag.hotSpot.y: 0
    }
    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        preventStealing: true
        acceptedButtons: Qt.LeftButton | Qt.MiddleButton | Qt.RightButton
        drag.target: tile.draggable ? proxy : null
        drag.threshold: 10
        drag.smoothed: false
        onClicked: function(event) {
            if (event.button === Qt.RightButton) tile.contextRequested()
            else tile.activated(event.button)
        }
        drag.onActiveChanged: { if (drag.active) tile.dragBegan() }
        onPositionChanged: function(event) {
            if (drag.active) {
                const point = mouse.mapToItem(null, event.x, event.y)
                tile.dragMoved(point.x, point.y)
            }
        }
        onReleased: {
            if (drag.active) {
                proxy.Drag.drop()
                tile.dragEnded()
            }
            proxy.x = tile.width / 2
            proxy.y = tile.height / 2
        }
        onCanceled: { tile.dragEnded(); proxy.x = tile.width / 2; proxy.y = tile.height / 2 }
    }
}
