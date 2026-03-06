import json
import paho.mqtt.client as mqtt

BROKER = "192.168.1.116"  
PORT = 1883  
TOPIC = "#"  # Subscribe to all topics
JSON_FILE = "messages.json"

def load_existing_messages():
    """Load existing messages from JSON file."""
    try:
        with open(JSON_FILE, "r") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

def save_messages(messages):
    """Save messages to JSON file."""
    with open(JSON_FILE, "w") as f:
        json.dump(messages, f, indent=4)

def on_message(client, userdata, msg):
    """Callback when a message is received."""
    messages = load_existing_messages()
    messages[msg.topic] = msg.payload.decode("utf-8")
    save_messages(messages)
    print(f"Received message on {msg.topic}: {msg.payload.decode('utf-8')}")

client = mqtt.Client()
client.username_pw_set("caytu", "caytu")
client.on_message = on_message

client.connect(BROKER, PORT, 60)
client.subscribe(TOPIC)

print(f"Subscribed to {TOPIC} on {BROKER}:{PORT}")
client.loop_forever()
