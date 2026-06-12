from fastapi import APIRouter, HTTPException, Form, UploadFile, File
from pydantic import BaseModel
from .biometry import verify_faces
import pyotp
import sqlite3
import shutil
import os
from database import get_db_connection

router = APIRouter()

# Структура данных, которая приходит от сканера
class ScanRequest(BaseModel):
    iin: str
    scanned_token: str

@router.post("/verify")
def verify_qr_code(scan_data: ScanRequest):
    """
    Основной эндпоинт для охранника.
    Принимает ИИН и токен из QR-кода, проверяет их и возвращает результат.
    Логирует попытку доступа в базу.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # 1. Ищем студента и его квартиру по ИИН
        cursor.execute('''
            SELECT s.id, s.full_name, s.photo_path, s.totp_secret, s.registration_status, a.apartment_number
            FROM students s
            LEFT JOIN apartments a ON s.apartment_id = a.id
            WHERE s.iin = ?
        ''', (scan_data.iin,))
        
        student = cursor.fetchone()
        
        if not student:
            conn.close()
            return {"status": "error", "message": "❌ ДОСТУП ЗАПРЕЩЕН: Студент не найден в базе"}
        
        if student['registration_status'] != 'Одобрен':
            conn.close()
            return {"status": "error", "message": f"❌ ДОСТУП ЗАПРЕЩЕН: Статус заявки - {student['registration_status']}"}

        # 2. Проверка динамического QR-кода (защита от скриншотов)
        totp = pyotp.TOTP(student['totp_secret'])
        
        # valid_window=1 позволяет принимать коды, которые устарели буквально пару секунд назад
        if not totp.verify(scan_data.scanned_token, valid_window=1):
            conn.close()
            return {"status": "error", "message": "❌ ДОСТУП ЗАПРЕЩЕН: QR-код устарел или недействителен (Попытка пройти по скриншоту)"}

        # 3. Логируем успешный доступ
        cursor.execute('''
            INSERT INTO access_logs (student_id, full_name, apartment_number, status)
            VALUES (?, ?, ?, 'allowed')
        ''', (student['id'], student['full_name'], student['apartment_number'] or 'Не назначена'))
        
        conn.commit()
        conn.close()

        return {
            "status": "success",
            "message": "✅ ДОСТУП РАЗРЕШЕН",
            "student_info": {
                "full_name": student['full_name'],
                "apartment": student['apartment_number'] if student['apartment_number'] else "Квартира не назначена",
                "photo": student['photo_path'] or "Нет фото (показать заглушку)"
            }
        }
    except Exception as e:
        return {"status": "error", "message": f"❌ Ошибка сервера: {str(e)}"}

@router.get("/debug-token/{iin}")
def get_current_token(iin: str):
    """
    Вспомогательный эндпоинт для тестирования без фронтенда.
    Генерирует текущий 6-значный код студента, который должен быть зашит в его QR.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT totp_secret FROM students WHERE iin = ?", (iin,))
        student = cursor.fetchone()
        conn.close()
        
        if not student:
            raise HTTPException(status_code=404, detail="Студент не найден")
            
        totp = pyotp.TOTP(student['totp_secret'])
        return {
            "iin": iin, 
            "current_valid_token": totp.now(),
            "info": "Скопируйте этот токен и вставьте в /verify для проверки.",
            "valid_for_seconds": 30 - (int(__import__('time').time()) % 30)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка: {str(e)}")

@router.post("/verify-with-face")
async def verify_with_face(iin: str = Form(...), snapshot: UploadFile = File(...)):
    """
    Проверка лица студента через биометрию.
    Требует наличие фото студента в папке uploads.
    """
    try:
        # Проверяем существование студента
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM students WHERE iin = ?", (iin,))
        student = cursor.fetchone()
        conn.close()
        
        if not student:
            return {"status": "error", "message": "❌ Студент не найден"}
        
        # 1. Берем путь к сохраненному фото студента
        stored_photo = f"uploads/{iin}.jpg"
        
        # 2. Сохраняем фото с камеры охранника временно
        temp_snapshot = f"uploads/temp_{iin}.jpg"
        try:
            with open(temp_snapshot, "wb") as buffer:
                shutil.copyfileobj(snapshot.file, buffer)
            
            # 3. Запускаем биометрию
            is_match, message = verify_faces(stored_photo, temp_snapshot)
            
            # Удаляем временное фото
            if os.path.exists(temp_snapshot):
                os.remove(temp_snapshot)
            
            if is_match:
                return {"status": "success", "message": "✅ Личность подтверждена"}
            else:
                return {"status": "error", "message": f"❌ Биометрия не совпала: {message}"}
        except Exception as e:
            # Удаляем временное фото при ошибке
            if os.path.exists(temp_snapshot):
                os.remove(temp_snapshot)
            return {"status": "error", "message": f"Ошибка обработки фото: {str(e)}"}
    except Exception as e:
        return {"status": "error", "message": f"Ошибка сервера: {str(e)}"}