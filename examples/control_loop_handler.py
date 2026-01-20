"""
Control loop handler for external client control of Basilisk simulations.
"""

import zmq
import pickle
import vizMessage_pb2
from Basilisk.utilities import vizSupport
from Basilisk.architecture import messaging

class ControlLoopHandler:
    """
    Handles external client control commands for Basilisk simulation.
    Replaces the internal while-loop with external command-driven execution.
    """
    
    def __init__(self, scSim, viz=None, port=5556, timestep_ns=None):
        """
        Args:
            scSim: SimulationBaseClass instance
            viz: Optional vizInterface instance for state streaming
            port: ZMQ port for control socket
            timestep_ns: Fixed timestep in nanoseconds (if None, uses TotalSim.NextTaskTime)
        """
        self.scSim = scSim
        self.viz = viz
        self.message_registry = {}  # {name: {'msg': msg_obj, 'payload_class': class}}
        
        # Store the fixed timestep if provided
        self.timestep_ns = timestep_ns
        
        # Setup ZMQ socket for control
        self.context = zmq.Context()
        self.control_socket = self.context.socket(zmq.REP)
        self.control_socket.bind(f"tcp://*:{port}")
        
        print(f"Control loop handler listening on port {port}")
        print("Waiting for external client to connect...")
    
    def register_message(self, name, msg_object, payload_class=None):
        """
        Register a message object for GET/SET operations.
        
        Args:
            name: String identifier for the message
            msg_object: Basilisk Message object with read()/write() methods
            payload_class: Optional payload class for creating new instances (for SET)
        """
        # If no payload class provided, we'll determine it lazily on first use
        # This avoids reading unwritten messages during registration
        if payload_class is None:
            # Use zeroMsgPayload to get the type without reading
            if hasattr(msg_object, 'zeroMsgPayload'):
                payload_class = type(msg_object.zeroMsgPayload)
        
        self.message_registry[name] = {
            'msg': msg_object,
            'payload_class': payload_class
        }
        print(f"Registered message: {name}")
    
    def handle_update(self, control_msg):
        """Execute single simulation timestep."""
        import sys
        try:
            # Get current simulation time
            current_time = self.scSim.TotalSim.CurrentNanos
            
            # Determine timestep to use
            if self.timestep_ns is not None:
                # Use fixed timestep provided at initialization
                timestep = self.timestep_ns
            else:
                # Fall back to NextTaskTime (may grow exponentially if no tasks scheduled)
                timestep = self.scSim.TotalSim.NextTaskTime
                if timestep == 0 or timestep > 10e9:  # Cap at 10 seconds
                    print(f"[SERVER] WARNING: NextTaskTime={timestep} seems wrong, using 1 second default", flush=True)
                    timestep = 1000000000  # 1 second in nanoseconds
            
            # Execute single timestep
            next_time = current_time + timestep
            self.scSim.ConfigureStopTime(next_time)
            self.scSim.ExecuteSimulation()
            
            # Prepare response
            response = vizMessage_pb2.VizResponse()
            response.success = True
            
            # Optionally return full state via vizInterface
            if control_msg.returnState and self.viz:
                # Trigger vizInterface to generate VizMessage
                self.viz.UpdateState(next_time)
                # Note: VizMessage would be sent separately via its own publisher
            
            return response.SerializeToString()
            
        except Exception as e:
            print(f"[SERVER] handle_update: EXCEPTION: {e}", flush=True)
            import traceback
            traceback.print_exc()
            response = vizMessage_pb2.VizResponse()
            response.success = False
            response.errorMessage = f"UPDATE failed: {str(e)}"
            return response.SerializeToString()
    
    def handle_get(self, control_msg):
        """Read a message from registry."""
        try:
            msg_name = control_msg.messageName
            
            if msg_name not in self.message_registry:
                raise KeyError(f"Message '{msg_name}' not registered")
            
            # Read the message payload
            msg_entry = self.message_registry[msg_name]
            msg_obj = msg_entry['msg']
            payload = msg_obj.read()
            
            # Convert to serializable dict - extract only basic data types
            # This avoids pickling SWIG-wrapped C++ objects
            data_dict = {}
            for attr_name in dir(payload):
                if attr_name.startswith('_'):
                    continue
                try:
                    attr_value = getattr(payload, attr_name)
                    if not callable(attr_value):
                        # Convert arrays to lists
                        if hasattr(attr_value, '__iter__') and not isinstance(attr_value, str):
                            data_dict[attr_name] = list(attr_value)
                        elif isinstance(attr_value, (int, float, bool, str)):
                            data_dict[attr_name] = attr_value
                except:
                    continue
            
            # Pickle the dictionary instead of the SWIG object
            pickled_data = pickle.dumps(data_dict)
            
            # Create response
            response = vizMessage_pb2.VizResponse()
            response.success = True
            response.messageData = pickled_data
            
            # Get metadata if available
            if hasattr(msg_obj, 'timeWritten'):
                response.timeWritten = msg_obj.timeWritten()
            
            return response.SerializeToString()
            
        except Exception as e:
            import traceback
            response = vizMessage_pb2.VizResponse()
            response.success = False
            response.errorMessage = f"GET failed: {str(e)}\n{traceback.format_exc()}"
            return response.SerializeToString()
    
    def handle_set(self, control_msg):
        """Write a message to registry."""
        try:
            msg_name = control_msg.messageName
            
            if msg_name not in self.message_registry:
                raise KeyError(f"Message '{msg_name}' not registered")
            
            # Unpickle the payload dictionary
            payload_dict = pickle.loads(control_msg.messageData)
            
            # Get the message entry
            msg_entry = self.message_registry[msg_name]
            msg_obj = msg_entry['msg']
            payload_class = msg_entry['payload_class']
            
            # If payload_class wasn't determined during registration, get it now
            if payload_class is None:
                if hasattr(msg_obj, 'zeroMsgPayload'):
                    payload_class = type(msg_obj.zeroMsgPayload)
                    # Update registry for next time
                    msg_entry['payload_class'] = payload_class
                else:
                    raise RuntimeError(f"Cannot determine payload type for {msg_name}")
            
            # Create a brand new payload instance using the stored class
            new_payload = payload_class()
            
            # Set attributes from dictionary
            for key, value in payload_dict.items():
                if hasattr(new_payload, key):
                    setattr(new_payload, key, value)
            
            # Write the new message
            current_time = self.scSim.TotalSim.CurrentNanos
            msg_obj.write(new_payload, current_time)
            
            # Create response
            response = vizMessage_pb2.VizResponse()
            response.success = True
            
            return response.SerializeToString()
            
        except Exception as e:
            import traceback
            response = vizMessage_pb2.VizResponse()
            response.success = False
            response.errorMessage = f"SET failed: {str(e)}\n{traceback.format_exc()}"
            return response.SerializeToString()
    
    def run(self):
        """
        Main control loop - waits for commands from external client.
        This replaces the while-loop in traditional Basilisk scripts.
        """
        print("Control loop started. Waiting for commands...")
        
        while True:
            # Wait for control command
            control_data = self.control_socket.recv()
            
            # Parse control message
            control_msg = vizMessage_pb2.VizControl()
            control_msg.ParseFromString(control_data)
            
            # Handle action
            if control_msg.action == vizMessage_pb2.VizControl.UPDATE:
                response = self.handle_update(control_msg)
            elif control_msg.action == vizMessage_pb2.VizControl.GET:
                response = self.handle_get(control_msg)
            elif control_msg.action == vizMessage_pb2.VizControl.SET:
                response = self.handle_set(control_msg)
            else:
                response = vizMessage_pb2.VizResponse()
                response.success = False
                response.errorMessage = "Unknown action"
                response = response.SerializeToString()
            
            # Send response
            self.control_socket.send(response)
