#!/usr/bin/env python3
"""
Скрипт для импорта данных из Excel файлов в MySQL БД
Использует файлы шаблонов как источник данных

Использование:
    python import_from_excel.py --apartments "Список РКА по квар.xlsx"
    python import_from_excel.py --students "Список посл на 05.02.26.xlsx"
"""

import pandas as pd
import argparse
from datetime import datetime
from pathlib import Path
import pyotp

try:
    from database_mysql import get_db_connection, DB_CONFIG
    USE_MYSQL = True
except ImportError:
    print("⚠️  MySQL модуль не доступен. Используем SQLite.")
    from database import get_db_connection
    USE_MYSQL = False

def import_apartments(excel_file):
    """Импортировать данные о квартирах из Excel"""
    try:
        df = pd.read_excel(excel_file)
        print(f"\n📊 Загруженный DataFrame ({len(df)} строк):")
        print(df.head())
        
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True) if USE_MYSQL else conn.cursor()
        
        imported = 0
        for idx, row in df.iterrows():
            try:
                # Адаптируем названия колонок (могут быть разные в разных файлах)
                apartment_number = row.get('Номер') or row.get('apartment_number') or row.get('Квартира')
                rooms = int(row.get('Комнаты') or row.get('rooms') or 4)
                max_beds = int(row.get('Мест') or row.get('max_beds') or 8)
                rka_code = str(row.get('РКА') or row.get('RKA Code') or 'RKA001')
                
                if not apartment_number:
                    continue
                
                # Проверяем наличие
                check_query = "SELECT id FROM apartments WHERE apartment_number = %s"
                cursor.execute(check_query, (apartment_number,))
                if cursor.fetchone():
                    print(f"⏭️  Кв. {apartment_number} уже существует, пропускаем")
                    continue
                
                # Вставляем новую квартиру
                insert_query = '''
                    INSERT INTO apartments (apartment_number, rooms_count, max_beds, rka_code, status)
                    VALUES (%s, %s, %s, %s, 'Активна')
                '''
                cursor.execute(insert_query, (apartment_number, rooms, max_beds, rka_code))
                imported += 1
                print(f"✅ Кв. {apartment_number} ({max_beds} мест) импортирована")
            except Exception as e:
                print(f"❌ Ошибка в строке {idx + 2}: {e}")
        
        conn.commit()
        cursor.close()
        conn.close()
        
        print(f"\n🎉 Успешно импортировано {imported} квартир")
        return True
    except Exception as e:
        print(f"❌ Ошибка при импорте квартир: {e}")
        return False

def import_students(excel_file):
    """Импортировать данные о студентах из Excel"""
    try:
        df = pd.read_excel(excel_file)
        print(f"\n📊 Загруженный DataFrame ({len(df)} строк):")
        print(df.head())
        
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True) if USE_MYSQL else conn.cursor()
        
        imported = 0
        for idx, row in df.iterrows():
            try:
                # Адаптируем названия колонок
                iin = str(row.get('ИИН') or row.get('iid') or row.get('ID'))
                full_name = str(row.get('ФИО') or row.get('full_name') or row.get('Фамилия Имя'))
                phone = str(row.get('Телефон') or row.get('phone') or row.get('phone_number') or '+7')
                
                if not iin or not full_name:
                    continue
                
                # Проверяем наличие
                check_query = "SELECT id FROM students WHERE iin = %s"
                cursor.execute(check_query, (iin,))
                if cursor.fetchone():
                    print(f"⏭️  Студент {iin} уже существует, пропускаем")
                    continue
                
                # Заполняем обязательные поля
                birth_date = row.get('Дата рождения') or datetime.now().date()
                faculty = str(row.get('Факультет') or row.get('faculty') or 'Неизвестно')
                course = int(row.get('Курс') or row.get('course') or 1)
                funding_type = row.get('Основа') or row.get('funding_type') or 'Грант'
                address_reg = str(row.get('Адрес') or row.get('address') or 'Не указан')
                doc_number = str(row.get('Документ') or row.get('doc_number') or iin)
                doc_date = row.get('Дата выдачи') or datetime.now().date()
                
                # Генерируем TOTP secret
                totp_secret = pyotp.random_base32()
                
                # Вставляем нового студента
                insert_query = '''
                    INSERT INTO students 
                    (iin, full_name, birth_date, faculty_specialty, course, funding_type,
                     phone_number, address_registered, doc_number, doc_issue_date, 
                     registration_status, totp_secret)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                '''
                cursor.execute(insert_query, (
                    iin, full_name, birth_date, faculty, course, funding_type,
                    phone, address_reg, doc_number, doc_date,
                    'На рассмотрении', totp_secret
                ))
                imported += 1
                print(f"✅ Студент {full_name} ({iin}) импортирован")
            except Exception as e:
                print(f"❌ Ошибка в строке {idx + 2}: {e}")
        
        conn.commit()
        cursor.close()
        conn.close()
        
        print(f"\n🎉 Успешно импортировано {imported} студентов")
        return True
    except Exception as e:
        print(f"❌ Ошибка при импорте студентов: {e}")
        return False

def main():
    parser = argparse.ArgumentParser(
        description='Импортировать данные из Excel файлов в БД'
    )
    parser.add_argument('--apartments', help='Путь к файлу с квартирами')
    parser.add_argument('--students', help='Путь к файлу со студентами')
    parser.add_argument('--all', help='Импортировать все доступные файлы', action='store_true')
    
    args = parser.parse_args()
    
    if not (args.apartments or args.students or args.all):
        parser.print_help()
        return
    
    if args.apartments:
        if Path(args.apartments).exists():
            import_apartments(args.apartments)
        else:
            print(f"❌ Файл не найден: {args.apartments}")
    
    if args.students:
        if Path(args.students).exists():
            import_students(args.students)
        else:
            print(f"❌ Файл не найден: {args.students}")
    
    if args.all:
        # Ищем файлы в текущей директории
        for ext_file in Path('.').glob('*.xlsx'):
            print(f"\n🔍 Найден файл: {ext_file}")
            if 'квартир' in ext_file.name.lower() or 'рка' in ext_file.name.lower():
                import_apartments(str(ext_file))
            elif 'студент' in ext_file.name.lower() or 'посл' in ext_file.name.lower():
                import_students(str(ext_file))

if __name__ == '__main__':
    main()
