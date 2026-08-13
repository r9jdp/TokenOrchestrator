import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from service import KeyService


service = KeyService()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Start automatic expiry/unblock worker
    cleanup_task = asyncio.create_task(
        service.cleanup_loop()
    )

    yield

    # Stop worker when server shuts down
    cleanup_task.cancel()

    try:
        await cleanup_task
    except asyncio.CancelledError:
        pass


app = FastAPI(
    title="Token Orchestrator",
    description="API Key Management Service",
    lifespan=lifespan,
)


# -----------------------------------------
# 1. Create key
# -----------------------------------------

@app.post("/keys", status_code=201)
async def create_key():
    key_id = await service.create_key()

    return {
        "keyId": key_id
    }


# -----------------------------------------
# 2. Get random available key
# -----------------------------------------

@app.get("/keys")
async def get_available_key():
    key_id = await service.get_available_key()

    if key_id is None:
        return JSONResponse(
            status_code=404,
            content={}
        )

    return {
        "keyId": key_id
    }


# -----------------------------------------
# 3. Get information about one key
# -----------------------------------------

@app.get("/keys/{key_id}")
async def get_key_info(key_id: str):
    key = await service.get_key_info(key_id)

    if key is None:
        return JSONResponse(
            status_code=404,
            content={}
        )

    return key


# -----------------------------------------
# 4. Delete key permanently
# -----------------------------------------

@app.delete("/keys/{key_id}")
async def delete_key(key_id: str):
    deleted = await service.delete_key(key_id)

    if not deleted:
        return JSONResponse(
            status_code=404,
            content={}
        )

    return {}


# -----------------------------------------
# 5. Manually unblock key
# -----------------------------------------

@app.put("/keys/{key_id}")
async def unblock_key(key_id: str):
    success = await service.unblock_key(key_id)

    if not success:
        return JSONResponse(
            status_code=404,
            content={}
        )

    return {}


# -----------------------------------------
# 6. Keep key alive
# -----------------------------------------

@app.put("/keepalive/{key_id}")
async def keep_alive(key_id: str):
    success = await service.keep_alive(key_id)

    if not success:
        return JSONResponse(
            status_code=404,
            content={}
        )

    return {}
    


# POST /keys: Generate new keys.
# Status: 201
# GET /keys: Retrieve an available key for client use.
# Status: 200 / 404 
# Response: { "keyId": "<keyID>" } / {}
# GET /keys/:id: Provide information (e.g., assignment timestamps) about a specific key.
# Status: 200 / 404 
# Response: 
# { 
# "isBlocked" : "<true> / <false>", 
# "blockedAt" : "<blockedTime>", 
# "createdAt" : "<createdTime>" 
# } / {}
# DELETE /keys/:id: Remove a specific key, identified by :id, from the system.
# Status: 200 / 404
# PUT /keys/:id: Unblock a key for further use.
# Status: 200 / 404
# PUT /keepalive/:id: Signal the server to keep the specified key, identified by :id, from being deleted.
# Status: 200 / 404