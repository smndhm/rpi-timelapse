#!/usr/bin/python3

from time import sleep
from datetime import datetime, timedelta
import sys
import os
import picamera
import RPi.GPIO as GPIO
import ST7789
from PIL import Image, ImageDraw, ImageFont

# --- Display & button GPIO (adjust to match your HAT) ---
PIN_DC   = 25
PIN_RST  = 27
PIN_BL   = 24
PIN_BTN1 = 21  # stop timelapse
# --------------------------------------------------------

# default
interval_default = 10
usb_folder = False

# init display
display = ST7789.ST7789(
    height=240, width=240, rotation=0,
    port=0, cs=0,
    dc=PIN_DC, rst=PIN_RST, backlight=PIN_BL,
    spi_speed_hz=80_000_000,
)
display.begin()

# init button
GPIO.setmode(GPIO.BCM)
GPIO.setup(PIN_BTN1, GPIO.IN, pull_up_down=GPIO.PUD_UP)

def update_display(project, count, interval, start_time):
    elapsed = str(datetime.now() - start_time).split('.')[0]
    img  = Image.new('RGB', (240, 240), color=(0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.text((10,  20), f"Project",              fill=(150, 150, 150))
    draw.text((10,  45), project,                 fill=(255, 255, 255))
    draw.text((10,  90), f"Photos",               fill=(150, 150, 150))
    draw.text((10, 115), str(count),              fill=(0,   255,   0))
    draw.text((10, 160), f"Interval: {interval}s", fill=(150, 150, 150))
    draw.text((10, 190), f"Elapsed:  {elapsed}",  fill=(150, 150, 150))
    draw.text((10, 220), "BTN1: stop",            fill=( 80,  80,  80))
    display.display(img)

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
    if len(sys.argv) > 3:
        usb_base = os.path.realpath('/media/usb/' + sys.argv[3])
        if usb_base.startswith('/media/usb/') and os.path.isdir(usb_base):
            usb_folder = usb_base
else:
    project  = input("Project name: ")
    interval = int(input("Picture interval (seconds): "))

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

timestamp  = datetime.now()
start_time = datetime.now()
count      = 0

try:
    for filename in camera.capture_continuous(path + '{counter:04d}.jpg'):
        count += 1
        print('Captured %s' % filename)
        update_display(project, count, interval, start_time)

        if not GPIO.input(PIN_BTN1):  # active LOW
            print("Button pressed, stopping.")
            break

        timestamp = timestamp + timedelta(seconds=interval)
        wait = timestamp - datetime.now()
        wait_seconds = wait.seconds + wait.microseconds / 1e6
        if wait_seconds > 0:
            sleep(wait_seconds)
except KeyboardInterrupt:
    print("Interrupted.")
finally:
    camera.close()
    GPIO.cleanup()
