"""
ANgel System - Database Module
Supports both SQLite (default) and MySQL (recommended for production)
"""

import os
import sqlite3
from contextlib import contextmanager
from dotenv import load_dotenv

# Загружаем переменные окружения
load_dotenv()

# Определяем тип БД
DB_TYPE = os.getenv("DB_TYPE", "sqlite")  # "sqlite" или "mysql"

if DB_TYPE == "mysql":
    try:
        import mysql.connector
        from mysql.connector import Error
        HAS_MYSQL = True
    except ImportError:
        print("⚠️  MySQL connector not installed, falling back to SQLite")
        HAS_MYSQL = False
        DB_TYPE = "sqlite"
else:
    HAS_MYSQL = False

# ==================== SQLite Config ====================
DB_FILE = "angel_system_dorm.db"
UPLOADS_DIR = os.getenv("UPLOADS_DIR", "uploads")
YEAR = int(os.getenv("YEAR", 2026))

# ==================== MySQL Config ====================
if HAS_MYSQL and DB_TYPE == "mysql":
    MYSQL_CONFIG = {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", 3306)),
        "user": os.getenv("DB_USER", "root"),
        "password": os.getenv("DB_PASSWORD", ""),
        "database": os.getenv("DB_NAME", "angel_dorm"),
        "charset": "utf8mb4",
        "use_unicode": True,
        "autocommit": False
    }

# Создаём папку uploads если её нет
if not os.path.exists(UPLOADS_DIR):
    os.makedirs(UPLOADS_DIR)

# ==================== Connection Management ====================

