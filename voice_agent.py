import speech_recognition as sr
import pyttsx3
from main import OfflineAIAgent
import time
import os
from datetime import datetime
import sys
import numpy as np
from threading import Thread, Event

class VoiceAssistant:
    def __init__(self):
        self.agent = OfflineAIAgent()
        self.recognizer = sr.Recognizer()
        
        # Configure speech recognition
        self.recognizer.dynamic_energy_threshold = True
        self.recognizer.energy_threshold = 4000
        self.recognizer.pause_threshold = 0.8
        self.recognizer.phrase_threshold = 0.3
        
        # Initialize TTS
        try:
            self.tts = pyttsx3.init()
            # Adjust TTS properties for better clarity
            self.tts.setProperty('rate', 175)  # Speed of speech
            self.tts.setProperty('volume', 0.9)  # Volume level
        except Exception as e:
            print(f"⚠️ Warning: Text-to-speech initialization failed: {e}")
            self.tts = None

        # State for the listening animation
        self.is_listening = Event()
        self.animation_thread = None

    def check_audio_devices(self):
        """Check and list available audio devices."""
        try:
            mics = sr.Microphone.list_microphone_names()
            if not mics:
                raise Exception("No microphones found")
            print("🎤 Available microphones:")
            for i, mic in enumerate(mics):
                print(f"  {i}: {mic}")
            return True
        except Exception as e:
            print(f"❌ Error checking audio devices: {e}")
            print("Please ensure you have a working microphone connected.")
            return False

    def speak(self, text, is_confirmation=False):
        """Speak text with optional confirmation mode."""
        if not self.tts:
            print(f"🔊 {text}")
            return

        if is_confirmation:
            # Use a different voice or rate for confirmations
            orig_rate = self.tts.getProperty('rate')
            self.tts.setProperty('rate', 150)  # Slower for confirmations
            self.tts.say(text)
            self.tts.runAndWait()
            self.tts.setProperty('rate', orig_rate)
        else:
            self.tts.say(text)
            self.tts.runAndWait()

    def listening_animation(self):
        """Display an animated indicator while listening."""
        frames = ["◐", "◓", "◑", "◒"]
        i = 0
        while self.is_listening.is_set():
            sys.stdout.write(f"\r🎤 Listening... {frames[i]} ")
            sys.stdout.flush()
            time.sleep(0.2)
            i = (i + 1) % len(frames)
        sys.stdout.write("\r                      \r")
        sys.stdout.flush()

    def reduce_noise(self, audio_data):
        """Basic noise reduction using amplitude thresholding."""
        try:
            import numpy as np
            # Convert audio data to numpy array
            audio_array = np.frombuffer(audio_data.frame_data, dtype=np.int16)
            
            # Calculate noise floor (assuming first 500ms is noise)
            noise_sample = audio_array[:int(len(audio_array) * 0.1)]
            noise_threshold = np.std(noise_sample) * 2
            
            # Apply soft threshold
            audio_array[np.abs(audio_array) < noise_threshold] *= 0.1
            
            # Pack back into audio data
            audio_data.frame_data = audio_array.tobytes()
        except Exception:
            # If noise reduction fails, return original audio
            pass
        return audio_data

    def confirm_critical_operation(self, operation):
        """Ask for voice confirmation for critical operations."""
        self.speak(f"Please confirm: {operation}. Say 'yes' to proceed or 'no' to cancel.", True)
        
        with sr.Microphone() as source:
            self.recognizer.adjust_for_ambient_noise(source, duration=0.5)
            try:
                print("Waiting for confirmation...")
                audio = self.recognizer.listen(source, timeout=5)
                response = self.recognizer.recognize_google(audio).lower()
                return "yes" in response or "confirm" in response
            except Exception:
                self.speak("No confirmation received. Operation cancelled.")
                return False

    def is_critical_operation(self, command):
        """Check if a command requires confirmation."""
        critical_keywords = ['delete', 'remove', 'clear', 'send email']
        return any(keyword in command.lower() for keyword in critical_keywords)

    def run(self):
        """Main voice interaction loop."""
        if not self.check_audio_devices():
            return

        print("\n🎤 Voice Assistant Ready! Say 'exit' to quit.")
        self.speak("Voice assistant ready!")

        while True:
            with sr.Microphone() as source:
                # Adjust for ambient noise and show visual indicator
                self.recognizer.adjust_for_ambient_noise(source, duration=0.5)
                self.is_listening.set()
                self.animation_thread = Thread(target=self.listening_animation)
                self.animation_thread.start()

                try:
                    print("\nListening...")
                    audio = self.recognizer.listen(source, timeout=10, phrase_time_limit=15)
                    self.is_listening.clear()
                    self.animation_thread.join()

                    # Apply noise reduction
                    audio = self.reduce_noise(audio)

                    command = self.recognizer.recognize_google(audio)
                    print(f"\nYou said: {command}")

                    if command.lower() == "exit":
                        self.speak("Goodbye!")
                        break

                    # Check for critical operations
                    if self.is_critical_operation(command):
                        if not self.confirm_critical_operation(command):
                            print("Operation cancelled.")
                            continue

                    # Execute command via agent
                    result = self.agent.run(command)
                    print(f"Agent: {result}")
                    
                    # Speak truncated result to avoid long TTS
                    speak_result = result[:300]
                    if len(result) > 300:
                        speak_result += "... Response truncated for speech."
                    self.speak(speak_result)

                except sr.WaitTimeoutError:
                    self.is_listening.clear()
                    if self.animation_thread:
                        self.animation_thread.join()
                    print("\nNo speech detected.")
                except sr.UnknownValueError:
                    self.is_listening.clear()
                    if self.animation_thread:
                        self.animation_thread.join()
                    print("\nCould not understand audio")
                    self.speak("Sorry, I didn't catch that.")
                except Exception as e:
                    self.is_listening.clear()
                    if self.animation_thread:
                        self.animation_thread.join()
                    print(f"\nError: {e}")
                    self.speak("An error occurred.")

if __name__ == "__main__":
    os.system('cls' if os.name == 'nt' else 'clear')
    assistant = VoiceAssistant()
    assistant.run()
