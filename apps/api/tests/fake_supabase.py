"""A tiny stand-in for Supabase Auth, for running the stack WITHOUT Docker.

Implements just what this project uses: admin create/list/update user,
password sign-in and refresh. Passwords are kept in plain text in
auth.users.encrypted_password, so this is for local testing only.

    uvicorn tests.fake_supabase:app --port 54321
"""
import os
import time
from uuid import uuid4

import asyncpg
import jwt
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

DSN = os.environ["DATABASE_URL"].replace("postgresql+asyncpg", "postgresql")
SECRET = os.environ["SUPABASE_JWT_SECRET"]
app = FastAPI()


async def db():
    return await asyncpg.connect(DSN)


def session_for(uid, email):
    now = int(time.time())
    token = jwt.encode(
        {"sub": str(uid), "email": email, "aud": "authenticated", "role": "authenticated",
         "iat": now, "exp": now + 3600},
        SECRET, algorithm="HS256",
    )
    return {
        "access_token": token, "token_type": "bearer", "expires_in": 3600, "expires_at": now + 3600,
        "refresh_token": f"r-{uid}",
        "user": {"id": str(uid), "email": email, "aud": "authenticated", "role": "authenticated",
                 "app_metadata": {}, "user_metadata": {}, "created_at": "2026-01-01T00:00:00Z"},
    }


@app.post("/auth/v1/admin/users")
async def create(req: Request):
    body = await req.json()
    c = await db()
    try:
        if await c.fetchval("select 1 from auth.users where lower(email)=lower($1)", body["email"]):
            raise HTTPException(422, "A user with this email address has already been registered")
        uid = uuid4()
        await c.execute(
            "insert into auth.users (id,email,aud,role,encrypted_password) values ($1,$2,'authenticated','authenticated',$3)",
            uid, body["email"], body.get("password"))
    finally:
        await c.close()
    return {"id": str(uid), "email": body["email"]}


@app.get("/auth/v1/admin/users")
async def list_users():
    c = await db()
    try:
        rows = await c.fetch("select id,email from auth.users")
    finally:
        await c.close()
    return {"users": [{"id": str(r["id"]), "email": r["email"]} for r in rows]}


@app.put("/auth/v1/admin/users/{uid}")
async def update(uid: str, req: Request):
    body = await req.json()
    c = await db()
    try:
        await c.execute("update auth.users set encrypted_password=$1 where id=$2::uuid", body.get("password"), uid)
    finally:
        await c.close()
    return {"id": uid}


@app.post("/auth/v1/token")
async def token(req: Request, grant_type: str = "password"):
    body = await req.json()
    c = await db()
    try:
        if grant_type == "refresh_token":
            uid = body["refresh_token"][2:]
            row = await c.fetchrow("select id,email from auth.users where id=$1::uuid", uid)
        else:
            row = await c.fetchrow(
                "select id,email from auth.users where lower(email)=lower($1) and encrypted_password=$2",
                body.get("email"), body.get("password"))
    finally:
        await c.close()
    if row is None:
        return JSONResponse(status_code=400, content={"error": "invalid_grant", "error_description": "Invalid login credentials", "msg": "Invalid login credentials"})
    return session_for(row["id"], row["email"])


@app.post("/auth/v1/logout")
async def logout():
    return {}


@app.get("/auth/v1/.well-known/jwks.json")
async def jwks():
    return {"keys": []}
