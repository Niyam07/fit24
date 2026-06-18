#!/usr/bin/env python3
"""
Minimal Fitbit server for testing
"""
import os
from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
import uvicorn

app = FastAPI()

@app.get("/fitbit/whoami")
async def fitbit_whoami():
    return {"connected": False, "user_id": None}

@app.get("/fitbit/login")
async def fitbit_login():
    return {"auth_url": "https://www.fitbit.com/oauth2/authorize?response_type=code&client_id=23THVH&redirect_uri=http://localhost:8000/fitbit/callback&scope=activity%20heartrate%20sleep%20profile&state=test"}

@app.api_route("/fitbit/callback", methods=["GET", "POST"])
async def fitbit_callback(request: Request):
    params = request.query_params
    code = params.get("code")
    state = params.get("state")

    print(f"Fitbit callback received - code: {code[:10]}..., state: {state}")

    # Redirect back to frontend
    redirect_url = f"http://127.0.0.1:5173?fitbit_status=success&fitbit_user=test_user"
    return RedirectResponse(redirect_url, status_code=303)

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)