
import cv2
import mediapipe as mp
import pyautogui
import time
import keyboard
import threading
import speech_recognition as sr
import webbrowser


from mediapipe.tasks import python
from mediapipe.tasks.python import vision


# ==========================================
# 1. MODEL SETTINGS
# ==========================================

MODEL_PATH = "models/face_landmarker.task"

base_options = python.BaseOptions(
    model_asset_path=MODEL_PATH
)

options = vision.FaceLandmarkerOptions(
    base_options=base_options,
    num_faces=1
)

detector = vision.FaceLandmarker.create_from_options(options)


# ==========================================
# 2. EYE SETTINGS
# ==========================================

LEFT_IRIS_CENTER = 473
RIGHT_IRIS_CENTER = 468

LEFT_EYE = [386, 374]
RIGHT_EYE = [159, 145]

UP_THRESHOLD = 0.518
DOWN_THRESHOLD = 0.485

UP_RELEASE = 0.512
DOWN_RELEASE = 0.491

smoothed_position = None
SMOOTHING = 0.08

current_direction = "CENTER"


# ==========================================
# 3. DOUBLE BLINK SETTINGS
# ==========================================

LEFT_EYE_POINTS = [362, 385, 387, 263, 373, 380]
RIGHT_EYE_POINTS = [33, 160, 158, 133, 153, 144]

BLINK_THRESHOLD = 0.19
BLINK_OPEN_THRESHOLD = 0.23

eyes_closed = False
scroll_enabled = False

blink_count = 0
first_blink_time = 0

DOUBLE_BLINK_INTERVAL = 1.0


# ==========================================
# 4. MOUSE SETTINGS
# ==========================================

SCREEN_WIDTH, SCREEN_HEIGHT = pyautogui.size()

MOUSE_SMOOTHING = 0.25
HEAD_SENSITIVITY = 6.0

initial_mouse_x, initial_mouse_y = pyautogui.position()

smoothed_mouse_x = float(initial_mouse_x)
smoothed_mouse_y = float(initial_mouse_y)

reference_nose_x = None
reference_nose_y = None

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0


# ==========================================
# 5. SCROLL SETTINGS
# ==========================================

SCROLL_HOLD_SECONDS = 0.25
SCROLL_INTERVAL = 0.05

SCROLL_SPEED = 5
MIN_SCROLL_SPEED = 1
MAX_SCROLL_SPEED = 20

scroll_start_time = None
last_scroll_time = 0

scroll_direction = None


# ==========================================
# 6. MOUTH SETTINGS
# ==========================================

MOUTH_OPEN_THRESHOLD = 0.055
MOUTH_CLOSE_THRESHOLD = 0.030

mouth_calibrated = False
mouth_calibration_active = False
mouth_calibration_values = []

CALIBRATION_FRAMES = 60

mouth_baseline = 0.0

mouth_open_threshold = MOUTH_OPEN_THRESHOLD
mouth_close_threshold = MOUTH_CLOSE_THRESHOLD

RIGHT_CLICK_THRESHOLD = 0.18

CLICK_COOLDOWN = 1.5

MOUTH_OPEN_CONFIRM_TIME = 0.15
MOUTH_CLOSE_CONFIRM_TIME = 0.15

last_click_time = 0

mouth_open_confirm_time = None
mouth_close_confirm_time = None

mouth_was_open = False
mouth_status = "CLOSED"
mouth_action = "NONE"

mouth_start_offset = None
mouth_side_movement = 0.0

DRAG_HOLD_SECONDS = 1.0

mouth_open_started_at = None
mouth_dragging = False

# NEW: Mouth neutral reset protection
MOUTH_NEUTRAL_RESET_TIME = 0.5

mouth_gesture_locked = False
mouth_neutral_start_time = None


# ==========================================
# 7. GLOBAL KEYBOARD SETTINGS
# ==========================================

control_paused = False
quit_program = False

keyboard_lock = threading.Lock()
pending_commands = []