@contextmanager
def get_db_connection():
    """Универсальный менеджер подключения для обеих БД"""
    if DB_TYPE == "mysql" and HAS_MYSQL:
        try:
            import mysql.connector
            conn = mysql.connector.connect(**MYSQL_CONFIG)
            yield conn
        except Exception as e:
            print(f"❌ MySQL connection error: {e}")
            raise
        finally:
            if conn and conn.is_connected():
                conn.close()
    else:
        conn = sqlite3.connect(DB_FILE, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        yield conn
        conn.close()

def execute_query(query, params=None, fetch_one=False, fetch_all=False):
    """Выполнить запрос для текущей БД"""
    with get_db_connection() as conn:
        if DB_TYPE == "mysql" and HAS_MYSQL:
            cursor = conn.cursor(dictionary=True)
        else:
            cursor = conn.cursor()
        
        if params:
            cursor.execute(query, params)
        else:
            cursor.execute(query)
        
        if fetch_one:
            result = cursor.fetchone()
        elif fetch_all:
            result = cursor.fetchall()
        else:
            result = None
            
        conn.commit()
        cursor.close()
        return result

def init_db():
    """Инициализация всех таблиц"""
    if DB_TYPE == "mysql" and HAS_MYSQL:
        _init_mysql()
    else:
        _init_sqlite()
    
    print(f"✅ Database initialized ({DB_TYPE.upper()})")

def _init_sqlite():
    """Инициализация SQLite схемы"""
    conn = sqlite3.connect(DB_FILE, check_same_thread=False)
    cursor = conn.cursor()
    
    sql_queries = [
        # Таблица квартир
        '''CREATE TABLE IF NOT EXISTS apartments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            apartment_number TEXT UNIQUE NOT NULL,
            rooms_count INTEGER NOT NULL,
            max_beds INTEGER NOT NULL,
            occupied_beds INTEGER DEFAULT 0,
            rka_code TEXT NOT NULL,
            status TEXT DEFAULT "Активна",
            floor INTEGER DEFAULT 1,
            building TEXT DEFAULT "Основное",
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )''',
        
        # Таблица студентов
        '''CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            iin TEXT UNIQUE NOT NULL,
            full_name TEXT NOT NULL,
            birth_date TEXT NOT NULL,
            nationality TEXT DEFAULT "казах",
            faculty_specialty TEXT NOT NULL,
            course INTEGER NOT NULL,
            funding_type TEXT NOT NULL,
            phone_number TEXT NOT NULL,
            email TEXT,
            address_registered TEXT NOT NULL,
            address_actual TEXT,
            photo_path TEXT,
            doc_number TEXT NOT NULL,
            doc_type TEXT DEFAULT "Удостоверение личности",
            doc_issue_date TEXT NOT NULL,
            doc_issued_by TEXT DEFAULT "МВД РК",
            registration_status TEXT DEFAULT "На рассмотрении",
            apartment_id INTEGER,
            totp_secret TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (apartment_id) REFERENCES apartments(id)
        )''',
        
        # Журнал заселения
        '''CREATE TABLE IF NOT EXISTS settlement_journal (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            course INTEGER NOT NULL,
            full_name TEXT NOT NULL,
            phone_number TEXT NOT NULL,
            address_registered TEXT NOT NULL,
            apartment_number TEXT NOT NULL,
            order_number TEXT UNIQUE NOT NULL,
            settlement_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            admin_id INTEGER,
            FOREIGN KEY (student_id) REFERENCES students(id)
        )''',
        
        # Контакты родителей
        '''CREATE TABLE IF NOT EXISTS parent_contacts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            parent_name TEXT NOT NULL,
            parent_phone TEXT NOT NULL,
            relationship TEXT DEFAULT "родитель",
            FOREIGN KEY (student_id) REFERENCES students(id)
        )''',
        
        # Логи доступа
        '''CREATE TABLE IF NOT EXISTS access_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            full_name TEXT NOT NULL,
            apartment_number TEXT,
            access_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            status TEXT DEFAULT "allowed",
            reason TEXT,
            FOREIGN KEY (student_id) REFERENCES students(id)
        )''',
        
        # Логи администратора
        '''CREATE TABLE IF NOT EXISTS admin_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            admin_name TEXT NOT NULL,
            action TEXT NOT NULL,
            table_name TEXT,
            record_id INTEGER,
            old_value TEXT,
            new_value TEXT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )'''
    ]
    
    for query in sql_queries:
        try:
            cursor.execute(query)
            conn.commit()
        except sqlite3.OperationalError as e:
            if "already exists" in str(e):
                pass  # Таблица уже существует
            else:
                print(f"❌ Error: {e}")
    
    cursor.close()
    conn.close()

def _init_mysql():
    """Инициализация MySQL схемы"""
    try:
        import mysql.connector
        
        with get_db_connection() as conn:
            cursor = conn.cursor()
            
            sql_queries = [
                # Таблица квартир
                """CREATE TABLE IF NOT EXISTS apartments (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    apartment_number VARCHAR(20) NOT NULL UNIQUE,
                    rooms_count INT NOT NULL,
                    max_beds INT NOT NULL,
                    occupied_beds INT DEFAULT 0,
                    rka_code CHAR(16) NOT NULL,
                    status ENUM('Активна', 'Ремонт', 'Склад', 'Семейная') DEFAULT 'Активна',
                    floor INT DEFAULT 1,
                    building VARCHAR(50) DEFAULT 'Основное',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    KEY idx_status (status)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
                
                # Таблица студентов
                """CREATE TABLE IF NOT EXISTS students (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    iin CHAR(12) NOT NULL UNIQUE,
                    full_name VARCHAR(255) NOT NULL,
                    birth_date DATE NOT NULL,
                    nationality VARCHAR(50) DEFAULT 'казах',
                    faculty_specialty VARCHAR(255) NOT NULL,
                    course INT NOT NULL,
                    funding_type ENUM('Грант', 'Платно') NOT NULL,
                    phone_number VARCHAR(20) NOT NULL,
                    email VARCHAR(255),
                    address_registered TEXT NOT NULL,
                    address_actual TEXT,
                    photo_path VARCHAR(255),
                    doc_number VARCHAR(50) NOT NULL,
                    doc_type VARCHAR(50) DEFAULT 'Удостоверение личности',
                    doc_issue_date DATE NOT NULL,
                    doc_issued_by VARCHAR(100) DEFAULT 'МВД РК',
                    registration_status ENUM('На рассмотрении', 'Одобрен', 'Отклонен', 'Выселен') DEFAULT 'На рассмотрении',
                    apartment_id INT,
                    totp_secret VARCHAR(32) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    FOREIGN KEY (apartment_id) REFERENCES apartments(id) ON DELETE SET NULL,
                    KEY idx_iin (iin),
                    KEY idx_status (registration_status),
                    KEY idx_course (course),
                    KEY idx_funding (funding_type)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
                
                # Журнал заселения
                """CREATE TABLE IF NOT EXISTS settlement_journal (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    student_id INT NOT NULL,
                    course INT NOT NULL,
                    full_name VARCHAR(255) NOT NULL,
                    phone_number VARCHAR(20) NOT NULL,
                    address_registered TEXT NOT NULL,
                    apartment_number VARCHAR(20) NOT NULL,
                    order_number VARCHAR(50) NOT NULL UNIQUE,
                    settlement_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    admin_id INT,
                    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
                    KEY idx_course (course),
                    KEY idx_order (order_number),
                    KEY idx_date (settlement_date)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
                
                # Контакты родителей
                """CREATE TABLE IF NOT EXISTS parent_contacts (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    student_id INT NOT NULL,
                    parent_name VARCHAR(255) NOT NULL,
                    parent_phone VARCHAR(20) NOT NULL,
                    relationship VARCHAR(50) DEFAULT 'родитель',
                    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
                    KEY idx_student (student_id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
                
                # Логи доступа
                """CREATE TABLE IF NOT EXISTS access_logs (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    student_id INT NOT NULL,
                    full_name VARCHAR(255) NOT NULL,
                    apartment_number VARCHAR(20),
                    access_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    status ENUM('allowed', 'denied') DEFAULT 'allowed',
                    reason VARCHAR(255),
                    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
                    KEY idx_time (access_time),
                    KEY idx_status (status)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
                
                # Логи администратора
                """CREATE TABLE IF NOT EXISTS admin_logs (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    admin_name VARCHAR(255) NOT NULL,
                    action VARCHAR(100) NOT NULL,
                    table_name VARCHAR(50),
                    record_id INT,
                    old_value TEXT,
                    new_value TEXT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    KEY idx_action (action),
                    KEY idx_table (table_name),
                    KEY idx_time (timestamp)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci"""
            ]
            
            for query in sql_queries:
                try:
                    cursor.execute(query)
                    conn.commit()
                except Exception as e:
                    if "already exists" in str(e):
                        pass
                    else:
                        print(f"❌ Error: {e}")
            
            cursor.close()
    
    except Exception as e:
        print(f"❌ MySQL initialization error: {e}")
        raise

def get_next_order_number(year=None):
    """Генерирует следующий номер ордера в формате ОРД-YYYY-XXXX"""
    if year is None:
        year = YEAR
    
    try:
        with get_db_connection() as conn:
            if DB_TYPE == "mysql" and HAS_MYSQL:
                cursor = conn.cursor(dictionary=True)
                cursor.execute(
                    "SELECT COUNT(*) as cnt FROM settlement_journal WHERE YEAR(settlement_date) = %s",
                    (year,)
                )
                result = cursor.fetchone()
                count = result['cnt'] if result else 0
            else:
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT COUNT(*) FROM settlement_journal WHERE strftime('%Y', settlement_date) = ?",
                    (str(year),)
                )
                count = cursor.fetchone()[0]
            
            cursor.close()
            next_num = count + 1
            return f"ОРД-{year}-{next_num:04d}"
    except Exception as e:
        print(f"Error generating order number: {e}")
        return f"ОРД-{year}-0001"

def test_connection():
    """Проверка подключения к БД"""
    try:
        with get_db_connection() as conn:
            if DB_TYPE == "mysql" and HAS_MYSQL:
                cursor = conn.cursor()
                cursor.execute("SELECT 1")
                cursor.fetchone()
            else:
                cursor = conn.cursor()
                cursor.execute("SELECT 1")
                cursor.fetchone()
            cursor.close()
            print(f"✅ Database connection successful ({DB_TYPE.upper()})!")
            return True
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        return False

if __name__ == "__main__":
    if test_connection():
        init_db()
    else:
        print("Cannot initialize database without connection")
