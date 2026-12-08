import QtQuick

// Cyber-baroque gloria around the login portal, shared by the greeter and the
// lock. Two instances (plane) run inside LoginCard: "back" sits behind the portal and
// "front" in front of it (never over the form, which LoginCard draws last).
//
// Sprites are the palette-tinted scene-*.png files from the login packet.
// Positions are in portal pixels (centre of each sprite); k scales a sprite
// from its painted size. Motion uses render-thread animators only and waits
// for card.motion, so the lock never animates before it secures the session.
Item {
    id: scene

    required property Item card
    property string plane: "back"
    property url packet: ""
    readonly property real s: card.s
    readonly property real cx: card.frameWidth / 2
    readonly property real cy: card.frameHeight * 0.42
    // The HUD needs to read on dark grounds: the accent lifted toward the ink.
    readonly property color glow: Qt.tint(card.accent, tint(card.ink, 0.5))

    function sprite(name) { return packet.toString() === "" ? "" : packet + "scene-" + name + ".png"; }
    function rand(seed) { const v = Math.sin(seed * 12.9898) * 43758.5453; return v - Math.floor(v); }
    function tint(color, alpha) { return Qt.rgba(color.r, color.g, color.b, alpha); }

    // name, x, y, k, opacity, bob, period(ms), sway(deg), spin(ms/turn, 0 none), drift
    readonly property var backItems: [
        ["cloud-tiny", 1330, 180, 0.9, 0.55, 8, 15000, 0, 0, 40],
        ["rosette", -430, 130, 0.42, 0.5, 10, 11000, 0, 90000, 0],
        ["medallion", 1270, 650, 0.45, 0.5, 12, 12000, 0, -70000, 0],
        ["cartouche", -560, 620, 0.42, 0.45, 9, 13000, 3, 0, 0],
        ["corbel", 1420, 380, 0.42, 0.45, 8, 10500, 4, 0, 0],
        ["column", 1380, 1000, 0.5, 0.45, 6, 14000, 2, 0, 0],
        ["finial", -260, -10, 0.5, 0.5, 10, 9500, 5, 0, 0],
        ["volute", 1520, 120, 0.55, 0.5, 9, 12500, 6, 0, 0],
        ["key", 1180, -10, 0.45, 0.55, 12, 10000, 0, 60000, 0],
        ["ribbon-long", -470, 10, 0.6, 0.5, 14, 13500, 4, 0, 30],
        ["drapery", 402, 70, 0.95, 0.75, 6, 16000, 1, 0, 0],
        ["putto-back", 1450, 560, 0.42, 0.6, 16, 9000, 4, 0, 20],
        ["putto-tumble", -640, 380, 0.4, 0.55, 18, 11000, 10, 0, 20],
        ["putto-halo", 1010, 70, 0.5, 0.85, 14, 8000, 3, 0, 10],
        ["angel-trumpet", -300, 60, 0.6, 0.9, 14, 10500, 2, 0, 16],
        ["archangel-key", -290, 650, 0.78, 1.0, 12, 9200, 1.2, 0, 0],
        ["archangel-lantern", 1095, 660, 0.78, 1.0, 12, 9800, 1.2, 0, 0],
        ["cloud", -420, 960, 1.4, 0.9, 6, 17000, 0, 0, 30],
        ["cloud-small", 1220, 990, 1.3, 0.9, 6, 18000, 0, 0, 30],
        ["mist", 402, 1030, 1.6, 0.6, 4, 12000, 0, 0, 40]
    ]
    readonly property var frontItems: [
        ["putto-ledge", 150, 25, 0.45, 1.0, 6, 7000, 1, 0, 0],
        ["putto-mask", 720, 70, 0.48, 1.0, 12, 8200, 3, 0, 0],
        ["putto-ribbon", -60, 420, 0.5, 1.0, 14, 7600, 3, 0, 8],
        ["putto-orb", 880, 880, 0.55, 1.0, 14, 8600, 3, 0, 8],
        ["putto-cloud", -90, 930, 0.7, 1.0, 10, 9400, 2, 0, 0],
        ["cherub-head", 1050, 260, 0.4, 0.9, 10, 7200, 4, 0, 0],
        ["halo", -520, 260, 0.45, 0.8, 10, 9000, 0, 0, 0],
        ["shell", 1300, 820, 0.38, 0.75, 9, 10200, 0, 80000, 0],
        ["ribbon", 1200, 940, 0.6, 0.85, 12, 11800, 5, 0, 24],
        ["garland", -380, 1010, 0.6, 0.8, 5, 12600, 2, 0, 0]
    ]

    // A Latin inscription for the HUD ring.
    readonly property string legend: "· CLAVIS · LVX · VOLVTA · SVB ROSA · PORTA COELI · NIHIL OBSTAT "

    component Floater: Item {
        id: floater
        property var spec
        readonly property real bob: spec[5]
        readonly property int period: spec[6]
        readonly property real sway: spec[7]
        readonly property int spin: spec[8]
        readonly property real drift: spec[9]
        readonly property real phase: scene.rand(spec[1] * 0.37 + spec[2])

        x: spec[1] * scene.s - width / 2
        y: spec[2] * scene.s - height / 2
        width: art.width
        height: art.height
        opacity: art.status === Image.Ready ? spec[4] : 0
        transform: Translate { id: push }

        Item {
            id: motion
            width: art.width
            height: art.height
            Image {
                id: art
                source: scene.sprite(floater.spec[0])
                width: implicitWidth * floater.spec[3] * scene.s
                height: implicitHeight * floater.spec[3] * scene.s
                asynchronous: true
                smooth: true
                mipmap: true
            }
        }

        SequentialAnimation {
            running: scene.card.motion && floater.bob > 0
            loops: Animation.Infinite
            YAnimator { target: motion; from: -floater.bob * scene.s; to: floater.bob * scene.s; duration: floater.period / 2 * (0.8 + floater.phase * 0.4); easing.type: Easing.InOutSine }
            YAnimator { target: motion; from: floater.bob * scene.s; to: -floater.bob * scene.s; duration: floater.period / 2 * (0.8 + floater.phase * 0.4); easing.type: Easing.InOutSine }
        }
        SequentialAnimation {
            running: scene.card.motion && floater.drift > 0
            loops: Animation.Infinite
            XAnimator { target: motion; from: -floater.drift * scene.s; to: floater.drift * scene.s; duration: floater.period * 0.9; easing.type: Easing.InOutSine }
            XAnimator { target: motion; from: floater.drift * scene.s; to: -floater.drift * scene.s; duration: floater.period * 0.9; easing.type: Easing.InOutSine }
        }
        SequentialAnimation {
            running: scene.card.motion && floater.sway > 0 && floater.spin === 0
            loops: Animation.Infinite
            RotationAnimator { target: motion; from: -floater.sway; to: floater.sway; duration: floater.period * 0.65; easing.type: Easing.InOutSine }
            RotationAnimator { target: motion; from: floater.sway; to: -floater.sway; duration: floater.period * 0.65; easing.type: Easing.InOutSine }
        }
        RotationAnimator {
            target: motion
            running: scene.card.motion && floater.spin !== 0
            loops: Animation.Infinite
            from: 0
            to: floater.spin > 0 ? 360 : -360
            duration: Math.abs(floater.spin)
        }

        // A rejected password startles the host away from the portal.
        SequentialAnimation {
            id: flinch
            NumberAnimation { target: push; property: "x"; to: Math.sign(floater.spec[1] - scene.cx) * 26 * scene.s; duration: 120; easing.type: Easing.OutQuad }
            NumberAnimation { target: push; property: "x"; to: 0; duration: 900; easing.type: Easing.OutElastic }
        }
        Connections {
            target: scene.card
            function onFlinched() { flinch.restart(); }
        }
    }

    // ---- back: gloria rays, HUD rings, inscription -------------------------
    Item {
        id: gloria
        visible: scene.plane === "back"
        x: scene.cx * scene.s
        y: scene.cy * scene.s

        Item {
            id: rays
            readonly property real radius: scene.card.frameHeight * 0.78 * scene.s
            Repeater {
                model: 48
                Rectangle {
                    id: ray
                    required property int index
                    readonly property bool long: index % 2 === 0
                    width: long ? 2 : 1
                    height: rays.radius * (long ? 1 : 0.72)
                    x: -width / 2
                    y: -height
                    transformOrigin: Item.Bottom
                    rotation: index * 7.5
                    antialiasing: true
                    gradient: Gradient {
                        GradientStop { position: 0.0; color: scene.tint(scene.glow, 0) }
                        GradientStop { position: 0.55; color: scene.tint(scene.glow, ray.long ? 0.5 : 0.3) }
                        GradientStop { position: 1.0; color: scene.tint(scene.card.ink, 0) }
                    }
                }
            }
            RotationAnimator on rotation {
                running: scene.card.motion
                from: 0; to: 360; duration: 360000
                loops: Animation.Infinite
            }
        }

        // Outer ring: hairline plus tick marks, turning against the rays.
        Item {
            id: ticks
            readonly property real radius: scene.card.frameHeight * 0.6 * scene.s
            Rectangle {
                x: -ticks.radius; y: -ticks.radius
                width: ticks.radius * 2; height: width
                radius: width / 2
                color: "transparent"
                border.width: 1.5
                border.color: scene.tint(scene.glow, 0.6)
            }
            Repeater {
                model: 120
                Rectangle {
                    required property int index
                    width: 1
                    height: (index % 10 === 0 ? 18 : 8) * scene.s
                    x: -width / 2
                    y: -ticks.radius
                    // Rotate about the ring centre.
                    transform: Rotation { origin.x: 0.5; origin.y: ticks.radius; angle: index * 3 }
                    color: scene.tint(index % 10 === 0 ? scene.card.ink : scene.glow, index % 10 === 0 ? 0.85 : 0.6)
                }
            }
            RotationAnimator on rotation {
                running: scene.card.motion
                from: 0; to: -360; duration: 240000
                loops: Animation.Infinite
            }
        }

        // Inner inscription ring.
        Item {
            id: legend
            readonly property real radius: scene.card.frameHeight * 0.53 * scene.s
            Rectangle {
                x: -legend.radius - 10 * scene.s; y: x
                width: (legend.radius + 10 * scene.s) * 2; height: width
                radius: width / 2
                color: "transparent"
                border.width: 1
                border.color: scene.tint(scene.glow, 0.45)
            }
            Repeater {
                model: scene.legend.length
                Text {
                    required property int index
                    text: scene.legend.charAt(index)
                    color: scene.tint(scene.card.ink, 0.7)
                    font.family: scene.card.serif
                    font.pixelSize: 16 * scene.s
                    font.weight: Font.DemiBold
                    x: -width / 2
                    y: -legend.radius
                    transform: Rotation { origin.x: width / 2; origin.y: legend.radius; angle: index * 360 / scene.legend.length }
                }
            }
            RotationAnimator on rotation {
                running: scene.card.motion
                from: 0; to: 360; duration: 200000
                loops: Animation.Infinite
            }
        }
    }

    Repeater {
        model: scene.plane === "back" ? scene.backItems : scene.frontItems
        Floater {
            required property var modelData
            spec: modelData
        }
    }

    // ---- front: rising motes of light ---------------------------------------
    Repeater {
        model: scene.plane === "front" ? 30 : 0
        Rectangle {
            id: mote
            required property int index
            readonly property real r: scene.rand(index + 1)
            readonly property real q: scene.rand(index * 7 + 3)
            width: (2 + q * 3.5) * scene.s
            height: width
            rotation: 45
            antialiasing: true
            color: q > 0.6 ? scene.card.ink : scene.glow
            x: (-0.55 + r * 2.1) * scene.card.frameWidth * scene.s
            y: scene.card.frameHeight * scene.s
            opacity: 0
            YAnimator on y {
                running: scene.card.motion
                loops: Animation.Infinite
                from: scene.card.frameHeight * (1.0 + mote.q * 0.1) * scene.s
                to: scene.card.frameHeight * (0.05 + mote.r * 0.3) * scene.s
                duration: 14000 + mote.q * 12000
            }
            SequentialAnimation on opacity {
                running: scene.card.motion
                loops: Animation.Infinite
                PauseAnimation { duration: mote.r * 3000 }
                OpacityAnimator { from: 0; to: 0.75; duration: 3000 + mote.q * 2000; easing.type: Easing.InOutSine }
                OpacityAnimator { from: 0.75; to: 0; duration: 9000 + mote.q * 8000; easing.type: Easing.InOutSine }
            }
        }
    }
}