def request_pause(event):
    with keyboard_lock:
        pending_commands.append("PAUSE")


def request_resume(event):
    with keyboard_lock:
        pending_commands.append("RESUME")


def request_quit(event):
    with keyboard_lock:
        pending_commands.append("QUIT")


def request_speed_up():
    with keyboard_lock:
        pending_commands.append("SPEED_UP")


def request_speed_down():
    with keyboard_lock:
        pending_commands.append("SPEED_DOWN")


keyboard.on_press_key("p", request_pause, suppress=False)
keyboard.on_press_key("r", request_resume, suppress=False)
keyboard.on_press_key("q", request_quit, suppress=False)

keyboard.add_hotkey(
    "shift+=",
    request_speed_up,
    suppress=False
)

keyboard.add_hotkey(
    "-",
    request_speed_down,
    suppress=False
)


# ==========================================
# 8. VOICE CONTROL
# ==========================================

voice_stop_event = threading.Event()


def voice_listener():
    """Listen for voice commands and send them to the main control loop."""
    recognizer = sr.Recognizer()
    recognizer.dynamic_energy_threshold = True
    recognizer.pause_threshold = 0.7
    recognizer.non_speaking_duration = 0.4

    try:
        microphone = sr.Microphone()

        with microphone as source:
            print("VOICE: Calibrating microphone...")
            recognizer.adjust_for_ambient_noise(source, duration=1)
            print("VOICE CONTROL READY")
            print("Say: open browser, scroll down, scroll up, pause, resume, or exit")

            while not voice_stop_event.is_set():
                try:
                    print("VOICE: Listening...")
                    audio = recognizer.listen(
                        source,
                        timeout=1,
                        phrase_time_limit=4
                    )
                    print("VOICE: Audio captured. Recognizing...")

                    command_text = recognizer.recognize_google(audio).lower().strip()
                    print("VOICE COMMAND DETECTED:", command_text)

                    command = None

                    if (
                        "open browser" in command_text
                        or "open the browser" in command_text
                        or "open google" in command_text
                        or "open the google" in command_text
                    ):
                        command = "OPEN_BROWSER"
                    elif "scroll down" in command_text:
                        command = "VOICE_SCROLL_DOWN"
                    elif "scroll up" in command_text:
                        command = "VOICE_SCROLL_UP"
                    elif "pause" in command_text:
                        command = "PAUSE"
                    elif "resume" in command_text or "continue" in command_text:
                        command = "RESUME"
                    elif "exit" in command_text or "quit" in command_text or "close program" in command_text:
                        command = "QUIT"

                    if command:
                        with keyboard_lock:
                            pending_commands.append(command)
                        print("VOICE: Command queued:", command)
                    else:
                        print("VOICE: No matching command. Please try again.")

                except sr.WaitTimeoutError:
                    # No speech in this listening window; continue listening.
                    continue
                except sr.UnknownValueError:
                    print("VOICE: Speech was heard, but I could not understand it.")
                except sr.RequestError as error:
                    print("VOICE NETWORK ERROR:", error)
                    time.sleep(2)
                except OSError as error:
                    print("VOICE MICROPHONE ERROR:", error)
                    break

    except Exception as error:
        print("VOICE CONTROL ERROR:", error)
        print("Check that your microphone is connected and enabled.")




# ==========================================
# 8. HELPER FUNCTIONS
# ==========================================

def calculate_eye_position(landmarks, iris_index, eye_points):

    iris_y = landmarks[iris_index].y

    point1 = landmarks[eye_points[0]].y
    point2 = landmarks[eye_points[1]].y

    top_y = min(point1, point2)
    bottom_y = max(point1, point2)

    eye_height = bottom_y - top_y

    if eye_height < 0.001:
        return 0.5

    return (iris_y - top_y) / eye_height


