#!/usr/bin/env python3
"""
OpenEVSE MQTT Middleware

This script acts as a middleware between a controller and an OpenEVSE device:
1. Publishes a birth message with all command and state topics
2. Subscribes to all topics under the base topic
3. Translates simple commands (ON/OFF) to the proper JSON format for OpenEVSE
4. Runs forever in a loop
"""

import paho.mqtt.client as mqtt
import json
import time
import argparse
import logging
import signal
import sys
import os


logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("OpenEVSE-Middleware")

parser = argparse.ArgumentParser(description='OpenEVSE MQTT Middleware')
parser.add_argument('--broker', type=str, default='localhost', help='MQTT broker address')
parser.add_argument('--port', type=int, default=1883, help='MQTT broker port')
parser.add_argument('--username', type=str, default=os.environ.get('MQTT_USERNAME', 'caytu'), help='MQTT username')
parser.add_argument('--password', type=str, default=os.environ.get('MQTT_PASSWORD', 'caytu'), help='MQTT password')
parser.add_argument('--base-topic', type=str, default='DAUSTCharger/openevse', help='Base topic')
parser.add_argument('--device-id', type=str, default='2210', help='Device ID (from announce topic)')
parser.add_argument('--verbose', '-v', action='store_true', help='Enable verbose logging')
args = parser.parse_args()

# Set log level
if args.verbose:
    logger.setLevel(logging.DEBUG)

# Define topics
base_topic = args.base_topic
birth_topic = "DAUSTCharger/topics"  # Special birth message topic

# Define command and state topics
command_topics = [
    f"{base_topic}/override/set",
    f"{base_topic}/claim/set",
    f"{base_topic}/schedule/set",
    f"{base_topic}/limit/set",
    f"{base_topic}/divertmode/set",
    f"{base_topic}/shaper/set",
    f"{base_topic}/restart"
]

state_topics = [
    f"{base_topic}/announce/{args.device_id}",
    f"{base_topic}/mqtt_connected",
    f"{base_topic}/config",
    f"{base_topic}/override",
    f"{base_topic}/claim",
    f"{base_topic}/schedule",
    f"{base_topic}/limit",
    f"{base_topic}/evse_connected",
    f"{base_topic}/amp",
    f"{base_topic}/voltage",
    f"{base_topic}/power",
    f"{base_topic}/pilot",
    f"{base_topic}/max_current",
    f"{base_topic}/temp",
    f"{base_topic}/temp_max",
    f"{base_topic}/temp1",
    f"{base_topic}/temp2",
    f"{base_topic}/temp3",
    f"{base_topic}/temp4",
    f"{base_topic}/state",
    f"{base_topic}/status",
    f"{base_topic}/flags",
    f"{base_topic}/vehicle",
    f"{base_topic}/colour",
    f"{base_topic}/manual_override",
    f"{base_topic}/freeram",
    f"{base_topic}/divertmode",
    f"{base_topic}/srssi",
    f"{base_topic}/time",
    f"{base_topic}/local_time",
    f"{base_topic}/offset",
    f"{base_topic}/uptime",
    f"{base_topic}/session_elapsed",
    f"{base_topic}/session_energy",
    f"{base_topic}/total_energy",
    f"{base_topic}/total_day",
    f"{base_topic}/total_week",
    f"{base_topic}/total_month",
    f"{base_topic}/total_year",
    f"{base_topic}/total_switches",
    f"{base_topic}/elapsed",
    f"{base_topic}/wattsec",
    f"{base_topic}/watthour",
    f"{base_topic}/config_version"
]

# Create the birth message structure similar to GPS script
controller_birth_message = {
    'command': command_topics,
    'state': state_topics
}

# Flag to track connection status
connected = False
birth_message_published = False

# Define callback for connection
def on_connect(client, userdata, flags, rc):
    global connected
    if rc == 0:
        connected = True
        logger.info(f"Connected to MQTT broker at {args.broker}")
        
        # Subscribe to all topics under the base topic
        client.subscribe("DAUSTCharger/#")
        logger.info(f"Subscribed to DAUSTCharger/#")
        
        # Publish birth message
        publish_birth_message(client)
    else:
        connected = False
        logger.error(f"Failed to connect to MQTT broker with code {rc}")

# Define callback for disconnection
def on_disconnect(client, userdata, rc):
    global connected
    connected = False
    if rc != 0:
        logger.warning(f"Unexpected disconnection from MQTT broker with code {rc}")
    else:
        logger.info("Disconnected from MQTT broker")

