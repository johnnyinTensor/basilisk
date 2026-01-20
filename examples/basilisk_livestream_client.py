import zmq
import vizMessage_pb2
import time

class BasiliskLivestreamClient:
    """
    A standalone Python client to receive and decode livestream data from Basilisk.
    It implements the ZeroMQ handshake and update protocol used by Basilisk's vizInterface.
    """
    
    def __init__(self, port=5556, host="localhost"):
        self.address = f"tcp://*:{port}"
        self.context = zmq.Context()
        self.socket = self.context.socket(zmq.REP)
        
        self.connected = False
        self.frame_count = 0

    def connect(self):
        """
        Connects to the Basilisk simulation and performs the handshake.
        Basilisk (vizInterface) acts as a REQ socket and initiates the connection.
        """
        print(f"Binding to {self.address}. Waiting for Basilisk...")
        self.socket.bind(self.address)
        
        # Handshake sequence:
        # 1. Receive PING from Basilisk (from Reset() line 122)
        msg = self.socket.recv()
        print(f"Received from Basilisk: {msg.decode('utf-8')}")
        
        # 2. Send response (Basilisk expects 4 bytes at line 124)
        self.socket.send(b"PONG")
        
        # 3. Receive second PING from Basilisk (from Reset() line 125)
        msg = self.socket.recv()
        print(f"Received second handshake from Basilisk: {msg.decode('utf-8')}")
        
        # 4. Send response (This will be received by Basilisk in its first UpdateState() call at line 1189)
        self.socket.send(b"ACK_")
        
        self.connected = True
        print("Livestream connection established.")

    def receive_message(self):
        """
        Receives and decodes the next simulation update message.
        """
        if not self.connected:
            self.connect()

        # Basilisk sends messages which we must respond to.
        # There are two main types of messages in liveStream mode:
        # 1. SIM_UPDATE (Multi-part): Contains simulation state protobuffer.
        # 2. REQUEST_INPUT (Single-part): Asks for user input/settings updates.
        
        parts = self.socket.recv_multipart()
        
        # Handle REQUEST_INPUT (single-part message)
        if len(parts) == 1:
            request = parts[0].decode('utf-8')
            if request == "REQUEST_INPUT":
                # Basilisk expects a multi-part reply with:
                # Part 1: A status string ("VIZARD_INPUT" or "ERROR")
                # Part 2: A VizInput protobuffer message
                
                # Create empty VizInput message
                # Note: This is where you would populate user inputs if needed
                viz_input = vizMessage_pb2.VizInput()
                viz_input.frameNumber = self.frame_count
                
                # Send as multi-part message
                self.socket.send(b"VIZARD_INPUT", zmq.SNDMORE)
                self.socket.send(viz_input.SerializeToString())
                
                # Now that we've handled the input request, wait for the next SIM_UPDATE
                return self.receive_message()
            else:
                print(f"Warning: Received unexpected single-part message: {request}")
                # We still need to send something back to satisfy the REQ-REP pattern
                self.socket.send(b"ERROR")
                return None
        
        # Handle SIM_UPDATE (multi-part message)
        if len(parts) < 4:
            print(f"Warning: Received unexpected message format with {len(parts)} parts.")
            # Send OK to try and keep the sim going
            self.socket.send(b"OK")
            return None
        
        header = parts[0].decode('utf-8')
        # parts[1] and parts[2] are empty
        pb_data = parts[3]
        
        if header != "SIM_UPDATE":
            print(f"Warning: Unexpected header '{header}'")
            self.socket.send(b"OK")
            return None

        # Decode the protobuffer
        viz_msg = vizMessage_pb2.VizMessage()
        viz_msg.ParseFromString(pb_data)
        
        # Send acknowledgment back to Basilisk (received at line 1226)
        self.socket.send(b"OK")
        
        self.frame_count += 1
        return viz_msg

    def close(self):
        self.socket.close()
        self.context.term()

    @staticmethod
    def get_spacecraft_data(viz_msg):
        """Helper to extract spacecraft state data."""
        sc_data = []
        for sc in viz_msg.spacecraft:
            data = {
                "name": sc.spacecraftName,
                "position": list(sc.position),
                "velocity": list(sc.velocity),
                "rotation": list(sc.rotation)
            }
            sc_data.append(data)
        return sc_data

    @staticmethod
    def get_celestial_bodies(viz_msg):
        """Helper to extract celestial body data."""
        bodies = []
        for body in viz_msg.celestialBodies:
            data = {
                "name": body.bodyName,
                "position": list(body.position),
                "velocity": list(body.velocity)
            }
            bodies.append(data)
        return bodies

    @staticmethod
    def get_timestamp(viz_msg):
        """Helper to extract simulation time."""
        return {
            "frameNumber": viz_msg.currentTime.frameNumber,
            "simTimeElapsed": viz_msg.currentTime.simTimeElapsed
        }

    @staticmethod
    def get_gyro_data(viz_msg, spacecraft_name=None):
        """
        Helper to extract gyro sensor data from spacecraft.
        
        Args:
            viz_msg: The VizMessage protobuffer
            spacecraft_name: Optional name of specific spacecraft. If None, returns data from all spacecraft.
        
        Returns:
            List of dicts containing gyro data for each spacecraft that has gyros.
            Each dict contains:
                - 'spacecraftName': name of the spacecraft
                - 'gyros': list of gyro measurements, each with 'angularVelocity' [rad/s]
        
        Note:
            If vizMessage_pb2.py hasn't been regenerated after adding Gyro to vizMessage.proto,
            this will raise an AttributeError. Run: protoc --python_out=. vizMessage.proto
        """
        gyro_data = []
        
        for sc in viz_msg.spacecraft:
            # Skip if we're filtering by spacecraft name and this isn't it
            if spacecraft_name and sc.spacecraftName != spacecraft_name:
                continue
            
            # Check if the protobuffer has the gyros field
            if not hasattr(sc, 'gyros'):
                raise AttributeError(
                    "Spacecraft message doesn't have 'gyros' field. "
                    "You need to regenerate vizMessage_pb2.py from vizMessage.proto.\n"
                    "Run: cd basilisk/src/utilities/vizProtobuffer && "
                    "protoc --python_out=../../../../examples vizMessage.proto"
                )
            
            if len(sc.gyros) > 0:
                gyros = []
                for gyro in sc.gyros:
                    gyros.append({
                        "angularVelocity": list(gyro.angularVelocity)  # [omega_x, omega_y, omega_z]
                    })
                
                gyro_data.append({
                    "spacecraftName": sc.spacecraftName,
                    "gyros": gyros
                })
        
        return gyro_data
