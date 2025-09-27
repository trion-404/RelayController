
---

# RelayControlApp – PyQt5 MQTT Relay Controller

This application is a **PyQt5-based desktop GUI** for controlling multiple relays and a dimmer via MQTT.
It allows you to:

* Connect to an MQTT broker with authentication.
* Control up to 12 relays with ON/OFF toggles.
* Control a dimmer/slider value.
* Send arbitrary custom MQTT commands.
* Subscribe to a relay status topic to keep button states in sync.

---

## Features

* **Configurable MQTT Settings**: Broker, port, username, password, and topic patterns can be set via a settings dialog.
* **Relay Control**: 12 relay toggle buttons send MQTT commands to topics like `home/relay/{n}/command`.
* **Dimmer Control**: A horizontal slider and LCD display send brightness values to an MQTT topic.
* **Custom Command**: Enter any custom payload and publish it to a configured MQTT topic.
* **Status Feedback**: Subscribes to a relay status topic (`home/relay/status`) and updates button states automatically.

---

## Requirements

* Python 3.7 or newer
* The following Python packages:

  * `PyQt5`
  * `paho-mqtt`

Install dependencies with:

```bash
pip install PyQt5 paho-mqtt
```

---

## File Structure

```
project_root/
│
├── MainWindow.ui       # Qt Designer UI file defining the main window layout
├── main.py    # The code provided above
└── README.md           # This file
```

---

## Running the Application

1. **Install Python and dependencies** (see Requirements).
2. **Ensure `MainWindow.ui` exists** in the same folder as `main.py`.

   * This UI must contain:

     * 12 push buttons named `pushButton` through `pushButton_12`
     * One slider named `horizontalSlider`
     * One LCD widget named `lcdNumber`
     * One line edit named `lineEdit`
     * One button named `pushButton_13` for sending custom commands
     * A menu bar with a menu named `menumqtt` for adding the settings action.
3. **Run the program:**

```bash
python main.py
```

The main window will open.

---

## Using the Application

### Initial Connection

* By default, the application connects to:

  * Broker: `broker.emqx.io` # free broker
  * Port: `1883`
  * No username/password
  * Topics:

    * Relay Command: `home/relay/{}/command`
    * Slider Command: `home/dimmer/set`
    * Custom Command: `home/command/send`
    * Relay Status (subscribe): `home/relay/status`

### Configuring MQTT Settings

1. In the menu bar, open **Settings…**.
2. Enter the broker address, port, credentials, and topic patterns.
3. Click **OK**.
   The app will save the settings (using `QSettings`) and reconnect automatically.

### Controlling Relays

* Each relay button corresponds to one relay number.
* Clicking toggles ON/OFF and sends:

  * Topic: `home/relay/{n}/command` (n = relay number)
  * Payload: `ON` or `OFF`

### Controlling the Dimmer

* Move the slider to change the value.
* The value appears in the LCD display.
* The value is published to `home/dimmer/set`.

### Sending Custom Commands

* Enter a text command into the line edit field.
* Click the **Send** button.
* The payload is published to `home/command/send`.

### Receiving Relay Status

* The app listens to `home/relay/status`.

* The message payload must be JSON:

  ```json
  {
    "relay": 1,
    "state": "ON"
  }
  ```

* The corresponding button is updated to reflect the state.

---

## Saving Settings

* All MQTT settings are saved in your system’s application settings store under:

  * Organization: `MyCompany`
  * Application: `RelayControlApp`
* These are automatically loaded on startup.

---

## Stopping the Application

* When you close the window, the app stops the MQTT loop and disconnects cleanly.

---

## Troubleshooting

* **Not connected to MQTT broker**:

  * The status bar will show “Not connected to MQTT broker!”.
  * Check broker address, port, and credentials in Settings.
* **UI Errors**:

  * Make sure your `MainWindow.ui` widget names match those expected by the code.
* **Python Import Errors**:

  * Ensure `PyQt5` and `paho-mqtt` are installed.

---




* subscribes to `home/relay/{n}/command` (per relay)
* publishes status JSON to `home/relay/status`
* subscribes to `home/dimmer/set` for a dimmer value
* executes real relay switching on GPIO pins

---

### ESP8266 MQTT Relay Controller

