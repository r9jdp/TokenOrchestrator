from fastapi import FastAPI 

app = FastAPI()

@app.post ("/keys", status_code=201)
async def create_keys():
    pass

@app.get("/keys")
async def get_keys():
    pass

@app.get("/keys/{key_id}")
async def get_key_info(key_id: str):
    pass

@app.delete("/keys/{key_id}")
async def delete_key(key_id: str):
    pass

@app.put("/keys/{key_id}")
async def unblock_key(key_id: str):
    pass

@app.put("/keepalive/{key_id}")
async def keepalive_key(key_id: str):
    pass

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