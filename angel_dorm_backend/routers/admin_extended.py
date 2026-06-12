"""
Advanced Admin Panel Router with Full Management Capabilities
Расширенная админ-панель с редактированием, заселением и отчетами
"""

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import Optional, List
import mysql.connector
from mysql.connector import Error
from datetime import datetime
import pandas as pd
import io
from fastapi.responses import StreamingResponse

try:
    from database_mysql import (
        execute_query, get_db_connection, get_order_number,
        get_pending_students, get_available_apartments, 
        get_settlement_journal_by_course, DB_CONFIG
    )
except ImportError:
    # Fallback для старой БД если MySQL не настроена
    from database import execute_query, get_db_connection

router = APIRouter()

# ===== PYDANTIC MODELS =====

class StudentUpdate(BaseModel):
    """Модель для обновления данных студента"""
    id: int
    full_name: Optional[str] = None
    phone_number: Optional[str] = None
    address_registered: Optional[str] = None
    address_actual: Optional[str] = None
    doc_number: Optional[str] = None
    doc_issue_date: Optional[str] = None
    course: Optional[int] = None

class SettleRequest(BaseModel):
    """Модель для заселения студента"""
    student_id: int
    apartment_id: int

class ParentContactUpdate(BaseModel):
    """Модель для обновления контактов родителей"""
    student_id: int
    parent_name: str
    parent_phone: str
    relationship: str = 'родитель'

# ===== ENDPOINTS =====