```cpp
#include <ESP8266WiFi.h>
#include <PubSubClient.h>

// ---------- WiFi ----------
const char* ssid = "YOUR_WIFI_SSID";
const char* password = "YOUR_WIFI_PASSWORD";

// ---------- MQTT ----------
const char* mqtt_server = "broker.emqx.io";
const int   mqtt_port   = 1883;
const char* mqtt_user   = ""; // if needed
const char* mqtt_pass   = ""; // if needed

WiFiClient espClient;
PubSubClient client(espClient);

// ---------- Relay Pins ----------
#define RELAY_COUNT 4      // how many relays physically connected
uint8_t relayPins[RELAY_COUNT] = {D1, D2, D5, D6}; // adjust to your board pins

// ---------- Topics ----------
String topicRelayCmdBase = "home/relay/";       // + {n}/command
String topicRelayStatus  = "home/relay/status"; // publish status
String topicDimmer       = "home/dimmer/set";   // subscribe dimmer value

// current dimmer value
int dimmerValue = 0;

void setupPins() {
  for (uint8_t i=0;i<RELAY_COUNT;i++) {
    pinMode(relayPins[i], OUTPUT);
    digitalWrite(relayPins[i], LOW); // all off
  }
}

// ---------- WiFi Connect ----------
void setup_wifi() {
  delay(10);
  Serial.println();
  Serial.print("Connecting to ");
  Serial.println(ssid);
  WiFi.mode(WIFI_STA);
  WiFi.begin(ssid, password);

  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println("");
  Serial.print("WiFi connected, IP address: ");
  Serial.println(WiFi.localIP());
}

// ---------- Publish Relay Status ----------
void publishRelayStatus(uint8_t relayNum, bool state) {
  String payload = "{\"relay\":" + String(relayNum) + ",\"state\":\"" + (state ? "ON" : "OFF") + "\"}";
  client.publish(topicRelayStatus.c_str(), payload.c_str());
}

// ---------- MQTT Callback ----------
void callback(char* topic, byte* payload, unsigned int length) {
  String t = topic;
  String message;
  for (unsigned int i = 0; i < length; i++) message += (char)payload[i];
  Serial.print("Message arrived [");
  Serial.print(t);
  Serial.print("]: ");
  Serial.println(message);

  // handle relay commands
  for (uint8_t i=0;i<RELAY_COUNT;i++) {
    String expected = topicRelayCmdBase + String(i+1) + "/command";
    if (t == expected) {
      bool on = (message == "ON");
      digitalWrite(relayPins[i], on ? HIGH : LOW);
      publishRelayStatus(i+1, on);
      return;
    }
  }

  // handle dimmer
  if (t == topicDimmer) {
    dimmerValue = message.toInt();
    Serial.print("Dimmer set to: "); Serial.println(dimmerValue);
    // you can map this value to PWM output if needed
    // analogWrite(PWM_PIN, map(dimmerValue,0,100,0,1023));
  }
}

// ---------- Reconnect MQTT ----------
void reconnect() {
  while (!client.connected()) {
    Serial.print("Attempting MQTT connection...");
    String clientId = "ESP8266-Relay-" + String(ESP.getChipId());
    if (client.connect(clientId.c_str(), mqtt_user, mqtt_pass)) {
      Serial.println("connected");
      // subscribe to all relay topics and dimmer topic
      for (uint8_t i=0;i<RELAY_COUNT;i++) {
        String subTopic = topicRelayCmdBase + String(i+1) + "/command";
        client.subscribe(subTopic.c_str());
      }
      client.subscribe(topicDimmer.c_str());
    } else {
      Serial.print("failed, rc=");
      Serial.print(client.state());
      Serial.println(" try again in 5 seconds");
      delay(5000);
    }
  }
}

void setup() {
  Serial.begin(115200);
  setupPins();
  setup_wifi();
  client.setServer(mqtt_server, mqtt_port);
  client.setCallback(callback);
}

void loop() {
  if (!client.connected()) {
    reconnect();
  }
  client.loop();
}
```

---

### How It Works

* **WiFi**: connect to your network (edit `ssid` and `password`).
* **MQTT**: connect to the broker (edit server, port, user/pass if needed).
* **Relay Control**:

  * Subscribes to topics `home/relay/1/command` … `home/relay/N/command`.
  * When message `"ON"` or `"OFF"` arrives, sets GPIO accordingly.
  * Publishes status JSON back to `home/relay/status`.
* **Dimmer Control**:

  * Subscribes to `home/dimmer/set`.
  * Receives integer value from 0–100 (or any range).
  * You can output PWM to a pin if needed.

---

### Matching to the PyQt5 App

* The desktop app sends:

  * `home/relay/{n}/command` with `"ON"/"OFF"`.
  * `home/dimmer/set` with slider value.
  * You can add a handler for `home/command/send` if you want (just subscribe similarly).
* The ESP8266 publishes status JSON to `home/relay/status` so the app updates button states.

---
## License

This code is provided “as is” without warranty of any kind.
You may use and modify it for your own projects.

---



