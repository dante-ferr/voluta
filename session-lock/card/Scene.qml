import QtQuick

// Cyber-baroque gloria around the login portal, shared by the greeter and the
// lock. Two instances (plane) run inside LoginCard: "back" sits behind the portal and
// "front" in front of it (never over the form, which LoginCard draws last).
//
// Sprites are the palette-tinted scene-*.png files from the login packet.
// Positions are in portal pixels (centre of each sprite, origin at the
// portal's top-left; the circle centre is the portal centre); k scales a sprite
// from its painted size. Motion uses render-thread animators only and waits
// for card.motion, so the lock never animates before it secures the session.
Item {
    id: scene

    required property Item card
    property string plane: "back"
    property url packet: ""
    readonly property real s: card.s
    readonly property real cx: card.frameWidth / 2
    readonly property real cy: card.frameHeight / 2
    readonly property real reach: card.reach
    readonly property real spread: card.spread
    // The HUD needs to read on dark grounds: the accent lifted toward the ink.
    readonly property color glow: Qt.tint(card.accent, tint(card.ink, 0.5))

    function sprite(name) { return packet.toString() === "" ? "" : packet + "scene-" + name + ".png"; }
    function rand(seed) { const v = Math.sin(seed * 12.9898) * 43758.5453; return v - Math.floor(v); }
    function tint(color, alpha) { return Qt.rgba(color.r, color.g, color.b, alpha); }

    // name, x, y, k, opacity, bob, period(ms), sway(deg), spin(ms/turn, 0 none), drift
    // Every sprite, with its motion, stays inside the circle of `reach` portal
    // pixels around the portal centre, so the screen edges stay empty.
    readonly property var backItems: [
        ["drapery", 402, 60, 0.7, 0.75, 6, 16000, 1, 0, 0],
        ["putto-tumble", 770, -50, 0.28, 0.6, 12, 11000, 8, 0, 8],
        ["angel-trumpet", 100, 15, 0.3, 0.9, 12, 10500, 2, 0, 8],
        ["key", 975, 150, 0.34, 0.6, 10, 10000, 0, 60000, 0],
        ["rosette", -215, 280, 0.27, 0.55, 10, 11000, 0, 90000, 0],
        ["medallion", 1015, 770, 0.28, 0.55, 10, 12000, 0, -70000, 0],
        ["cartouche", -215, 800, 0.27, 0.5, 9, 13000, 3, 0, 0],
        ["archangel-key", -80, 530, 0.55, 1.0, 12, 9200, 1.2, 0, 0],
        ["archangel-lantern", 885, 540, 0.55, 1.0, 12, 9800, 1.2, 0, 0],
        ["cloud", 100, 1105, 0.68, 0.9, 5, 17000, 0, 0, 14],
        ["cloud-small", 710, 1110, 0.64, 0.9, 5, 18000, 0, 0, 14],
        ["mist", 402, 1150, 0.85, 0.6, 4, 12000, 0, 0, 14]
    ]
    readonly property var frontItems: [
        ["putto-halo", 402, -140, 0.31, 0.95, 12, 8000, 3, 0, 6],
        ["putto-ledge", 160, 10, 0.34, 1.0, 5, 7000, 1, 0, 0],
        ["putto-mask", 690, 40, 0.34, 1.0, 10, 8200, 3, 0, 0],
        ["putto-ribbon", -140, 200, 0.3, 1.0, 12, 7600, 3, 0, 8],
        ["cherub-head", 985, 320, 0.27, 0.9, 10, 7200, 4, 0, 0],
        ["halo", -250, 630, 0.28, 0.8, 10, 9000, 0, 0, 0],
        ["shell", 1010, 880, 0.25, 0.75, 9, 10200, 0, 80000, 0],
        ["ribbon", 930, 990, 0.34, 0.85, 10, 11800, 5, 0, 10],
        ["ribbon-long", -130, 985, 0.34, 0.85, 10, 13500, 4, 0, 10],
        ["putto-cloud", 160, 1090, 0.4, 1.0, 8, 9400, 2, 0, 0],
        ["putto-orb", 660, 1075, 0.36, 1.0, 10, 8600, 3, 0, 6],
        ["putto-back", 402, 1205, 0.26, 0.85, 10, 9000, 4, 0, 6]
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

        x: (scene.cx + (spec[1] - scene.cx) * scene.spread) * scene.s - width / 2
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
            readonly property real radius: scene.reach * 0.97 * scene.s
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
            readonly property real radius: scene.reach * 0.86 * scene.s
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
            readonly property real radius: scene.reach * 0.76 * scene.s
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
            // Each mote climbs a vertical chord of the circle.
            readonly property real dx: (r * 2 - 1) * 0.62 * scene.reach
            readonly property real chord: Math.sqrt(scene.reach * scene.reach - dx * dx) * 0.88
            x: (scene.cx + dx * scene.spread) * scene.s
            y: (scene.cy + chord) * scene.s
            opacity: 0
            YAnimator on y {
                running: scene.card.motion
                loops: Animation.Infinite
                from: (scene.cy + mote.chord) * scene.s
                to: (scene.cy - mote.chord * (0.35 + mote.q * 0.55)) * scene.s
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
