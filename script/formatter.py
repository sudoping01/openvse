import paho.mqtt.client as mqtt
import json
import time

class OpenEVSE:
    def __init__(self, broker_host="localhost", username="caytu" , password="caytu" , broker_port=1883):
        """Initialize the OpenEVSE client."""
        self.client = mqtt.Client()
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.client.username_pw_set(username, password)

        
        self.base_topic = None
        self.charger_state = {
            "amp": None,        # Current in amps (float)
            "wh": None,         # Energy in watt-hours (float)
            "temp1": None,      # Temperature 1 in Celsius (float)
            "pilot": None,      # Pilot current in amps (float)
            "status": None,     # Charger status (string)
            "override": None,   # Manual override (dict or None)
            "claim": None,      # Claim state (dict or None)
            "schedule": None,   # Schedule data (dict or None)
            "limit": None       # Limit data (dict or None)
        }
        self.json_topics = ["override", "claim", "schedule", "limit"]
        self.client.connect(broker_host, broker_port, 60)
        self.client.loop_start()

    def _on_connect(self, client, userdata, flags, rc):
        """Callback when the client connects to the broker."""
        print(f"Connected with result code {rc}")
        client.subscribe("DAUSTCharger/#")

    def _on_message(self, client, userdata, msg):
        """Callback when a message is received."""
        topic = msg.topic
        payload = msg.payload.decode()

        # Handle device announcement
        if topic.startswith("openevse/announce/"):
            try:
                data = json.loads(payload)
                state = data.get("state")
                if state == "connected":
                    self.base_topic = data.get("mqtt")
                    print(f"Discovered base topic: {self.base_topic}")
                    self.client.subscribe(f"{self.base_topic}/#")
                elif state == "disconnected":
                    print("Device disconnected")
                    self.base_topic = None
                    self.charger_state = {k: None for k in self.charger_state}
            except json.JSONDecodeError:
                print("Failed to decode announcement message")
            return

        # Handle status updates
        if self.base_topic and topic.startswith(self.base_topic):
            key = topic[len(self.base_topic)+1:].split("/")[0]
            if key in self.json_topics:
                try:
                    self.charger_state[key] = json.loads(payload) if payload else None
                except json.JSONDecodeError:
                    print(f"Failed to decode JSON for {key}")
            elif key in ["amp", "wh", "temp1", "pilot"]:
                try:
                    self.charger_state[key] = float(payload) if payload else None
                except ValueError:
                    print(f"Failed to convert {key} to float: {payload}")
            else:
                self.charger_state[key] = payload if payload else None

    def get_state(self):
        """Return the current normalized state of the charger."""
        if self.base_topic is None:
            raise Exception("Charger not yet discovered")
        return self.charger_state

    def set_override(self, override_data):
        """Set or update the manual override."""
        if self.base_topic is None:
            raise Exception("Charger not yet discovered")
        if isinstance(override_data, dict):
            payload = json.dumps(override_data)
        elif override_data in ["toggle", "clear"]:
            payload = override_data
        else:
            raise ValueError("Invalid override data. Use dict, 'toggle', or 'clear'")
        self.client.publish(f"{self.base_topic}/override/set", payload)
        print(f"Set override: {payload}")

    def set_divertmode(self, enabled):
        """Enable (True) or disable (False) divert mode."""
        if self.base_topic is None:
            raise Exception("Charger not yet discovered")
        value = "1" if enabled else "2"
        self.client.publish(f"{self.base_topic}/divertmode/set", value)
        print(f"Set divert mode: {'enabled' if enabled else 'disabled'}")

    def restart(self, device):
        """Restart the gateway or EVSE module."""
        if self.base_topic is None:
            raise Exception("Charger not yet discovered")
        if device not in ["gateway", "evse"]:
            raise ValueError("Device must be 'gateway' or 'evse'")
        payload = json.dumps({"device": device})
        self.client.publish(f"{self.base_topic}/restart", payload)
        print(f"Restarted {device}")

# Example usage
if __name__ == "__main__":
    # Initialize the OpenEVSE client
    evse = OpenEVSE(broker_host="localhost", broker_port=1883)

    # Wait for the charger to be discovered
    print("Waiting for charger discovery...")
    while evse.base_topic is None:
        time.sleep(1)
    print(f"Charger discovered with base topic: {evse.base_topic}")

    # Main loop to demonstrate functionality
    try:
        while True:
            # Get and display the current state
            state = evse.get_state()
            print("\nCurrent Charger State:")
            for key, value in state.items():
                print(f"  {key}: {value}")

            # Example: Set a manual override
            override = {"charge_current": 10, "state": "active"}
            evse.set_override(override)

            # Example: Enable divert mode
            evse.set_divertmode(True)

            # Wait a bit to see updates (status updates every 30s)
            time.sleep(10)
    except KeyboardInterrupt:
        print("\nStopped by user")
        evse.client.loop_stop()