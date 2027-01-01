import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Services.Notifications

Scope {
    id: root

    readonly property string runtimeDir: (Quickshell.env("XDG_RUNTIME_DIR") || "/tmp") + "/ronan-shell"
    readonly property string dndFilePath: runtimeDir + "/dnd.state"

    property bool dnd: false
    property int maxVisibleToasts: 4
    property int maxHistory: 50

    // Active visible toasts (array of wrapper objects)
    property var toasts: []
    // Persistent notification history (newest first, array of plain dicts + live ref)
    property var history: []

    readonly property int unreadCount: history.length

    FileView {
        id: dndFile
        path: root.dndFilePath
        watchChanges: true
        blockLoading: true
        printErrors: false
        onFileChanged: {
            reload()
            root.syncDndFromFile()
        }
    }

    function syncDndFromFile() {
        const raw = (dndFile.text() || "").trim().toLowerCase()
        const val = (raw === "1" || raw === "true" || raw === "on")
        if (root.dnd !== val) root.dnd = val
    }

    function setDnd(enabled) {
        const v = Boolean(enabled)
        root.dnd = v
        if (v) root.toasts = []
        Quickshell.execDetached(["/bin/sh", "-c",
            "mkdir -p \"" + root.runtimeDir + "\" && printf '%s\\n' '" + (v ? "1" : "0") + "' > \"" + root.dndFilePath + "\""
        ])
    }

    function toggleDnd() {
        setDnd(!root.dnd)
    }

    function urgencyString(u) {
        if (u === NotificationUrgency.Critical) return "critical"
        if (u === NotificationUrgency.Low) return "low"
        return "normal"
    }

    function formatClock(dateObj) {
        const h = dateObj.getHours()
        const m = dateObj.getMinutes()
        return (h < 10 ? "0" : "") + h + ":" + (m < 10 ? "0" : "") + m
    }

    function makeRecord(notif) {
        const acts = []
        const rawActs = notif.actions || []
        for (let i = 0; i < rawActs.length; i++) {
            const a = rawActs[i]
            if (a && a.identifier && a.identifier !== "default") {
                acts.push({ id: String(a.identifier), label: String(a.text || a.identifier), actionObj: a })
            }
        }
        const rawTimeout = Number(notif.expireTimeout || 0)
        const urg = urgencyString(notif.urgency)
        const timeoutMs = urg === "critical" ? 0
            : (rawTimeout > 0 ? Math.max(2000, Math.min(15000, Math.round(rawTimeout * 1000))) : 5500)
        return {
            id: Number(notif.id),
            app: String(notif.appName || "Notification"),
            appIcon: String(notif.appIcon || ""),
            image: String(notif.image || ""),
            summary: String(notif.summary || ""),
            body: String(notif.body || ""),
            urgency: urg,
            actions: acts,
            hasInlineReply: Boolean(notif.hasInlineReply),
            replyPlaceholder: String(notif.inlineReplyPlaceholder || "Reply..."),
            time: formatClock(new Date()),
            ts: Date.now(),
            timeoutMs: timeoutMs,
            expiresAt: timeoutMs > 0 ? (Date.now() + timeoutMs) : 0,
            hovered: false,
            notifObj: notif
        }
    }

    function dismissToast(id) {
        root.toasts = root.toasts.filter(t => t.id !== Number(id))
    }

    function setToastHovered(id, hov) {
        const list = root.toasts.slice()
        for (let i = 0; i < list.length; i++) {
            if (list[i].id === Number(id)) {
                list[i] = Object.assign({}, list[i], {
                    hovered: hov,
                    expiresAt: (!hov && list[i].timeoutMs > 0) ? (Date.now() + 2500) : list[i].expiresAt
                })
                break
            }
        }
        root.toasts = list
    }

    function dismissHistory(id) {
        const target = root.history.find(h => h.id === Number(id))
        root.history = root.history.filter(h => h.id !== Number(id))
        root.toasts = root.toasts.filter(t => t.id !== Number(id))
        if (target && target.notifObj) {
            try { target.notifObj.dismiss() } catch (e) {}
        }
    }

    function clearAll() {
        const old = root.history.slice()
        root.history = []
        root.toasts = []
        for (let i = 0; i < old.length; i++) {
            if (old[i] && old[i].notifObj) {
                try { old[i].notifObj.dismiss() } catch (e) {}
            }
        }
    }

    function invokeAction(id, actionId) {
        const rec = root.toasts.find(t => t.id === Number(id)) || root.history.find(h => h.id === Number(id))
        if (!rec) return
        const act = (rec.actions || []).find(a => a.id === actionId)
        if (act && act.actionObj) {
            try { act.actionObj.invoke() } catch (e) {}
        }
        dismissToast(id)
    }

    function sendReply(id, text) {
        const msg = String(text || "").trim()
        if (!msg) return
        const rec = root.toasts.find(t => t.id === Number(id)) || root.history.find(h => h.id === Number(id))
        if (rec && rec.notifObj) {
            try { rec.notifObj.sendInlineReply(msg) } catch (e) {}
        }
        dismissToast(id)
    }

    NotificationServer {
        id: server
        keepOnReload: true
        persistenceSupported: true
        bodySupported: true
        bodyMarkupSupported: true
        bodyHyperlinksSupported: true
        bodyImagesSupported: true
        actionsSupported: true
        actionIconsSupported: false
        imageSupported: true
        inlineReplySupported: true

        onNotification: (notif) => {
            notif.tracked = true
            const rec = root.makeRecord(notif)

            // Update history (replace if same id, else prepend)
            const nextHist = [rec].concat(root.history.filter(h => h.id !== rec.id)).slice(0, root.maxHistory)
            root.history = nextHist

            // Show toast unless DND (critical still breaks through DND)
            if (!root.dnd || rec.urgency === "critical") {
                const nextToasts = [rec].concat(root.toasts.filter(t => t.id !== rec.id)).slice(0, root.maxVisibleToasts)
                root.toasts = nextToasts
            }

            notif.closed.connect(function() {
                root.dismissToast(rec.id)
            })
        }
    }

    Timer {
        id: expireTimer
        interval: 400
        repeat: true
        running: root.toasts.length > 0
        onTriggered: {
            const now = Date.now()
            let changed = false
            const kept = []
            for (let i = 0; i < root.toasts.length; i++) {
                const t = root.toasts[i]
                if (!t.hovered && t.expiresAt > 0 && now >= t.expiresAt) {
                    changed = true
                    if (t.notifObj) {
                        try { t.notifObj.expire() } catch (e) {}
                    }
                } else {
                    kept.push(t)
                }
            }
            if (changed) root.toasts = kept
        }
    }

    IpcHandler {
        target: "notifications"
        function isDnd(): bool { return root.dnd }
        function setDnd(on: bool): void { root.setDnd(on) }
        function toggleDnd(): bool { root.toggleDnd(); return root.dnd }
        function clearAll(): void { root.clearAll() }
        function count(): int { return root.history.length }
        function list(): string {
            return JSON.stringify(root.history.map(h => ({
                id: h.id, app: h.app, summary: h.summary, body: h.body,
                urgency: h.urgency, time: h.time, actions: (h.actions || []).map(a => ({ id: a.id, label: a.label }))
            })))
        }
    }

    Component.onCompleted: syncDndFromFile()
}

