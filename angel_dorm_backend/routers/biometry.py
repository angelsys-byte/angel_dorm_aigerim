# biometry.py
import os

try:
    from deepface import DeepFace
    _HAS_DEEPFACE = True
except Exception:
    DeepFace = None
    _HAS_DEEPFACE = False

def verify_faces(stored_photo_path, camera_snapshot_path):
    """
    Сравнивает два фото. Возвращает True, если это один и тот же человек.
    Если DeepFace не установлен — возвращает (False, объяснение).
    """
    # Проверяем, доступны ли файлы
    if not os.path.exists(stored_photo_path) or not os.path.exists(camera_snapshot_path):
        return False, "Файл не найден"

    if not _HAS_DEEPFACE:
        return False, "DeepFace не установлен в окружении"

    try:
        result = DeepFace.verify(
            img1_path=stored_photo_path,
            img2_path=camera_snapshot_path,
            model_name='VGG-Face',
            enforce_detection=False
        )
        return result.get('verified', False), "Успешно"
    except Exception as e:
        return False, str(e)