from pydantic import BaseModel
from fastapi import FastAPI, HTTPException, Query
from database import (
    get_bridge_statuses,
    get_bridge_history,
    register_push_device,
)
app = FastAPI(title="WellandCanalBridgeStatus API")

class PushTokenRequest(BaseModel):
    expo_push_token: str


@app.get("/")
def root():
    return {"message": "WellandCanalBridgeStatus API is running"}


@app.get("/bridges")
def get_bridges():
    bridges = get_bridge_statuses()

    if not bridges:
        raise HTTPException(
            status_code=503,
            detail="Bridge statuses have not been populated yet."
        )

    return {
        "bridges": bridges
    }


@app.get("/history")
def get_history(
    bridge_id: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
):
    valid_bridge_ids = {
        "lakeshore",
        "carlton",
        "queenston",
        "glendale",
        "highway-20",
    }

    if bridge_id and bridge_id not in valid_bridge_ids:
        raise HTTPException(
            status_code=400,
            detail="Invalid bridge ID."
        )

    history = get_bridge_history(bridge_id, limit)

    return {
        "history": history
    }

@app.post("/devices/register")
def register_device(request: PushTokenRequest):
    if not request.expo_push_token.startswith("ExponentPushToken["):
        raise HTTPException(
            status_code=400,
            detail="Invalid Expo push token."
        )

    device_id = register_push_device(request.expo_push_token)

    return {
        "message": "Device registered successfully",
        "device_id": device_id,
    }