def calculate_eye_aspect_ratio(landmarks, eye_points):

    p1 = landmarks[eye_points[0]]
    p2 = landmarks[eye_points[1]]
    p3 = landmarks[eye_points[2]]
    p4 = landmarks[eye_points[3]]
    p5 = landmarks[eye_points[4]]
    p6 = landmarks[eye_points[5]]

    vertical1 = abs(p2.y - p6.y)
    vertical2 = abs(p3.y - p5.y)

    horizontal = abs(p1.x - p4.x)

    if horizontal < 0.001:
        return 0

    return (vertical1 + vertical2) / (2 * horizontal)


def calculate_mouth_ratio(landmarks):

    upper_lip = landmarks[13]
    lower_lip = landmarks[14]

    left_corner = landmarks[78]
    right_corner = landmarks[308]

    mouth_height = abs(lower_lip.y - upper_lip.y)
    mouth_width = abs(right_corner.x - left_corner.x)

    if mouth_width < 0.001:
        return 0

    return mouth_height / mouth_width


# ==========================================
# 9. START WEBCAM
# ==========================================

camera = cv2.VideoCapture(0)

if not camera.isOpened():

    print("Error: Cannot open webcam")

    keyboard.unhook_all()
    detector.close()

    raise SystemExit


print("AI Eye and Head Control Started")
print("--------------------------------")
print("C = Calibrate Mouth")
print("P = Pause Controls")
print("R = Resume Controls")
print("Q = Quit Program")
print("+ = Increase Scroll Speed")
print("- = Decrease Scroll Speed")

# Start voice recognition in the background so webcam controls remain responsive.
voice_thread = threading.Thread(target=voice_listener, daemon=True)
voice_thread.start()


