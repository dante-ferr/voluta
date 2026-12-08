import QtQuick
import QtQuick.Window
import "../session-lock/card"

// Windowed preview of the shared login/lock screen. Run tools/preview-login.sh.
//   Tab     switch between the startup greeter and the lock
//   Enter   (with any text) pretend the password was wrong: shake + flinch
//   Ctrl+A  show the painting of a secondary display (resize for portrait)
//   Space   pause / resume the scene motion (when the field is empty)
//   F11     toggle fullscreen; Escape clears the field, then closes
Window {
    id: win
    width: 1600
    height: 900
    visible: true
    title: "Voluta login preview"

    readonly property string packet: Qt.application.arguments[Qt.application.arguments.length - 1]
    property var conf: ({})
    property string mode: "login"
    property bool motion: true
    // `tools/preview-login.sh art` starts on the painting.
    property bool art: Qt.application.arguments.indexOf("art") >= 0

    function value(key, fallback) {
        const found = conf[key];
        return found === undefined || found === "" ? fallback : found;
    }
    function file(key) {
        const name = value(key, "");
        return name === "" ? "" : "file://" + packet + "/" + name;
    }

    Component.onCompleted: {
        const request = new XMLHttpRequest();
        request.open("GET", "file://" + packet + "/theme.conf", false);
        request.send();
        const result = {};
        for (const line of request.responseText.split("\n")) {
            const match = /^\s*([A-Za-z]\w*)\s*=\s*(.*?)\s*$/.exec(line);
            if (match)
                result[match[1]] = match[2];
        }
        conf = result;
        card.focusInput();
    }

    color: value("bgColor", "#101014")

    Backdrop {
        anchors.fill: parent
        source: win.file("wallpaper")
        base: win.value("bgColor", "#101014")
        accent: win.value("accentColor", "#b08a5a")
    }

    LoginCard {
        id: card
        anchors.centerIn: parent
        mode: win.mode
        motion: win.motion
        base: win.value("bgColor", "#101014")
        ink: win.value("fgColor", "#f0e6da")
        accent: win.value("accentColor", "#b08a5a")
        accent2: win.value("accent2Color", "#6f86a8")
        alert: win.value("alertColor", "#c2554a")
        frameSource: win.file("frame")
        glassSource: win.file("glass")
        scenePacket: win.value("scene", "") === "1" ? "file://" + win.packet + "/" : ""
        frameWidth: Number(win.value("frameWidth", 624))
        frameHeight: Number(win.value("frameHeight", 1040))
        content: Qt.rect(Number(win.value("contentLeft", 111)), Number(win.value("contentTop", 311)),
                         Number(win.value("contentWidth", 330)), Number(win.value("contentHeight", 585)))
        users: win.mode === "lock"
            ? [{ name: win.value("userName", "user"), label: win.value("userLabel", "User"), icon: win.file("avatar") }]
            : [{ name: win.value("userName", "user"), label: win.value("userLabel", "User"), icon: win.file("avatar") },
               { name: "guest", label: "Guest", icon: "" }]
        sessions: win.mode === "lock" ? [] : ["Hyprland (uwsm-managed)", "Hyprland"]
        powerActions: win.mode === "lock" ? [] : [
            { id: "suspend", icon: "\u{F0904}", label: "Suspend" },
            { id: "reboot", icon: "\u{F0709}", label: "Restart" },
            { id: "poweroff", icon: "\u{F0425}", label: "Shut down" }
        ]
        onPasswordEdited: text => password = text
        onSubmitted: { busy = true; reject.start(); }
        onPowerRequested: id => { message = "Preview: " + id + " not run"; messageIsError = false; }
    }

    ArtPane {
        anchors.fill: parent
        visible: win.art
        landscape: win.file("artLandscape")
        portrait: win.file("artPortrait")
        base: win.value("bgColor", "#101014")
        ink: win.value("fgColor", "#f0e6da")
        accent: win.value("accentColor", "#b08a5a")
    }

    Timer {
        id: reject
        interval: 700
        onTriggered: { card.busy = false; card.fail(""); }
    }

    Shortcut { sequence: "Tab"; onActivated: { win.mode = win.mode === "login" ? "lock" : "login"; card.focusInput(); } }
    Shortcut { sequence: "Space"; enabled: card.password === ""; onActivated: win.motion = !win.motion }
    Shortcut { sequence: "Ctrl+A"; onActivated: win.art = !win.art }
    Shortcut { sequence: "F11"; onActivated: win.visibility = win.visibility === Window.FullScreen ? Window.Windowed : Window.FullScreen }
    Shortcut { sequence: "Escape"; enabled: card.password === ""; onActivated: Qt.quit() }

    Text {
        visible: !win.art
        anchors.left: parent.left
        anchors.bottom: parent.bottom
        anchors.margins: 30
        text: win.mode + (win.motion ? "" : " · paused") + "   Tab mode · Enter wrong password · Space motion · Ctrl+A art · F11 fullscreen · Esc quit"
        color: Qt.rgba(1, 1, 1, 0.45)
        font.family: "JetBrains Mono"
        font.pixelSize: 11
    }
}
