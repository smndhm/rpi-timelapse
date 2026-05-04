#!/usr/bin/python3

import io
from time import sleep
from datetime import datetime, timedelta
import os
import sys
import picamera
import RPi.GPIO as GPIO
import ST7789
from PIL import Image, ImageDraw, ImageFont

# --- GPIO config (adjust to match your HAT) ---
PIN_DC    = 25
PIN_RST   = 27
PIN_BL    = 24
PIN_UP    = 6
PIN_DOWN  = 19
PIN_LEFT  = 5
PIN_RIGHT = 26
PIN_CTR   = 13
PIN_KEY1  = 21
PIN_KEY2  = 20
PIN_KEY3  = 16
# -----------------------------------------------

W, H = 240, 240

WHITE = (255, 255, 255)
GRAY  = (150, 150, 150)
GREEN = (  0, 255,   0)
DIM   = ( 80,  80,  80)
BLACK = (  0,   0,   0)

try:
    font_lg = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 36)
    font_md = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 20)
    font_sm = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 14)
except OSError:
    font_lg = font_md = font_sm = ImageFont.load_default()

# init display
display = ST7789.ST7789(
    height=H, width=W, rotation=0,
    port=0, cs=0,
    dc=PIN_DC, rst=PIN_RST, backlight=PIN_BL,
    spi_speed_hz=80_000_000,
)
display.begin()

# init GPIO
GPIO.setmode(GPIO.BCM)
for pin in (PIN_UP, PIN_DOWN, PIN_LEFT, PIN_RIGHT, PIN_CTR, PIN_KEY1, PIN_KEY2, PIN_KEY3):
    GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)

def show(img):
    display.display(img)

def blank():
    return Image.new('RGB', (W, H), BLACK)

def centered_x(draw, text, font):
    bbox = draw.textbbox((0, 0), text, font=font)
    return (W - (bbox[2] - bbox[0])) // 2

def wait_release(*pins):
    for pin in pins:
        while not GPIO.input(pin):
            sleep(0.02)

# --- setup screen: pick a numeric value with joystick ---
def select_value(label, value, step_sm, step_lg, min_val, max_val, fmt):
    while True:
        img  = blank()
        d    = ImageDraw.Draw(img)
        text = fmt(value)
        d.text((centered_x(d, 'TIMELAPSE', font_sm), 15), 'TIMELAPSE', fill=GRAY,  font=font_sm)
        d.text((centered_x(d, label,       font_sm), 60), label,       fill=GRAY,  font=font_sm)
        d.text((centered_x(d, text,        font_lg), 95), text,        fill=WHITE, font=font_lg)
        d.text((10, 175), '↑↓  fine    ←→  coarse', fill=DIM, font=font_sm)
        d.text((10, 200), 'KEY1 : confirm',                              fill=DIM, font=font_sm)
        show(img)

        if   not GPIO.input(PIN_UP):    value = min(max_val, value + step_sm); wait_release(PIN_UP)
        elif not GPIO.input(PIN_DOWN):  value = max(min_val, value - step_sm); wait_release(PIN_DOWN)
        elif not GPIO.input(PIN_LEFT):  value = max(min_val, value - step_lg); wait_release(PIN_LEFT)
        elif not GPIO.input(PIN_RIGHT): value = min(max_val, value + step_lg); wait_release(PIN_RIGHT)
        elif not GPIO.input(PIN_KEY1):  wait_release(PIN_KEY1); return value

        sleep(0.05)

# --- live preview until KEY1 is pressed ---
def show_preview(camera):
    while GPIO.input(PIN_KEY1):
        stream = io.BytesIO()
        camera.capture(stream, format='jpeg', use_video_port=True, resize=(W, H))
        stream.seek(0)
        img = Image.open(stream).convert('RGB')
        d   = ImageDraw.Draw(img)
        d.text((5, H - 22), 'KEY1 : start', fill=DIM, font=font_sm)
        show(img)
        sleep(0.4)
    wait_release(PIN_KEY1)

# --- status screen during capture ---
def update_display(project, count, interval, duration_min, start_time):
    img  = blank()
    d    = ImageDraw.Draw(img)
    elapsed  = str(datetime.now() - start_time).split('.')[0]
    dur_str  = f'{duration_min} min' if duration_min > 0 else '∞'
    d.text((10,  18), 'Project',              fill=GRAY,  font=font_sm)
    d.text((10,  38), project,                fill=WHITE, font=font_md)
    d.text((10,  80), 'Photos',               fill=GRAY,  font=font_sm)
    d.text((10, 100), str(count),             fill=GREEN, font=font_lg)
    d.text((10, 155), f'Interval : {interval}s',  fill=GRAY,  font=font_sm)
    d.text((10, 178), f'Duration : {dur_str}',    fill=GRAY,  font=font_sm)
    d.text((10, 200), f'Elapsed  : {elapsed}',    fill=GRAY,  font=font_sm)
    d.text((10, 222), 'KEY1 : stop',              fill=DIM,   font=font_sm)
    show(img)

# --- init camera ---
try:
    camera = picamera.PiCamera()
except picamera.exc.PiCameraError as e:
    print(f"Camera initialization failed: {e}")
    sys.exit(1)

camera.resolution = (1640, 1232)
# camera.resolution = camera.MAX_RESOLUTION
# camera.hflip = True
# camera.vflip = True
# camera.rotation = 90

# --- startup: configure then preview ---
interval     = select_value('Interval (seconds)', 10,  1, 10,   1, 3600, lambda v: f'{v} s')
duration_min = select_value('Duration (minutes)',  0,  1, 10,   0,  600, lambda v: '∞' if v == 0 else f'{v} min')

show_preview(camera)

# --- build output path ---
project = datetime.now().strftime('timelapse_%Y%m%d_%H%M%S')
path    = os.path.dirname(os.path.realpath(__file__)) + '/' + project + '/'
os.makedirs(path)
os.chmod(path, 0o755)

print(f"Project : {project}")
print(f"Interval: {interval}s  Duration: {'∞' if duration_min == 0 else str(duration_min) + 'min'}")

timestamp  = datetime.now()
start_time = datetime.now()
end_time   = None if duration_min == 0 else start_time + timedelta(minutes=duration_min)
count      = 0

try:
    for filename in camera.capture_continuous(path + '{counter:04d}.jpg'):
        count += 1
        print('Captured %s' % filename)
        update_display(project, count, interval, duration_min, start_time)

        if not GPIO.input(PIN_KEY1):
            print("Button pressed, stopping.")
            break

        if end_time and datetime.now() >= end_time:
            print("Duration reached, stopping.")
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
