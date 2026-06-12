# 🚀 ANgel System v2.0 - УСТАНОВКА И НАСТРОЙКА

## 📋 Требования

- **Python:** 3.9+
- **MySQL:** 8.0+ (или MariaDB 10.5+)
- **Node.js:** (опционально, для фронтенда)

---

## 1️⃣ УСТАНОВКА MySQL

### На macOS (Homebrew)

```bash
# Установка MySQL
brew install mysql

# Запуск MySQL сервера
brew services start mysql

# Проверка статуса
brew services list | grep mysql

# Подключение к MySQL (без пароля по умолчанию)
mysql -u root
```

После подключения:
```sql
-- Проверка подключения
SELECT VERSION();

-- Выход
EXIT;
```

### На Linux (Ubuntu/Debian)

```bash
sudo apt-get install mysql-server

sudo systemctl start mysql
sudo systemctl enable mysql

# Безопасная установка
sudo mysql_secure_installation
```

### На Windows

1. Скачайте MySQL Community Server с https://dev.mysql.com/downloads/mysql/
2. Запустите установщик
3. Следуйте инструкциям мастера установки

---

## 2️⃣ КОНФИГУРАЦИЯ ПРИЛОЖЕНИЯ

### Шаг 1: Скопируйте .env.example в .env

```bash
cd '/Users/angeldev/Desktop/ДС Айгерим/angel_dorm_backend'
cp .env.example .env
```

### Шаг 2: Отредактируйте .env

**Для локальной разработки (macOS с Homebrew):**
```
MYSQL_HOST=127.0.0.1
MYSQL_USER=root
MYSQL_PASSWORD=
MYSQL_DATABASE=angel_dorm_db
MYSQL_PORT=3306
```

**Если вы установили пароль:**
```
MYSQL_HOST=localhost
MYSQL_USER=root
MYSQL_PASSWORD=your_password
MYSQL_DATABASE=angel_dorm_db
MYSQL_PORT=3306
```

### Шаг 3: Установите зависимости

```bash
source .venv/bin/activate
pip install -r requirements.txt
```

---

## 3️⃣ ИНИЦИАЛИЗАЦИЯ БАЗЫ ДАННЫХ

База данных создаст автоматически при первом запуске приложения. Просто запустите:

```bash
cd '/Users/angeldev/Desktop/ДС Айгерим/angel_dorm_backend'
source ../.venv/bin/activate
python << 'EOF'
from database_mysql import init_db
init_db()
print("✅ База данных инициализирована!")
EOF
```

Или через Python REPL:
```python
>>> from database_mysql import init_db
>>> init_db()
✅ Все таблицы успешно созданы!
```

---

## 4️⃣ ПРОВЕРКА ПОДКЛЮЧЕНИЯ К БД

```bash
python << 'EOF'
from database_mysql import get_db_connection
try:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT DATABASE()")
    result = cursor.fetchone()
    print(f"✅ Подключено к БД: {result[0]}")
    cursor.close()
    conn.close()
except Exception as e:
    print(f"❌ Ошибка подключения: {e}")
EOF
```

---

## 5️⃣ ЗАПУСК ПРИЛОЖЕНИЯ

