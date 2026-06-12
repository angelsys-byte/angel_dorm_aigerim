"""
MySQL Database Connection and Schema for ANgel System
Полная схема согласно ТЗ с поддержкой всех требуемых функций
"""

import mysql.connector
from mysql.connector import Error
import os
from datetime import datetime

# Конфигурация подключения (может быть переопределена через .env)
DB_CONFIG = {
    'host': os.getenv('MYSQL_HOST', 'localhost'),
    'user': os.getenv('MYSQL_USER', 'root'),
    'password': os.getenv('MYSQL_PASSWORD', ''),
    'database': os.getenv('MYSQL_DATABASE', 'angel_dorm_db'),
    'port': int(os.getenv('MYSQL_PORT', '3306')),
    'autocommit': False,  # Для транзакций
    'charset': 'utf8mb4',
    'collation': 'utf8mb4_unicode_ci'
}

def get_db_connection():
    """Получить подключение к MySQL БД"""
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        return conn
    except Error as e:
        print(f"❌ Ошибка подключения к БД: {e}")
        raise

def init_db():
    """Инициализация базы данных - создание всех таблиц"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Создание базы если её нет
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {DB_CONFIG['database']} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        cursor.execute(f"USE {DB_CONFIG['database']}")
        
        print("✅ База данных инициализирована")
        
        # 1. Таблица квартир
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS apartments (
                id INT AUTO_INCREMENT PRIMARY KEY,
                apartment_number VARCHAR(20) NOT NULL UNIQUE COMMENT "Номер квартиры, например 15/64",
                rooms_count INT NOT NULL COMMENT "Количество комнат",
                max_beds INT NOT NULL COMMENT "Максимальное количество мест (6, 8, 12)",
                occupied_beds INT DEFAULT 0 COMMENT "Количество фактически заселенных",
                rka_code CHAR(16) NOT NULL COMMENT "Регистрационный код адреса (РКА)",
                status ENUM('Активна', 'Ремонт', 'Склад', 'Семейная') DEFAULT 'Активна',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                INDEX idx_status (status),
                INDEX idx_occupied (occupied_beds)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ''')
        
        # 2. Таблица студентов
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS students (
                id INT AUTO_INCREMENT PRIMARY KEY,
                iin CHAR(12) NOT NULL UNIQUE,
                full_name VARCHAR(255) NOT NULL,
                birth_date DATE NOT NULL,
                nationality VARCHAR(50) DEFAULT 'казах',
                faculty_specialty VARCHAR(255) NOT NULL,
                course INT NOT NULL COMMENT "Курс (1, 2, 3, 4)",
                funding_type ENUM('Грант', 'Платно') NOT NULL,
                phone_number VARCHAR(20) NOT NULL,
                address_registered TEXT NOT NULL COMMENT "Адрес прописки (из договора)",
                address_actual TEXT NULL COMMENT "Адрес фактического проживания",
                photo_path VARCHAR(255) COMMENT "Путь к фото для биометрии",
                
                doc_number VARCHAR(50) NOT NULL,
                doc_type VARCHAR(50) DEFAULT 'Удостоверение личности',
                doc_issue_date DATE NOT NULL,
                doc_issued_by VARCHAR(100) DEFAULT 'МВД РК',
                
                registration_status ENUM('На рассмотрении', 'Одобрен', 'Отклонен', 'Выселен') 
                    DEFAULT 'На рассмотрении',
                apartment_id INT NULL COMMENT "Квартира, куда заселили",
                totp_secret VARCHAR(32) NOT NULL,
                
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                
                FOREIGN KEY (apartment_id) REFERENCES apartments(id) ON DELETE SET NULL,
                INDEX idx_iin (iin),
                INDEX idx_status (registration_status),
                INDEX idx_course (course),
                INDEX idx_funding (funding_type),
                INDEX idx_apartment (apartment_id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ''')
        
        # 3. Журнал заселения по курсам
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS settlement_journal (
                id INT AUTO_INCREMENT PRIMARY KEY,
                student_id INT NOT NULL,
                course INT NOT NULL COMMENT "Курс на момент заселения (для группировки)",
                full_name VARCHAR(255) NOT NULL COMMENT "Дублируется для сохранения истории",
                phone_number VARCHAR(20) NOT NULL COMMENT "Номер телефона студента",
                address_registered TEXT NOT NULL COMMENT "Адрес прописки",
                apartment_number VARCHAR(20) NOT NULL COMMENT "Номер квартиры, куда заселили",
                order_number VARCHAR(50) NOT NULL UNIQUE COMMENT "Сгенерированный номер ордера",
                settlement_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT "Дата и время заселения",
                admin_id INT COMMENT "ID администратора, оформившего ордер",
                
                FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
                INDEX idx_course (course),
                INDEX idx_settlement_date (settlement_date),
                INDEX idx_order (order_number)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ''')
        
        # 4. Таблица контактов родителей (для несовершеннолетних)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS parent_contacts (
                id INT AUTO_INCREMENT PRIMARY KEY,
                student_id INT NOT NULL UNIQUE,
                parent_name VARCHAR(255) NOT NULL,
                parent_phone VARCHAR(20) NOT NULL,
                relationship VARCHAR(50) DEFAULT 'родитель',
                
                FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
                INDEX idx_parent_phone (parent_phone)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ''')
        
        # 5. Журнал входов/доступа (для охраны)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS access_logs (
                id INT AUTO_INCREMENT PRIMARY KEY,
                student_id INT NOT NULL,
                full_name VARCHAR(255) NOT NULL,
                apartment_number VARCHAR(20),
                access_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                status ENUM('allowed', 'denied', 'expired') DEFAULT 'allowed',
                
                FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
                INDEX idx_student (student_id),
                INDEX idx_time (access_time),
                INDEX idx_status (status)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ''')
        
        # 6. Администраторы системы
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS admins (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(50) NOT NULL UNIQUE,
                password_hash VARCHAR(255) NOT NULL,
                full_name VARCHAR(255) NOT NULL,
                email VARCHAR(100) NOT NULL UNIQUE,
                role ENUM('admin', 'moderator', 'gatekeeper') DEFAULT 'moderator',
                is_active BOOLEAN DEFAULT TRUE,
                
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_login TIMESTAMP NULL,
                
                INDEX idx_username (username),
                INDEX idx_role (role)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        ''')
        
        conn.commit()
        cursor.close()
        conn.close()
        
        print("✅ Все таблицы успешно созданы!")
        return True
        
    except Error as e:
        print(f"❌ Ошибка инициализации БД: {e}")
        return False

def get_order_number(year=None):
    """Генерирует номер ордера вида ОРД-2026-0001"""
    if year is None:
        year = datetime.now().year
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Берем последний номер ордера за этот год
        cursor.execute(
            "SELECT MAX(CAST(SUBSTRING(order_number, -4) AS UNSIGNED)) FROM settlement_journal WHERE YEAR(settlement_date) = %s",
            (year,)
        )
        result = cursor.fetchone()
        last_num = result[0] if result[0] else 0
        
        cursor.close()
        conn.close()
        
        next_num = last_num + 1
        return f"ОРД-{year}-{next_num:04d}"
    except Error as e:
        print(f"❌ Ошибка при генерации номера ордера: {e}")
        return None

def execute_query(query, params=None, fetch_one=False, fetch_all=False, commit=False):
    """
    Универсальная функция для выполнения SQL запросов
    
    :param query: SQL запрос
    :param params: Параметры для подстановки
    :param fetch_one: Вернуть одну строку
    :param fetch_all: Вернуть все строки
    :param commit: Коммитить изменения
    :return: Результат запроса
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        if params:
            cursor.execute(query, params)
        else:
            cursor.execute(query)
        
        if commit:
            conn.commit()
        
        result = None
        if fetch_one:
            result = cursor.fetchone()
        elif fetch_all:
            result = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        return result
    except Error as e:
        print(f"❌ Ошибка выполнения запроса: {e}")
        return None

