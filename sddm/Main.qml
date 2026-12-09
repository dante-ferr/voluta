import QtQuick
import QtQuick.Window
import "card"
import "card/displays.js" as Displays

// Voluta SDDM greeter. The card and backdrop are the same QML files the
// session lock uses (session-lock/card), so startup and lock look identical.
// SDDM provides config, userModel, sessionModel, keyboard and sddm.
//
// theme.conf and shared/ point at the user-writable login packet that the
// palette watcher mirrors from ~/.config/wallust/assets/generated/login.
Item {
    id: root

    function value(key, fallback) {
        const found = config[key];
        return found === undefined || found === null || found === "" ? fallback : found;
    }
    function shared(key) {
        const name = String(value(key, ""));
        return name === "" || name.indexOf("/") >= 0 ? "" : Qt.resolvedUrl("shared/" + name);
    }

    // SDDM loads one copy of this theme per screen. The main screen shows the
    // card; the others show a painting.
    readonly property var current: ({ name: Screen.name })
    readonly property bool art: shared("artLandscape") !== "" && shared("artPortrait") !== ""
        && Displays.secondary(Qt.application.screens, current, String(value("mainDisplay", "")),
                              String(value("mainModel", "")), String(value("mainSerial", "")))
    readonly property int turn: Displays.rotation(Qt.application.screens, current,
                                                  String(value("rotatedDisplays", "")), width, height)

    // SDDM focuses X's primary screen, which need not be the chosen one.
    Timer {
        interval: 400
        running: true
        repeat: true
        property int tries: 0
        onTriggered: {
            if (!root.art && Qt.application.screens.length > 1) {
                root.Window.window?.requestActivate();
                card.focusInput();
            }
            running = ++tries < 4;
        }
    }

    // Runs once the password is accepted: the card's view enters the portal
    // and the paintings rise out of sight.
    property real departure: 0
    NumberAnimation {
        id: depart
        target: root
        property: "departure"
        to: 1
        duration: 600
        easing.type: Easing.InOutSine
    }

    property var users: []
    property var sessions: []
    property bool busy: false

    function collectUsers() {
        const list = [];
        for (let i = 0; i < userRows.count; i++) {
            const row = userRows.itemAt(i);
            if (!row)
                continue;
            // The packet owner's avatar beats SDDM's default face, which
            // cannot be read from a private home directory.
            const own = row.userName === String(value("userName", ""));
            // SDDM's stock silhouettes clash with the card; the initial is used instead.
            let icon = String(row.userIcon || "");
            if (icon.indexOf("/sddm/faces/") >= 0)
                icon = "";
            if (own && shared("avatar") !== "")
                icon = shared("avatar");
            list.push({ name: row.userName, label: row.userLabel || row.userName, icon: icon });
        }
        users = list;
        let index = list.findIndex(entry => entry.name === userModel.lastUser);
        card.userIndex = index < 0 ? 0 : index;
    }
    function collectSessions() {
        const list = [];
        for (let i = 0; i < sessionRows.count; i++)
            list.push(sessionRows.itemAt(i)?.sessionName ?? "");
        sessions = list;
        card.sessionIndex = Math.max(0, Math.min(sessionModel.lastIndex, list.length - 1));
    }

    Repeater {
        id: userRows
        model: userModel
        delegate: Item {
            required property string name
            required property string realName
            required property string icon
            readonly property string userName: name
            readonly property string userLabel: realName
            readonly property string userIcon: icon
        }
        onCountChanged: Qt.callLater(root.collectUsers)
    }
    Repeater {
        id: sessionRows
        model: sessionModel
        delegate: Item {
            required property string name
            readonly property string sessionName: name
        }
        onCountChanged: Qt.callLater(root.collectSessions)
    }

    Item {
        id: stage
        anchors.centerIn: parent
        width: root.turn % 180 === 0 ? root.width : root.height
        height: root.turn % 180 === 0 ? root.height : root.width
        rotation: root.turn

    Backdrop {
        visible: !root.art
        anchors.fill: parent
        source: root.shared("wallpaper") !== "" ? root.shared("wallpaper") : Qt.resolvedUrl("Backgrounds/wallpaper.jpg")
        base: root.value("bgColor", "#101014")
        accent: root.value("accentColor", "#b08a5a")
    }

    LoginCard {
        id: card
        visible: !root.art
        departure: root.departure
        anchors.centerIn: parent
        mode: "login"
        base: root.value("bgColor", "#101014")
        ink: root.value("fgColor", "#f0e6da")
        accent: root.value("accentColor", "#b08a5a")
        accent2: root.value("accent2Color", "#6f86a8")
        alert: root.value("alertColor", "#c2554a")
        frameSource: root.shared("frame")
        glassSource: root.shared("glass")
        scenePacket: String(root.value("scene", "")) === "1" ? Qt.resolvedUrl("shared/") : ""
        frameWidth: Number(root.value("frameWidth", 624))
        frameHeight: Number(root.value("frameHeight", 1040))
        content: Qt.rect(Number(root.value("contentLeft", 111)), Number(root.value("contentTop", 311)),
                         Number(root.value("contentWidth", 330)), Number(root.value("contentHeight", 585)))
        users: root.users
        sessions: root.sessions
        capsLock: keyboard.capsLock
        busy: root.busy
        powerActions: {
            const actions = [];
            if (sddm.canSuspend)
                actions.push({ id: "suspend", icon: "\u{F0904}", label: "Suspend" });
            if (sddm.canReboot)
                actions.push({ id: "reboot", icon: "\u{F0709}", label: "Restart" });
            if (sddm.canPowerOff)
                actions.push({ id: "poweroff", icon: "\u{F0425}", label: "Shut down" });
            return actions;
        }
        onSubmitted: (user, password, session) => {
            root.busy = true;
            message = "";
            sddm.login(user, password, session);
        }
        onPowerRequested: id => {
            if (id === "suspend")
                sddm.suspend();
            else if (id === "reboot")
                sddm.reboot();
            else if (id === "poweroff")
                sddm.powerOff();
        }
        Component.onCompleted: focusInput()
    }

    Veil {
        anchors.fill: parent
        visible: !root.art && opacity > 0
        departure: root.departure
        color: root.value("bgColor", "#101014")
    }

    Rectangle {
        anchors.fill: parent
        visible: root.art
        color: root.value("bgColor", "#101014")
    }

    Loader {
        width: parent.width
        height: parent.height
        y: -height * root.departure
        active: root.art
        sourceComponent: ArtPane {
            landscape: root.shared("artLandscape")
            portrait: root.shared("artPortrait")
            base: root.value("bgColor", "#101014")
            ink: root.value("fgColor", "#f0e6da")
            accent: root.value("accentColor", "#b08a5a")
        }
    }
    }

    Connections {
        target: sddm
        function onLoginFailed() {
            root.busy = false;
            card.fail("");
        }
        function onLoginSucceeded() {
            card.message = "Welcome";
            card.messageIsError = false;
            depart.start();
        }
    }
}