```bash
cd '/Users/angeldev/Desktop/ДС Айгерим/angel_dorm_backend'
source ../.venv/bin/activate
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

При успешном запуске вы увидите:
```
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
INFO:     Application startup complete
```

---

## 6️⃣ ДОСТУП К АДМИН-ПАНЕЛИ

1. **Откройте браузер:** http://127.0.0.1:8000
2. **Админ-панель:** Откройте файл `angel_dorm_frontend/admin-panel.html` в браузере
3. **API Документация:** http://127.0.0.1:8000/docs (Swagger UI)

---

## 📱 ФУНКЦИОНАЛЬНОСТЬ СИСТЕМЫ

### Для Студентов
- 📝 **Регистрация** - `register.html`
- 🎫 **Электронный пропуск** - `index.html`
- 📸 **Биометрия** - загрузка фото при регистрации

### Для Администратора
- 👥 **Управление студентами** - редактирование данных (inline edit)
- 🏠 **Заселение** - выбор квартиры, генерация ордеров
- 📋 **Журнал по курсам** - 4 вкладки (1-4 курс)
- 🏢 **Визуализация общежития** - интерактивная шахматка квартир
- 📊 **Экспорт в Excel** - динамические отчеты

### Для Охраны
- 📲 **Сканирование QR** - `scanner.html`
- ✅ **Проверка доступа** - верификация студентов
- 📊 **Логирование входов** - история доступа

---

## 🗄️ СТРУКТУРА БАЗЫ ДАННЫХ

### Таблицы

1. **apartments** - Квартиры и комнаты
2. **students** - Данные студентов
3. **settlement_journal** - История заселения
4. **parent_contacts** - Контакты родителей (для несовершеннолетних)
5. **access_logs** - Логи входов/доступа
6. **admins** - Учетные записи администраторов

---

## 🔧 УСТАНОВКА ДАННЫХ ИЗ EXCEL

### Если у вас есть Excel файлы с данными:

```python
import pandas as pd
from database_mysql import get_db_connection

# Пример загрузки квартир из Excel
df_apartments = pd.read_excel('Список РКА по квар.xlsx')

conn = get_db_connection()
cursor = conn.cursor()

for _, row in df_apartments.iterrows():
    cursor.execute('''
        INSERT INTO apartments (apartment_number, rooms_count, max_beds, rka_code)
        VALUES (%s, %s, %s, %s)
    ''', (row['Номер'], row['Комнаты'], row['Мест'], row['РКА']))

conn.commit()
cursor.close()
conn.close()

print("✅ Квартиры загружены")
```

---

## 🐛 РЕШЕНИЕ ПРОБЛЕМ

### Ошибка: "Access denied for user 'root'@'localhost'"

**Решение:** Проверьте пароль в `.env`

```bash
# На macOS без пароля:
mysql -u root

# Или с паролем:
mysql -u root -p
# Введите пароль
```

### Ошибка: "Can't connect to MySQL server"

**Решение:** Убедитесь что MySQL запущен

```bash
# macOS
brew services list | grep mysql
brew services start mysql

# Linux
sudo systemctl status mysql
sudo systemctl start mysql
```

### Ошибка: "ModuleNotFoundError: No module named 'mysql'"

**Решение:** Установите зависимости

```bash
pip install mysql-connector-python PyMySQL
```

---

## 📞 ПОДДЕРЖКА API

### Основные endpoints

```
GET  /api/student/{iin}/qr_data         - Данные для QR кода
POST /api/student/register               - Регистрация студента

GET  /api/admin-ext/students             - Список студентов
PUT  /api/admin-ext/students/{id}        - Редактировать студента
GET  /api/admin-ext/apartments           - Список квартир
POST /api/admin-ext/settle-student       - Заселить студента
GET  /api/admin-ext/journal/{course}     - Журнал по курсу
GET  /api/admin-ext/reports/excel        - Скачать отчет Excel

POST /api/scanner/verify                 - Проверить QR код
GET  /api/scanner/debug-token/{iin}      - Получить текущий токен
```

---

## ✅ КОНТРОЛЬНЫЙ СПИСОК

- [ ] MySQL установлена и запущена
- [ ] .env файл настроен
- [ ] Зависимости установлены (pip install -r requirements.txt)
- [ ] БД инициализирована (init_db())
- [ ] Backend запущен на http://127.0.0.1:8000
- [ ] Админ-панель открывается (admin-panel.html)
- [ ] Студенты могут зарегистрироваться
- [ ] Администратор может заселять студентов
- [ ] Охранник может сканировать QR коды

---

**Версия:** 2.0 (2026-06-12)
**Статус:** ✅ Готово к использованию
