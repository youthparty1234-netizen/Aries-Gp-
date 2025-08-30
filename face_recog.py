import face_recognition
import cv2

def recognize_face():
    # Load a sample picture of the creator (save as creator.jpg in this folder)
    known_image = face_recognition.load_image_file("creator.jpg")
    known_encoding = face_recognition.face_encodings(known_image)[0]
    
    video_capture = cv2.VideoCapture(0)
    print("Looking for your face...")

    while True:
        ret, frame = video_capture.read()
        rgb_frame = frame[:, :, ::-1]
        face_locations = face_recognition.face_locations(rgb_frame)
        face_encodings = face_recognition.face_encodings(rgb_frame, face_locations)

        for face_encoding in face_encodings:
            matches = face_recognition.compare_faces([known_encoding], face_encoding)
            if True in matches:
                print("Hello Creator!")
                video_capture.release()
                cv2.destroyAllWindows()
                return