"""
Test script to verify the watcher is working
This simulates a file arriving in data/incoming/
"""
import os
import shutil
import time

# Paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INCOMING_DIR = os.path.join(BASE_DIR, "data", "incoming")
TEST_FILE = os.path.join(BASE_DIR, "data", "processed", "baisaran_2025-12-02_1400.jpg")

print("="*60)
print("WATCHER TEST SCRIPT")
print("="*60)
print("\nThis script will:")
print("1. Copy a test file to data/incoming/")
print("2. The watcher should detect it within 5 seconds")
print("3. main.py will run automatically")
print("4. File will be processed and moved to data/processed/")
print("\nMake sure your FastAPI server is running!")
print("="*60)

input("\nPress ENTER to start the test...")

# Check if test file exists
if not os.path.exists(TEST_FILE):
    print(f"\n❌ Test file not found: {TEST_FILE}")
    print("Please use any image file from data/processed/")
    exit(1)

# Copy file to incoming
test_filename = "test_watcher_" + str(int(time.time())) + ".jpg"
dest_path = os.path.join(INCOMING_DIR, test_filename)

print(f"\n📁 Copying test file to: {dest_path}")
shutil.copy(TEST_FILE, dest_path)
print("✅ File copied!")

print("\n👁️ Waiting for watcher to detect the file...")
print("   (Check your FastAPI terminal for watcher logs)")
print("\n⏳ The watcher checks every 5 seconds...")
print("   You should see processing start within 5-7 seconds")

# Wait and check
for i in range(15):
    time.sleep(1)
    if not os.path.exists(dest_path):
        print(f"\n✅ SUCCESS! File was processed and moved!")
        print(f"   Processing took approximately {i+1} seconds to start")
        print("\n📊 Check the following:")
        print("   - data/processed/ (file should be there)")
        print("   - data/result/image/ (result JSON should be there)")
        print("   - FastAPI logs (should show full pipeline execution)")
        break
    print(f"   Waiting... {i+1}s", end="\r")
else:
    print("\n\n⚠️ File still in incoming folder after 15 seconds")
    print("   Possible issues:")
    print("   1. FastAPI server not running")
    print("   2. Watcher not started")
    print("   3. Error in processing")
    print("\n   Check FastAPI logs for errors")

print("\n" + "="*60)
