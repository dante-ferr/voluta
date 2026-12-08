import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Services.Pam
import "card"

// Voluta session lock: the SDDM login card on every output, checked by PAM.
// Launched only through hypr/scripts/LockScreen.sh, which keeps hyprlock as
// the fallback when this shell fails to take the lock.
//
// Rendering rules carried over from the hyprlock profile: no entrance fade,
// no work before the first frame except reading one small settings file.
ShellRoot {
    id: root

    readonly property string configHome: Quickshell.env("XDG_CONFIG_HOME") || (Quickshell.env("HOME") + "/.config")
    readonly property string packet: Quickshell.env("VOLUTA_LOGIN_PACKET") || (configHome + "/wallust/assets/generated/login")
    readonly property string readyFile: Quickshell.env("VOLUTA_LOCK_READY")
    readonly property string userName: Quickshell.env("USER")
    property var conf: ({})
    property string password: ""
    property string pending: ""
    property string message: ""
    property bool messageIsError: false
    // The scene stays still until a second after the lock is secure.
    property bool motion: false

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

    Timer {
        id: motionDelay
        interval: 1000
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
                lock.locked = false;
                Qt.callLater(Qt.quit);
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
            if (secure)
                motionDelay.start();
            if (secure && root.readyFile !== "")
                Quickshell.execDetached(["/bin/sh", "-c", "printf ready > \"$1\"", "sh", root.readyFile]);
        }

        WlSessionLockSurface {
            id: surface
            color: root.value("bgColor", "#101014")

            Backdrop {
                anchors.fill: parent
                source: root.file("wallpaper")
                base: root.value("bgColor", "#101014")
                accent: root.value("accentColor", "#b08a5a")
            }

            LoginCard {
                id: card
                anchors.centerIn: parent
                Component.onCompleted: {
                    surfaces.add(card);
                    card.focusInput();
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
