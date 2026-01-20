"""
External Python client for controlling Basilisk simulations.
Provides UPDATE, GET, SET operations over ZMQ.
"""

import zmq
import pickle
import vizMessage_pb2
from Basilisk.architecture import messaging

class BasiliskControlClient:
    """
    External client for controlling Basilisk simulation.
    """
    
    def __init__(self, host="localhost", port=5556):
        self.context = zmq.Context()
        self.socket = self.context.socket(zmq.REQ)
        self.socket.connect(f"tcp://{host}:{port}")
        print(f"Connected to Basilisk at tcp://{host}:{port}")
    
    def _send_command(self, control_msg):
        """Send control message and receive response."""
        self.socket.send(control_msg.SerializeToString())
        response_data = self.socket.recv()
        
        response = vizMessage_pb2.VizResponse()
        response.ParseFromString(response_data)
        
        if not response.success:
            raise RuntimeError(f"Command failed: {response.errorMessage}")
        
        return response
    
    def update(self, return_state=False):
        """
        Execute single simulation timestep.
        
        Args:
            return_state: If True, request full state data (requires viz)
            
        Returns:
            VizResponse
        """
        control = vizMessage_pb2.VizControl()
        control.action = vizMessage_pb2.VizControl.UPDATE
        control.returnState = return_state
        
        return self._send_command(control)
    
    def get(self, message_name):
        """
        Read a message from Basilisk.
        
        Args:
            message_name: Name of registered message
            
        Returns:
            Deserialized message payload object
        """
        control = vizMessage_pb2.VizControl()
        control.action = vizMessage_pb2.VizControl.GET
        control.messageName = message_name
        
        response = self._send_command(control)
        
        # Unpickle the payload
        payload = pickle.loads(response.messageData)
        return payload
    
    def set(self, message_name, payload):
        """
        Write a message to Basilisk.
        
        Args:
            message_name: Name of registered message
            payload: Message payload object (will be converted to dict)
        """
        control = vizMessage_pb2.VizControl()
        control.action = vizMessage_pb2.VizControl.SET
        control.messageName = message_name
        
        # Convert payload to dictionary to avoid pickling SWIG objects
        payload_dict = {}
        for attr_name in dir(payload):
            if attr_name.startswith('_'):
                continue
            try:
                attr_value = getattr(payload, attr_name)
                if not callable(attr_value):
                    # Convert arrays to lists
                    if hasattr(attr_value, '__iter__') and not isinstance(attr_value, str):
                        payload_dict[attr_name] = list(attr_value)
                    elif isinstance(attr_value, (int, float, bool, str)):
                        payload_dict[attr_name] = attr_value
            except:
                continue
        
        control.messageData = pickle.dumps(payload_dict)
        
        return self._send_command(control)
    
    def close(self):
        """Close the connection."""
        self.socket.close()
        self.context.term()
