import QtQuick
import Quickshell
import Quickshell.Io

Scope {
    id: root

    readonly property string socketPath: Quickshell.env("NIRI_SOCKET") || ""

    readonly property var workspaces: {
        const list = state.workspaces.slice()
        list.sort((a, b) => {
            const oa = String(a.output || "")
            const ob = String(b.output || "")
            if (oa !== ob) return oa < ob ? -1 : 1
            return Number(a.idx || 0) - Number(b.idx || 0)
        })
        return list
    }

    readonly property var windows: state.windows

    readonly property var focusedWindow: {
        for (let i = 0; i < state.windows.length; i++) {
            if (state.windows[i].is_focused) return state.windows[i]
        }
        return null
    }

    readonly property int activeWorkspaceId: {
        for (let i = 0; i < state.workspaces.length; i++) {
            if (state.workspaces[i].is_focused) return Number(state.workspaces[i].id || -1)
        }
        for (let i = 0; i < state.workspaces.length; i++) {
            if (state.workspaces[i].is_active) return Number(state.workspaces[i].id || -1)
        }
        return -1
    }

    readonly property bool desktopOccluded: {
        const activeIds = new Set(state.workspaces
            .filter(workspace => workspace.is_active || workspace.is_focused)
            .map(workspace => workspace.id))
        return state.windows.some(window => activeIds.has(window.workspace_id))
    }

    QtObject {
        id: state
        property var workspaces: []
        property var windows: []
        property var pendingActions: []
    }

    function sendAction(actionObj) {
        if (!root.socketPath || !actionObj) return
        const payload = JSON.stringify({ Action: actionObj }) + "\n"
        state.pendingActions.push(payload)
        if (!actionSock.connected) {
            actionSock.connected = true
        } else {
            flushActions()
        }
    }

    function flushActions() {
        while (state.pendingActions.length > 0 && actionSock.connected) {
            actionSock.write(state.pendingActions.shift())
        }
        if (actionSock.connected) {
            actionSock.flush()
            actionCloseTimer.restart()
        }
    }

    function focusWorkspace(idx) {
        sendAction({ FocusWorkspace: { reference: { Index: Number(idx) } } })
    }

    function focusWorkspaceUp() {
        sendAction({ FocusWorkspaceUp: {} })
    }

    function focusWorkspaceDown() {
        sendAction({ FocusWorkspaceDown: {} })
    }

    function focusWindow(winId) {
        if (Number(winId) > 0) sendAction({ FocusWindow: { id: Number(winId) } })
    }

    function closeWindow(winId) {
        if (Number(winId) > 0) sendAction({ CloseWindow: { id: Number(winId) } })
    }

    function consume(line) {
        let event
        try {
            event = JSON.parse(line)
        } catch (error) {
            console.warn("Invalid Niri event:", error)
            return
        }
        if (!event || typeof event !== "object") return

        if (event.WorkspacesChanged) {
            state.workspaces = event.WorkspacesChanged.workspaces || []
        } else if (event.WorkspaceActivated) {
            const activation = event.WorkspaceActivated
            const activeWorkspace = state.workspaces.find(workspace => workspace.id === activation.id)
            if (!activeWorkspace) return
            state.workspaces = state.workspaces.map(workspace => Object.assign({}, workspace, {
                is_active: workspace.id === activation.id || (workspace.output !== activeWorkspace.output && workspace.is_active),
                is_focused: activation.focused ? workspace.id === activation.id : workspace.is_focused
            }))
        } else if (event.WorkspaceActiveWindowChanged) {
            const ev = event.WorkspaceActiveWindowChanged
            state.workspaces = state.workspaces.map(workspace => workspace.id === ev.workspace_id
                ? Object.assign({}, workspace, { active_window_id: ev.active_window_id })
                : workspace)
        } else if (event.WindowsChanged) {
            state.windows = event.WindowsChanged.windows || []
        } else if (event.WindowOpenedOrChanged) {
            const changed = event.WindowOpenedOrChanged.window
            if (!changed) return
            let list = state.windows.map(w => changed.is_focused && w.id !== changed.id
                ? Object.assign({}, w, { is_focused: false })
                : w)
            const idx = list.findIndex(w => w.id === changed.id)
            if (idx >= 0) list[idx] = changed
            else list.push(changed)
            state.windows = list
        } else if (event.WindowClosed) {
            state.windows = state.windows.filter(window => window.id !== event.WindowClosed.id)
        } else if (event.WindowFocusChanged) {
            const fid = event.WindowFocusChanged.id
            state.windows = state.windows.map(w => Object.assign({}, w, { is_focused: w.id === fid }))
        }
    }

    Socket {
        id: stream
        path: root.socketPath
        parser: SplitParser {
            onRead: line => root.consume(line)
        }
        onConnectedChanged: {
            if (connected) {
                reconnect.stop()
                write(JSON.stringify("EventStream") + "\n")
                flush()
            } else {
                state.workspaces = []
                state.windows = []
                reconnect.start()
            }
        }
        onError: reconnect.start()
    }

    Socket {
        id: actionSock
        path: root.socketPath
        onConnectedChanged: {
            if (connected) root.flushActions()
        }
        onError: {
            state.pendingActions = []
            connected = false
        }
    }

    Timer {
        id: actionCloseTimer
        interval: 250
        repeat: false
        onTriggered: {
            if (state.pendingActions.length === 0) actionSock.connected = false
        }
    }

    Timer {
        id: reconnect
        interval: 1000
        onTriggered: if (!stream.connected && root.socketPath) stream.connected = true
    }

    Component.onCompleted: if (socketPath) stream.connected = true
}