# Вспомогательные функции для работы с БД

def get_student_by_iin(iin):
    """Получить данные студента по ИИН"""
    query = '''
        SELECT s.*, a.apartment_number, p.parent_name, p.parent_phone
        FROM students s
        LEFT JOIN apartments a ON s.apartment_id = a.id
        LEFT JOIN parent_contacts p ON s.id = p.student_id
        WHERE s.iin = %s
    '''
    return execute_query(query, (iin,), fetch_one=True)

def get_pending_students():
    """Получить студентов со статусом 'На рассмотрении'"""
    query = '''
        SELECT s.*, a.apartment_number, p.parent_name, p.parent_phone
        FROM students s
        LEFT JOIN apartments a ON s.apartment_id = a.id
        LEFT JOIN parent_contacts p ON s.id = p.student_id
        WHERE s.registration_status = 'На рассмотрении'
        ORDER BY s.created_at DESC
    '''
    return execute_query(query, fetch_all=True)

def get_available_apartments():
    """Получить доступные квартиры (есть свободные места)"""
    query = '''
        SELECT *
        FROM apartments
        WHERE occupied_beds < max_beds AND status = 'Активна'
        ORDER BY apartment_number ASC
    '''
    return execute_query(query, fetch_all=True)

def get_settlement_journal_by_course(course):
    """Получить журнал заселения по курсу"""
    query = '''
        SELECT *
        FROM settlement_journal
        WHERE course = %s
        ORDER BY settlement_date DESC
    '''
    return execute_query(query, (course,), fetch_all=True)

def create_tables_if_not_exist():
    """Создать таблицы если их нет (вызывается при старте приложения)"""
    init_db()
