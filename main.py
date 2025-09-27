import sys
import json
from PyQt5 import QtCore, QtGui, QtWidgets, uic
import paho.mqtt.client as mqtt

# --- Default MQTT Configuration (used on first run) ---
DEFAULT_MQTT_BROKER = "mqtt.eclipseprojects.io"
DEFAULT_MQTT_PORT = 1883
DEFAULT_MQTT_USER = ""
DEFAULT_MQTT_PASS = ""

# --- Default Topic Configuration (used on first run) ---
DEFAULT_TOPIC_RELAY_COMMAND = "home/relay/{}/command"
DEFAULT_TOPIC_SLIDER = "home/dimmer/set"
DEFAULT_TOPIC_CUSTOM_COMMAND = "home/command/send"
DEFAULT_TOPIC_RELAY_STATUS = "home/relay/status"

#================================================================================
# MQTT Settings Dialog
#================================================================================
class MqttSettingsDialog(QtWidgets.QDialog):
    # This class is unchanged and remains in the main logic file
    def __init__(self, parent=None, current_settings=None):
        super().__init__(parent)
        self.setWindowTitle("MQTT Settings")
        
        # ... (The rest of the MqttSettingsDialog class is identical to the previous version) ...
        self.broker_edit = QtWidgets.QLineEdit()
        self.port_edit = QtWidgets.QLineEdit()
        self.port_edit.setValidator(QtGui.QIntValidator(1, 65535))
        self.user_edit = QtWidgets.QLineEdit()
        self.pass_edit = QtWidgets.QLineEdit()
        self.pass_edit.setEchoMode(QtWidgets.QLineEdit.Password)
        self.relay_cmd_edit = QtWidgets.QLineEdit()
        self.slider_cmd_edit = QtWidgets.QLineEdit()
        self.custom_cmd_edit = QtWidgets.QLineEdit()
        self.relay_status_edit = QtWidgets.QLineEdit()

        if current_settings:
            self.broker_edit.setText(current_settings.get("broker", ""))
            self.port_edit.setText(str(current_settings.get("port", "")))
            self.user_edit.setText(current_settings.get("user", ""))
            self.pass_edit.setText(current_settings.get("password", ""))
            self.relay_cmd_edit.setText(current_settings.get("topic_relay_cmd", ""))
            self.slider_cmd_edit.setText(current_settings.get("topic_slider", ""))
            self.custom_cmd_edit.setText(current_settings.get("topic_custom", ""))
            self.relay_status_edit.setText(current_settings.get("topic_relay_status", ""))

        main_layout = QtWidgets.QVBoxLayout()
        connection_group = QtWidgets.QGroupBox("Connection Details")
        form_layout1 = QtWidgets.QFormLayout()
        form_layout1.addRow("Broker Address:", self.broker_edit)
        form_layout1.addRow("Port:", self.port_edit)
        form_layout1.addRow("Username:", self.user_edit)
        form_layout1.addRow("Password:", self.pass_edit)
        connection_group.setLayout(form_layout1)
        main_layout.addWidget(connection_group)

        topics_group = QtWidgets.QGroupBox("Topics")
        form_layout2 = QtWidgets.QFormLayout()
        form_layout2.addRow("Relay Command (use {} for number):", self.relay_cmd_edit)
        form_layout2.addRow("Slider Command:", self.slider_cmd_edit)
        form_layout2.addRow("Custom Command:", self.custom_cmd_edit)
        form_layout2.addRow("Relay Status (Subscribe):", self.relay_status_edit)
        topics_group.setLayout(form_layout2)
        main_layout.addWidget(topics_group)
        
        self.button_box = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)
        main_layout.addWidget(self.button_box)
        
        self.setLayout(main_layout)

    def get_settings(self):
        return {
            "broker": self.broker_edit.text(), "port": int(self.port_edit.text()),
            "user": self.user_edit.text(), "password": self.pass_edit.text(),
            "topic_relay_cmd": self.relay_cmd_edit.text(), "topic_slider": self.slider_cmd_edit.text(),
            "topic_custom": self.custom_cmd_edit.text(), "topic_relay_status": self.relay_status_edit.text(),
        }