try:

    while True:

        # ==========================================
        # 10. GLOBAL KEYBOARD COMMAND PROCESSING
        # ==========================================

        with keyboard_lock:
            commands = pending_commands.copy()
            pending_commands.clear()

        for command in commands:

            if command == "PAUSE" and not control_paused:

                control_paused = True

                pyautogui.mouseUp(button="left")

                mouth_dragging = False
                mouth_was_open = False
                mouth_open_started_at = None

                mouth_start_offset = None
                mouth_side_movement = 0.0

                mouth_open_confirm_time = None
                mouth_close_confirm_time = None

                mouth_gesture_locked = False
                mouth_neutral_start_time = None

                mouth_calibration_active = False
                mouth_calibration_values = []

                eyes_closed = False
                blink_count = 0

                scroll_direction = None
                scroll_start_time = None

                print("CONTROLS PAUSED")

            elif command == "RESUME" and control_paused:

                control_paused = False

                reference_nose_x = None
                reference_nose_y = None

                smoothed_position = None
                current_direction = "CENTER"

                eyes_closed = False
                blink_count = 0

                mouth_open_confirm_time = None
                mouth_close_confirm_time = None

                mouth_gesture_locked = False
                mouth_neutral_start_time = None

                print("CONTROLS RESUMED")

            elif command == "QUIT":

                quit_program = True
                print("QUIT REQUESTED")

            elif command == "SPEED_UP":

                SCROLL_SPEED = min(
                    MAX_SCROLL_SPEED,
                    SCROLL_SPEED + 1
                )

                print("SCROLL SPEED:", SCROLL_SPEED)

            elif command == "SPEED_DOWN":

                SCROLL_SPEED = max(
                    MIN_SCROLL_SPEED,
                    SCROLL_SPEED - 1
                )

                print("SCROLL SPEED:", SCROLL_SPEED)

            elif command == "OPEN_BROWSER":
                print("VOICE ACTION: Opening Google...")
                webbrowser.open("https://www.google.com")

            elif command == "VOICE_SCROLL_DOWN":
                print("VOICE ACTION: Scroll down")
                pyautogui.scroll(-SCROLL_SPEED)

            elif command == "VOICE_SCROLL_UP":
                print("VOICE ACTION: Scroll up")
                pyautogui.scroll(SCROLL_SPEED)

        if quit_program:
            break

        # ==========================================
        # 11. READ WEBCAM
        # ==========================================

        success, frame = camera.read()

        if not success:
            print("Cannot read webcam")
            break

        frame = cv2.flip(frame, 1)

        height, width, _ = frame.shape

        rgb_frame = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB
        )

        mp_image = mp.Image(
            image_format=mp.ImageFormat.SRGB,
            data=rgb_frame
        )

        results = detector.detect(mp_image)

        head_direction = "NO FACE"
        eye_direction = "NO FACE"

        # ==========================================
        # 12. FACE DETECTION AND CONTROL
        # ==========================================

        if results.face_landmarks and not control_paused:

            landmarks = results.face_landmarks[0]

            now = time.time()

            # ==========================================
            # 13. HEAD CONTROLLED MOUSE
            # ==========================================

            nose_x = landmarks[1].x * width
            nose_y = landmarks[1].y * height

            difference_x = nose_x - (width / 2)
            difference_y = nose_y - (height / 2)

            if difference_x < -30:
                head_direction = "LEFT"

            elif difference_x > 30:
                head_direction = "RIGHT"

            elif difference_y < -30:
                head_direction = "UP"

            elif difference_y > 30:
                head_direction = "DOWN"

            else:
                head_direction = "CENTER"

            if reference_nose_x is None:

                reference_nose_x = nose_x
                reference_nose_y = nose_y

                initial_mouse_x, initial_mouse_y = pyautogui.position()

                smoothed_mouse_x = float(initial_mouse_x)
                smoothed_mouse_y = float(initial_mouse_y)

            head_move_x = nose_x - reference_nose_x
            head_move_y = nose_y - reference_nose_y

            target_x = (
                initial_mouse_x
                + head_move_x * HEAD_SENSITIVITY
            )

            target_y = (
                initial_mouse_y
                + head_move_y * HEAD_SENSITIVITY
            )

            target_x = max(1, min(SCREEN_WIDTH - 2, target_x))
            target_y = max(1, min(SCREEN_HEIGHT - 2, target_y))

            smoothed_mouse_x = (
                MOUSE_SMOOTHING * target_x
                + (1 - MOUSE_SMOOTHING) * smoothed_mouse_x
            )

            smoothed_mouse_y = (
                MOUSE_SMOOTHING * target_y
                + (1 - MOUSE_SMOOTHING) * smoothed_mouse_y
            )

            pyautogui.moveTo(
                int(smoothed_mouse_x),
                int(smoothed_mouse_y)
            )

            # ==========================================
            # 14. DOUBLE BLINK DETECTION
            # ==========================================

            left_ear = calculate_eye_aspect_ratio(
                landmarks,
                LEFT_EYE_POINTS
            )

            right_ear = calculate_eye_aspect_ratio(
                landmarks,
                RIGHT_EYE_POINTS
            )

            both_eyes_closed = (
                left_ear < BLINK_THRESHOLD
                and right_ear < BLINK_THRESHOLD
            )

            both_eyes_open = (
                left_ear > BLINK_OPEN_THRESHOLD
                and right_ear > BLINK_OPEN_THRESHOLD
            )

            if not eyes_closed:

                if both_eyes_closed:
                    eyes_closed = True

            else:

                if both_eyes_open:

                    eyes_closed = False

                    if blink_count == 0:

                        blink_count = 1
                        first_blink_time = now

                    elif now - first_blink_time <= DOUBLE_BLINK_INTERVAL:

                        blink_count = 0

                        scroll_enabled = not scroll_enabled

                        scroll_start_time = None
                        scroll_direction = None
                        last_scroll_time = 0

                        print(
                            "Eye Scrolling:",
                            "ON" if scroll_enabled else "OFF"
                        )

                    else:

                        blink_count = 1
                        first_blink_time = now

            if (
                blink_count > 0
                and now - first_blink_time > DOUBLE_BLINK_INTERVAL
            ):
                blink_count = 0

            # ==========================================
            # 15. EYE GAZE DETECTION
            # ==========================================

            left_position = calculate_eye_position(
                landmarks,
                LEFT_IRIS_CENTER,
                LEFT_EYE
            )

            right_position = calculate_eye_position(
                landmarks,
                RIGHT_IRIS_CENTER,
                RIGHT_EYE
            )

            current_position = (
                left_position + right_position
            ) / 2

            if smoothed_position is None:

                smoothed_position = current_position

            else:

                smoothed_position = (
                    SMOOTHING * current_position
                    + (1 - SMOOTHING) * smoothed_position
                )

            if current_direction == "UP":

                if smoothed_position < UP_RELEASE:
                    current_direction = "CENTER"

            elif current_direction == "DOWN":

                if smoothed_position > DOWN_RELEASE:
                    current_direction = "CENTER"

            else:

                if smoothed_position > UP_THRESHOLD:
                    current_direction = "UP"

                elif smoothed_position < DOWN_THRESHOLD:
                    current_direction = "DOWN"

            eye_direction = current_direction

            # ==========================================
            # 16. EYE CONTROLLED SCROLLING
            # ==========================================

            if scroll_enabled and eye_direction in ["UP", "DOWN"]:

                if scroll_direction != eye_direction:

                    scroll_direction = eye_direction
                    scroll_start_time = now
                    last_scroll_time = 0

                if (
                    scroll_start_time is not None
                    and now - scroll_start_time >= SCROLL_HOLD_SECONDS
                ):

                    if now - last_scroll_time >= SCROLL_INTERVAL:

                        if eye_direction == "UP":
                            pyautogui.scroll(SCROLL_SPEED)

                        else:
                            pyautogui.scroll(-SCROLL_SPEED)

                        last_scroll_time = now

            else:

                scroll_direction = None
                scroll_start_time = None

            # ==========================================
            # 17. MOUTH CALIBRATION
            # ==========================================

            mouth_value = calculate_mouth_ratio(landmarks)

            if mouth_calibration_active:

                mouth_calibration_values.append(mouth_value)

                mouth_status = "CALIBRATING"

                if len(mouth_calibration_values) >= CALIBRATION_FRAMES:

                    mouth_baseline = (
                        sum(mouth_calibration_values)
                        / len(mouth_calibration_values)
                    )

                    mouth_open_threshold = mouth_baseline + 0.025
                    mouth_close_threshold = mouth_baseline + 0.012

                    mouth_calibrated = True
                    mouth_calibration_active = False

                    mouth_was_open = False
                    mouth_open_started_at = None

                    mouth_open_confirm_time = None
                    mouth_close_confirm_time = None

                    mouth_gesture_locked = False
                    mouth_neutral_start_time = None

                    mouth_status = "CALIBRATED"

                    print("Mouth calibration completed!")
                    print("Baseline:", round(mouth_baseline, 4))
                    print("Open threshold:", round(mouth_open_threshold, 4))

            else:

                # ==========================================
                # 18. MOUTH CLICK, DRAG AND RESET PROTECTION
                # ==========================================

                left_corner = landmarks[78]
                right_corner = landmarks[308]
                nose = landmarks[1]

                mouth_center_x = (
                    left_corner.x + right_corner.x
                ) / 2

                mouth_width = abs(
                    right_corner.x - left_corner.x
                )

                if mouth_width > 0.001:

                    mouth_offset = (
                        mouth_center_x - nose.x
                    ) / mouth_width

                else:

                    mouth_offset = 0

                # WAIT FOR NORMAL CLOSED MOUTH

                if mouth_gesture_locked:

                    mouth_status = "RESET WAIT"

                    if mouth_value < mouth_close_threshold:

                        if mouth_neutral_start_time is None:
                            mouth_neutral_start_time = now

                        elif (
                            now - mouth_neutral_start_time
                            >= MOUTH_NEUTRAL_RESET_TIME
                        ):

                            mouth_gesture_locked = False
                            mouth_neutral_start_time = None

                            mouth_status = "READY"

                            print("MOUTH READY")

                    else:

                        mouth_neutral_start_time = None

                # DETECT MOUTH OPENING

                elif not mouth_was_open:

                    if mouth_value > mouth_open_threshold:

                        if mouth_open_confirm_time is None:
                            mouth_open_confirm_time = now

                        elif (
                            now - mouth_open_confirm_time
                            >= MOUTH_OPEN_CONFIRM_TIME
                        ):

                            mouth_was_open = True
                            mouth_status = "OPEN"

                            mouth_start_offset = mouth_offset
                            mouth_side_movement = 0.0

                            mouth_open_started_at = now
                            mouth_dragging = False

                            mouth_close_confirm_time = None

                    else:

                        mouth_open_confirm_time = None

                # MOUTH IS OPEN

                else:

                    if mouth_start_offset is not None:

                        movement = abs(
                            mouth_offset - mouth_start_offset
                        )

                        mouth_side_movement = max(
                            mouth_side_movement,
                            movement
                        )

                    # Start drag after 1 second

                    if (
                        not mouth_dragging
                        and mouth_open_started_at is not None
                        and now - mouth_open_started_at >= DRAG_HOLD_SECONDS
                    ):

                        pyautogui.mouseDown(button="left")

                        mouth_dragging = True
                        mouth_action = "DRAGGING"

                        print("DRAG STARTED")

                    # Confirm mouth closing

                    if mouth_value < mouth_close_threshold:

                        if mouth_close_confirm_time is None:
                            mouth_close_confirm_time = now

                        elif (
                            now - mouth_close_confirm_time
                            >= MOUTH_CLOSE_CONFIRM_TIME
                        ):

                            mouth_was_open = False
                            mouth_status = "CLOSED"

                            if mouth_dragging:

                                pyautogui.mouseUp(button="left")

                                mouth_action = "DRAG RELEASED"

                                print("DRAG RELEASED")

                            elif now - last_click_time >= CLICK_COOLDOWN:

                                if (
                                    mouth_side_movement
                                    >= RIGHT_CLICK_THRESHOLD
                                ):

                                    pyautogui.rightClick()
                                    mouth_action = "RIGHT CLICK"

                                else:

                                    pyautogui.doubleClick(interval=0.15)
                                    mouth_action = "DOUBLE CLICK"

                                last_click_time = now

                                print("MOUTH ACTION:", mouth_action)

                            else:

                                mouth_action = "CLICK COOLDOWN"

                            # LOCK UNTIL MOUTH RETURNS TO NEUTRAL

                            mouth_gesture_locked = True
                            mouth_neutral_start_time = None

                            mouth_start_offset = None
                            mouth_side_movement = 0.0

                            mouth_open_started_at = None
                            mouth_dragging = False

                            mouth_open_confirm_time = None
                            mouth_close_confirm_time = None

                    else:

                        mouth_close_confirm_time = None

            # ==========================================
            # 19. DRAW FACE LANDMARKS
            # ==========================================

            for point in landmarks:

                x = int(point.x * width)
                y = int(point.y * height)

                cv2.circle(
                    frame,
                    (x, y),
                    1,
                    (0, 255, 0),
                    -1
                )

            for iris_index in [LEFT_IRIS_CENTER, RIGHT_IRIS_CENTER]:

                x = int(landmarks[iris_index].x * width)
                y = int(landmarks[iris_index].y * height)

                cv2.circle(
                    frame,
                    (x, y),
                    5,
                    (255, 0, 0),
                    -1
                )

            # ==========================================
            # 20. DISPLAY INFORMATION
            # ==========================================

            display_text = [
                (f"Head: {head_direction}", 35, (0, 255, 0)),
                (f"Eyes: {eye_direction}", 65, (255, 0, 0)),
                (f"Scroll: {'ON' if scroll_enabled else 'OFF'}", 95, (0, 255, 255)),
                (f"Scroll Speed: {SCROLL_SPEED}", 125, (0, 255, 255)),
                (f"Blink Count: {blink_count}", 155, (255, 255, 0)),
                (f"Left EAR: {left_ear:.3f}", 185, (255, 255, 0)),
                (f"Right EAR: {right_ear:.3f}", 215, (255, 255, 0)),
                (f"Mouth: {mouth_status}", 245, (0, 255, 255)),
                (f"Mouth Value: {mouth_value:.3f}", 275, (0, 255, 255)),
                (f"Action: {mouth_action}", 305, (255, 255, 0))
            ]

            for text, y, color in display_text:

                cv2.putText(
                    frame,
                    text,
                    (20, y),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    color,
                    2
                )

            if mouth_calibration_active:

                cv2.putText(
                    frame,
                    f"CALIBRATING: {len(mouth_calibration_values)}/{CALIBRATION_FRAMES}",
                    (20, 340),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (0, 0, 255),
                    2
                )

            elif mouth_calibrated:

                cv2.putText(
                    frame,
                    "MOUTH: CALIBRATED",
                    (20, 340),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (0, 255, 0),
                    2
                )

            else:

                cv2.putText(
                    frame,
                    "Press C to calibrate mouth",
                    (20, 340),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (255, 255, 255),
                    1
                )

            if mouth_dragging:

                cv2.putText(
                    frame,
                    "DRAGGING...",
                    (20, 375),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (0, 0, 255),
                    2
                )

            if smoothed_position is not None:

                cv2.putText(
                    frame,
                    f"Eye Value: {smoothed_position:.3f}",
                    (20, 405),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (0, 255, 255),
                    2
                )

        elif not control_paused:

            # ==========================================
            # 21. RESET WHEN FACE IS LOST
            # ==========================================

            smoothed_position = None
            current_direction = "CENTER"

            scroll_direction = None
            scroll_start_time = None

            reference_nose_x = None
            reference_nose_y = None

            eyes_closed = False
            blink_count = 0

            mouth_was_open = False
            mouth_status = "CLOSED"

            mouth_start_offset = None
            mouth_side_movement = 0.0
            mouth_open_started_at = None

            mouth_open_confirm_time = None
            mouth_close_confirm_time = None

            mouth_gesture_locked = False
            mouth_neutral_start_time = None

            if mouth_dragging:

                pyautogui.mouseUp(button="left")

                mouth_dragging = False
                mouth_action = "DRAG CANCELLED"

        # ==========================================
        # 22. PAUSED DISPLAY
        # ==========================================

        if control_paused:

            cv2.putText(
                frame,
                "CONTROLS PAUSED",
                (20, 50),
                cv2.FONT_HERSHEY_SIMPLEX,
                1.0,
                (0, 0, 255),
                3
            )

            cv2.putText(
                frame,
                "Press R to Resume",
                (20, 90),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (255, 255, 255),
                2
            )

        # ==========================================
        # 23. SHOW WEBCAM
        # ==========================================

        cv2.imshow("AI Eye and Head Control", frame)

        key = cv2.waitKey(1) & 0xFF

        if key in (ord("c"), ord("C")):

            if not control_paused:

                mouth_calibration_values = []
                mouth_calibration_active = True

                mouth_calibrated = False
                mouth_was_open = False
                mouth_open_started_at = None

                mouth_open_confirm_time = None
                mouth_close_confirm_time = None

                mouth_gesture_locked = False
                mouth_neutral_start_time = None

                mouth_status = "CALIBRATING"

                print("MOUTH CALIBRATION STARTED")
                print("Keep your mouth CLOSED.")

            else:

                print("Resume controls before calibration.")


except pyautogui.FailSafeException:

    print("Emergency stop activated!")

except Exception as error:

    print("Error:", error)

finally:

    voice_stop_event.set()

    pyautogui.mouseUp(button="left")

    keyboard.unhook_all()

    camera.release()

    detector.close()

    cv2.destroyAllWindows()

    print("AI Eye Control Stopped")
