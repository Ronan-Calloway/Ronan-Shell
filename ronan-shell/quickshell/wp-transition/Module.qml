// Ronan Shell — GPU-Accelerated Wallpaper Transition Engine (Quickshell / Qt6 ShaderEffect)
// Runs inside the unified Quickshell host with zero process-spawn lag, zero idle VRAM/CPU,
// fast 1920x1200 proxy texture loading, locked 60fps+ GLSL shader transitions, and
// zero-flash handoff to native 8K swaybg.

import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland

Scope {
    id: root

    readonly property string homeDir: Quickshell.env("HOME") || ""
    readonly property string runtimeDir: {
        const xdg = Quickshell.env("XDG_RUNTIME_DIR") || "/tmp"
        return xdg + "/ronan-shell"
    }

    property bool active: false
    property bool playing: false
    property string oldSource: ""
    property string newSource: ""
    property string finalWallPath: ""
    property int effectIndex: 0
    property int focalIndex: 0
    property int cycleCounter: 0
    property color accentColor: "#3898ff"
    property int durationMs: 560
    property real progress: 0.0
    property int jobId: 0

    readonly property var effectNames: ["radial", "wipe", "bloom", "zoom"]
    readonly property var focalPoints: [
        Qt.point(0.50, 0.50),
        Qt.point(0.28, 0.42),
        Qt.point(0.72, 0.45),
        Qt.point(0.50, 0.65)
    ]

    function _toFileUrl(p) {
        if (!p || p.length === 0) return ""
        if (p.startsWith("file://")) return p
        return "file://" + p
    }

    function _resolveEffect(fx) {
        const name = (fx || "auto").toLowerCase().trim()
        const idx = effectNames.indexOf(name)
        if (idx >= 0) return idx
        const next = root.cycleCounter % effectNames.length
        root.cycleCounter = root.cycleCounter + 1
        return next
    }

    function _maybeStartAnimation() {
        if (!root.active || root.playing) return
        if (!winLoader.item) return
        if (winLoader.item.texturesReady) {
            root.playing = true
            fallbackStartTimer.stop()
            anim.stop()
            root.progress = 0.0
            anim.start()
        }
    }

    function _handoffSwaybg() {
        if (!root.finalWallPath || root.finalWallPath.length === 0) {
            cleanupTimer.restart()
            return
        }
        // Spawn native full-res (e.g. 8K) swaybg and cleanly retire old swaybg after it maps
        const target = root.finalWallPath
        const rdir = root.runtimeDir
        swaybgProc.command = [
            "/usr/bin/python3", "-c",
            "import os, signal, subprocess, sys, time\n" +
            "new_wp, rdir = sys.argv[1], sys.argv[2]\n" +
            "os.makedirs(rdir, exist_ok=True)\n" +
            "old_pids = []\n" +
            "try:\n" +
            "    out = subprocess.check_output(['pgrep', '-u', str(os.getuid()), '-x', 'swaybg'], text=True)\n" +
            "    old_pids = [int(x) for x in out.splitlines() if x.strip().isdigit()]\n" +
            "except Exception:\n" +
            "    pass\n" +
            "log_fh = open(os.path.join(rdir, 'swaybg.log'), 'a', encoding='utf-8')\n" +
            "proc = subprocess.Popen(['swaybg', '-i', new_wp, '-m', 'fill'], start_new_session=True, stdout=log_fh, stderr=log_fh)\n" +
            "with open(os.path.join(rdir, 'swaybg.pid'), 'w', encoding='utf-8') as pf:\n" +
            "    pf.write(str(proc.pid))\n" +
            "# Give swaybg time to decode & map even 29MB 8K PNG before retiring old swaybg\n" +
            "time.sleep(0.55)\n" +
            "for pid in old_pids:\n" +
            "    if pid != proc.pid:\n" +
            "        try: os.kill(pid, signal.SIGTERM)\n" +
            "        except OSError: pass\n",
            target, rdir
        ]
        swaybgProc.running = false
        swaybgProc.running = true
        cleanupTimer.restart()
    }

    Process {
        id: swaybgProc
        running: false
    }

    NumberAnimation {
        id: anim
        target: root
        property: "progress"
        from: 0.0
        to: 1.0
        duration: root.durationMs
        easing.type: Easing.OutCubic
        onFinished: {
            if (root.active) {
                root._handoffSwaybg()
            }
        }
    }

    // Safety timer in case an image fails to load so the animation never stalls
    Timer {
        id: fallbackStartTimer
        interval: 280
        repeat: false
        onTriggered: {
            if (root.active && !root.playing) {
                root.playing = true
                anim.stop()
                root.progress = 0.0
                anim.start()
            }
        }
    }

    // Keep finished GPU frame visible while native 8K swaybg finishes decoding & mapping underneath,
    // then unload overlay completely so idle VRAM/CPU returns to 0.
    Timer {
        id: cleanupTimer
        interval: 750
        repeat: false
        onTriggered: {
            root.active = false
            root.playing = false
            root.oldSource = ""
            root.newSource = ""
            root.progress = 0.0
        }
    }

    IpcHandler {
        target: "wp-transition"

        function status(): string {
            return JSON.stringify({
                active: root.active,
                playing: root.playing,
                effect: root.effectNames[root.effectIndex] || "radial",
                progress: root.progress,
                jobId: root.jobId
            })
        }

        function play(oldDisplay: string, newDisplay: string, realNewPath: string, effect: string, accent: string, duration: int): string {
            anim.stop()
            fallbackStartTimer.stop()
            cleanupTimer.stop()

            root.jobId = root.jobId + 1
            root.playing = false
            root.progress = 0.0
            root.effectIndex = root._resolveEffect(effect)
            root.focalIndex = root.jobId % root.focalPoints.length
            root.accentColor = (accent && accent.length > 0) ? accent : "#3898ff"
            root.durationMs = (duration && duration >= 180 && duration <= 2500) ? duration : 560
            root.finalWallPath = (realNewPath && realNewPath.length > 0) ? realNewPath : newDisplay
            root.oldSource = root._toFileUrl(oldDisplay)
            root.newSource = root._toFileUrl(newDisplay)
            root.active = true
            fallbackStartTimer.restart()
            Qt.callLater(root._maybeStartAnimation)
            return "ok:" + root.effectNames[root.effectIndex]
        }

        function cancel(): void {
            anim.stop()
            fallbackStartTimer.stop()
            cleanupTimer.stop()
            root.active = false
            root.playing = false
            root.oldSource = ""
            root.newSource = ""
            root.progress = 0.0
        }
    }

    LazyLoader {
        id: winLoader
        active: root.active
        component: PanelWindow {
            id: win
            screen: Quickshell.screens.length > 0 ? Quickshell.screens[0] : null
            anchors { top: true; bottom: true; left: true; right: true }
            color: "transparent"
            exclusiveZone: 0
            mask: Region {}
            WlrLayershell.namespace: "ronan-qs-wp-transition"
            WlrLayershell.layer: WlrLayer.Background
            WlrLayershell.exclusionMode: ExclusionMode.Ignore

            readonly property int texW: Math.max(1280, Math.round(win.width * (win.screen ? win.screen.devicePixelRatio : 1.25)))
            readonly property int texH: Math.max(720, Math.round(win.height * (win.screen ? win.screen.devicePixelRatio : 1.25)))

            readonly property bool oldOk: imgOld.status === Image.Ready || imgOld.status === Image.Error || root.oldSource.length === 0
            readonly property bool newOk: imgNew.status === Image.Ready || imgNew.status === Image.Error
            readonly property bool texturesReady: oldOk && newOk

            onTexturesReadyChanged: {
                if (texturesReady) root._maybeStartAnimation()
            }

            Image {
                id: imgOld
                anchors.fill: parent
                clip: true
                source: root.oldSource
                fillMode: Image.PreserveAspectCrop
                asynchronous: true
                cache: false
                smooth: true
                mipmap: false
                sourceSize: Qt.size(win.texW, win.texH)
                visible: false
                layer.enabled: true
                layer.smooth: true
            }

            Image {
                id: imgNew
                anchors.fill: parent
                clip: true
                source: root.newSource
                fillMode: Image.PreserveAspectCrop
                asynchronous: true
                cache: false
                smooth: true
                mipmap: false
                sourceSize: Qt.size(win.texW, win.texH)
                visible: false
                layer.enabled: true
                layer.smooth: true
            }

            ShaderEffect {
                anchors.fill: parent
                visible: win.texturesReady
                property variant oldTex: imgOld
                property variant newTex: imgNew
                property real progress: root.progress
                property real effectType: root.effectIndex
                property real aspect: win.height > 0 ? (win.width / win.height) : 1.6
                property point focal: root.focalPoints[root.focalIndex]
                property color accentColor: root.accentColor
                fragmentShader: Qt.resolvedUrl("transition.frag.qsb")
            }
        }
    }
}
