import QtQuick
import Quickshell
import qs.Ui

BarWidget {
    id: root
    moduleName: "io.github.robbieuk1.macmode"
    implicitWidth: button.implicitWidth
    implicitHeight: button.implicitHeight
    WidgetButton {
        id: button
        bar: root.bar
        text: "▣"
        onPressed: {
            const controller = decodeURIComponent(Qt.resolvedUrl("../app/controller.py").toString().replace("file://", ""))
            Quickshell.execDetached(["python3", controller, "toggle"])
        }
    }
}
