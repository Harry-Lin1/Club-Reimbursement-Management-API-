from fastapi import FastAPI

from app.routers.claims import router as claims_router

app = FastAPI()
app.include_router(claims_router)

@app.get("/health")
def health():
    return {"status": "ok"}