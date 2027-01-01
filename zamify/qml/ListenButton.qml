import QtQuick
import QtQuick.Templates as T
import org.kde.kirigami as Kirigami

// Round button whose halo follows the loudness of the recording.
T.AbstractButton {
    id: button

    property bool listening: false
    property real level: 0

    // The colors of the app icon, zamify.svg.
    readonly property color topColor: "#fb923c"
    readonly property color bottomColor: "#ea580c"

    function shade(base: color): color {
        return down ? Qt.darker(base, 1.15) : hovered ? Qt.lighter(base, 1.08) : base;
    }

    implicitWidth: Kirigami.Units.gridUnit * 9
    implicitHeight: implicitWidth

    text: listening ? "Stop listening" : "Identify song"
    Accessible.name: text
    Keys.onReturnPressed: clicked()
    Keys.onEnterPressed: clicked()

    HoverHandler {
        cursorShape: Qt.PointingHandCursor
    }

    background: Item {
        Repeater {
            model: 2

            Rectangle {
                required property int index

                anchors.centerIn: parent
                width: button.width
                height: width
                radius: width / 2
                color: button.bottomColor
                opacity: button.listening ? 0.22 - index * 0.1 : 0
                scale: button.listening ? 1.08 + index * 0.1 + button.level * (0.25 + index * 0.25) : 1

                Behavior on scale {
                    NumberAnimation { duration: 120; easing.type: Easing.OutQuad }
                }
                Behavior on opacity {
                    NumberAnimation { duration: Kirigami.Units.longDuration }
                }
            }
        }

        Rectangle {
            anchors.fill: parent
            radius: width / 2
            gradient: Gradient {
                GradientStop { position: 0; color: button.shade(button.topColor) }
                GradientStop { position: 1; color: button.shade(button.bottomColor) }
            }
        }

        Rectangle {
            anchors.fill: parent
            anchors.margins: -Kirigami.Units.smallSpacing
            radius: width / 2
            color: "transparent"
            border.width: 2
            border.color: button.topColor
            visible: button.visualFocus
        }
    }

    contentItem: Item {
        Row {
            anchors.centerIn: parent
            spacing: button.width * 0.05

            Repeater {
                model: [0.16, 0.34, 0.5, 0.26, 0.4]

                Rectangle {
                    required property real modelData

                    anchors.verticalCenter: parent.verticalCenter
                    width: button.width * 0.055
                    height: button.width * modelData * (button.listening ? 0.35 + button.level * 0.9 : 1)
                    radius: width / 2
                    color: "white"

                    Behavior on height {
                        NumberAnimation { duration: 120; easing.type: Easing.OutQuad }
                    }
                }
            }
        }
    }
}
