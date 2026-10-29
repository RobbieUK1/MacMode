pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell
import Quickshell.Io
import Quickshell.Wayland

ShellRoot {
    id: root
    property var desktop: ({monitors: {}, pins: []})
    readonly property var theme: root.desktop.theme || ({})
    readonly property color backgroundColor: theme.background || "#101114"
    readonly property color foregroundColor: theme.foreground || "#d6d8de"
    readonly property color accentColor: theme.accent || "#b5bdc9"
    readonly property color mutedColor: theme.muted || "#666c77"
    readonly property color warningColor: theme.yellow || "#b9ab88"
    readonly property bool lightMode: theme.mode === "light"
    function alpha(c, opacity) {
        if (typeof c === "string") c = Qt.color(c)
        return Qt.rgba(c.r, c.g, c.b, opacity)
    }
    property string lastPayload: ""
    property string pendingPayload: ""
    property string drawerMonitor: ""
    property bool dragging: false
    property int menusOpen: 0
    property point dragPoint: Qt.point(0, 0)
    property url dragIcon: ""
    property string dragMonitor: ""
    property string controller: decodeURIComponent(Qt.resolvedUrl("controller.py").toString().replace("file://", ""))
    readonly property var applications: DesktopEntries.applications.values
    function receive(payload) {
        if (root.dragging || root.menusOpen > 0) { root.pendingPayload = payload; return }
        if (payload === root.lastPayload) return
        try { root.desktop = JSON.parse(payload); root.lastPayload = payload }
        catch (error) { console.warn(error) }
    }
    function endDrag() {
        root.dragging = false
        if (root.pendingPayload) { root.receive(root.pendingPayload); root.pendingPayload = "" }
    }
    function act(action, argument) {
        Quickshell.execDetached(["python3", root.controller, action, argument || ""])
    }
    function entryFor(name) {
        if (!name) return null
        const direct = DesktopEntries.heuristicLookup(name)
        if (direct) return direct
        const lower = name.toLowerCase()
        for (let i = 0; i < root.applications.length; ++i) {
            const entry = root.applications[i]
            if (entry.startupClass.toLowerCase() === lower) return entry
        }
        return null
    }
    function iconUrl(name) {
        if (name && name.startsWith("/")) return "file://" + name
        return Quickshell.iconPath(name || "application-x-executable", "application-x-executable")
    }
    function pin(id, before) {
        if (!id || id === before || !DesktopEntries.byId(id)) return
        root.act("pin", JSON.stringify({id: id, before: before || ""}))
    }
    function unpin(id) { root.act("unpin", JSON.stringify({id: id})) }
    function appFromDrop(event) {
        if (event.source && event.source.appId && DesktopEntries.byId(event.source.appId))
            return event.source.appId
        if (event.formats.indexOf("application/x-macmode-app") !== -1) {
            const id = event.getDataAsString("application/x-macmode-app")
            if (DesktopEntries.byId(id)) return id
        }
        const urls = event.urls || []
        for (let i = 0; i < urls.length; ++i) {
            let path = decodeURIComponent(urls[i].toString())
            if (!path.endsWith(".desktop")) continue
            const segment = path.indexOf("/applications/")
            const id = (segment >= 0 ? path.substring(segment + 14).replace(/\//g, "-")
                                     : path.substring(path.lastIndexOf("/") + 1)).replace(/\.desktop$/, "")
            const entry = DesktopEntries.byId(id)
            if (entry) return entry.id
        }
        return ""
    }
    function dockItems(info) {
        const pins = root.desktop.pins || []
        const out = []
        const grouped = {}
        for (let i = 0; i < pins.length; ++i) {
            const entry = DesktopEntries.byId(pins[i])
            const item = {id: pins[i], name: entry ? entry.name : pins[i], icon: entry ? entry.icon : "application-x-executable",
                          pinned: true, windows: []}
            out.push(item)
            grouped[pins[i]] = item
        }
        const windows = info.windows || []
        for (let j = 0; j < windows.length; ++j) {
            const window = windows[j]
            const entry = root.entryFor(window.app)
            const key = entry ? entry.id : "running:" + window.app
            if (!grouped[key]) {
                grouped[key] = {id: entry ? entry.id : "", name: entry ? entry.name : window.app,
                                icon: entry ? entry.icon : "application-x-executable", pinned: false, windows: []}
                out.push(grouped[key])
            }
            grouped[key].windows.push(window)
        }
        return out
    }
    function primary(item) {
        for (let i = 0; i < item.windows.length; ++i)
            if (item.windows[i].minimized) return item.windows[i]
        for (let j = 0; j < item.windows.length; ++j)
            if (item.windows[j].focused) return item.windows[j]
        return item.windows.length ? item.windows[0] : null
    }
    function activate(item, button) {
        const entry = DesktopEntries.byId(item.id)
        if (button === Qt.MiddleButton || !item.windows.length) { if (entry) entry.execute(); return }
        let selected = root.primary(item)
        if (selected && selected.focused && item.windows.length > 1) {
            const index = item.windows.indexOf(selected)
            selected = item.windows[(index + 1) % item.windows.length]
        }
        if (selected) root.act("focus", selected.address)
    }
    function filteredApps(query) {
        const lower = query.toLowerCase().trim()
        return root.applications.filter(function(entry) {
            return !lower || (entry.name + " " + entry.genericName + " " + entry.id).toLowerCase().indexOf(lower) >= 0
        }).sort(function(a, b) { return a.name.localeCompare(b.name) })
    }
    IpcHandler {
        target: "macmode"
        function openApps(monitor: string): void { root.drawerMonitor = monitor || root.desktop.focusedMonitor || "" }
        function closeApps(): void { root.drawerMonitor = "" }
        function status(): string {
            return JSON.stringify({applications: root.applications.length, pins: root.desktop.pins,
                                   dragging: root.dragging, drawerMonitor: root.drawerMonitor, theme: root.desktop.theme,
                                   icons: (root.desktop.pins || []).map(function(id) {
                                       const entry = DesktopEntries.byId(id)
                                       return {id: id, icon: entry ? entry.icon : "", url: root.iconUrl(entry ? entry.icon : "")}
                                   })})
        }
    }
    Process {
        id: poll
        command: ["python3", root.controller, "sync"]
        running: true
        stdout: StdioCollector { onStreamFinished: root.receive(text) }
        stderr: StdioCollector { onStreamFinished: { if (text.trim()) console.warn(text) } }
    }
    Timer { interval: 850; running: true; repeat: true; onTriggered: { if (!root.dragging && !poll.running) poll.running = true } }
    Variants {
        model: Quickshell.screens
        Scope {
            id: surface
            required property var modelData
            property var info: root.desktop.monitors[modelData.name] || ({enabled:false, windows:[]})
            PanelWindow {
                id: dock
                screen: surface.modelData
                property var items: root.dockItems(surface.info)
                readonly property bool drawerOpen: root.drawerMonitor === surface.modelData.name
                visible: surface.info.enabled && !surface.info.fullscreen
                WlrLayershell.namespace: "macmode-dock"
                WlrLayershell.keyboardFocus: drawerOpen ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
                anchors { bottom: true }
                margins { bottom: 10 }
                implicitWidth: drawerOpen ? Math.min(760, surface.modelData.width - 40) : Math.min(surface.modelData.width - 32, row.implicitWidth + 24)
                implicitHeight: drawerOpen ? Math.min(620, surface.modelData.height - 150) + 86 : 68
                exclusiveZone: 78
                color: "transparent"
                function beforeAt(x) {
                    for (let i = 0; i < appRepeater.count; ++i) {
                        const item = appRepeater.itemAt(i)
                        if (item && item.modelData.pinned && x < item.mapToItem(dropArea, item.width / 2, 0).x)
                            return item.modelData.id
                    }
                    return ""
                }
                GlassSurface {
                    anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom }
                    width: Math.min(parent.width, row.implicitWidth + 24)
                    height: 68
                    tint: root.backgroundColor
                    accent: root.accentColor
                    foreground: root.foregroundColor
                    lightMode: root.lightMode
                    highlighted: dropArea.containsDrag
                    DropArea {
                        id: dropArea
                        anchors.fill: parent
                        onEntered: function(event) { event.accepted = root.appFromDrop(event) !== "" }
                        onDropped: function(event) {
                            const id = root.appFromDrop(event)
                            if (id) {
                                root.pin(id, dock.beforeAt(event.x))
                                event.acceptProposedAction()
                                root.drawerMonitor = ""
                            }
                        }
                    }
                    Flickable {
                        anchors { fill: parent; leftMargin: 12; rightMargin: 12; topMargin: 4; bottomMargin: 4 }
                        contentWidth: row.implicitWidth
                        contentHeight: height
                        clip: true
                        flickableDirection: Flickable.HorizontalFlick
                        Row {
                            id: row
                            spacing: 4
                            AppIcon {
                                    backgroundTint: root.backgroundColor
                                    foreground: root.foregroundColor
                                    accent: root.accentColor
                                    muted: root.mutedColor
                                    warning: root.warningColor
                                title: "Apps — drag an app from the drawer to pin it"
                                iconSource: root.iconUrl("view-app-grid")
                                fallback: "▦"
                                onActivated: root.drawerMonitor = root.drawerMonitor === surface.modelData.name ? "" : surface.modelData.name
                                onContextRequested: dockMenu.popup()
                                Menu {
                                    popupType: Popup.Window
                                    palette.window: root.backgroundColor
                                    palette.base: root.backgroundColor
                                    palette.button: root.backgroundColor
                                    palette.text: root.foregroundColor
                                    palette.windowText: root.foregroundColor
                                    palette.buttonText: root.foregroundColor
                                    palette.highlight: root.accentColor
                                    palette.highlightedText: root.backgroundColor
                                    onAboutToShow: { root.menusOpen += 1 }
                                    onClosed: {
                                        root.menusOpen = Math.max(0, root.menusOpen - 1)
                                        Qt.callLater(function() { if (root.pendingPayload) { root.receive(root.pendingPayload); root.pendingPayload = "" } })
                                    }
                                    id: dockMenu
                                    MenuItem { text: "Restack windows at 75% area"; onTriggered: root.act("arrange", surface.info.workspace) }
                                    MenuItem { text: "Return to tiling"; onTriggered: root.act("toggle", surface.info.workspace) }
                                }
                            }
                            Rectangle { width: 1; height: 36; y: 12; color: root.alpha(root.foregroundColor, 0.22) }
                            Repeater {
                                id: appRepeater
                                model: dock.items
                                AppIcon {
                                    backgroundTint: root.backgroundColor
                                    foreground: root.foregroundColor
                                    accent: root.accentColor
                                    muted: root.mutedColor
                                    warning: root.warningColor
                                    id: appTile
                                    required property var modelData
                                    appId: modelData.id
                                    title: modelData.name + (modelData.windows.length ? "\n" + modelData.windows.map(function(w) { return (w.minimized ? "↓ " : "") + w.title }).join("\n") : "\nPinned app")
                                    iconSource: root.iconUrl(modelData.icon)
                                    fallback: modelData.name.substring(0, 1).toUpperCase()
                                    pinned: modelData.pinned
                                    windowCount: modelData.windows.length
                                    focused: modelData.windows.some(function(w) { return w.focused })
                                    minimized: modelData.windows.length > 0 && modelData.windows.every(function(w) { return w.minimized })
                                    onActivated: function(button) { root.activate(modelData, button) }
                                    onContextRequested: appMenu.popup()
                                    onDragBegan: { root.dragging = true; root.dragIcon = iconSource; root.dragMonitor = surface.modelData.name }
                                    onDragMoved: function(x, y) { root.dragPoint = Qt.point(x, y) }
                                    onDragEnded: root.endDrag()
                                    Menu {
                                    popupType: Popup.Window
                                    palette.window: root.backgroundColor
                                    palette.base: root.backgroundColor
                                    palette.button: root.backgroundColor
                                    palette.text: root.foregroundColor
                                    palette.windowText: root.foregroundColor
                                    palette.buttonText: root.foregroundColor
                                    palette.highlight: root.accentColor
                                    palette.highlightedText: root.backgroundColor
                                    onAboutToShow: { root.menusOpen += 1 }
                                    onClosed: {
                                        root.menusOpen = Math.max(0, root.menusOpen - 1)
                                        Qt.callLater(function() { if (root.pendingPayload) { root.receive(root.pendingPayload); root.pendingPayload = "" } })
                                    }
                                        id: appMenu
                                        MenuItem {
                                            text: appTile.modelData.pinned ? "Remove from dock" : "Pin to dock"
                                            enabled: appTile.appId !== ""
                                            onTriggered: appTile.modelData.pinned ? root.unpin(appTile.appId) : root.pin(appTile.appId, "")
                                        }
                                        MenuItem {
                                            text: "Open new window"
                                            enabled: appTile.appId !== ""
                                            onTriggered: { const entry = DesktopEntries.byId(appTile.appId); if (entry) entry.execute() }
                                        }
                                        MenuSeparator {}
                                        MenuItem {
                                            text: "Restore / focus window"
                                            enabled: appTile.windowCount > 0
                                            onTriggered: root.activate(appTile.modelData, Qt.LeftButton)
                                        }
                                        MenuItem {
                                            text: "Minimize window"
                                            enabled: appTile.windowCount > 0
                                            onTriggered: root.act("minimize", root.primary(appTile.modelData).address)
                                        }
                                        MenuItem {
                                            text: "Maximize / restore size"
                                            enabled: appTile.windowCount > 0
                                            onTriggered: root.act("maximize", root.primary(appTile.modelData).address)
                                        }
                                        MenuItem {
                                            text: "Close window"
                                            enabled: appTile.windowCount > 0
                                            onTriggered: root.act("close", root.primary(appTile.modelData).address)
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
                GlassSurface {
                    id: drawer
                    visible: dock.drawerOpen
                    anchors { horizontalCenter: parent.horizontalCenter; top: parent.top }
                    width: parent.width
                    height: dock.height - 86
                    onVisibleChanged: {
                        if (visible) Qt.callLater(function() { search.text = ""; search.forceActiveFocus() })
                    }
                    tint: root.backgroundColor
                    accent: root.accentColor
                    foreground: root.foregroundColor
                    lightMode: root.lightMode
                    ColumnLayout {
                        anchors { fill: parent; margins: 20 }
                        spacing: 14
                        RowLayout {
                            Text { text: "Applications"; color: root.foregroundColor; font.pixelSize: 22; Layout.fillWidth: true }
                            Button { palette.buttonText: root.foregroundColor; palette.button: root.backgroundColor; text: "Close"; onClicked: root.drawerMonitor = "" }
                        }
                        TextField {
                            id: search
                            palette.base: root.alpha(root.backgroundColor, 0.75)
                            palette.text: root.foregroundColor
                            palette.highlight: root.accentColor
                            palette.highlightedText: root.backgroundColor
                            palette.placeholderText: root.mutedColor
                            Layout.fillWidth: true
                            placeholderText: "Search apps…"
                            Keys.onEscapePressed: root.drawerMonitor = ""
                            Keys.onReturnPressed: {
                                if (grid.count > 0) { grid.model[0].execute(); root.drawerMonitor = "" }
                            }
                        }
                        Text {
                            text: "Drag an app onto the dock to pin it. Right-click a dock icon to remove its pin."
                            color: root.foregroundColor
                            font.pixelSize: 12
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                        }
                        GridView {
                            id: grid
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            clip: true
                            cellWidth: 112
                            cellHeight: 100
                            model: root.filteredApps(search.text)
                            ScrollBar.vertical: ScrollBar {}
                            delegate: AppIcon {
                                    backgroundTint: root.backgroundColor
                                    foreground: root.foregroundColor
                                    accent: root.accentColor
                                    muted: root.mutedColor
                                    warning: root.warningColor
                                required property var modelData
                                appId: modelData.id
                                title: modelData.name
                                iconSource: root.iconUrl(modelData.icon)
                                fallback: modelData.name.substring(0, 1).toUpperCase()
                                showLabel: true
                                onActivated: { modelData.execute(); root.drawerMonitor = "" }
                                onDragBegan: { root.dragging = true; root.dragIcon = iconSource; root.dragMonitor = surface.modelData.name }
                                    onDragMoved: function(x, y) { root.dragPoint = Qt.point(x, y) }
                                onDragEnded: root.endDrag()
                                onContextRequested: pickerMenu.popup()
                                Menu {
                                    popupType: Popup.Window
                                    palette.window: root.backgroundColor
                                    palette.base: root.backgroundColor
                                    palette.button: root.backgroundColor
                                    palette.text: root.foregroundColor
                                    palette.windowText: root.foregroundColor
                                    palette.buttonText: root.foregroundColor
                                    palette.highlight: root.accentColor
                                    palette.highlightedText: root.backgroundColor
                                    onAboutToShow: { root.menusOpen += 1 }
                                    onClosed: {
                                        root.menusOpen = Math.max(0, root.menusOpen - 1)
                                        Qt.callLater(function() { if (root.pendingPayload) { root.receive(root.pendingPayload); root.pendingPayload = "" } })
                                    }
                                    id: pickerMenu
                                    MenuItem { text: "Pin to dock"; onTriggered: root.pin(modelData.id, "") }
                                }
                            }
                        }
                    }
                }
                Image {
                    z: 100
                    visible: root.dragging && root.dragMonitor === surface.modelData.name
                    source: root.dragIcon
                    x: root.dragPoint.x - 20
                    y: root.dragPoint.y - 20
                    width: 40; height: 40
                    opacity: 0.85
                }
            }
        }
    }
}
