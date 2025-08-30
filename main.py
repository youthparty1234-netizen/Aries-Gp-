from voice_recognition.voice_recog import recognize_voice
from face_recognition.face_recog import recognize_face
from offline_data.bible_reader import read_bible

def main():
    print("Welcome to Aries-GP!")
    
    # Voice recognition test
    recognize_voice()
    
    # Face recognition test
    recognize_face()
    
    # Offline Bible reading
    read_bible()

if __name__ == "__main__":
    main()