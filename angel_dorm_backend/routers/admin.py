"""
ANgel System - Extended Admin Router
Полное управление студентами, квартирами, заселением и отчетами по ТЗ
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from database import get_db_connection, get_next_order_number, YEAR, DB_TYPE
import pandas as pd
import io
from fastapi.responses import StreamingResponse

router = APIRouter()

# ==================== Pydantic Models ====================

class SettleRequest(BaseModel):
    apartment_id: int

class StudentUpdate(BaseModel):
    """Обновление данных студента"""
    full_name: Optional[str] = None
    phone_number: Optional[str] = None
    email: Optional[str] = None
    address_actual: Optional[str] = None
    doc_number: Optional[str] = None
    registration_status: Optional[str] = None

class ApartmentUpdate(BaseModel):
    """Обновление данных квартиры"""
    apartment_number: Optional[str] = None
    rooms_count: Optional[int] = None
    max_beds: Optional[int] = None
    rka_code: Optional[str] = None
    status: Optional[str] = None

# ==================== СТУДЕНТЫ ====================

@router.get("/students")
def get_all_students(course: Optional[int] = None, funding: Optional[str] = None, status: Optional[str] = None):
    """Получить всех студентов с фильтрацией"""
    try:
        with get_db_connection() as conn:
            if DB_TYPE == "sqlite":
                cursor = conn.cursor()
            else:
                cursor = conn.cursor(dictionary=True)
            
            query = "SELECT * FROM students WHERE 1=1"
            params = []
            
            if course:
                if DB_TYPE == "sqlite":
                    query += " AND course = ?"
                else:
                    query += " AND course = %s"
                params.append(course)
            if funding:
                if DB_TYPE == "sqlite":
                    query += " AND funding_type = ?"
                else:
                    query += " AND funding_type = %s"
                params.append(funding)
            if status:
                if DB_TYPE == "sqlite":
                    query += " AND registration_status = ?"
                else:
                    query += " AND registration_status = %s"
                params.append(status)
            
            cursor.execute(query, params)
            students = cursor.fetchall()
            cursor.close()
            
            if DB_TYPE == "sqlite":
                return [dict(row) for row in students]
            else:
                return students if students else []
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/students/{student_id}")
def get_student(student_id: int):
    """Получить данные студента по ID"""
    try:
        with get_db_connection() as conn:
            if DB_TYPE == "sqlite":
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM students WHERE id = ?", (student_id,))
                student = cursor.fetchone()
                result = dict(student) if student else None
            else:
                cursor = conn.cursor(dictionary=True)
                cursor.execute("SELECT * FROM students WHERE id = %s", (student_id,))
                result = cursor.fetchone()
            
            cursor.close()
            
            if not result:
                raise HTTPException(status_code=404, detail="Студент не найден")
            
            return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.put("/students/{student_id}")
def update_student(student_id: int, data: StudentUpdate):
    """Обновить данные студента (inline-edit)"""
    try:
        # Формируем UPDATE запрос только для переданных полей
        update_fields = []
        params = []
        
        if data.full_name is not None:
            if DB_TYPE == "sqlite":
                update_fields.append("full_name = ?")
            else:
                update_fields.append("full_name = %s")
            params.append(data.full_name)
        if data.phone_number is not None:
            if DB_TYPE == "sqlite":
                update_fields.append("phone_number = ?")
            else:
                update_fields.append("phone_number = %s")
            params.append(data.phone_number)
        if data.email is not None:
            if DB_TYPE == "sqlite":
                update_fields.append("email = ?")
            else:
                update_fields.append("email = %s")
            params.append(data.email)
        if data.address_actual is not None:
            if DB_TYPE == "sqlite":
                update_fields.append("address_actual = ?")
            else:
                update_fields.append("address_actual = %s")
            params.append(data.address_actual)
        if data.doc_number is not None:
            if DB_TYPE == "sqlite":
                update_fields.append("doc_number = ?")
            else:
                update_fields.append("doc_number = %s")
            params.append(data.doc_number)
        if data.registration_status is not None:
            if DB_TYPE == "sqlite":
                update_fields.append("registration_status = ?")
            else:
                update_fields.append("registration_status = %s")
            params.append(data.registration_status)
        
        if not update_fields:
            raise HTTPException(status_code=400, detail="Нет данных для обновления")
        
        params.append(student_id)
        if DB_TYPE == "sqlite":
            query = f"UPDATE students SET {', '.join(update_fields)} WHERE id = ?"
        else:
            query = f"UPDATE students SET {', '.join(update_fields)} WHERE id = %s"
        
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            conn.commit()
            cursor.close()
        
        return {"message": "Студент обновлен успешно", "student_id": student_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ==================== КВАРТИРЫ ====================

@router.get("/apartments")
def get_all_apartments(status: Optional[str] = None):
    """Получить все квартиры"""
    try:
        with get_db_connection() as conn:
            if DB_TYPE == "sqlite":
                cursor = conn.cursor()
            else:
                cursor = conn.cursor(dictionary=True)
            
            query = "SELECT * FROM apartments WHERE 1=1"
            params = []
            
            if status:
                if DB_TYPE == "sqlite":
                    query += " AND status = ?"
                else:
                    query += " AND status = %s"
                params.append(status)
            
            query += " ORDER BY apartment_number"
            cursor.execute(query, params)
            apartments = cursor.fetchall()
            cursor.close()
            
            if DB_TYPE == "sqlite":
                return [dict(row) for row in apartments]
            else:
                return apartments if apartments else []
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/applications")
def get_pending_applications():
    """
    Получить список всех новых заявок (со статусом 'На рассмотрении').
    """
    try:
        with get_db_connection() as conn:
            if DB_TYPE == "sqlite":
                cursor = conn.cursor()
            else:
                cursor = conn.cursor(dictionary=True)
            
            query = "SELECT id, iin, full_name, course, faculty_specialty, phone_number, photo_path, birth_date FROM students WHERE registration_status = 'На рассмотрении'"
            cursor.execute(query)
            students = cursor.fetchall()
            cursor.close()
            
            if DB_TYPE == "sqlite":
                return [dict(row) for row in students]
            else:
                return students if students else []
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/apartments/available")
def get_available_apartments():
    """
    Получить список квартир, где есть свободные места.
    """
    try:
        with get_db_connection() as conn:
            if DB_TYPE == "sqlite":
                cursor = conn.cursor()
            else:
                cursor = conn.cursor(dictionary=True)
            
            query = """SELECT id, apartment_number, rooms_count, max_beds, occupied_beds, rka_code, building, floor 
                      FROM apartments WHERE occupied_beds < max_beds AND status = 'Активна' 
                      ORDER BY building, apartment_number"""
            cursor.execute(query)
            apartments = cursor.fetchall()
            cursor.close()
            
            if DB_TYPE == "sqlite":
                return [dict(row) for row in apartments]
            else:
                return apartments if apartments else []
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.put("/apartments/{apartment_id}")
def update_apartment(apartment_id: int, data: ApartmentUpdate):
    """Обновить данные квартиры"""
    try:
        update_fields = []
        params = []
        
        for field, value in data.dict().items():
            if value is not None:
                if DB_TYPE == "sqlite":
                    update_fields.append(f"{field} = ?")
                else:
                    update_fields.append(f"{field} = %s")
                params.append(value)
        
        if not update_fields:
            raise HTTPException(status_code=400, detail="Нет данных для обновления")
        
        params.append(apartment_id)
        if DB_TYPE == "sqlite":
            query = f"UPDATE apartments SET {', '.join(update_fields)} WHERE id = ?"
        else:
            query = f"UPDATE apartments SET {', '.join(update_fields)} WHERE id = %s"
        
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            conn.commit()
            cursor.close()
        
        return {"message": "Квартира обновлена успешно", "apartment_id": apartment_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ==================== ЗАСЕЛЕНИЕ И ОРДЕРА ====================

@router.post("/settle/{student_id}")
def settle_student(student_id: int, request: SettleRequest):
    """Заселить студента в квартиру и сгенерировать ордер"""
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            
            # 1. Проверяем студента
            if DB_TYPE == "sqlite":
                cursor.execute("SELECT * FROM students WHERE id = ?", (student_id,))
                student = cursor.fetchone()
                student = dict(student) if student else None
                
                cursor.execute("SELECT * FROM apartments WHERE id = ?", (request.apartment_id,))
                apartment = cursor.fetchone()
                apartment = dict(apartment) if apartment else None
            else:
                cursor = conn.cursor(dictionary=True)
                cursor.execute("SELECT * FROM students WHERE id = %s", (student_id,))
                student = cursor.fetchone()
                
                cursor.execute("SELECT * FROM apartments WHERE id = %s", (request.apartment_id,))
                apartment = cursor.fetchone()
            
            if not student:
                raise HTTPException(status_code=404, detail="Студент не найден")
            
            if not apartment:
                raise HTTPException(status_code=404, detail="Квартира не найдена")
            
            if apartment['occupied_beds'] >= apartment['max_beds']:
                raise HTTPException(status_code=400, detail="Нет свободных мест в квартире")
            
            # 2. Генерируем номер ордера
            order_number = get_next_order_number(YEAR)
            
            # 3. Обновляем студента
            if DB_TYPE == "sqlite":
                cursor.execute(
                    "UPDATE students SET registration_status = 'Одобрен', apartment_id = ? WHERE id = ?",
                    (request.apartment_id, student_id)
                )
                
                # Инкрементируем occupied_beds
                cursor.execute(
                    "UPDATE apartments SET occupied_beds = occupied_beds + 1 WHERE id = ?",
                    (request.apartment_id,)
                )
                
                # Записываем в settlement_journal
                cursor.execute('''
                    INSERT INTO settlement_journal 
                    (student_id, course, full_name, phone_number, address_registered, apartment_number, order_number)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (
                    student_id,
                    student['course'],
                    student['full_name'],
                    student['phone_number'],
                    student['address_registered'],
                    apartment['apartment_number'],
                    order_number
                ))
            else:
                cursor.execute(
                    "UPDATE students SET registration_status = 'Одобрен', apartment_id = %s WHERE id = %s",
                    (request.apartment_id, student_id)
                )
                
                cursor.execute(
                    "UPDATE apartments SET occupied_beds = occupied_beds + 1 WHERE id = %s",
                    (request.apartment_id,)
                )
                
                cursor.execute('''
                    INSERT INTO settlement_journal 
                    (student_id, course, full_name, phone_number, address_registered, apartment_number, order_number)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                ''', (
                    student_id,
                    student['course'],
                    student['full_name'],
                    student['phone_number'],
                    student['address_registered'],
                    apartment['apartment_number'],
                    order_number
                ))
            
            conn.commit()
            cursor.close()
        
        return {
            "status": "success",
            "message": f"✅ {student['full_name']} заселен в кв. {apartment['apartment_number']}",
            "order_number": order_number,
            "settlement_date": datetime.now().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ==================== ЖУРНАЛ ПО КУРСАМ ====================

@router.get("/settlement-journal/course/{course}")
def get_settlement_journal_by_course(course: int):
    """Получить журнал заселения по курсам"""
    try:
        if course not in [1, 2, 3, 4]:
            raise HTTPException(status_code=400, detail="Курс должен быть от 1 до 4")
        
        with get_db_connection() as conn:
            if DB_TYPE == "sqlite":
                cursor = conn.cursor()
                query = "SELECT * FROM settlement_journal WHERE course = ? ORDER BY settlement_date DESC"
            else:
                cursor = conn.cursor(dictionary=True)
                query = "SELECT * FROM settlement_journal WHERE course = %s ORDER BY settlement_date DESC"
            
            cursor.execute(query, (course,))
            records = cursor.fetchall()
            cursor.close()
            
            if DB_TYPE == "sqlite":
                return [dict(row) for row in records]
            else:
                return records if records else []
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/settlement-journal/all")
def get_all_settlement_journal():
    """Получить весь журнал заселения"""
    try:
        with get_db_connection() as conn:
            if DB_TYPE == "sqlite":
                cursor = conn.cursor()
            else:
                cursor = conn.cursor(dictionary=True)
            
            query = "SELECT * FROM settlement_journal ORDER BY settlement_date DESC"
            cursor.execute(query)
            records = cursor.fetchall()
            cursor.close()
            
            if DB_TYPE == "sqlite":
                return [dict(row) for row in records]
            else:
                return records if records else []
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ==================== ЭКСПОРТ В EXCEL ====================

@router.get("/export/reports")
def export_reports():
    """Экспорт комплексного отчета со всеми студентами и категориями"""
    try:
        with get_db_connection() as conn:
            if DB_TYPE == "sqlite":
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT s.*, a.apartment_number 
                    FROM students s 
                    LEFT JOIN apartments a ON s.apartment_id = a.id
                    WHERE s.registration_status = 'Одобрен'
                    ORDER BY s.funding_type, s.course, s.full_name
                """)
                students = cursor.fetchall()
                students = [dict(row) for row in students]
            else:
                cursor = conn.cursor(dictionary=True)
                cursor.execute("""
                    SELECT s.*, a.apartment_number 
                    FROM students s 
                    LEFT JOIN apartments a ON s.apartment_id = a.id
                    WHERE s.registration_status = 'Одобрен'
                    ORDER BY s.funding_type, s.course, s.full_name
                """)
                students = cursor.fetchall()
            
            cursor.close()
        
        # Создаём Excel с несколькими листами
        output = io.BytesIO()
        
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            # Лист 1: На гранте
            grant_students = [s for s in students if s.get('funding_type') == 'Грант']
            if grant_students:
                df_grant = pd.DataFrame(grant_students)[
                    ['iin', 'full_name', 'birth_date', 'course', 'faculty_specialty', 'phone_number', 'apartment_number']
                ]
                df_grant.columns = ['ИИН', 'ФИО', 'Дата рождения', 'Курс', 'Специальность', 'Телефон', 'Квартира']
                df_grant.to_excel(writer, sheet_name='Грант', index=False)
            
            # Лист 2: На платной основе
            paid_students = [s for s in students if s.get('funding_type') == 'Платно']
            if paid_students:
                df_paid = pd.DataFrame(paid_students)[
                    ['iin', 'full_name', 'birth_date', 'course', 'faculty_specialty', 'phone_number', 'apartment_number']
                ]
                df_paid.columns = ['ИИН', 'ФИО', 'Дата рождения', 'Курс', 'Специальность', 'Телефон', 'Квартира']
                df_paid.to_excel(writer, sheet_name='Платно', index=False)
            
            # Лист 3: Несовершеннолетние (студенты младше 18 лет)
            from datetime import date
            today = date.today()
            minors = [
                s for s in students 
                if (today.year - int(str(s.get('birth_date', '2000'))[:4])) < 18
            ]
            if minors:
                df_minors = pd.DataFrame(minors)[
                    ['iin', 'full_name', 'birth_date', 'course', 'phone_number', 'apartment_number']
                ]
                df_minors.columns = ['ИИН', 'ФИО', 'Дата рождения', 'Курс', 'Телефон', 'Квартира']
                df_minors.to_excel(writer, sheet_name='Несовершеннолетние', index=False)
            
            # Лист 4: Шахматка квартир
            with get_db_connection() as conn2:
                if DB_TYPE == "sqlite":
                    cursor2 = conn2.cursor()
                    cursor2.execute("""
                        SELECT a.apartment_number, a.rooms_count, a.max_beds, a.occupied_beds, a.rka_code, a.status, a.building, a.floor
                        FROM apartments a
                        ORDER BY a.building, a.floor, a.apartment_number
                    """)
                    apartments = cursor2.fetchall()
                    apartments = [dict(row) for row in apartments]
                else:
                    cursor2 = conn2.cursor(dictionary=True)
                    cursor2.execute("""
                        SELECT a.apartment_number, a.rooms_count, a.max_beds, a.occupied_beds, a.rka_code, a.status, a.building, a.floor
                        FROM apartments a
                        ORDER BY a.building, a.floor, a.apartment_number
                    """)
                    apartments = cursor2.fetchall()
                cursor2.close()
            
            if apartments:
                df_apt = pd.DataFrame(apartments)[
                    ['apartment_number', 'building', 'floor', 'rooms_count', 'max_beds', 'occupied_beds', 'rka_code', 'status']
                ]
                df_apt.columns = ['Квартира', 'Здание', 'Этаж', 'Комнат', 'Макс мест', 'Занято', 'РКА', 'Статус']
                df_apt.to_excel(writer, sheet_name='Шахматка', index=False)
        
        output.seek(0)
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename=Aigerim_Report_{YEAR}.xlsx"}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ==================== СТАТИСТИКА ====================

