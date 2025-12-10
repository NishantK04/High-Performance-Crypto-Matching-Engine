from fastapi import FastAPI
from api.routes import router as order_router
from api.websocket_routes import router as ws_router

app = FastAPI(title="GoQuant Matching Engine")

# Include both routers
app.include_router(order_router)
app.include_router(ws_router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