#================================================================================
# Main Application Class
#================================================================================
class RelayControlApp(QtWidgets.QMainWindow):
    def __init__(self, parent=None):
        super(RelayControlApp, self).__init__(parent)
        
        # --- Load the UI file at runtime ---
        uic.loadUi('MainWindow.ui', self)
        
        self.client = None
        self.load_settings()

        # NOTE: The widget names (e.g., self.pushButton) are created dynamically by loadUi
        self.relay_buttons = [
            self.pushButton, self.pushButton_2, self.pushButton_3, self.pushButton_4,
            self.pushButton_5, self.pushButton_8, self.pushButton_6, self.pushButton_7,
            self.pushButton_10, self.pushButton_11, self.pushButton_9, self.pushButton_12
        ]

        self.create_actions()
        self.setup_signals()
        self.reconnect_mqtt()

    # The rest of the application logic is identical to the previous version
    def load_settings(self):
        self.settings = QtCore.QSettings("MyCompany", "RelayControlApp")
        self.mqtt_broker = self.settings.value("mqtt/broker", DEFAULT_MQTT_BROKER)
        self.mqtt_port = int(self.settings.value("mqtt/port", DEFAULT_MQTT_PORT))
        self.mqtt_user = self.settings.value("mqtt/user", DEFAULT_MQTT_USER)
        self.mqtt_password = self.settings.value("mqtt/password", DEFAULT_MQTT_PASS)
        self.topic_relay_cmd = self.settings.value("mqtt/topic_relay_cmd", DEFAULT_TOPIC_RELAY_COMMAND)
        self.topic_slider = self.settings.value("mqtt/topic_slider", DEFAULT_TOPIC_SLIDER)
        self.topic_custom = self.settings.value("mqtt/topic_custom", DEFAULT_TOPIC_CUSTOM_COMMAND)
        self.topic_relay_status = self.settings.value("mqtt/topic_relay_status", DEFAULT_TOPIC_RELAY_STATUS)

    def save_settings(self, new_settings):
        for key, value in new_settings.items():
            self.settings.setValue(f"mqtt/{key.replace('topic_', 'topic/')}", value)

    def create_actions(self):
        self.settings_action = QtWidgets.QAction("Settings...", self)
        self.settings_action.triggered.connect(self.open_mqtt_settings_dialog)
        self.menumqtt.addAction(self.settings_action)

    def open_mqtt_settings_dialog(self):
        current_settings = {
            "broker": self.mqtt_broker, "port": self.mqtt_port, "user": self.mqtt_user,
            "password": self.mqtt_password, "topic_relay_cmd": self.topic_relay_cmd,
            "topic_slider": self.topic_slider, "topic_custom": self.topic_custom,
            "topic_relay_status": self.topic_relay_status
        }
        dialog = MqttSettingsDialog(self, current_settings)
        if dialog.exec_():
            new_settings = dialog.get_settings()
            self.save_settings(new_settings)
            self.load_settings()
            self.reconnect_mqtt()

    def setup_signals(self):
        for i, button in enumerate(self.relay_buttons):
            relay_number = i + 1
            button.setCheckable(True)
            button.toggled.connect(lambda state, num=relay_number: self.toggle_relay(state, num))
        self.horizontalSlider.valueChanged.connect(self.slider_value_changed)
        self.pushButton_13.clicked.connect(self.send_custom_command)

    def reconnect_mqtt(self):
        if self.client and self.client.is_connected():
            self.client.loop_stop()
            self.client.disconnect()
        self.setup_mqtt_client()
        
    def setup_mqtt_client(self):
        self.client = mqtt.Client(client_id=f"relay-control-ui-{id(self)}")
        self.client.on_connect = self.on_connect
        self.client.on_disconnect = self.on_disconnect
        self.client.on_message = self.on_message
        if self.mqtt_user:
            self.client.username_pw_set(self.mqtt_user, self.mqtt_password)
        self.statusbar.showMessage(f"Connecting to {self.mqtt_broker}...")
        try:
            self.client.connect(self.mqtt_broker, self.mqtt_port, 60)
            self.client.loop_start()
        except Exception as e:
            self.statusbar.showMessage(f"MQTT Connection Error: {e}")

    def on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            self.statusbar.showMessage(f"Connected to {self.mqtt_broker}", 5000)
            if self.topic_relay_status:
                client.subscribe(self.topic_relay_status)
        else:
            self.statusbar.showMessage(f"Connection Failed: {mqtt.connack_string(rc)}")

    def on_disconnect(self, client, userdata, rc):
        msg = "Disconnected" if rc == 0 else "Unexpectedly disconnected"
        self.statusbar.showMessage(msg)

    def on_message(self, client, userdata, msg):
        try:
            payload = msg.payload.decode('utf-8')
            if msg.topic == self.topic_relay_status:
                data = json.loads(payload)
                relay_num, state = data.get("relay"), data.get("state")
                if relay_num and state in ["ON", "OFF"]:
                    self.update_button_state(relay_num, state)
        except Exception as e:
            print(f"Error processing message: {e}")

    def update_button_state(self, relay_number, state):
        if 1 <= relay_number <= len(self.relay_buttons):
            button = self.relay_buttons[relay_number - 1]
            button.blockSignals(True)
            button.setChecked(state == "ON")
            button.blockSignals(False)

    def toggle_relay(self, state, relay_number):
        if not self.client or not self.client.is_connected():
            self.statusbar.showMessage("Not connected to MQTT broker!", 3000)
            return
        topic = self.topic_relay_cmd.format(relay_number)
        payload = "ON" if state else "OFF"
        self.client.publish(topic, payload)

    def slider_value_changed(self, value):
        if not self.client or not self.client.is_connected(): return
        self.lcdNumber.display(value)
        self.client.publish(self.topic_slider, str(value))
        
    def send_custom_command(self):
        if not self.client or not self.client.is_connected():
            self.statusbar.showMessage("Not connected to MQTT broker!", 3000)
            return
        command = self.lineEdit.text()
        if not command: return
        self.client.publish(self.topic_custom, command)
        self.lineEdit.clear()

    def closeEvent(self, event):
        if self.client and self.client.is_connected():
            self.client.loop_stop()
            self.client.disconnect()
        event.accept()

#================================================================================
# Main execution block
#================================================================================
if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    window = RelayControlApp()
    window.show()
    sys.exit(app.exec_())