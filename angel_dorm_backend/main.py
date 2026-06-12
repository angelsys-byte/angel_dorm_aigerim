from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from database import init_db, UPLOADS_DIR
from routers import student, admin, guard
from routers import admin_extended
import os

app = FastAPI(
    title="ANgel System - Дом студентов «Айгерим»",
    description="Полнофункциональная система управления общежитием с контролем доступа",
    version="2.0"
)

app.add_middleware(
    CORSMiddleware, 
    allow_origins=["*"], 
    allow_credentials=True, 
    allow_methods=["*"], 
    allow_headers=["*"]
)

@app.on_event("startup")
def startup_event():
    init_db()
    # Создаём папку uploads если её нет
    if not os.path.exists(UPLOADS_DIR):
        os.makedirs(UPLOADS_DIR)

# Монтируем статические файлы для раздачи фото
app.mount("/uploads", StaticFiles(directory=UPLOADS_DIR), name="uploads")

# Подключаем роуты
app.include_router(student.router, prefix="/api/student", tags=["Student"])
app.include_router(admin.router, prefix="/api/admin", tags=["Admin"])
app.include_router(admin_extended.router, prefix="/api/admin-ext", tags=["Admin Extended"])
app.include_router(guard.router, prefix="/api/scanner", tags=["Guard"])

@app.get("/")
def root():
    return {
        "message": "ANgel System API v2.0",
        "endpoints": {
            "student": "/api/student/*",
            "admin": "/api/admin/*",
            "admin_extended": "/api/admin-ext/*",
            "scanner": "/api/scanner/*",
            "docs": "/docs"
        }
    }
