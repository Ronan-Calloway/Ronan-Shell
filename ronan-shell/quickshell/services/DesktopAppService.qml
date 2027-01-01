import QtQuick
import Quickshell
import Quickshell.Io

Scope {
    id: root

    readonly property string homeDir: Quickshell.env("HOME") || ""
    readonly property string configDir: homeDir + "/.config/ronan-shell"
    readonly property string runtimeDir: (Quickshell.env("XDG_RUNTIME_DIR") || "/tmp") + "/ronan-shell"
    readonly property string pinsFilePath: configDir + "/dock-pins.json"

    readonly property var knownContainers: ["opensuse", "ubuntu", "alma"]
    readonly property var candyAliases: ({
        "vscode": ["code", "visual-studio-code", "vscode"],
        "visual-studio-code": ["code", "visual-studio-code", "vscode"],
        "org.telegram.desktop": ["telegram", "telegram-desktop", "org.telegram.desktop"],
        "signal-desktop": ["signal", "signal-desktop"],
        "org.gnome.nautilus": ["org.gnome.Nautilus", "system-file-manager", "nautilus"],
        "steam": ["steam", "steam_icon"]
    })

    FileView {
        id: pinsFile
        path: root.pinsFilePath
        watchChanges: true
        blockLoading: true
        printErrors: false
        onFileChanged: reload()
    }

    FileView {
        id: resolvedPinsCache
        path: root.runtimeDir + "/dock-pins-resolved.json"
        watchChanges: true
        blockLoading: true
        printErrors: false
        onFileChanged: reload()
    }

    readonly property var pinIds: {
        const raw = pinsFile.text()
        if (!raw || raw.length === 0) return []
        try {
            const arr = JSON.parse(raw)
            return Array.isArray(arr) ? arr.filter(x => typeof x === "string" && x.length > 0) : []
        } catch (e) { return [] }
    }

    readonly property var cachedPinIconMap: {
        const map = ({})
        const raw = resolvedPinsCache.text()
        if (!raw || raw.length === 0) return map
        try {
            const obj = JSON.parse(raw)
            const list = (obj && Array.isArray(obj.pins)) ? obj.pins : []
            for (let i = 0; i < list.length; i++) {
                if (list[i] && list[i].id && list[i].icon) {
                    map[list[i].id] = list[i].icon
                }
            }
        } catch (e) {}
        return map
    }

    // Memo cache so repeated Quickshell.iconPath calls are O(1)
    property var _iconCache: ({})

    // IMPORTANT: Never build an O(N) index synchronously inside a binding on
    // DesktopEntries.applications.values — Quickshell emits updates as entries
    // load one-by-one, causing O(N^2) freezes across 1,200+ desktop files.
    property var entryIndex: ({ byId: ({}), byKey: ({}) })
    property var allApps: []
    property int catalogRev: 0

    function rebuildIndex() {
        const rawEntries = DesktopEntries.applications ? DesktopEntries.applications.values : []
        const byId = ({})
        const byKey = ({})
        for (let i = 0; i < rawEntries.length; i++) {
            const e = rawEntries[i]
            if (!e || !e.id) continue
            const id = String(e.id)
            const idDesktop = id.endsWith(".desktop") ? id : (id + ".desktop")
            byId[id] = e
            byId[idDesktop] = e

            const base = id.replace(/\.desktop$/i, "").toLowerCase()
            const shortBase = base.indexOf(".") !== -1 ? base.split(".").pop() : base
            const wm = String(e.startupClass || "").toLowerCase()
            const wmDash = wm.replace(/\s+/g, "-")
            if (id) byKey[id.toLowerCase()] = byKey[id.toLowerCase()] || e
            if (base) byKey[base] = byKey[base] || e
            if (shortBase) byKey[shortBase] = byKey[shortBase] || e
            if (wm) byKey[wm] = byKey[wm] || e
            if (wmDash) byKey[wmDash] = byKey[wmDash] || e
        }
        root.entryIndex = { byId: byId, byKey: byKey }
        root.catalogRev++
    }

    function ensureAllApps() {
        if (root.allApps.length > 0) return root.allApps
        const rawEntries = DesktopEntries.applications ? DesktopEntries.applications.values : []
        const list = []
        const seen = ({})
        for (let i = 0; i < rawEntries.length; i++) {
            const e = rawEntries[i]
            if (!e || e.noDisplay || !e.name) continue
            const execStr = cleanExec(e.execString || "")
            if (!execStr) continue
            const key = String(e.name).toLowerCase() + "|" + execStr
            if (seen[key]) continue
            seen[key] = true
            const rawIcon = String(e.icon || "")
            list.push({
                id: String(e.id || ""),
                name: String(e.name || ""),
                sub: String(e.genericName || e.comment || ""),
                exec: execStr,
                terminal: Boolean(e.runInTerminal),
                icon_path: quickIconRef(rawIcon, e.id),
                raw_icon: rawIcon,
                glyph: "󰣆",
                categories: e.categories || [],
                keywords: e.keywords || [],
                entry: e
            })
        }
        list.sort((a, b) => a.name.toLowerCase().localeCompare(b.name.toLowerCase()))
        root.allApps = list
        return list
    }

    Timer {
        id: indexDebounce
        interval: 250
        repeat: false
        onTriggered: {
            root.rebuildIndex()
            // Clear cached launcher list so next open refreshes cleanly
            root.allApps = []
        }
    }

    Connections {
        target: DesktopEntries
        function onApplicationsChanged() {
            indexDebounce.restart()
        }
    }

    Component.onCompleted: {
        indexDebounce.restart()
    }

    function cleanExec(raw) {
        if (!raw) return ""
        return String(raw).replace(/\s+%[fFuUdDnNickvm]/g, "").trim()
    }

    function quickIconRef(iconName, fallbackId) {
        const fid = String(fallbackId || "")
        if (fid && cachedPinIconMap[fid]) return cachedPinIconMap[fid]
        if (fid && cachedPinIconMap[fid + ".desktop"]) return cachedPinIconMap[fid + ".desktop"]
        const raw = String(iconName || "").trim()
        if (!raw) return ""
        if (raw.indexOf("file://") === 0) return raw
        if (raw.indexOf("/") === 0) return "file://" + raw
        return "image://icon/" + raw
    }

    function resolveIcon(iconName, fallbackId) {
        const fid = String(fallbackId || "")
        if (fid && cachedPinIconMap[fid]) return cachedPinIconMap[fid]
        if (fid && cachedPinIconMap[fid + ".desktop"]) return cachedPinIconMap[fid + ".desktop"]

        const raw = String(iconName || "").trim()
        const cacheKey = raw + "\0" + fid
        if (root._iconCache[cacheKey] !== undefined) return root._iconCache[cacheKey]

        let resolved = ""
        if (raw.length > 0) {
            if (raw.indexOf("file://") === 0) resolved = raw
            else if (raw.indexOf("/") === 0) resolved = "file://" + raw
            else {
                resolved = Quickshell.iconPath(raw, true) || ""
                if (!resolved) {
                    const aliases = candyAliases[raw.toLowerCase()] || []
                    for (let i = 0; i < aliases.length; i++) {
                        const pa = Quickshell.iconPath(aliases[i], true)
                        if (pa && pa.length > 0) { resolved = pa; break }
                    }
                }
            }
        }
        if (!resolved && fid.length > 0) {
            const base = fid.replace(/\.desktop$/i, "")
            const cands = [base, base.toLowerCase(), base.split(".").pop().toLowerCase()]
            for (let i = 0; i < cands.length; i++) {
                const pf = Quickshell.iconPath(cands[i], true)
                if (pf && pf.length > 0) { resolved = pf; break }
            }
        }
        if (!resolved) {
            resolved = Quickshell.iconPath("application-x-executable", true) || ""
        }
        root._iconCache[cacheKey] = resolved
        return resolved
    }

    function parseContainerWindow(appId) {
        const low = String(appId || "").toLowerCase()
        if (!low || low.indexOf(".") === -1) return null
        const parts = low.split(".")
        const tail = parts[parts.length - 1]
        for (let i = 0; i < knownContainers.length; i++) {
            if (tail === knownContainers[i] && parts.length >= 2) {
                const rest = parts.slice(0, parts.length - 1)
                return {
                    container: tail,
                    stripped: rest.join("."),
                    app: rest[rest.length - 1]
                }
            }
        }
        return null
    }

    function resolveEntry(appId) {
        if (!appId) return null
        const id = String(appId)
        if (entryIndex.byId[id]) return entryIndex.byId[id]
        const low = id.toLowerCase()
        const stripped = low.replace(/\.desktop$/i, "")
        if (entryIndex.byKey[low]) return entryIndex.byKey[low]
        if (entryIndex.byKey[stripped]) return entryIndex.byKey[stripped]

        // Container-suffixed window IDs like "org.mozilla.firefox.opensuse" must
        // resolve to "opensuse-firefox" rather than falling through to tail "opensuse".
        const cw = parseContainerWindow(stripped)
        if (cw) {
            const contKey = cw.container + "-" + cw.app
            const contFull = cw.container + "-" + cw.stripped
            if (entryIndex.byKey[contFull]) return entryIndex.byKey[contFull]
            if (entryIndex.byKey[contKey]) return entryIndex.byKey[contKey]
            return null
        }

        const shortId = stripped.indexOf(".") !== -1 ? stripped.split(".").pop() : stripped
        return entryIndex.byKey[shortId] || null
    }

    function detectContainer(desktopId, rawExec) {
        const dLow = String(desktopId || "").toLowerCase()
        const eLow = String(rawExec || "").toLowerCase()
        for (let i = 0; i < knownContainers.length; i++) {
            const c = knownContainers[i]
            if (dLow.indexOf(c + "-") === 0 || eLow.indexOf("distrobox-" + c + "-home") !== -1) return c
        }
        return ""
    }

    function buildDockItems(niriWindows) {
        const wins = Array.isArray(niriWindows) ? niriWindows : []
        const winByKey = ({})
        const winContByKey = ({})
        for (let i = 0; i < wins.length; i++) {
            const w = wins[i]
            const aid = String(w.app_id || "").toLowerCase()
            if (!aid) continue
            if (!winByKey[aid]) {
                winByKey[aid] = []
                winContByKey[aid] = parseContainerWindow(aid)
            }
            winByKey[aid].push(w)
        }

        const aids = Object.keys(winByKey)
        const items = []
        const matched = ({})

        // 1. Pinned items
        for (let i = 0; i < pinIds.length; i++) {
            const did = pinIds[i]
            const entry = resolveEntry(did)
            const rawExec = entry ? cleanExec(entry.execString || "") : ""
            const cmd = (entry && entry.runInTerminal && rawExec) ? ("kitty -e " + rawExec) : rawExec
            const pinCont = detectContainer(did, rawExec)
            const base = did.replace(/\.desktop$/i, "").toLowerCase()
            const stripped = (pinCont && base.indexOf(pinCont + "-") === 0) ? base.slice(pinCont.length + 1) : base
            const shortId = stripped.indexOf(".") !== -1 ? stripped.split(".").pop() : stripped
            const wm = entry ? String(entry.startupClass || "").toLowerCase() : ""
            const wmDash = wm.replace(/\s+/g, "-")

            const exactCands = pinCont
                ? [wm, wmDash, base, stripped + "." + pinCont].filter(Boolean)
                : [base, stripped, shortId, wm, wmDash].filter(Boolean)

            const matchedWins = []
            for (let c = 0; c < exactCands.length; c++) {
                const k = exactCands[c]
                if (!winByKey[k] || matched[k]) continue
                if (!pinCont && winContByKey[k]) continue
                matched[k] = true
                for (let j = 0; j < winByKey[k].length; j++) matchedWins.push(winByKey[k][j])
            }

            if (pinCont) {
                for (let a = 0; a < aids.length; a++) {
                    const aid = aids[a]
                    if (matched[aid]) continue
                    const cw = winContByKey[aid]
                    if (cw && cw.container === pinCont && (cw.app === shortId || cw.app === stripped || cw.stripped === stripped)) {
                        matched[aid] = true
                        for (let j = 0; j < winByKey[aid].length; j++) matchedWins.push(winByKey[aid][j])
                    }
                }
            }

            items.push({
                id: did,
                name: entry ? String(entry.name || did) : did.replace(/\.desktop$/i, ""),
                icon: resolveIcon(entry ? entry.icon : "", did),
                exec: cmd,
                running: matchedWins.length > 0,
                focused: matchedWins.some(w => Boolean(w.is_focused)),
                win_id: matchedWins.length > 0 ? Number(matchedWins[0].id || 0) : 0,
                pinned: true,
                container: pinCont
            })
        }

        // 2. Unpinned running windows
        for (let i = 0; i < aids.length; i++) {
            const aid = aids[i]
            if (matched[aid]) continue
            const wlist = winByKey[aid]
            const entry = resolveEntry(aid)
            const rawExec = entry ? cleanExec(entry.execString || "") : ""
            const nm = (entry && entry.name) ? String(entry.name) : String(wlist[0].title || aid)
            items.push({
                id: entry ? String(entry.id) : (aid + ".desktop"),
                name: nm.slice(0, 30),
                icon: resolveIcon(entry ? entry.icon : "", aid),
                exec: rawExec,
                running: true,
                focused: wlist.some(w => Boolean(w.is_focused)),
                win_id: Number(wlist[0].id || 0),
                pinned: false,
                container: winContByKey[aid] ? winContByKey[aid].container : ""
            })
        }

        return items
    }

    function savePins(newPins) {
        const clean = (Array.isArray(newPins) ? newPins : []).filter(x => typeof x === "string" && x.length > 0)
        const json = JSON.stringify(clean, null, 2)
        const escaped = json.replace(/'/g, "'\\''")
        Quickshell.execDetached(["/bin/sh", "-c",
            "printf '%s\\n' '" + escaped + "' > \"" + root.pinsFilePath + ".tmp\" && mv -f \"" + root.pinsFilePath + ".tmp\" \"" + root.pinsFilePath + "\""
        ])
    }

    function togglePin(desktopId) {
        if (!desktopId) return
        const did = desktopId.endsWith(".desktop") ? desktopId : (desktopId + ".desktop")
        const cur = pinIds.slice()
        const idx = cur.indexOf(did)
        if (idx >= 0) cur.splice(idx, 1)
        else cur.push(did)
        savePins(cur)
    }

    function movePin(srcId, dstId) {
        const cur = pinIds.slice()
        const si = cur.indexOf(srcId)
        const di = cur.indexOf(dstId)
        if (si < 0 || di < 0 || si === di) return
        const item = cur.splice(si, 1)[0]
        cur.splice(di, 0, item)
        savePins(cur)
    }

    function launchEntry(item) {
        if (!item) return
        if (item.entry && typeof item.entry.execute === "function") {
            try { item.entry.execute(); return } catch (e) {}
        }
        const cmd = item.exec || ""
        if (!cmd) return
        if (item.terminal) {
            Quickshell.execDetached(["kitty", "-e", "sh", "-c", cmd])
        } else {
            Quickshell.execDetached(["sh", "-c", "nohup " + cmd + " >/dev/null 2>&1 &"])
        }
    }
}
