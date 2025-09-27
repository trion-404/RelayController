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