# Define callback for message reception
def on_message(client, userdata, msg):
    try:
        topic = msg.topic
        payload = msg.payload.decode('utf-8')
        
        # Check if this is a command topic
        if topic in command_topics:
            logger.debug(f"Received command on {topic}: {payload}")
            
            # Translate simple commands to proper format
            translated_payload = translate_command(topic, payload)
            
            if translated_payload and translated_payload != payload:
                logger.info(f"Translated command on {topic}: {payload} -> {translated_payload}")
                # Republish the translated command
                client.publish(topic, translated_payload)
        else:
            logger.debug(f"Received message on {topic}: {payload}")
    
    except Exception as e:
        logger.error(f"Error processing message on {msg.topic}: {e}")

# Function to translate simple commands to proper format
def translate_command(topic, payload):
    # Skip if payload is already in JSON format or is a special command
    if payload.strip().startswith('{') or payload.strip() in ["clear", "release", "toggle"]:
        return None
    
    # Handle override/set commands
    if topic == f"{base_topic}/override/set":
        if payload.upper() in ["ON", "TRUE", "1", "ACTIVE"]:
            return '{"state": "active"}'
        elif payload.upper() in ["OFF", "FALSE", "0", "DISABLED"]:
            return '{"state": "disabled"}'
    
    # Handle claim/set commands
    elif topic == f"{base_topic}/claim/set":
        if payload.upper() in ["ON", "TRUE", "1", "ACTIVE"]:
            return '{"state": "active"}'
        elif payload.upper() in ["OFF", "FALSE", "0", "DISABLED"]:
            return '{"state": "disabled"}'
    
    # Handle divertmode/set commands
    elif topic == f"{base_topic}/divertmode/set":
        if payload.upper() in ["ON", "TRUE", "1", "ENABLE", "ENABLED"]:
            return "1"
        elif payload.upper() in ["OFF", "FALSE", "0", "DISABLE", "DISABLED"]:
            return "2"
    
    # Handle shaper/set commands
    elif topic == f"{base_topic}/shaper/set":
        if payload.upper() in ["ON", "TRUE", "1", "ENABLE", "ENABLED"]:
            return "1"
        elif payload.upper() in ["OFF", "FALSE", "0", "DISABLE", "DISABLED"]:
            return "0"
    
    # Handle restart commands
    elif topic == f"{base_topic}/restart":
        if payload.upper() in ["GATEWAY", "WIFI", "ESP"]:
            return '{"device": "gateway"}'
        elif payload.upper() in ["EVSE", "CHARGER"]:
            return '{"device": "evse"}'
    
    # Handle limit/set commands
    elif topic == f"{base_topic}/limit/set":
        # Try to parse as a simple limit value
        try:
            limit_value = float(payload)
            return json.dumps({
                "type": "energy",  # Default to energy limit
                "value": limit_value,
                "auto_release": True
            })
        except ValueError:
            pass
    
    # If we couldn't translate, return the original payload
    return payload

# Function to publish birth message (similar to GPS script)
def publish_birth_message(client):
    global birth_message_published
    
    # Convert to string like in the GPS script
    payload = str(controller_birth_message)
    
    # Publish with retain flag
    logger.info(f"Publishing birth message to {birth_topic}")
    result = client.publish("DAUSTCharger/topics", payload, retain=True)
    
    if result.rc == 0:
        logger.info("Birth message published successfully")
        birth_message_published = True
    else:
        logger.error(f"Failed to publish birth message: {result.rc}")

# Handle graceful shutdown
def signal_handler(sig, frame):
    logger.info("Received shutdown signal, disconnecting...")
    client.loop_stop()
    client.disconnect()
    sys.exit(0)

# Register signal handlers
signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

# Create MQTT client with unique client ID
client_id = f"openevse_middleware_{time.time()}"
client = mqtt.Client(client_id=client_id)
client.on_connect = on_connect
client.on_message = on_message
client.on_disconnect = on_disconnect

# Set username and password if provided
if args.username:
    client.username_pw_set(args.username, args.password)

# Connect to broker
try:
    logger.info(f"Connecting to MQTT broker at {args.broker}:{args.port}...")
    client.connect(args.broker, args.port, 60)
    
    # Start the loop
    client.loop_start()
    
    # Main loop
    while True:
        # Check connection status
        if not connected:
            logger.warning("Not connected to MQTT broker, attempting to reconnect...")
            try:
                client.reconnect()
            except Exception as e:
                logger.error(f"Failed to reconnect: {e}")
        
        # If birth message hasn't been published and we're connected, publish it
        if connected and not birth_message_published:
            publish_birth_message(client)
        
        # Sleep to avoid CPU hogging
        time.sleep(5)
    
except KeyboardInterrupt:
    logger.info("Script interrupted by user")
except Exception as e:
    logger.error(f"Error: {e}")
finally:
    # Stop the loop and disconnect
    client.loop_stop()
    client.disconnect()
    logger.info("Script terminated")