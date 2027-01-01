from fastapi import FastAPI

from app.routers.claims import router as claims_router
from app.routers.auth import router as auth_router
from app.web import router as web_router

app = FastAPI()

app.include_router(claims_router)
app.include_router(auth_router)
app.include_router(web_router)

@app.get("/health")
def health():
    return {"status": "ok"}