@router.get("/students")
def get_all_students(
    status: Optional[str] = Query(None),
    course: Optional[int] = Query(None),
    funding_type: Optional[str] = Query(None)
):
    """
    Получить всех студентов с опциональной фильтрацией
    ?status=На рассмотрении&course=1&funding_type=Грант
    """
    try:
        query = "SELECT s.*, a.apartment_number, p.parent_name, p.parent_phone FROM students s LEFT JOIN apartments a ON s.apartment_id = a.id LEFT JOIN parent_contacts p ON s.id = p.student_id WHERE 1=1"
        params = []
        
        if status:
            query += " AND s.registration_status = %s"
            params.append(status)
        if course:
            query += " AND s.course = %s"
            params.append(course)
        if funding_type:
            query += " AND s.funding_type = %s"
            params.append(funding_type)
        
        query += " ORDER BY s.created_at DESC"
        
        students = execute_query(query, tuple(params) if params else None, fetch_all=True)
        return students or []
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/students/{student_id}")
def get_student(student_id: int):
    """Получить данные студента по ID"""
    try:
        query = '''
            SELECT s.*, a.apartment_number, p.parent_name, p.parent_phone
            FROM students s
            LEFT JOIN apartments a ON s.apartment_id = a.id
            LEFT JOIN parent_contacts p ON s.id = p.student_id
            WHERE s.id = %s
        '''
        student = execute_query(query, (student_id,), fetch_one=True)
        
        if not student:
            raise HTTPException(status_code=404, detail="Студент не найден")
        
        return student
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.put("/students/{student_id}")
def update_student(student_id: int, data: StudentUpdate):
    """Обновить данные студента (inline edit)"""
    try:
        # Строим динамический UPDATE запрос
        updates = []
        params = []
        
        if data.full_name:
            updates.append("full_name = %s")
            params.append(data.full_name)
        if data.phone_number:
            updates.append("phone_number = %s")
            params.append(data.phone_number)
        if data.address_registered:
            updates.append("address_registered = %s")
            params.append(data.address_registered)
        if data.address_actual:
            updates.append("address_actual = %s")
            params.append(data.address_actual)
        if data.doc_number:
            updates.append("doc_number = %s")
            params.append(data.doc_number)
        if data.doc_issue_date:
            updates.append("doc_issue_date = %s")
            params.append(data.doc_issue_date)
        if data.course:
            updates.append("course = %s")
            params.append(data.course)
        
        if not updates:
            raise HTTPException(status_code=400, detail="Нечего обновлять")
        
        updates.append("updated_at = NOW()")
        params.append(student_id)
        
        query = f"UPDATE students SET {', '.join(updates)} WHERE id = %s"
        execute_query(query, tuple(params), commit=True)
        
        return {"message": "Данные студента обновлены", "student_id": student_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/apartments")
def get_apartments(available_only: bool = Query(True)):
    """Получить квартиры (по умолчанию только доступные)"""
    try:
        if available_only:
            apartments = get_available_apartments()
        else:
            query = "SELECT * FROM apartments ORDER BY apartment_number ASC"
            apartments = execute_query(query, fetch_all=True)
        
        return apartments or []
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/settle-student")
def settle_student(data: SettleRequest):
    """
    Заселить студента в квартиру с автоматической генерацией ордера
    Выполняет транзакцию:
    1. Меняет статус на 'Одобрен'
    2. Инкрементирует occupied_beds
    3. Генерирует номер ордера
    4. Создает запись в settlement_journal
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # 1. Проверяем существование студента и квартиры
        cursor.execute("SELECT * FROM students WHERE id = %s", (data.student_id,))
        student = cursor.fetchone()
        
        if not student:
            conn.close()
            raise HTTPException(status_code=404, detail="Студент не найден")
        
        cursor.execute("SELECT * FROM apartments WHERE id = %s", (data.apartment_id,))
        apartment = cursor.fetchone()
        
        if not apartment:
            conn.close()
            raise HTTPException(status_code=404, detail="Квартира не найдена")
        
        # 2. Проверяем, есть ли свободные места
        if apartment['occupied_beds'] >= apartment['max_beds']:
            conn.close()
            raise HTTPException(status_code=400, detail="В квартире нет свободных мест")
        
        # Начинаем транзакцию
        try:
            # Обновляем статус студента и apartment_id
            cursor.execute(
                "UPDATE students SET registration_status = %s, apartment_id = %s, updated_at = NOW() WHERE id = %s",
                ('Одобрен', data.apartment_id, data.student_id)
            )
            
            # Инкрементируем occupied_beds
            cursor.execute(
                "UPDATE apartments SET occupied_beds = occupied_beds + 1, updated_at = NOW() WHERE id = %s",
                (data.apartment_id,)
            )
            
            # Генерируем номер ордера
            cursor.execute(
                "SELECT MAX(CAST(SUBSTRING(order_number, -4) AS UNSIGNED)) FROM settlement_journal WHERE YEAR(settlement_date) = YEAR(NOW())"
            )
            last_num = cursor.fetchone()
            last_num = last_num[0] if last_num[0] else 0
            order_number = f"ОРД-{datetime.now().year}-{last_num + 1:04d}"
            
            # Создаем запись в settlement_journal
            cursor.execute('''
                INSERT INTO settlement_journal 
                (student_id, course, full_name, phone_number, address_registered, apartment_number, order_number, admin_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ''', (
                data.student_id,
                student['course'],
                student['full_name'],
                student['phone_number'],
                student['address_registered'],
                apartment['apartment_number'],
                order_number,
                None  # admin_id будет NULL, можно добавить при аутентификации
            ))
            
            conn.commit()
            cursor.close()
            conn.close()
            
            return {
                "message": "✅ Студент успешно заселен",
                "student_id": data.student_id,
                "apartment_number": apartment['apartment_number'],
                "order_number": order_number,
                "settlement_date": datetime.now().isoformat()
            }
        except Exception as e:
            conn.rollback()
            cursor.close()
            conn.close()
            raise HTTPException(status_code=500, detail=f"Ошибка транзакции: {str(e)}")
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/journal/{course}")
def get_journal_by_course(course: int):
    """Получить журнал заселения по курсу"""
    if course not in [1, 2, 3, 4]:
        raise HTTPException(status_code=400, detail="Курс должен быть 1, 2, 3 или 4")
    
    try:
        records = get_settlement_journal_by_course(course)
        return records or []
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/reports/excel")
def export_excel_report(course: Optional[int] = Query(None)):
    """
    Экспортировать динамические отчеты в Excel
    - Вкладка 1: Студенты на гранте
    - Вкладка 2: Студенты на платной основе
    - Вкладка 3: Несовершеннолетние (с контактами родителей)
    - Вкладка 4: Шахматка квартир
    """
    try:
        # Создаем Excel writer
        excel_buffer = io.BytesIO()
        
        with pd.ExcelWriter(excel_buffer, engine='openpyxl') as writer:
            
            # ===== ВКЛАДКА 1: ГРАНТ =====
            grant_query = '''
                SELECT 
                    s.iin, s.full_name, s.course, s.faculty_specialty, 
                    s.phone_number, a.apartment_number, sj.order_number
                FROM students s
                LEFT JOIN apartments a ON s.apartment_id = a.id
                LEFT JOIN settlement_journal sj ON s.id = sj.student_id
                WHERE s.funding_type = 'Грант' AND s.registration_status = 'Одобрен'
                ORDER BY s.course, s.full_name
            '''
            grant_df = pd.read_sql(grant_query, get_db_connection())
            grant_df.columns = ['ИИН', 'ФИО', 'Курс', 'Специальность', 'Телефон', 'Квартира', 'Номер ордера']
            grant_df.to_excel(writer, sheet_name='Грант', index=False)
            
            # ===== ВКЛАДКА 2: ПЛАТНО =====
            paid_query = '''
                SELECT 
                    s.iin, s.full_name, s.course, s.faculty_specialty,
                    s.phone_number, a.apartment_number, sj.order_number
                FROM students s
                LEFT JOIN apartments a ON s.apartment_id = a.id
                LEFT JOIN settlement_journal sj ON s.id = sj.student_id
                WHERE s.funding_type = 'Платно' AND s.registration_status = 'Одобрен'
                ORDER BY s.course, s.full_name
            '''
            paid_df = pd.read_sql(paid_query, get_db_connection())
            paid_df.columns = ['ИИН', 'ФИО', 'Курс', 'Специальность', 'Телефон', 'Квартира', 'Номер ордера']
            paid_df.to_excel(writer, sheet_name='Платно', index=False)
            
            # ===== ВКЛАДКА 3: НЕСОВЕРШЕННОЛЕТНИЕ =====
            minors_query = '''
                SELECT 
                    s.iin, s.full_name, s.course, s.faculty_specialty,
                    s.phone_number, p.parent_name, p.parent_phone,
                    a.apartment_number, sj.order_number
                FROM students s
                LEFT JOIN parent_contacts p ON s.id = p.student_id
                LEFT JOIN apartments a ON s.apartment_id = a.id
                LEFT JOIN settlement_journal sj ON s.id = sj.student_id
                WHERE YEAR(CURDATE()) - YEAR(s.birth_date) < 18 
                    AND s.registration_status = 'Одобрен'
                ORDER BY s.full_name
            '''
            minors_df = pd.read_sql(minors_query, get_db_connection())
            minors_df.columns = ['ИИН', 'ФИО', 'Курс', 'Специальность', 'Телефон', 'Родитель', 'Тел. Родителя', 'Квартира', 'Номер ордера']
            minors_df.to_excel(writer, sheet_name='Несовершеннолетние', index=False)
            
            # ===== ВКЛАДКА 4: ШАХМАТКА КВАРТИР =====
            apartments_query = '''
                SELECT 
                    a.apartment_number, a.rooms_count, a.max_beds, a.occupied_beds,
                    (a.max_beds - a.occupied_beds) AS free_beds,
                    a.rka_code, a.status
                FROM apartments
                ORDER BY a.apartment_number
            '''
            apts_df = pd.read_sql(apartments_query, get_db_connection())
            apts_df.columns = ['Квартира', 'Комнат', 'Всего мест', 'Заселено', 'Свободно', 'РКА Код', 'Статус']
            apts_df.to_excel(writer, sheet_name='Шахматка', index=False)
        
        excel_buffer.seek(0)
        
        return StreamingResponse(
            iter([excel_buffer.getvalue()]),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename=Aigerim_Report_{datetime.now().year}.xlsx"}
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка экспорта: {str(e)}")

@router.post("/parent-contact")
def set_parent_contact(data: ParentContactUpdate):
    """Добавить/обновить контакты родителя"""
    try:
        # Проверяем, есть ли уже контакт
        query = "SELECT id FROM parent_contacts WHERE student_id = %s"
        existing = execute_query(query, (data.student_id,), fetch_one=True)
        
        if existing:
            # UPDATE
            query = "UPDATE parent_contacts SET parent_name = %s, parent_phone = %s, relationship = %s WHERE student_id = %s"
            params = (data.parent_name, data.parent_phone, data.relationship, data.student_id)
        else:
            # INSERT
            query = "INSERT INTO parent_contacts (student_id, parent_name, parent_phone, relationship) VALUES (%s, %s, %s, %s)"
            params = (data.student_id, data.parent_name, data.parent_phone, data.relationship)
        
        execute_query(query, params, commit=True)
        return {"message": "Контакт родителя сохранен"}
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/apartment-distribution")
def get_apartment_distribution():
    """Получить распределение студентов по квартирам (для визуализации)"""
    try:
        query = '''
            SELECT 
                a.id, a.apartment_number, a.rooms_count, a.max_beds, a.occupied_beds,
                a.rka_code, a.status,
                GROUP_CONCAT(s.full_name SEPARATOR ', ') AS residents
            FROM apartments a
            LEFT JOIN students s ON a.id = s.apartment_id AND s.registration_status = 'Одобрен'
            GROUP BY a.id
            ORDER BY a.apartment_number
        '''
        apartments = execute_query(query, fetch_all=True)
        return apartments or []
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
