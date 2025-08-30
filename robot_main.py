#!/usr/bin/env python3
# Updated robot_main.py with gp_core integration (calls gp.answer for general questions)
import os, time
from gtts import gTTS
from playsound import playsound
import speech_recognition as sr
import face_recognition, cv2
from gp_core import GpCore

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
VOICE_FOLDER = os.path.join(BASE_DIR, "voice_modules")

def tts_feedback(text):
    tmp = os.path.join(BASE_DIR, "tmp_feedback.mp3")
    tts = gTTS(text=text, lang='en')
    tts.save(tmp)
    playsound(tmp)
    os.remove(tmp)

# Minimal stubbed auth for demo; in real package preserve full auth
print("Starting Aries Gp robot (gp_core demo)...")
# instantiate gp core and ensure knowledge exists
gp = GpCore(kb_dir=os.path.join(BASE_DIR, "gp_knowledge"))
gp.refresh()

print("You can ask questions. Type your query (or 'exit').")
while True:
    q = input("Ask Gp a question: ").strip()
    if not q:
        continue
    if q.lower() in ("exit","quit","shutdown","bye"):
        tts_feedback("Goodbye Master Andy.")
        break
    answer = gp.answer(q)
    print("Gp answer:\n", answer)
    tts_feedback(answer)
