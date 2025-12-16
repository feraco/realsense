#!/usr/bin/env python3
"""Safe RealSense camera detection script."""

import sys

try:
    import pyrealsense2 as rs
    print(f"✓ pyrealsense2 version: {rs.__version__}")
    
    ctx = rs.context()
    devices = ctx.query_devices()
    
    print(f"\nFound {len(devices)} RealSense device(s)")
    
    if len(devices) == 0:
        print("\nNo cameras detected. Please:")
        print("  1. Connect your RealSense camera via USB")
        print("  2. Check USB cable is working")
        print("  3. Try a different USB port")
        sys.exit(1)
    
    for i, dev in enumerate(devices):
        print(f"\nDevice {i}:")
        try:
            print(f"  Name: {dev.get_info(rs.camera_info.name)}")
        except:
            print(f"  Name: (unavailable)")
        
        try:
            print(f"  Serial: {dev.get_info(rs.camera_info.serial_number)}")
        except:
            print(f"  Serial: (unavailable)")
        
        try:
            print(f"  Firmware: {dev.get_info(rs.camera_info.firmware_version)}")
        except:
            print(f"  Firmware: (unavailable)")
        
        try:
            print(f"  USB Type: {dev.get_info(rs.camera_info.usb_type_descriptor)}")
        except:
            print(f"  USB Type: (unavailable)")
    
    print("\n⚠️  Note: RealSense on macOS (especially Apple Silicon) has known issues.")
    print("   The camera may be detected but fail when streaming.")
    print("   For development, use: poetry run vision-console run --sim")
    
except Exception as e:
    print(f"\n❌ Error: {e}")
    print("\n⚠️  RealSense SDK has stability issues on macOS.")
    print("   For development without hardware, use simulated mode:")
    print("   poetry run vision-console run --sim")
    sys.exit(1)
