# Basilisk Python Livestream Client

This directory contains a standalone Python client for receiving real-time simulation data from a Basilisk simulation. This allows for custom data processing, monitoring, or non-Vizard visualizations.

## Files

- `basilisk_livestream_client.py`: Core client class that handles ZeroMQ communication and Protobuffer decoding.
- `example_livestream_receiver.py`: A simple script demonstrating how to use the client.
- `example_gyro_receiver.py`: A specialized script for receiving and processing gyro sensor data.
- `vizMessage_pb2.py`: Python bindings for the visualization protocol (copied from `src/utilities/vizProtobuffer/`).

## Dependencies

The client requires the following Python packages:

```bash
pip install pyzmq protobuf numpy
```

## How to Use

1. **Configure Basilisk for Live Streaming:**
   In your Basilisk simulation script, ensure `vizSupport.enableUnityVisualization` is called with `liveStream=True`.

   ```python
   viz = vizSupport.enableUnityVisualization(scSim, simTaskName, scObject, 
                                             liveStream=True)
   ```

2. **Run the Receiver:**
   Start the example receiver script. It will wait for the Basilisk simulation to connect.

   ```bash
   python3 examples/example_livestream_receiver.py
   ```

3. **Start the Simulation:**
   Run your Basilisk simulation script (e.g., `python3 examples/scenarioBasicOrbitStream.py`).

The receiver will perform a handshake and begin printing spacecraft state data as it receives it from the simulation.

## Communication Protocol

- **Socket Type**: ZeroMQ `REP` (Reply)
- **Port**: 5556 (default)
- **Data Format**: **Google Protocol Buffers** (NOT JSON). This is a binary serialization format designed for high performance and language interoperability.
- **Flow**: 
  1. Handshake (PING/PONG/PING/ACK)
  2. For each timestep: Receive `SIM_UPDATE` multi-part message, send `OK` acknowledgment.

## Data Structure Architecture

The visualization system uses a three-layer architecture to move data from C++ dynamics to Python/Unity:

1. **C++ Internal Structs** (`vizStructures.h`): Basilisk uses standard C++ structs and vectors to hold simulation data before serialization.
2. **Protocol Buffer Schema** (`vizMessage.proto`): Defines the platform-independent binary format.
3. **Transport Layer** (ZeroMQ): Handles the actual byte transfer over TCP sockets.

## Updating the Data Structure

If you modify `vizMessage.proto` (e.g., adding new sensor data like `Gyro`), you must regenerate the bindings:

### 1. Regenerate C++ and Python Bindings
The easiest way is to use the existing CMake build system:

```bash
cd basilisk/dist3
make vizMessage
```

This will update:
- `src/utilities/vizProtobuffer/vizMessage.pb.h` / `.cc` (for C++)
- `src/utilities/vizProtobuffer/vizMessage_pb2.py` (for Python)

### 2. Update the Livestream Client
Copy the newly generated Python file to this directory:

```bash
cp src/utilities/vizProtobuffer/vizMessage_pb2.py examples/vizMessage_pb2.py
```

## Integrating New Sensors (e.g., Gyro)

To make new data available in the livestream:

1. **Connect the message in Python:**
   ```python
   # Create a reader for the gyro output message
   gyroInMsg = messaging.GyroMsgReader()
   gyroInMsg.subscribeTo(gyro_obj.gyroMeasOutMsg)
   
   # Add it to the vizInterface scData container
   viz.scData[0].gyroInMsgs.push_back(gyroInMsg)
   ```

2. **Update the client helper:**
   Add a helper method to `BasiliskLivestreamClient` to extract the new data from the `viz_msg` object.

```python
def get_gyro_data(self, viz_msg):
    # Data is available in viz_msg.spacecraft[N].gyros
    pass
```
