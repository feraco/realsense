#!/usr/bin/env python3
"""
Test script for RealSense camera detection and basic functionality.
Run this after installation to verify the camera is working.
"""

import sys

def main():
    print("=" * 60)
    print("RealSense Camera Test")
    print("=" * 60)
    print()
    
    # Test 1: Import pyrealsense2
    print("Test 1: Importing pyrealsense2...")
    try:
        import pyrealsense2 as rs
        print(f"✓ pyrealsense2 imported successfully (version {rs.__version__})")
    except ImportError as e:
        print(f"✗ Failed to import pyrealsense2: {e}")
        print("\nInstall with: poetry install --with realsense")
        return 1
    
    # Test 2: Create context
    print("\nTest 2: Creating RealSense context...")
    try:
        ctx = rs.context()
        print("✓ Context created successfully")
    except Exception as e:
        print(f"✗ Failed to create context: {e}")
        return 1
    
    # Test 3: Query devices
    print("\nTest 3: Querying connected devices...")
    try:
        devices = ctx.query_devices()
        device_count = len(devices)
        print(f"✓ Found {device_count} RealSense device(s)")
        
        if device_count == 0:
            print("\n⚠ No RealSense cameras detected!")
            print("\nTroubleshooting:")
            print("1. Ensure the camera is connected via USB")
            print("2. Check USB cable and port (try different port)")
            print("3. Verify USB permissions:")
            print("   - Run: groups")
            print("   - Should include 'video' group")
            print("4. Check udev rules:")
            print("   - ls -la /etc/udev/rules.d/*realsense*")
            print("5. Try: realsense-viewer")
            return 1
        
        # List device details
        for i, device in enumerate(devices):
            print(f"\nDevice {i+1}:")
            print(f"  Name: {device.get_info(rs.camera_info.name)}")
            print(f"  Serial: {device.get_info(rs.camera_info.serial_number)}")
            print(f"  Firmware: {device.get_info(rs.camera_info.firmware_version)}")
            
            # List sensors
            sensors = device.query_sensors()
            print(f"  Sensors: {len(sensors)}")
            for j, sensor in enumerate(sensors):
                sensor_name = sensor.get_info(rs.camera_info.name)
                print(f"    {j+1}. {sensor_name}")
    
    except Exception as e:
        print(f"✗ Failed to query devices: {e}")
        return 1
    
    # Test 4: Create and configure pipeline
    print("\nTest 4: Configuring pipeline...")
    try:
        pipeline = rs.pipeline()
        config = rs.config()
        
        # Enable streams with common resolution
        config.enable_stream(rs.stream.depth, 640, 480, rs.format.z16, 30)
        config.enable_stream(rs.stream.color, 640, 480, rs.format.bgr8, 30)
        
        print("✓ Pipeline configured")
        
        # Test pipeline can be resolved
        profile = config.resolve(pipeline)
        print("✓ Pipeline resolved successfully")
        
    except Exception as e:
        print(f"✗ Failed to configure pipeline: {e}")
        return 1
    
    # Test 5: Start pipeline and capture frame
    print("\nTest 5: Starting pipeline and capturing frames...")
    try:
        profile = pipeline.start(config)
        print("✓ Pipeline started")
        
        # Wait for frames with timeout
        print("  Waiting for frames...")
        for i in range(30):  # Skip first 30 frames to allow auto-exposure
            frames = pipeline.wait_for_frames(timeout_ms=5000)
        
        # Get one good frame
        frames = pipeline.wait_for_frames(timeout_ms=5000)
        
        depth_frame = frames.get_depth_frame()
        color_frame = frames.get_color_frame()
        
        if not depth_frame or not color_frame:
            print("✗ Failed to get valid frames")
            pipeline.stop()
            return 1
        
        # Get frame dimensions
        depth_width = depth_frame.get_width()
        depth_height = depth_frame.get_height()
        color_width = color_frame.get_width()
        color_height = color_frame.get_height()
        
        print(f"✓ Captured frames successfully")
        print(f"  Depth: {depth_width}x{depth_height}")
        print(f"  Color: {color_width}x{color_height}")
        
        # Test depth data
        center_x, center_y = depth_width // 2, depth_height // 2
        distance = depth_frame.get_distance(center_x, center_y)
        print(f"  Center distance: {distance:.3f} meters")
        
        # Stop pipeline
        pipeline.stop()
        print("✓ Pipeline stopped")
        
    except Exception as e:
        print(f"✗ Failed during capture: {e}")
        try:
            pipeline.stop()
        except:
            pass
        return 1
    
    # All tests passed
    print("\n" + "=" * 60)
    print("✓ All tests passed! Camera is working correctly.")
    print("=" * 60)
    print("\nYou can now run the Vision Console:")
    print("  poetry run vision-console run")
    print()
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
