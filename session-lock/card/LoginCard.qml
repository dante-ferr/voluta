import QtQuick
import QtQuick.Effects

// The Voluta login card, shared verbatim by the SDDM greeter and the
// Quickshell session lock. It only draws and collects input; the host decides
// how a password is checked (sddm.login or PAM) and reports back through
// busy/message/fail(). Keep this file free of SDDM and Quickshell imports.
//
// The plate is the cyber-baroque portal from the login packet (or the
// session-menu frame when the scene artwork is absent), tinted per palette,
// with the animated gloria of Scene.qml behind and in front of it. All other
// paint comes from the five palette tokens below; muted and hover tones are
// derived from them, never fixed.
Item {
    id: card

    // Palette tokens (Wallust): background, ink, menu accents, alert.
    property color base: "#101014"
    property color ink: "#f0e6da"
    property color accent: "#b08a5a"
    property color accent2: "#6f86a8"
    property color alert: "#c2554a"

    // Published artwork; the content rectangle is in frame pixels.
    property url frameSource: ""
    property url glassSource: ""
    property int frameWidth: 624
    property int frameHeight: 1040
    property rect content: Qt.rect(111, 311, 330, 585)
    // Fraction of the parent height the frame may use.
    property real fill: 0.9
    // Folder URL of the palette-tinted scene sprites; empty hides the scene.
    property url scenePacket: ""
    // Hosts hold this false until the first frame is safely on screen.
    property bool motion: true

    // 0 at rest, 1 once the view has passed through the doorway. The card must
    // be centred in its parent.
    property real departure: 0
    // 0 to 1 as the card first appears; the form rises and fades in late.
    property real entrance: 1
    // Hosts set this from their backdrop; the arrival waits for every image.
    property bool groundReady: true
    readonly property bool assetsReady: groundReady
        && (glassSource.toString() === "" || glass.status !== Image.Loading)
        && (frameSource.toString() === "" || frame.status !== Image.Loading)
    readonly property real doorX: (content.x + content.width / 2) * s
    readonly property real doorY: (content.y + content.height / 2) * s
    // Enough for the doorway to cover the whole screen.
    readonly property real zoom: !parent ? 1 : 1.2 * Math.max(parent.width / (content.width * s),
                                                              parent.height / (content.height * s))
    // Exponential growth reads as a steady approach.
    transform: [
        Scale {
            origin.x: card.doorX
            origin.y: card.doorY
            xScale: Math.pow(card.zoom, card.departure)
            yScale: xScale
        },
        Translate {
            x: (card.width / 2 - card.doorX) * card.departure
            y: (card.height / 2 - card.doorY) * card.departure
        }
    ]

    // "login" (startup greeter) or "lock" (session lock).
    property string mode: "login"
    // [{ name, label, icon }]; the lock passes exactly one user.
    property var users: []
    property int userIndex: 0
    // Session names (login only); hidden when empty.
    property var sessions: []
    property int sessionIndex: 0
    // [{ id, icon, label }]; each needs two presses.
    property var powerActions: []

    property bool busy: false
    property bool capsLock: false
    property string message: ""
    property bool messageIsError: false
    // Mirrors the field so several lock surfaces can show one password.
    property string password: ""

    signal submitted(string user, string password, int session)
    signal passwordEdited(string text)
    signal powerRequested(string id)
    signal flinched()

    // With the scene, everything sits in a circle of `reach` portal pixels
    // around the portal centre, sized to the screen's shorter side so the
    // screen edges stay empty. Without it, the frame fills the height.
    readonly property real reach: scenePacket.toString() !== "" ? 780 : 0
    readonly property real s: Math.min(1.25, Math.max(0.3, !parent ? 1 : reach > 0
        ? Math.min(parent.width, parent.height) * 0.92 / (2 * reach)
        : Math.min(parent.height * fill / frameHeight, parent.width * 0.92 / frameWidth)))
    // Spare width on landscape screens stretches the circle into an ellipse:
    // sprite centres move outward horizontally by up to 30%, sizes unchanged.
    readonly property real spread: !parent || reach <= 0 ? 1
        : Math.max(1, Math.min(1.3, parent.width * 0.9 / (2 * reach * s)))
    // Form text and controls keep a readable size when the portal is small.
    readonly property real u: Math.max(s, 0.8)
    readonly property var user: users.length > 0 ? users[Math.max(0, Math.min(userIndex, users.length - 1))] : ({ name: "", label: "", icon: "" })
    readonly property color muted: Qt.rgba(ink.r, ink.g, ink.b, 0.62)
    readonly property color faint: Qt.rgba(ink.r, ink.g, ink.b, 0.42)
    readonly property string serif: "Cinzel"
    readonly property string mono: "JetBrains Mono"
    readonly property string glyphs: "JetBrainsMono Nerd Font"
    property date now: new Date()

    function tint(color, alpha) { return Qt.rgba(color.r, color.g, color.b, alpha); }

    function submit() {
        if (busy || input.text.length === 0)
            return;
        submitted(user.name, input.text, sessionIndex);
    }

    // Host calls this after a rejected password.
    function fail(text) {
        message = text || "That password was not accepted";
        messageIsError = true;
        input.text = "";
        passwordEdited("");
        shake.restart();
        flinched();
        input.forceActiveFocus();
    }

    function focusInput() { input.forceActiveFocus(); }

    function cycle(list, index, step) {
        return list.length === 0 ? 0 : (index + step + list.length) % list.length;
    }

    width: frameWidth * s
    height: frameHeight * s

    onPasswordChanged: if (input.text !== password) input.text = password

    Timer {
        interval: 1000
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: card.now = new Date()
    }

    Scene {
        anchors.fill: parent
        card: card
        plane: "back"
        packet: card.scenePacket
        visible: card.scenePacket.toString() !== ""
    }

    Item {
        id: plate
        anchors.fill: parent

        // Tinted glass in the exact shape of the frame's opening.
        Image {
            id: glass
            anchors.fill: parent
            source: card.glassSource
            asynchronous: true
            visible: false
        }
        MultiEffect {
            anchors.fill: glass
            source: glass
            visible: glass.status === Image.Ready
            colorization: 1.0
            colorizationColor: card.base
            opacity: 0.86
        }
        // Without published artwork, keep a plain plate behind the content.
        Rectangle {
            visible: glass.status !== Image.Ready
            x: card.content.x * card.s - 14 * card.s
            y: card.content.y * card.s - 24 * card.s
            width: card.content.width * card.s + 28 * card.s
            height: card.content.height * card.s + 40 * card.s
            color: card.tint(card.base, 0.86)
            border.width: 1
            border.color: card.tint(card.accent, 0.6)
        }
        Image {
            id: frame
            anchors.fill: parent
            source: card.frameSource
            asynchronous: true
            opacity: status === Image.Ready ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 350; easing.type: Easing.OutCubic } }
            smooth: true
            mipmap: true
        }
    }

    Scene {
        anchors.fill: parent
        card: card
        plane: "front"
        packet: card.scenePacket
        visible: card.scenePacket.toString() !== ""
    }

    component Diamond: Rectangle {
        property real size: 7
        width: size
        height: size
        rotation: 45
        antialiasing: true
    }

    component Rule: Item {
        id: rule
        property color color: card.accent
        width: parent ? parent.width : 0
        height: 12 * card.s
        Rectangle {
            anchors.verticalCenter: parent.verticalCenter
            anchors.left: parent.left
            anchors.right: centre.left
            anchors.rightMargin: 8 * card.s
            height: 1
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: card.tint(rule.color, 0) }
                GradientStop { position: 1; color: card.tint(rule.color, 0.8) }
            }
        }
        Diamond {
            id: centre
            anchors.centerIn: parent
            size: 6 * card.s
            color: "transparent"
            border.width: 1
            border.color: rule.color
            Diamond { anchors.centerIn: parent; size: 2.4 * card.s; color: rule.color; rotation: 0 }
        }
        Rectangle {
            anchors.verticalCenter: parent.verticalCenter
            anchors.left: centre.right
            anchors.leftMargin: 8 * card.s
            anchors.right: parent.right
            height: 1
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: card.tint(rule.color, 0.8) }
                GradientStop { position: 1; color: card.tint(rule.color, 0) }
            }
        }
    }

    component Chevron: MouseArea {
        id: chevron
        property string glyph
        width: 26 * card.s
        height: 26 * card.s
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        Text {
            anchors.centerIn: parent
            text: chevron.glyph
            color: chevron.containsMouse ? card.accent : card.muted
            font.family: card.serif
            font.pixelSize: 18 * card.s
        }
    }

    Item {
        id: aperture
        // The form is gone before it grows large.
        opacity: Math.max(0, 1 - card.departure * 3)
                 * Math.min(1, Math.max(0, (card.entrance - 0.35) / 0.55))
        x: card.content.x * card.s
        y: card.content.y * card.s + (1 - Math.min(1, Math.max(0, (card.entrance - 0.35) / 0.65))) * 22 * card.u
        width: card.content.width * card.s
        height: card.content.height * card.s

        // Heading: mark, clock, date.
        Column {
            id: heading
            anchors.top: parent.top
            anchors.topMargin: 8 * card.u
            anchors.left: parent.left
            anchors.right: parent.right
            spacing: 2 * card.u

            Text {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                text: "VOLUTA"
                color: card.accent
                font.family: card.serif
                font.pixelSize: 12 * card.u
                font.weight: Font.DemiBold
                font.letterSpacing: 7 * card.u
            }
            Text {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                text: Qt.formatTime(card.now, "HH:mm")
                color: card.ink
                font.family: card.serif
                font.pixelSize: 66 * card.u
                font.weight: Font.Medium
                style: Text.Raised
                styleColor: card.tint(card.base, 0.8)
            }
            Text {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                text: Qt.formatDate(card.now, "dddd · d MMMM").toUpperCase()
                color: card.muted
                font.family: card.mono
                font.pixelSize: 10.5 * card.u
                font.letterSpacing: 1.2 * card.u
            }
            Item { width: 1; height: 10 * card.u }
            Rule { width: parent.width * 0.82; anchors.horizontalCenter: parent.horizontalCenter }
        }

        // Identity and password, centred in the room below the heading.
        Column {
            id: form
            y: {
                const top = heading.y + heading.height;
                return top + Math.max(0, (aperture.height - top - height) / 2);
            }
            anchors.left: parent.left
            anchors.right: parent.right
            spacing: 10 * card.u

            // Avatar with a slow orbit of four diamonds.
            Item {
                id: avatar
                width: 104 * card.u
                height: width
                anchors.horizontalCenter: parent.horizontalCenter

                Item {
                    id: orbit
                    anchors.fill: parent
                    Rectangle {
                        anchors.fill: parent
                        radius: width / 2
                        color: "transparent"
                        border.width: 1
                        border.color: card.tint(card.accent2, 0.55)
                    }
                    Repeater {
                        model: 4
                        Diamond {
                            required property int index
                            size: 6 * card.u
                            color: index % 2 === 0 ? card.accent : card.accent2
                            x: orbit.width / 2 + Math.cos(index * Math.PI / 2) * orbit.width / 2 - width / 2
                            y: orbit.height / 2 + Math.sin(index * Math.PI / 2) * orbit.height / 2 - height / 2
                        }
                    }
                    RotationAnimator on rotation {
                        from: 0
                        to: 360
                        duration: 60000
                        loops: Animation.Infinite
                        running: true
                    }
                }

                Rectangle {
                    id: disc
                    anchors.centerIn: parent
                    width: 82 * card.u
                    height: width
                    radius: width / 2
                    color: card.tint(card.base, 0.9)
                    border.width: 1.5
                    border.color: card.accent
                    Text {
                        anchors.centerIn: parent
                        visible: face.status !== Image.Ready
                        text: (card.user.label || card.user.name || "?").charAt(0).toUpperCase()
                        color: card.accent
                        font.family: card.serif
                        font.pixelSize: 36 * card.u
                        font.weight: Font.DemiBold
                    }
                }
                Image {
                    id: face
                    anchors.centerIn: parent
                    width: disc.width - 6
                    height: width
                    source: card.user.icon || ""
                    sourceSize: Qt.size(width * 2, height * 2)
                    fillMode: Image.PreserveAspectCrop
                    asynchronous: true
                    visible: false
                }
                Rectangle {
                    id: faceMask
                    anchors.fill: face
                    radius: width / 2
                    visible: false
                    layer.enabled: true
                }
                MultiEffect {
                    anchors.fill: face
                    source: face
                    visible: face.status === Image.Ready
                    maskEnabled: true
                    maskSource: faceMask
                }
            }

            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 4 * card.u
                Chevron {
                    glyph: "‹"
                    visible: card.users.length > 1
                    onClicked: card.userIndex = card.cycle(card.users, card.userIndex, -1)
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    width: Math.min(implicitWidth, aperture.width - 64 * card.u)
                    elide: Text.ElideRight
                    text: card.user.label || card.user.name
                    color: card.ink
                    font.family: card.serif
                    font.pixelSize: 19 * card.u
                    font.weight: Font.DemiBold
                    font.letterSpacing: 1.5 * card.u
                }
                Chevron {
                    glyph: "›"
                    visible: card.users.length > 1
                    onClicked: card.userIndex = card.cycle(card.users, card.userIndex, 1)
                }
            }

            // Password field: bracketed glass slab, diamonds instead of dots.
            Item {
                id: field
                width: parent.width
                height: 46 * card.u
                transform: Translate { id: shift }

                SequentialAnimation {
                    id: shake
                    NumberAnimation { target: shift; property: "x"; to: -10 * card.u; duration: 45 }
                    NumberAnimation { target: shift; property: "x"; to: 9 * card.u; duration: 70 }
                    NumberAnimation { target: shift; property: "x"; to: -6 * card.u; duration: 60 }
                    NumberAnimation { target: shift; property: "x"; to: 3 * card.u; duration: 50 }
                    NumberAnimation { target: shift; property: "x"; to: 0; duration: 40 }
                }

                Rectangle {
                    anchors.fill: parent
                    color: card.tint(card.base, 0.7)
                    border.width: 1
                    border.color: card.messageIsError && card.message !== "" ? card.alert
                        : card.tint(card.accent, input.activeFocus ? 0.85 : 0.4)
                    Behavior on border.color { ColorAnimation { duration: 160 } }
                }

                // Corner brackets.
                Repeater {
                    model: 4
                    Item {
                        required property int index
                        id: bracket
                        readonly property bool atRight: index % 2 === 1
                        readonly property bool atBottom: index > 1
                        width: 9 * card.u
                        height: 9 * card.u
                        x: atRight ? field.width - width + 3 : -3
                        y: atBottom ? field.height - height + 3 : -3
                        Rectangle { width: bracket.width; height: 1.5; color: card.accent; y: bracket.atBottom ? bracket.height - height : 0 }
                        Rectangle { width: 1.5; height: bracket.height; color: card.accent; x: bracket.atRight ? bracket.width - width : 0 }
                    }
                }

                TextInput {
                    id: input
                    anchors.fill: parent
                    anchors.leftMargin: 16 * card.u
                    anchors.rightMargin: 46 * card.u
                    verticalAlignment: TextInput.AlignVCenter
                    echoMode: TextInput.Password
                    passwordMaskDelay: 0
                    color: "transparent"
                    selectionColor: "transparent"
                    selectedTextColor: "transparent"
                    cursorDelegate: Item {}
                    selectByMouse: false
                    focus: true
                    font.pixelSize: 14 * card.u
                    enabled: !card.busy
                    onTextEdited: {
                        if (card.messageIsError)
                            card.message = "";
                        card.passwordEdited(text);
                    }
                    onAccepted: card.submit()
                    Keys.onEscapePressed: { text = ""; card.passwordEdited(""); }
                    Keys.onUpPressed: card.userIndex = card.cycle(card.users, card.userIndex, -1)
                    Keys.onDownPressed: card.userIndex = card.cycle(card.users, card.userIndex, 1)
                }

                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    x: input.x
                    visible: input.text.length === 0
                    text: card.mode === "lock" ? "Unlock" : "Password"
                    color: card.faint
                    font.family: card.serif
                    font.pixelSize: 13 * card.u
                    font.letterSpacing: 3 * card.u
                }

                Row {
                    id: diamonds
                    x: input.x
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 7 * card.u
                    Repeater {
                        model: Math.max(0, Math.min(input.text.length, Math.floor(input.width / (14 * card.u))))
                        Diamond {
                            size: 7 * card.u
                            color: card.accent
                            NumberAnimation on scale { from: 0; to: 1; duration: 140; easing.type: Easing.OutBack }
                        }
                    }
                }

                MouseArea {
                    id: go
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.bottom: parent.bottom
                    width: 44 * card.u
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: card.submit()
                    Diamond {
                        anchors.centerIn: parent
                        size: 20 * card.u
                        color: go.containsMouse && !card.busy ? card.tint(card.accent, 0.3) : "transparent"
                        border.width: 1
                        border.color: input.text.length > 0 || card.busy ? card.accent : card.faint
                        RotationAnimator on rotation {
                            running: card.busy
                            from: 45
                            to: 405
                            duration: 900
                            loops: Animation.Infinite
                            alwaysRunToEnd: true
                        }
                    }
                    Text {
                        anchors.centerIn: parent
                        visible: !card.busy
                        text: "\u{F0142}"
                        color: input.text.length > 0 ? card.accent : card.faint
                        font.family: card.glyphs
                        font.pixelSize: 15 * card.u
                    }
                }
            }

            Text {
                width: parent.width
                height: 16 * card.u
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                text: card.message !== "" ? card.message : (card.capsLock ? "Caps Lock is on" : "")
                color: card.messageIsError || card.capsLock ? card.alert : card.muted
                font.family: card.mono
                font.pixelSize: 10.5 * card.u
                font.letterSpacing: 0.5 * card.u
            }

            Rule {
                visible: card.sessions.length > 0 || card.powerActions.length > 0
                width: parent.width * 0.6
                anchors.horizontalCenter: parent.horizontalCenter
                color: card.accent2
            }

            Row {
                visible: card.sessions.length > 0
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 2 * card.u
                Chevron {
                    glyph: "‹"
                    visible: card.sessions.length > 1
                    onClicked: card.sessionIndex = card.cycle(card.sessions, card.sessionIndex, -1)
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    width: Math.min(implicitWidth, aperture.width - 64 * card.u)
                    elide: Text.ElideRight
                    text: card.sessions[card.sessionIndex] || ""
                    color: card.muted
                    font.family: card.mono
                    font.pixelSize: 11 * card.u
                }
                Chevron {
                    glyph: "›"
                    visible: card.sessions.length > 1
                    onClicked: card.sessionIndex = card.cycle(card.sessions, card.sessionIndex, 1)
                }
            }

            Row {
                visible: card.powerActions.length > 0
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 14 * card.u
                Repeater {
                    id: powerRow
                    model: card.powerActions
                    MouseArea {
                        id: power
                        required property var modelData
                        property bool armed: false
                        width: 34 * card.u
                        height: 34 * card.u
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            if (armed) {
                                armed = false;
                                card.powerRequested(modelData.id);
                            } else {
                                armed = true;
                                disarm.restart();
                            }
                        }
                        Timer { id: disarm; interval: 3000; onTriggered: power.armed = false }
                        Diamond {
                            anchors.centerIn: parent
                            size: 24 * card.u
                            color: power.armed ? card.tint(card.alert, 0.35) : (power.containsMouse ? card.tint(card.accent, 0.22) : "transparent")
                            border.width: 1
                            border.color: power.armed ? card.alert : (power.containsMouse ? card.accent : card.faint)
                        }
                        Text {
                            anchors.centerIn: parent
                            text: power.armed ? "\u{F012C}" : power.modelData.icon
                            color: power.armed ? card.alert : (power.containsMouse ? card.accent : card.muted)
                            font.family: card.glyphs
                            font.pixelSize: 15 * card.u
                        }
                    }
                }
            }
            Text {
                width: parent.width
                height: 12 * card.u
                visible: card.powerActions.length > 0
                horizontalAlignment: Text.AlignHCenter
                text: {
                    for (let i = 0; i < powerRow.count; i++) {
                        const item = powerRow.itemAt(i);
                        if (item && item.armed)
                            return "Press again to " + item.modelData.label.toLowerCase();
                    }
                    return "";
                }
                color: card.alert
                font.family: card.mono
                font.pixelSize: 9.5 * card.u
            }
        }
    }
}
