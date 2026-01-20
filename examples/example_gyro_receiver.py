#!/usr/bin/env python3
"""
Example script demonstrating how to extract gyro sensor data from 
Basilisk livestream messages using the BasiliskLivestreamClient.
"""

from basilisk_livestream_client import BasiliskLivestreamClient
import signal
import sys
import numpy as np

def main():
    # Initialize the client
    client = BasiliskLivestreamClient(port=5556)
    
    # Handle graceful exit on Ctrl+C
    def signal_handler(sig, frame):
        print("\nClosing connection...")
        client.close()
        sys.exit(0)
    signal.signal(signal.SIGINT, signal_handler)

    print("--- Basilisk Gyro Data Receiver Example ---")
    print("This example demonstrates how to extract gyro sensor measurements")
    print("from a Basilisk simulation with livestream enabled.")
    print("\nMake sure your Basilisk simulation:")
    print("  1. Has liveStream=True in vizInterface")
    print("  2. Has connected gyro messages to vizInterface.scData[N].gyroInMsgs")
    print("\nPress Ctrl+C to stop.")
    print("-" * 60)

    try:
        frame_count = 0
        gyro_history = []  # Store gyro data for analysis
        
        while True:
            viz_msg = client.receive_message()
            
            if viz_msg:
                frame_count += 1
                time_data = client.get_timestamp(viz_msg)
                sim_time = time_data['simTimeElapsed'] / 1e9  # Convert ns to seconds
                
                print(f"\n[Frame {frame_count}] Sim Time: {sim_time:.3f} s")
                
                # Method 1: Get gyro data from all spacecraft
                gyro_data = client.get_gyro_data(viz_msg)
                
                if gyro_data:
                    for sc_gyro in gyro_data:
                        sc_name = sc_gyro['spacecraftName']
                        print(f"  Spacecraft: {sc_name}")
                        
                        for idx, gyro in enumerate(sc_gyro['gyros']):
                            omega = gyro['angularVelocity']
                            omega_mag = np.linalg.norm(omega)
                            
                            print(f"    Gyro {idx}:")
                            print(f"      ω_x = {omega[0]:+.6f} rad/s")
                            print(f"      ω_y = {omega[1]:+.6f} rad/s")
                            print(f"      ω_z = {omega[2]:+.6f} rad/s")
                            print(f"      |ω| = {omega_mag:.6f} rad/s ({np.degrees(omega_mag):.3f} deg/s)")
                            
                            # Store data for analysis
                            gyro_history.append({
                                'time': sim_time,
                                'spacecraft': sc_name,
                                'gyro_idx': idx,
                                'omega': omega
                            })
                else:
                    print("  No gyro data available in this message.")
                    print("  Make sure gyro messages are connected to vizInterface!")
                
                # Method 2: Get gyro data from a specific spacecraft
                # Uncomment the following to filter by spacecraft name:
                # specific_gyro = client.get_gyro_data(viz_msg, spacecraft_name="bsk-Sat")
                # if specific_gyro:
                #     print(f"\n  Filtered data for 'bsk-Sat': {len(specific_gyro[0]['gyros'])} gyro(s)")
                
                # Display statistics every 10 frames
                if frame_count % 10 == 0 and len(gyro_history) > 0:
                    print("\n  --- Statistics (last 10 frames) ---")
                    recent_data = gyro_history[-10:]
                    omegas = np.array([d['omega'] for d in recent_data])
                    if len(omegas) > 0:
                        mean_omega = np.mean(omegas, axis=0)
                        std_omega = np.std(omegas, axis=0)
                        print(f"    Mean ω: [{mean_omega[0]:+.6f}, {mean_omega[1]:+.6f}, {mean_omega[2]:+.6f}] rad/s")
                        print(f"    Std  ω: [{std_omega[0]:.6f}, {std_omega[1]:.6f}, {std_omega[2]:.6f}] rad/s")

    except KeyboardInterrupt:
        print("\nStopping...")
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        print(f"\nReceived {frame_count} frames with gyro data")
        client.close()

if __name__ == "__main__":
    main()
