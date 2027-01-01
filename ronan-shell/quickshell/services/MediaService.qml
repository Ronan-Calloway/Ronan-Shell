import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Services.Mpris

Scope {
    id: root

    readonly property var browserNames: [
        "firefox", "chromium", "chrome", "brave", "vivaldi",
        "zen", "firedragon", "librewolf", "edge", "opera", "youtube"
    ]

    // Shared source selector controlled by the wallpaper widget (AUTO | YouTube | Spotify | playerId).
    // Automatically drives Widget, Top Bar, Dashboard (+ lyrics), and Quick Settings in lockstep.
    property string selectedSource: "auto"
    property int posTick: 0

    // Per-player real-time clock state to handle Firefox YouTube MPRIS pinning Position == mpris:length
    property var _clockState: ({})

    readonly property var players: Mpris.players.values.filter(player => playerId(player) !== "playerctld")
    readonly property var globalPlayer: choosePlayer(root.selectedSource)
    readonly property var sources: players.map(player => ({
        id: playerId(player), label: playerLabel(player)
    }))

    function playerId(player) {
        return player.dbusName.replace(/^org\.mpris\.MediaPlayer2\./, "")
    }

    function sourceName(player) {
        return playerId(player).toLowerCase() + " " + player.identity.toLowerCase()
    }

    function isBrowser(player) {
        const name = sourceName(player)
        return browserNames.some(browser => name.includes(browser))
    }

    function playerLabel(player) {
        if (isBrowser(player)) {
            const url = String(player.metadata["xesam:url"] || "")
            if (/^https?:\/\/([^/]+\.)?(youtube\.com|youtu\.be)(\/|$)/i.test(url))
                return "YouTube"
        }
        return player.identity || playerId(player)
    }

    function selectSource(source) {
        const src = String(source || "auto").trim()
        if (!src) return false
        if (src === "auto" || src === "spotify" || src === "youtube" ||
            players.some(player => playerId(player) === src)) {
            root.selectedSource = src
            root.posTick++
            return true
        }
        return false
    }

    function choosePlayer(source) {
        const src = source || "auto"
        if (src === "auto") {
            const dedicated = players.filter(player => !isBrowser(player))
            return dedicated.find(player => player.isPlaying && specialTrack(player.trackTitle))
                || dedicated.find(player => player.isPlaying)
                || players.find(player => player.isPlaying)
                || dedicated.find(player => player.trackTitle)
                || players.find(player => player.trackTitle)
                || dedicated[0] || players[0] || null
        }

        const exact = players.find(player => playerId(player) === src)
        if (exact) return exact
        const candidates = src === "spotify"
            ? players.filter(player => sourceName(player).includes("spotify"))
            : src === "youtube" ? players.filter(isBrowser) : []
        return candidates.find(player => player.isPlaying) || candidates[0] || null
    }

    function specialTrack(title) {
        return /monster \(kaibutsu\)|yoasobi - monster/i.test(title)
    }

    function _syncClock(player) {
        const id = playerId(player)
        const length = player.lengthSupported ? Math.max(0, player.length) : 0
        const rawPos = player.positionSupported ? Math.max(0, player.position) : 0
        const playing = Boolean(player.isPlaying)
        const trackKey = String(player.trackTitle || "") + "\0" + String(player.trackArtist || "") + "\0" + Math.round(length)
        const nowMs = Date.now()
        const rawAtEnd = (length > 0 && rawPos >= length - 0.5)

        let st = root._clockState[id]
        if (!st || st.trackKey !== trackKey) {
            const startPos = (rawAtEnd && playing) ? 0.0 : rawPos
            st = {
                trackKey: trackKey,
                lastRawPos: rawPos,
                anchorPos: startPos,
                anchorMs: nowMs,
                lastDisplayPos: startPos,
                fallbackActive: (rawAtEnd && playing),
                wasPlaying: playing
            }
            root._clockState[id] = st
            return st.lastDisplayPos
        }

        // Real seek or normal MPRIS advancement (e.g. Spotify / mpv / Firefox seek)
        if (Math.abs(rawPos - st.lastRawPos) > 0.35 && !(rawAtEnd && st.fallbackActive)) {
            st.lastRawPos = rawPos
            st.anchorPos = rawPos
            st.anchorMs = nowMs
            st.fallbackActive = rawAtEnd && playing
            st.lastDisplayPos = length > 0 ? Math.min(rawPos, length) : rawPos
            st.wasPlaying = playing
            return st.lastDisplayPos
        }

        if (rawPos !== st.lastRawPos && !rawAtEnd) {
            st.lastRawPos = rawPos
        }

        if (playing) {
            if (!st.wasPlaying) {
                // Just resumed from pause
                st.anchorPos = st.lastDisplayPos
                st.anchorMs = nowMs
                st.wasPlaying = true
            }
            if (st.fallbackActive || rawAtEnd) {
                st.fallbackActive = true
                let elapsed = st.anchorPos + Math.max(0, (nowMs - st.anchorMs) / 1000.0)
                if (length > 0 && elapsed >= length) {
                    elapsed = elapsed % length
                    st.anchorPos = elapsed
                    st.anchorMs = nowMs
                }
                st.lastDisplayPos = elapsed
            } else {
                const pos = player.positionSupported ? rawPos : (st.anchorPos + Math.max(0, (nowMs - st.anchorMs) / 1000.0))
                st.lastDisplayPos = length > 0 ? Math.min(pos, length) : pos
            }
        } else {
            // Paused or stopped: freeze displayed position seamlessly
            if (st.wasPlaying) {
                st.anchorPos = st.lastDisplayPos
                st.anchorMs = nowMs
                st.wasPlaying = false
            }
            if (!st.fallbackActive) {
                st.lastDisplayPos = length > 0 ? Math.min(rawPos, length) : rawPos
                st.anchorPos = st.lastDisplayPos
            }
        }

        return st.lastDisplayPos
    }

    function snapshot(player) {
        // Touch posTick so every consumer binding (TopBar, Widget, Dashboard, QuickSettings) updates smoothly
        const _tick = root.posTick
        if (!player) return { id: "", label: "", status: "", title: "", artist: "", album: "",
                             art: "", position: 0, length: 0, positionSupported: false, loop: "None" }
        const length = player.lengthSupported ? Math.max(0, player.length) : 0
        const position = _syncClock(player)
        const status = player.isPlaying ? "Playing"
            : player.playbackState === MprisPlaybackState.Paused ? "Paused" : "Stopped"
        const loop = player.loopState === MprisLoopState.Track ? "Track"
            : player.loopState === MprisLoopState.Playlist ? "Playlist" : "None"
        const art = player.trackArtUrl || (specialTrack(player.trackTitle)
            ? "file://" + Quickshell.env("HOME") + "/.config/ronan-shell/assets/monster-cover.jpg" : "")
        return {
            id: playerId(player), label: playerLabel(player), status: status,
            title: player.trackTitle, artist: player.trackArtist, album: player.trackAlbum,
            art: art, position: length > 0 ? Math.min(position, length) : position,
            length: length, positionSupported: true, loop: loop
        }
    }

    function action(player, command) {
        if (!player || !player.canControl) return false
        switch (command) {
        case "play-pause":
            if (!player.canTogglePlaying) return false
            player.togglePlaying()
            return true
        case "previous":
            if (!player.canGoPrevious) return false
            player.previous()
            return true
        case "next":
            if (!player.canGoNext) return false
            player.next()
            return true
        case "stop":
            player.stop()
            return true
        case "loop":
            if (!player.loopSupported) return false
            player.loopState = player.loopState === MprisLoopState.None ? MprisLoopState.Track
                : player.loopState === MprisLoopState.Track ? MprisLoopState.Playlist : MprisLoopState.None
            return true
        }
        return false
    }

    function seek(player, seconds) {
        if (!player || !isFinite(seconds)) return false
        const clamped = Math.max(0, seconds)
        const target = player.lengthSupported ? Math.min(player.length, clamped) : clamped
        const id = playerId(player)
        const st = root._clockState[id]
        if (st) {
            st.anchorPos = target
            st.anchorMs = Date.now()
            st.lastDisplayPos = target
        }
        if (player.canSeek && player.positionSupported) {
            player.position = target
        }
        root.posTick++
        return true
    }

    Timer {
        interval: 500
        repeat: true
        running: root.players.some(player => player.isPlaying)
        onTriggered: {
            for (const player of root.players) {
                if (player.isPlaying && player.positionSupported) player.positionChanged()
            }
            root.posTick++
        }
    }

    readonly property string barPayload: {
        const state = snapshot(globalPlayer)
        state.position = Math.floor(state.position)
        return JSON.stringify(state)
    }
    onBarPayloadChanged: mediaIpc.updated(barPayload)

    IpcHandler {
        id: mediaIpc
        target: "media"
        signal updated(payload: string)
        function barSnapshot(): string { return root.barPayload }
        function snapshotFor(source: string): string {
            return JSON.stringify(root.snapshot(root.choosePlayer(source)))
        }
        function selectSource(source: string): bool { return root.selectSource(source) }
        function getSelectedSource(): string { return root.selectedSource }
        function seekTo(seconds: real): bool { return root.seek(root.globalPlayer, seconds) }
        function command(command: string): bool { return root.action(root.globalPlayer, command) }
    }
}
