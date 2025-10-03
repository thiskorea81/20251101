# -*- coding: utf-8 -*-
from fastapi import FastAPI
import os, sqlite3, pathlib
from .routers_auth import router as auth_router, init_db as init_auth_db
from .routers_uploads import router as upload_router, init_db as init_uploads_db
from fastapi.middleware.cors import CORSMiddleware

BASE = pathlib.Path(__file__).resolve().parent
CORE_DB = str(BASE / "core.db")

def create_app():
    app = FastAPI(title="Teacher Diary API")
    app.include_router(auth_router,    prefix="/auth",   tags=["auth"])
    app.include_router(upload_router,  prefix="/upload", tags=["upload"])

    @app.on_event("startup")
    def _startup():
        with sqlite3.connect(CORE_DB) as c:
            c.execute("PRAGMA foreign_keys=ON")
        init_auth_db(CORE_DB)       # users/password_resets + admin 시드
        init_uploads_db(CORE_DB)    # students/contacts/subjects/clubs/teacher_profile

    return app

app = create_app()
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])