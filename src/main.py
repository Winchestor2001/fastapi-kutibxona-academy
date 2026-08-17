import uvicorn
from fastapi import FastAPI

from src.api.v1 import main_routers

app = FastAPI()

app.include_router(main_routers)

if __name__ == "__main__":
    uvicorn.run("main:app", port=8888, reload=True)
