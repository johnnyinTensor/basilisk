#!/usr/bin/env python3
"""
Example: External control of Basilisk simulation.
Demonstrates UPDATE, GET, and SET operations.

First run your simulation script with ControlLoopHandler, then run this.
"""

import time
import numpy as np
from external_control_client import BasiliskControlClient
from Basilisk.architecture import messaging

def main():
    print("=== External Basilisk Control Client ===\n")
    
    # Connect to running Basilisk simulation
    client = BasiliskControlClient(host="localhost", port=5556)
    
    print("Starting controlled execution...\n")
    
    for step in range(100):
        # Execute single timestep
        client.update()
        
        # Read gyro measurement
        # Note: We don't need to pass the payload_type anymore as pickle handles it
        gyro_data = client.get("gyroMeasOutMsg")
        omega = np.array(gyro_data.omega_BN_B)
        omega_mag = np.linalg.norm(omega)
        
        print(f"Step {step:3d}: |ω| = {omega_mag:.6f} rad/s "
              f"({np.rad2deg(omega_mag):.3f} deg/s)")
        
        # Conditional control injection
        if step == 50:
            print("\n>>> Injecting disturbance torque <<<\n")
            
            # Modify MTB command (example)
            # Make sure this message is registered in your simulation script
            mtb_cmd = messaging.MTBCmdMsgPayload()
            mtb_cmd.mtbDipoleCmds = [0.1, 0.0, 0.0]  # A·m²
            client.set("mtbParamsInMsg", mtb_cmd)
        
        time.sleep(0.01)  # Delay for readability
    
    print("\nSimulation complete!")
    client.close()

if __name__ == "__main__":
    main()
