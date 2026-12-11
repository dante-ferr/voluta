import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Services.Pam
import "card"
import "card/displays.js" as Displays

// Voluta session lock: the SDDM login card on the main output and paintings on
// the others, checked by PAM.
// Launched only through hypr/scripts/LockScreen.sh, which keeps hyprlock as
// the fallback when this shell fails to take the lock.
//
// Rendering rules carried over from the hyprlock profile: the first frame is
// opaque, with no work before it except reading one small settings file. The
// entrance starts once the session is secure and is skipped before sleep.
ShellRoot {
    id: root

    readonly property string configHome: Quickshell.env("XDG_CONFIG_HOME") || (Quickshell.env("HOME") + "/.config")
    readonly property string packet: Quickshell.env("VOLUTA_LOGIN_PACKET") || (configHome + "/wallust/assets/generated/login")
    readonly property string readyFile: Quickshell.env("VOLUTA_LOCK_READY")
    // Desktop pictures taken by LockScreen.sh just before locking, for the bloom.
    readonly property string shots: Quickshell.env("VOLUTA_LOCK_SHOTS")
    readonly property string userName: Quickshell.env("USER")
    property var conf: ({})
    property string password: ""
    property string pending: ""
    property string message: ""
    property bool messageIsError: false
    // The scene stays still until a second after the lock is secure.
    property bool motion: false
    // The arrival begins once the compositor has locked and every image is
    // decoded, so nothing pops in during it.
    property bool secured: false
    readonly property bool loaded: surfaces.instances.length > 0
        && surfaces.instances.every(entry => entry.assetsReady)
    onLoadedChanged: begin()
    function begin() {
        if (!secured || !loaded || leaving || begun)
            return;
        begun = true;
        motionDelay.start();
        if (arrival < 1)
            arrive.start();
    }
    property bool begun: false

    // 0 while the screen is still dark, 1 at rest: the view backs out of the
    // portal and the paintings come down. The form takes keys throughout.
    property real arrival: Quickshell.env("VOLUTA_LOCK_ENTRANCE") === "0" ? 1 : 0
    // The exit played backwards comes first: the desktop as it was, shrinking
    // into the tunnel's mouth until only darkness is left (0 to 1).
    property real closing: Quickshell.env("VOLUTA_LOCK_ENTRANCE") === "0" ? 1 : 0

    // After PAM accepts: enter the portal on the locked screen, unlock, then
    // reveal the desktop through overlays that were prepared underneath.
    property bool leaving: false
    property real departure: 0
    property real reveal: 0

    function secondary(screen) {
        return file("artLandscape") !== "" && file("artPortrait") !== ""
            && Displays.secondary(Quickshell.screens, screen, value("mainDisplay", ""),
                                  value("mainModel", ""), value("mainSerial", ""))
    }
    function leave() {
        if (leaving)
            return;
        leaving = true;
        settle.stop();
        arrive.stop();
        closing = 1;
        arrival = 1;
        // These timers, not the animations, guarantee the unlock and the exit.
        release.start();
        finish.start();
        enter.start();
    }

    function value(key, fallback) {
        const found = conf[key];
        return found === undefined || found === "" ? fallback : found;
    }
    function file(key) {
        const name = value(key, "");
        return name === "" || name.indexOf("/") >= 0 ? "" : "file://" + packet + "/" + name;
    }
    function parse(text) {
        const result = {};
        for (const line of text.split("\n")) {
            const match = /^\s*([A-Za-z][\w]*)\s*=\s*(.*?)\s*$/.exec(line);
            if (match)
                result[match[1]] = match[2];
        }
        return result;
    }

    function submit(text) {
        if (leaving)
            return;
        message = "";
        messageIsError = false;
        if (pam.active && pam.responseRequired) {
            pam.respond(text);
            return;
        }
        pending = text;
        if (!pam.start()) {
            pending = "";
            failed("Authentication could not start");
        }
    }
    function failed(text) {
        password = "";
        for (let i = 0; i < surfaces.instances.length; i++)
            surfaces.instances[i]?.fail(text);
    }

    SequentialAnimation {
        id: arrive
        NumberAnimation {
            target: root
            property: "closing"
            to: 1
            duration: 1700
            easing.type: Easing.InOutSine
        }
        NumberAnimation {
            target: root
            property: "arrival"
            to: 1
            duration: 1400
            easing.type: Easing.OutCubic
        }
    }
    // Shows the prompt even if the secure signal or the animation never comes.
    Timer {
        id: settle
        interval: 5000
        running: true
        onTriggered: {
            arrive.stop();
            root.begun = true;
            motionDelay.start();
            root.closing = 1;
            root.arrival = 1;
        }
    }
    NumberAnimation {
        id: enter
        target: root
        property: "departure"
        to: 1
        duration: 600
        easing.type: Easing.InOutSine
    }
    NumberAnimation {
        id: open
        target: root
        property: "reveal"
        to: 1
        // Linear; Daylight shapes its own opening and glare.
        duration: 1800
    }
    Timer {
        id: release
        // Just after the zoom, which must finish before the unlock.
        interval: 650
        onTriggered: {
            lock.locked = false;
            open.start();
            // Lets the launcher queue a new lock request behind the reveal.
            if (root.readyFile !== "")
                Quickshell.execDetached(["/bin/sh", "-c", "printf released > \"$1\"", "sh", root.readyFile]);
        }
    }
    Timer {
        id: finish
        interval: 2550
        onTriggered: Qt.quit()
    }

    Timer {
        id: motionDelay
        interval: 500
        onTriggered: root.motion = true
    }

    FileView {
        path: root.packet + "/theme.conf"
        blockLoading: true
        printErrors: false
        onLoaded: root.conf = root.parse(text())
    }

    // Mirror PAM's hyprlock service when installed; both include `login`.
    PamContext {
        id: pam
        config: Quickshell.env("VOLUTA_LOCK_PAM") || "login"
        user: root.userName
        onPamMessage: {
            if (responseRequired && root.pending !== "") {
                respond(root.pending);
                root.pending = "";
            } else if (message !== "") {
                root.message = message;
                root.messageIsError = messageIsError;
            }
        }
        onCompleted: result => {
            root.pending = "";
            if (result === PamResult.Success) {
                root.leave();
            } else if (result === PamResult.MaxTries) {
                root.failed("Too many attempts; wait a moment");
            } else {
                root.failed("");
            }
        }
        onError: error => {
            root.pending = "";
            root.failed("Authentication error: " + PamError.toString(error));
        }
    }

    WlSessionLock {
        id: lock
        locked: true

        onSecureChanged: {
            if (secure) {
                root.secured = true;
                root.begin();
            }
            if (secure && root.readyFile !== "")
                Quickshell.execDetached(["/bin/sh", "-c", "printf ready > \"$1\"", "sh", root.readyFile]);
        }

        WlSessionLockSurface {
            id: surface
            color: root.value("bgColor", "#101014")

            readonly property bool art: root.secondary(surface.screen)
            function takeKeys() {
                if (surface.art)
                    keys.item?.forceActiveFocus();
                else
                    card.focusInput();
            }
            onArtChanged: Qt.callLater(takeKeys)

            Backdrop {
                id: ground
                visible: !surface.art
                // Fades in first, so late-decoded images never pop.
                opacity: Math.min(1, root.arrival * 2.5)
                anchors.fill: parent
                source: root.file("wallpaper")
                base: root.value("bgColor", "#101014")
                accent: root.value("accentColor", "#b08a5a")
            }

            LoginCard {
                id: card
                visible: !surface.art
                departure: Math.max(root.departure, (1 - root.arrival) * 0.45)
                entrance: root.arrival
                groundReady: ground.ready && closer.ready
                opacity: Math.min(1, root.arrival * 3)
                anchors.centerIn: parent
                Component.onCompleted: {
                    surfaces.add(card);
                    surface.takeKeys();
                }
                Component.onDestruction: surfaces.remove(card)

                mode: "lock"
                base: root.value("bgColor", "#101014")
                ink: root.value("fgColor", "#f0e6da")
                accent: root.value("accentColor", "#b08a5a")
                accent2: root.value("accent2Color", "#6f86a8")
                alert: root.value("alertColor", "#c2554a")
                frameSource: root.file("frame")
                glassSource: root.file("glass")
                scenePacket: root.value("scene", "") === "1" ? "file://" + root.packet + "/" : ""
                motion: root.motion
                frameWidth: Number(root.value("frameWidth", 624))
                frameHeight: Number(root.value("frameHeight", 1040))
                content: Qt.rect(Number(root.value("contentLeft", 111)), Number(root.value("contentTop", 311)),
                                 Number(root.value("contentWidth", 330)), Number(root.value("contentHeight", 585)))
                users: [{ name: root.userName, label: root.value("userLabel", root.userName), icon: root.file("avatar") }]
                busy: pam.active && !pam.responseRequired
                message: root.message
                messageIsError: root.messageIsError
                password: root.password
                onPasswordEdited: text => root.password = text
                onSubmitted: (user, text) => root.submit(text)
            }

            // The darkness the entrance comes out of.
            Rectangle {
                anchors.fill: parent
                visible: !surface.art && opacity > 0
                opacity: Math.max(0, 1 - root.arrival * 1.25)
                color: root.value("bgColor", "#101014")
            }

            Veil {
                anchors.fill: parent
                visible: !surface.art && opacity > 0
                departure: root.departure
                color: root.value("bgColor", "#101014")
            }

            // Where the lock begins: the desktop as it was, drawn into the
            // tunnel's mouth, the exit's mirror image.
            Item {
                id: closer
                anchors.fill: parent
                visible: !surface.art && root.closing < 1
                readonly property url snapshot: root.shots !== "" && surface.screen
                    ? "file://" + root.shots + "/" + surface.screen.name + ".ppm" : ""
                readonly property bool ready: snapshot.toString() === "" || shot.status !== Image.Loading
                readonly property real passed: Math.max(width, height) * 1.4
                readonly property real mouth: 0.5 + passed * Math.pow(1 - root.closing, 2.6)

                Image {
                    id: shot
                    anchors.fill: parent
                    source: closer.snapshot
                    // Decoded before the first frame, so the lock never opens on black.
                    asynchronous: false
                    cache: false
                }
                ShaderEffect {
                    anchors.fill: parent
                    property color base: root.value("bgColor", "#101014")
                    property size size: Qt.size(width, height)
                    property real radius: closer.mouth
                    property real softness: Math.max(0.5, closer.mouth * 0.22)
                    fragmentShader: "card/shaders/tunnel.frag.qsb"
                }
            }

            // The desktop just before the lock, which a painting comes down over.
            Image {
                anchors.fill: parent
                visible: surface.art && root.arrival < 1
                source: closer.snapshot
                // Decoded before the first frame, so the lock never opens on black.
                asynchronous: false
                cache: false
            }

            Loader {
                width: parent.width
                height: parent.height
                y: -height * (1 - root.arrival)
                active: surface.art
                sourceComponent: ArtPane {
                    landscape: root.file("artLandscape")
                    portrait: root.file("artPortrait")
                    base: root.value("bgColor", "#101014")
                    ink: root.value("fgColor", "#f0e6da")
                    accent: root.value("accentColor", "#b08a5a")
                }
            }

            // The compositor may give the keyboard to a painting; what is typed
            // there goes to the card on the main output.
            Loader {
                id: keys
                active: surface.art
                onLoaded: item.forceActiveFocus()
                sourceComponent: TextInput {
                    readonly property string mirrored: root.password
                    onMirroredChanged: if (text !== mirrored) text = mirrored
                    Component.onCompleted: text = mirrored
                    width: 1
                    height: 1
                    opacity: 0
                    focus: true
                    echoMode: TextInput.Password
                    enabled: !(pam.active && !pam.responseRequired)
                    onTextEdited: root.password = text
                    onAccepted: if (text.length > 0) root.submit(text)
                    Keys.onEscapePressed: root.password = ""
                }
            }
        }
    }

    // Click-through overlays, mapped under the lock and seen once it lifts: the
    // main output's darkness opens onto a dazzling desktop and each painting
    // rises away.
    Variants {
        model: root.leaving ? Quickshell.screens : []

        PanelWindow {
            id: overlay
            required property var modelData
            readonly property bool art: root.secondary(modelData)

            screen: modelData
            color: "transparent"
            anchors { top: true; bottom: true; left: true; right: true }
            exclusionMode: ExclusionMode.Ignore
            WlrLayershell.layer: WlrLayer.Overlay
            WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
            WlrLayershell.namespace: "voluta-unlock"
            mask: Region {}

            Daylight {
                anchors.fill: parent
                progress: root.reveal
                tunnel: !overlay.art
                base: root.value("bgColor", "#101014")
                snapshot: root.shots !== "" ? "file://" + root.shots + "/" + overlay.modelData.name + ".ppm" : ""
            }
            Loader {
                width: parent.width
                height: parent.height
                // Gone in the first third, while the glare is still bright.
                y: -height * Math.pow(Math.min(1, root.reveal * 3), 2)
                active: overlay.art
                sourceComponent: ArtPane {
                    immediate: true
                    landscape: root.file("artLandscape")
                    portrait: root.file("artPortrait")
                    base: root.value("bgColor", "#101014")
                    ink: root.value("fgColor", "#f0e6da")
                    accent: root.value("accentColor", "#b08a5a")
                }
            }
        }
    }

    // Every surface's card, so a failure clears and shakes all of them.
    QtObject {
        id: surfaces
        property var instances: []
        function add(item) { instances = instances.concat([item]); }
        function remove(item) { instances = instances.filter(entry => entry !== item); }
    }
}
