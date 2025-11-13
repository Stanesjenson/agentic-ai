from deepface import DeepFace
import os

class FaceSearch:
    def search_by_face(self, input_str):
        reference_image, search_dir = input_str.split("|||")
        reference_image = os.path.expanduser(reference_image)
        search_dir = os.path.expanduser(search_dir)
        matches = []
        for root, _, files in os.walk(search_dir):
            for fname in files:
                if fname.lower().endswith(('.jpg', '.png', '.jpeg')):
                    img_path = os.path.join(root, fname)
                    try:
                        result = DeepFace.verify(reference_image, img_path, model_name='Facenet')
                        if result.get("verified", False):
                            matches.append(img_path)
                    except Exception:
                        continue
        return "Matches:\n" + "\n".join(matches) if matches else "No matching faces found"