@router.get("/statistics")
def get_statistics():
    """Получить статистику системы"""
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            
            # Количество студентов по статусам
            if DB_TYPE == "sqlite":
                cursor.execute("SELECT registration_status, COUNT(*) as count FROM students GROUP BY registration_status")
                status_counts = cursor.fetchall()
                status_dict = {row[0]: row[1] for row in status_counts}
                
                # Количество студентов по курсам
                cursor.execute("SELECT course, COUNT(*) as count FROM students WHERE registration_status = 'Одобрен' GROUP BY course")
                course_counts = cursor.fetchall()
                course_dict = {row[0]: row[1] for row in course_counts}
                
                # Информация по квартирам
                cursor.execute("SELECT COUNT(*) as total, SUM(max_beds) as total_beds, SUM(occupied_beds) as occupied_beds FROM apartments WHERE status = 'Активна'")
                apt_stats = cursor.fetchone()
                apt_total = apt_stats[0] if apt_stats[0] else 0
                apt_beds = apt_stats[1] if apt_stats[1] else 0
                apt_occupied = apt_stats[2] if apt_stats[2] else 0
            else:
                cursor = conn.cursor(dictionary=True)
                cursor.execute("SELECT registration_status, COUNT(*) as count FROM students GROUP BY registration_status")
                status_counts = cursor.fetchall()
                status_dict = {row['registration_status']: row['count'] for row in status_counts}
                
                cursor.execute("SELECT course, COUNT(*) as count FROM students WHERE registration_status = 'Одобрен' GROUP BY course")
                course_counts = cursor.fetchall()
                course_dict = {row['course']: row['count'] for row in course_counts}
                
                cursor.execute("SELECT COUNT(*) as total, SUM(max_beds) as total_beds, SUM(occupied_beds) as occupied_beds FROM apartments WHERE status = 'Активна'")
                apt_stats = cursor.fetchone()
                apt_total = apt_stats['total'] if apt_stats else 0
                apt_beds = apt_stats['total_beds'] if apt_stats else 0
                apt_occupied = apt_stats['occupied_beds'] if apt_stats else 0
            
            cursor.close()
        
        return {
            "students_by_status": status_dict,
            "students_by_course": course_dict,
            "apartments": {
                "total": apt_total,
                "total_beds": apt_beds or 0,
                "occupied_beds": apt_occupied or 0,
                "free_beds": (apt_beds or 0) - (apt_occupied or 0)
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/export/reports")
def export_excel_reports():
    """
    Генерирует Excel-файл со списками проживающих (Грант, Платно, Несовершеннолетние) 
    и отдает его для скачивания.
    """
    conn = get_db_connection()
    
    # 1. Запрос: Студенты на гранте
    df_grant = pd.read_sql_query("""
        SELECT s.full_name AS 'ФИО', s.iin AS 'ИИН', s.course AS 'Курс', 
               s.faculty_specialty AS 'Факультет/Спец', a.apartment_number AS 'Квартира', 
               s.phone_number AS 'Телефон'
        FROM students s
        LEFT JOIN apartments a ON s.apartment_id = a.id
        WHERE s.registration_status = 'Одобрен' AND s.funding_type = 'Грант'
    """, conn)

    # 2. Запрос: Студенты на платной основе
    df_paid = pd.read_sql_query("""
        SELECT s.full_name AS 'ФИО', s.iin AS 'ИИН', s.course AS 'Курс', 
               s.faculty_specialty AS 'Факультет/Спец', a.apartment_number AS 'Квартира', 
               s.phone_number AS 'Телефон'
        FROM students s
        LEFT JOIN apartments a ON s.apartment_id = a.id
        WHERE s.registration_status = 'Одобрен' AND s.funding_type = 'Платно'
    """, conn)

    # 3. Запрос: Несовершеннолетние (вычисляем тех, кому меньше 18 лет)
    df_minors = pd.read_sql_query("""
        SELECT s.full_name AS 'ФИО', s.iin AS 'ИИН', s.birth_date AS 'Дата рождения', 
               a.apartment_number AS 'Квартира', s.phone_number AS 'Телефон'
        FROM students s
        LEFT JOIN apartments a ON s.apartment_id = a.id
        WHERE s.registration_status = 'Одобрен' AND s.birth_date >= date('now', '-18 years')
    """, conn)

    conn.close()

    # Создаем Excel файл виртуально (в оперативной памяти)
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        # Если таблица пустая, pandas выдаст ошибку, поэтому делаем проверку
        if not df_grant.empty:
            df_grant.to_excel(writer, sheet_name='Грант', index=False)
        else:
            pd.DataFrame({'Инфо': ['Нет данных']}).to_excel(writer, sheet_name='Грант', index=False)
            
        if not df_paid.empty:
            df_paid.to_excel(writer, sheet_name='Платно', index=False)
        else:
            pd.DataFrame({'Инфо': ['Нет данных']}).to_excel(writer, sheet_name='Платно', index=False)
            
        if not df_minors.empty:
            df_minors.to_excel(writer, sheet_name='Несовер', index=False)
        else:
            pd.DataFrame({'Инфо': ['Нет данных']}).to_excel(writer, sheet_name='Несовер', index=False)

    output.seek(0)

    # Отправляем файл пользователю
    headers = {
        'Content-Disposition': 'attachment; filename="Aigerim_Report_2026.xlsx"'
    }
    return StreamingResponse(
        output, 
        headers=headers, 
        media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )