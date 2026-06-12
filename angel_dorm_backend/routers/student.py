from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
import pyotp, sqlite3, time, os, base64
from database import get_db_connection, UPLOADS_DIR

router = APIRouter()

class StudentRegistration(BaseModel):
    iin: str
    full_name: str
    birth_date: str
    faculty_specialty: str
    course: int
    funding_type: str
    phone_number: str
    photo: str = None  # Base64 кодированное фото (опционально)

@router.post("/register")
def register_student(data: StudentRegistration):
    """
    Регистрация нового студента. Создает заявку со статусом 'На рассмотрении'.
    Генерирует уникальный TOTP secret для QR кода.
    Сохраняет фото если было передано.
    """
    try:
        # Генерируем уникальный secret для динамического кода
        totp_secret = pyotp.random_base32()
        
        # Обработка фото если оно передано
        photo_path = None
        if data.photo:
            try:
                # Удаляем префикс data:image/jpeg;base64, если он есть
                photo_data = data.photo
                if ',' in photo_data:
                    photo_data = photo_data.split(',')[1]
                
                # Декодируем base64
                photo_bytes = base64.b64decode(photo_data)
                
                # Сохраняем файл с именем по ИИН
                photo_filename = f"{data.iin}.jpg"
                photo_path = os.path.join(UPLOADS_DIR, photo_filename)
                
                with open(photo_path, 'wb') as f:
                    f.write(photo_bytes)
                
                photo_path = photo_filename  # Сохраняем только имя файла для БД
            except Exception as e:
                # Если фото не сохранилось - продолжаем без него, но логируем
                print(f"Ошибка при сохранении фото: {str(e)}")
                photo_path = None
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Проверяем, не существует ли уже такой студент
        cursor.execute("SELECT id FROM students WHERE iin = ?", (data.iin,))
        if cursor.fetchone():
            conn.close()
            raise HTTPException(status_code=400, detail="Студент с этим ИИН уже зарегистрирован")
        
        # Вставляем нового студента
        cursor.execute('''
            INSERT INTO students (iin, full_name, birth_date, faculty_specialty, course, funding_type, phone_number, photo_path, totp_secret)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (data.iin, data.full_name, data.birth_date, data.faculty_specialty, data.course, data.funding_type, data.phone_number, photo_path, totp_secret))
        
        conn.commit()
        conn.close()
        
        return {
            "message": f"Заявка студента {data.full_name} принята на рассмотрение",
            "iin": data.iin,
            "status": "На рассмотрении",
            "photo_saved": photo_path is not None
        }
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=400, detail="Ошибка уникальности данных - ИИН или телефон уже используются")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка сервера: {str(e)}")

@router.get("/{iin}/qr_data")
def get_qr_data(iin: str):
    conn = get_db_connection()
    student = conn.execute('SELECT s.full_name, s.totp_secret, s.registration_status, s.photo_path, a.apartment_number FROM students s LEFT JOIN apartments a ON s.apartment_id = a.id WHERE s.iin = ?', (iin,)).fetchone()
    conn.close()
    if not student: raise HTTPException(status_code=404, detail="Не найден")
    totp = pyotp.TOTP(student['totp_secret'])
    return {"full_name": student['full_name'], "status": student['registration_status'], "apartment": student['apartment_number'] or "Не назначена", "current_token": totp.now(), "valid_for_seconds": 30 - (int(time.time()) % 30), "photo_path": student['photo_path']}