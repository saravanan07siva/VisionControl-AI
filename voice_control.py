
import speech_recognition as sr
import threading
import time
import webbrowser
import pyautogui

recognizer = sr.Recognizer()

voice_running = True


def voice_listener(command_queue):

    global voice_running

    try:
        microphone = sr.Microphone()

        with microphone as source:
            print("Calibrating microphone...")
            recognizer.adjust_for_ambient_noise(source, duration=1)

        print("Voice control ready. Listening...")

        while voice_running:

            try:
                with microphone as source:
                    audio = recognizer.listen(
                        source,
                        timeout=1,
                        phrase_time_limit=3
                    )

                command = recognizer.recognize_google(
                    audio
                ).lower()

                print("VOICE COMMAND:", command)

                if "open browser" in command:
                    command_queue.append("OPEN_BROWSER")

                elif "scroll down" in command:
                    command_queue.append("SCROLL_DOWN")

                elif "scroll up" in command:
                    command_queue.append("SCROLL_UP")

                elif "pause" in command:
                    command_queue.append("PAUSE")

                elif "resume" in command:
                    command_queue.append("RESUME")

                elif "exit" in command:
                    command_queue.append("QUIT")

            except sr.WaitTimeoutError:
                continue

            except sr.UnknownValueError:
                continue

            except sr.RequestError as error:
                print("Speech recognition error:", error)
                time.sleep(2)

    except Exception as error:
        print("Microphone error:", error)


def start_voice_control(command_queue):

    thread = threading.Thread(
        target=voice_listener,
        args=(command_queue,),
        daemon=True
    )

    thread.start()

    return thread


def stop_voice_control():
    global voice_running
    voice_running = False
