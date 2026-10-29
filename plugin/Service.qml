import QtQuick
import Quickshell

Item {
    property var shell: null
    Component.onCompleted: {
        const path = decodeURIComponent(Qt.resolvedUrl("../scripts/start.sh").toString().replace("file://", ""))
        Quickshell.execDetached(["bash", path])
    }
}
