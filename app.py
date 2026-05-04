#!/usr/bin/python3

from time import sleep
from datetime import datetime, timedelta
import sys
import os
import picamera

# defaults
interval_default = 10
duration_default = 60
usb_folder = False

# init camera
try:
    camera = picamera.PiCamera()
except picamera.exc.PiCameraError as e:
    print(f"Camera initialization failed: {e}")
    sys.exit(1)

camera.resolution = (1640, 1232)
# extra camera settings
# camera.resolution = camera.MAX_RESOLUTION
# camera.hflip = True
# camera.vflip = True
# camera.rotation = 90

# check arguments
if len(sys.argv) > 1:
    project  = sys.argv[1]
    interval = int(interval_default if len(sys.argv) <= 2 else sys.argv[2])
    duration = int(duration_default if len(sys.argv) <= 3 else sys.argv[3])
    if len(sys.argv) > 4:
        usb_base = os.path.realpath('/media/usb/' + sys.argv[4])
        if usb_base.startswith('/media/usb/') and os.path.isdir(usb_base):
            usb_folder = usb_base
else:
    project  = input("Project name: ")
    interval = int(input("Picture interval (seconds): "))
    duration = int(input("Timelapse length (minutes): "))

# build output path
if usb_folder:
    path = usb_folder + '/' + project + '/'
else:
    path = os.path.dirname(os.path.realpath(__file__)) + '/' + project + '/'

if not os.path.isdir(path):
    os.makedirs(path)
    os.chmod(path, 0o755)

print("Camera warm-up...")
sleep(2)

timestamp = datetime.now()
timestamp_end = timestamp + timedelta(seconds=(duration * 60))

try:
    for filename in camera.capture_continuous(path + '{counter:04d}.jpg'):
        print('Captured %s' % filename)
        if datetime.now() >= timestamp_end:
            print("Duration reached, stopping.")
            break
        timestamp = timestamp + timedelta(seconds=interval)
        wait = timestamp - datetime.now()
        wait_seconds = wait.seconds + wait.microseconds / 1e6
        if wait_seconds > 0:
            sleep(wait_seconds)
except KeyboardInterrupt:
    print("Interrupted by user.")
finally:
    camera.close()
