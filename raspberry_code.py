from flask import Flask, request
from RPLCD.gpio import CharLCD
import RPi.GPIO as GPIO
import threading
import time

# ---------------- GPIO SETUP ----------------
GPIO.setmode(GPIO.BCM)

# ---------------- PINS ----------------
TRIG  = 23
ECHO  = 24
SERVO = 18

# ---------------- GPIO DIRECTIONS ----------------
GPIO.setup(TRIG,  GPIO.OUT)
GPIO.setup(ECHO,  GPIO.IN)
GPIO.setup(SERVO, GPIO.OUT)

# ---------------- LCD SETUP ----------------
lcd = CharLCD(
    numbering_mode=GPIO.BCM,
    cols=16,
    rows=2,
    pin_rs=25,
    pin_e=8,
    pins_data=[7, 1, 12, 16]
)

# ---------------- SERVO PWM ----------------
pwm = GPIO.PWM(SERVO, 50)
pwm.start(0)
current_angle = 0

# ---------------- SHARED STATE ----------------
slot_data     = {"S1": False, "S2": False, "S3": False}
parking_full  = False          # <-- THE FLAG: True = all slots occupied, gate stays closed
state_lock    = threading.Lock()
lcd_lock      = threading.Lock()   # separate lock so only ONE thread writes to LCD at a time
_last_lcd_state = None             # track last displayed state to detect transitions

# ============================================================
# LCD
# ============================================================
def update_lcd():
    """
    Refresh both rows of the LCD based on current slot_data.
    Uses lcd_lock to prevent two threads writing simultaneously (garbage chars).
    Calls lcd.clear() only when switching between FULL and NOT-FULL to avoid flicker.
    """
    global _last_lcd_state
    with state_lock:
        available = list(slot_data.values()).count(False)
    new_state = "full" if available == 0 else "free"

    with lcd_lock:
        # Clear only on a state transition to remove leftover characters cleanly
        if new_state != _last_lcd_state:
            lcd.clear()
            _last_lcd_state = new_state

        lcd.cursor_pos = (0, 0)
        if new_state == "full":
            lcd.write_string("PARKING FULL    ")
            lcd.cursor_pos = (1, 0)
            lcd.write_string("WAIT...         ")
        else:
            lcd.write_string(f"FREE: {available}           "[:16])
            lcd.cursor_pos = (1, 0)
            lcd.write_string("WELCOME         ")

# ============================================================
# SERVO
# ============================================================
def move_servo_slow(target_angle, step=1, delay=0.02):
    """Smoothly move servo from current_angle to target_angle."""
    global current_angle
    if target_angle > current_angle:
        angles = range(current_angle, target_angle + 1, step)
    else:
        angles = range(current_angle, target_angle - 1, -step)
    for angle in angles:
        duty = 2 + (angle / 18)
        pwm.ChangeDutyCycle(duty)
        time.sleep(delay)
    pwm.ChangeDutyCycle(0)   # stop jitter when idle
    current_angle = target_angle

# ============================================================
# ULTRASONIC
# ============================================================
def get_distance():
    """Return distance in cm from HC-SR04 sensor."""
    GPIO.output(TRIG, False)
    time.sleep(0.05)

    GPIO.output(TRIG, True)
    time.sleep(0.00001)
    GPIO.output(TRIG, False)

    pulse_start = pulse_end = time.time()

    timeout = time.time() + 0.05
    while GPIO.input(ECHO) == 0:
        pulse_start = time.time()
        if time.time() > timeout:
            return 999  # sensor not responding

    timeout = time.time() + 0.05
    while GPIO.input(ECHO) == 1:
        pulse_end = time.time()
        if time.time() > timeout:
            return 999

    duration = pulse_end - pulse_start
    distance = round(duration * 17150, 2)
    return distance

# ============================================================
# GATE LOOP  (runs in its own thread)
# ============================================================
def gate_loop():
    """
    Continuously check the ultrasonic sensor.
    If a vehicle is detected AND parking is NOT full → open gate.
    If parking IS full → do nothing (gate stays closed).
    """
    print("[Gate] Thread started.")
    while True:
        dist = get_distance()
        print(f"[Gate] Distance: {dist} cm  |  Full: {parking_full}")

        if dist <= 10:
            if parking_full:
                print("[Gate] Parking full – gate BLOCKED.")
                with lcd_lock:
                    lcd.cursor_pos = (1, 0)
                    lcd.write_string("GATE LOCKED     ")
                time.sleep(2)
                update_lcd()   # restore normal display
            else:
                print("[Gate] Vehicle detected – opening gate.")
                move_servo_slow(90, step=1, delay=0.02)
                time.sleep(5)
                print("[Gate] Closing gate.")
                move_servo_slow(0, step=1, delay=0.02)
                time.sleep(2)   # debounce: prevent immediate re-trigger

        time.sleep(1)

# ============================================================
# FLASK  (runs in the main thread via app.run)
# ============================================================
app = Flask(__name__)

@app.route('/update', methods=['POST'])
def update():
    """
    Receive JSON like {"S1": true, "S2": false, "S3": true}
    True  = slot occupied
    False = slot free
    """
    global slot_data, parking_full
    data = request.get_json(force=True)
    if not data:
        return "Bad request", 400

    with state_lock:
        slot_data = data
        # Update the flag: all slots occupied → flag ON, gate will be blocked
        parking_full = all(slot_data.values())

    print(f"[Flask] Slots: {slot_data}  |  parking_full={parking_full}")
    update_lcd()
    return "OK", 200

@app.route('/status')
def status():
    with state_lock:
        return {
            "slots":        slot_data,
            "parking_full": parking_full,
            "gate_angle":   current_angle
        }

# ============================================================
# ENTRY POINT
# ============================================================
if __name__ == "__main__":
    try:
        lcd.clear()
        lcd.write_string("System Starting ")
        lcd.cursor_pos = (1, 0)
        lcd.write_string("Please wait...  ")
        time.sleep(1)
        update_lcd()

        # Start gate loop in a background thread (daemon → exits with main)
        gate_thread = threading.Thread(target=gate_loop, daemon=True)
        gate_thread.start()

        # Start Flask server (blocking)
        print("[Flask] Listening on 0.0.0.0:5000")
        app.run(host='0.0.0.0', port=5000)

    except KeyboardInterrupt:
        print("\n[Main] Shutting down...")
        lcd.clear()
        lcd.write_string("Goodbye!        ")
        pwm.stop()
        GPIO.cleanup()
