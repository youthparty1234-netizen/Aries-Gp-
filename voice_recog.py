import speech_recognition as sr
import pyttsx3

def recognize_voice():
    r = sr.Recognizer()
    engine = pyttsx3.init()
    engine.say("Say something!")
    engine.runAndWait()
    
    with sr.Microphone() as source:
        print("Listening...")
        audio = r.listen(source)
        try:
            text = r.recognize_google(audio)
            print(f"You said: {text}")
        except:
            print("Could not recognize your voice.")