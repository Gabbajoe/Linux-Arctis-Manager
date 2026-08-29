import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.plasmoid
import org.kde.plasma.plasma5support as Plasma5Support
import org.kde.plasma.workspace.dbus as DBus

PlasmoidItem {
    id: root

    readonly property string busName: "name.giacomofurlan.ArctisManager.Next"
    readonly property string statusPath: "/name/giacomofurlan/ArctisManager/Next/Status"
    readonly property string settingsPath: "/name/giacomofurlan/ArctisManager/Next/Settings"
    property bool daemonOnline: serviceWatcher.registered
    property string deviceName: daemonOnline ? "Arctis Nova Pro Wireless" : "LAM daemon offline"
    property string battery: "—"
    property string microphone: "—"
    property string hardwareEq: "—"
    property int hardwareEqIndex: 0
    readonly property var hardwareEqLabels: ["Flat", "Bass Boost", "Focus", "Smiley", "Custom"]

    toolTipMainText: deviceName
    toolTipSubText: daemonOnline
        ? "Battery " + battery + " · Mic " + microphone + " · EQ " + hardwareEq
        : ""
    hideOnWindowDeactivate: true

    function message(path, iface, member, signature, args) {
        return new DBus.dbusMessage({
            service: busName,
            path: path,
            interface: iface,
            member: member,
            signature: signature || "",
            arguments: args || []
        })
    }

    function call(message, success, failure) {
        const reply = DBus.SessionBus.asyncCall(message)
        reply.finished.connect(function() {
            if (reply.isError) {
                if (failure)
                    failure(reply.error)
            } else if (success) {
                const result = reply.value
                success(result && result.value !== undefined ? result.value : result)
            }
            reply.destroy()
        })
    }

    function refresh() {
        if (!daemonOnline) {
            battery = microphone = hardwareEq = "—"
            return
        }
        call(
            message(statusPath, busName + ".Status", "GetStatus", "s", []),
            function(value) {
                try {
                    const status = JSON.parse(value)
                    const level = status.headset.headset_batt_level.value
                    battery = level + "%"
                    microphone = status.mic.mic_muted.value ? "Muted" : "On"
                } catch (error) {
                    battery = microphone = "—"
                }
            },
            function(error) { battery = microphone = "—" }
        )
        call(
            message(settingsPath, busName + ".Settings", "GetSettings", "s", []),
            function(value) {
                try {
                    const settings = JSON.parse(value)
                    hardwareEqIndex = Number(settings.device.eq_preset || 0)
                    hardwareEq = hardwareEqLabels[hardwareEqIndex] || String(hardwareEqIndex)
                } catch (error) {
                    hardwareEq = "—"
                }
            },
            function(error) { hardwareEq = "—" }
        )
    }

    function setHardwareEq(index) {
        call(
            message(settingsPath, busName + ".Settings", "SetSetting", "(ss)",
                    ["eq_preset", JSON.stringify(index)]),
            function(value) { refresh() },
            function(error) { refresh() }
        )
    }

    DBus.DBusServiceWatcher {
        id: serviceWatcher
        busType: DBus.BusType.Session
        watchedService: root.busName
        onRegisteredChanged: root.refresh()
    }

    Plasma5Support.DataSource {
        id: commandRunner
        engine: "executable"
        onNewData: function(sourceName, data) {
            disconnectSource(sourceName)
        }

        function launchManager() {
            connectSource("/usr/local/bin/lam-gui")
        }
    }

    Timer {
        interval: 3000
        repeat: true
        running: root.daemonOnline
        triggeredOnStart: true
        onTriggered: root.refresh()
    }

    compactRepresentation: MouseArea {
        implicitWidth: Kirigami.Units.iconSizes.smallMedium
        implicitHeight: implicitWidth
        onClicked: root.expanded = !root.expanded

        Kirigami.Icon {
            anchors.fill: parent
            source: "arctis-manager"
            isMask: true
            color: Kirigami.Theme.textColor
            opacity: root.daemonOnline ? 1.0 : 0.45
        }
    }

    fullRepresentation: Item {
        implicitWidth: Kirigami.Units.gridUnit * 17
        implicitHeight: Kirigami.Units.gridUnit * 24
        Layout.minimumWidth: implicitWidth
        Layout.preferredWidth: implicitWidth
        Layout.maximumWidth: implicitWidth
        Layout.preferredHeight: implicitHeight

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: Kirigami.Units.largeSpacing
            spacing: Kirigami.Units.smallSpacing

            Kirigami.Heading {
                Layout.fillWidth: true
                level: 2
                text: root.deviceName
                elide: Text.ElideRight
            }

            Kirigami.Separator { Layout.fillWidth: true }

            GridLayout {
                columns: 2
                Layout.fillWidth: true
                PlasmaComponents.Label { text: "Battery" }
                PlasmaComponents.Label { text: root.battery; Layout.alignment: Qt.AlignRight }
                PlasmaComponents.Label { text: "Microphone" }
                PlasmaComponents.Label { text: root.microphone; Layout.alignment: Qt.AlignRight }
                PlasmaComponents.Label { text: "Hardware EQ" }
                PlasmaComponents.Label {
                    text: root.hardwareEq
                    Layout.alignment: Qt.AlignRight
                    font.capitalization: Font.Capitalize
                }
            }

            Kirigami.Separator { Layout.fillWidth: true }
            Kirigami.Heading { level: 3; text: "Hardware EQ" }

            QQC2.ButtonGroup {
                id: hardwareEqGroup
                exclusive: true
            }

            Flow {
                Layout.fillWidth: true
                spacing: Kirigami.Units.smallSpacing
                Repeater {
                    model: ["Flat", "Bass Boost", "Focus", "Smiley", "Custom"]
                    delegate: PlasmaComponents.Button {
                        required property string modelData
                        required property int index
                        text: modelData
                        checked: root.hardwareEqIndex === index
                        checkable: true
                        QQC2.ButtonGroup.group: hardwareEqGroup
                        onClicked: root.setHardwareEq(index)
                    }
                }
            }

            Item { Layout.fillHeight: true }

            RowLayout {
                Layout.fillWidth: true
                PlasmaComponents.Button {
                    text: "Refresh"
                    icon.name: "view-refresh"
                    onClicked: root.refresh()
                }
                Item { Layout.fillWidth: true }
                PlasmaComponents.Button {
                    id: openManagerButton
                    text: "Open Arctis Manager"
                    onClicked: commandRunner.launchManager()

                    contentItem: RowLayout {
                        spacing: Kirigami.Units.smallSpacing

                        Kirigami.Icon {
                            Layout.preferredWidth: Kirigami.Units.iconSizes.small
                            Layout.preferredHeight: Kirigami.Units.iconSizes.small
                            source: "arctis-manager"
                            isMask: true
                            color: Kirigami.Theme.textColor
                        }

                        PlasmaComponents.Label {
                            text: openManagerButton.text
                        }
                    }
                }
            }
        }
    }

    Component.onCompleted: refresh()
}
