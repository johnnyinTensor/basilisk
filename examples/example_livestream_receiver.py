#!/usr/bin/env python3
"""
Example script demonstrating how to use the BasiliskLivestreamClient to 
receive and process real-time simulation data.
"""

from basilisk_livestream_client import BasiliskLivestreamClient
import signal
import sys

def main():
    # Initialize the client
    # Default port is 5556, matching Basilisk's vizInterface default
    client = BasiliskLivestreamClient(port=5556)
    
    # Handle graceful exit on Ctrl+C
    def signal_handler(sig, frame):
        print("\nClosing connection...")
        client.close()
        sys.exit(0)
    signal.signal(signal.SIGINT, signal_handler)

    print("--- Basilisk Livestream Receiver Example ---")
    print("Please start your Basilisk simulation with liveStream=True.")
    print("Example: python3 examples/scenarioBasicOrbitStream.py")
    print("Press Ctrl+C to stop.")

    try:
        # The first call to receive_message() will trigger the connect/handshake
        while True:
            viz_msg = client.receive_message()
            
            if viz_msg:
                # 1. Extract and print timestamp
                time_data = client.get_timestamp(viz_msg)
                print(f"\n[Frame {time_data['frameNumber']}] Sim Time: {time_data['simTimeElapsed']/1e9:.3f} s")
                
                # 2. Extract and print spacecraft data
                sc_list = client.get_spacecraft_data(viz_msg)
                for sc in sc_list:
                    pos = sc['position']
                    print(f"  Spacecraft '{sc['name']}':")
                    print(f"    Pos (m): [{pos[0]:.1f}, {pos[1]:.1f}, {pos[2]:.1f}]")
                
                # 3. Extract and print gyro data (if available)
                try:
                    gyro_data = client.get_gyro_data(viz_msg)
                    if gyro_data:
                        print("  Gyro Measurements:")
                        for sc_gyro in gyro_data:
                            print(f"    Spacecraft '{sc_gyro['spacecraftName']}':")
                            for idx, gyro in enumerate(sc_gyro['gyros']):
                                omega = gyro['angularVelocity']
                                print(f"      Gyro {idx}: ω = [{omega[0]:.6f}, {omega[1]:.6f}, {omega[2]:.6f}] rad/s")
                except Exception as e:
                    # Handle any errors gracefully
                    print(f"  Note: Gyro data not available ({type(e).__name__}: {e})")
                
                # 4. Extract and print celestial body data
                bodies = client.get_celestial_bodies(viz_msg)
                if bodies:
                    print("  Celestial Bodies:")
                    for body in bodies:
                        print(f"    - {body['name']}")

    except Exception as e:
        print(f"Error: {e}")
    finally:
        client.close()

if __name__ == "__main__":
    main()
