
import keyboard
import time

print("GLOBAL KEYBOARD TEST STARTED")
print("Open YouTube or ChatGPT and press P, R or Q.")
print("Press ESC to stop this test.")

keyboard.on_press_key(
    "p",
    lambda event: print("P DETECTED")
)

keyboard.on_press_key(
    "r",
    lambda event: print("R DETECTED")
)

keyboard.on_press_key(
    "q",
    lambda event: print("Q DETECTED")
)

try:
    while True:
        if keyboard.is_pressed("esc"):
            break
        time.sleep(0.05)

except KeyboardInterrupt:
    pass

finally:
    keyboard.unhook_all()
    print("TEST STOPPED")
