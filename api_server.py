#!/usr/bin/env python3
"""
FastAPI server to serve station data from Valkey to React frontend
"""

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Dict
import valkey
import uvicorn
import json
import asyncio
from collections import deque
import time

app = FastAPI(title="Train Station API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Store active WebSocket connections
websocket_connections: List[WebSocket] = []

# High-performance message batching
message_buffer = deque()
buffer_lock = asyncio.Lock()
MAX_BATCH_SIZE = 100
BATCH_TIMEOUT = 0.016  # ~60fps
last_batch_time = 0

def get_valkey_client():
    """Get Valkey client connection"""
    return valkey.Valkey(host='localhost', port=6379, db=0, decode_responses=True)

@app.get("/api/stations", response_model=List[Dict])
async def get_stations():
    """Get all stations from Valkey"""
    try:
        client = get_valkey_client()

        # Get all station IDs
        station_ids = client.smembers("stations:all")

        stations = []
        for station_id in station_ids:
            station_data = client.hgetall(f"station:{station_id}")
            if station_data:
                # Convert lat/lon to float
                station_data['lat'] = float(station_data['lat'])
                station_data['lon'] = float(station_data['lon'])
                stations.append(station_data)

        return stations

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/routes", response_model=List[Dict])
async def get_routes():
    """Get all routes from Valkey"""
    try:
        client = get_valkey_client()

        # Get all route IDs
        route_ids = client.smembers("routes:all")

        routes = []
        for route_id in route_ids:
            # Get route metadata
            route_data = client.hgetall(f"route:{route_id}")
            if route_data:
                # Get route segments
                segment_count = int(route_data.get('segment_count', 0))
                segments = []

                for i in range(segment_count):
                    segment_data = client.hgetall(f"route:{route_id}:segment:{i}")
                    if segment_data:
                        # Parse JSON coordinates
                        segment_data['from_coords'] = json.loads(segment_data['from_coords'])
                        segment_data['to_coords'] = json.loads(segment_data['to_coords'])
                        segment_data['distance'] = float(segment_data['distance'])
                        segments.append(segment_data)

                route_data['segments'] = segments
                route_data['total_distance'] = float(route_data['total_distance'])
                route_data['segment_count'] = int(route_data['segment_count'])
                routes.append(route_data)

        return routes

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/trains", response_model=List[Dict])
async def get_trains():
    """Get all active trains from Valkey"""
    try:
        client = get_valkey_client()

        # Get all active train IDs
        train_ids = client.smembers("trains:active")

        trains = []
        for train_id in train_ids:
            train_data = client.hgetall(f"train:{train_id}")
            if train_data:
                # Convert numeric fields
                train_data['lat'] = float(train_data['lat'])
                train_data['lon'] = float(train_data['lon'])
                train_data['speed_kmh'] = float(train_data['speed_kmh'])
                train_data['current_segment'] = int(train_data['current_segment'])
                train_data['segment_progress'] = float(train_data['segment_progress'])
                train_data['at_station'] = train_data['at_station'].lower() == 'true'
                train_data['last_update'] = int(train_data['last_update'])
                trains.append(train_data)

        return trains

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/travellers", response_model=List[Dict])
async def get_travellers():
    """Get all active travellers from Valkey"""
    try:
        client = get_valkey_client()

        # Get all active traveller IDs
        traveller_ids = client.smembers("travellers:active")

        travellers = []
        for traveller_id in traveller_ids:
            traveller_data = client.hgetall(f"traveller:{traveller_id}")
            if traveller_data:
                # Convert numeric fields
                traveller_data['lat'] = float(traveller_data['lat'])
                traveller_data['lon'] = float(traveller_data['lon'])
                traveller_data['last_update'] = int(traveller_data['last_update'])
                travellers.append(traveller_data)

        return travellers

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time updates"""
    await websocket.accept()
    websocket_connections.append(websocket)

    try:
        # Keep connection alive and handle any incoming messages
        while True:
            try:
                # Wait for any message (can be ping/pong or subscription requests)
                await asyncio.wait_for(websocket.receive_text(), timeout=30.0)
            except asyncio.TimeoutError:
                # Send ping to keep connection alive
                await websocket.send_text(json.dumps({"type": "ping"}))
    except WebSocketDisconnect:
        websocket_connections.remove(websocket)
    except Exception as e:
        print(f"WebSocket error: {e}")
        if websocket in websocket_connections:
            websocket_connections.remove(websocket)

async def add_message_to_buffer(message: dict):
    """Add message to buffer for batched sending"""
    async with buffer_lock:
        message_buffer.append(message)

        # Check if we should flush the buffer
        current_time = time.time()
        global last_batch_time

        if (len(message_buffer) >= MAX_BATCH_SIZE or
            (current_time - last_batch_time) >= BATCH_TIMEOUT):
            await flush_message_buffer()
            last_batch_time = current_time

async def flush_message_buffer():
    """Flush all buffered messages to WebSocket clients"""
    if not message_buffer or not websocket_connections:
        return

    # Create batch of messages
    messages = list(message_buffer)
    message_buffer.clear()

    # Send all messages in parallel
    disconnected = []
    tasks = []

    for websocket in websocket_connections:
        task = send_messages_to_websocket(websocket, messages, disconnected)
        tasks.append(task)

    # Execute all sends in parallel
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)

    # Remove disconnected websockets
    for ws in disconnected:
        if ws in websocket_connections:
            websocket_connections.remove(ws)

async def send_messages_to_websocket(websocket: WebSocket, messages: list, disconnected: list):
    """Send multiple messages to a single WebSocket"""
    try:
        for message in messages:
            message_str = json.dumps(message)
            await websocket.send_text(message_str)
    except Exception:
        disconnected.append(websocket)

async def broadcast_to_websockets(message: dict):
    """Legacy method - now adds to buffer"""
    await add_message_to_buffer(message)

async def valkey_subscriber_task():
    """High-performance async Valkey subscriber task"""
    import valkey.asyncio as aioredis

    try:
        # Use async Valkey client for better performance
        client = aioredis.from_url("redis://localhost:6379", decode_responses=True)
        pubsub = client.pubsub()
        await pubsub.subscribe('train:positions', 'traveller:positions')

        print("🚀 Async Valkey subscriber started - high-performance mode!")

        async for message in pubsub.listen():
            try:
                if message['type'] == 'message':
                    channel = message['channel']
                    data = json.loads(message['data'])

                    if channel == 'train:positions':
                        ws_message = {
                            'type': 'train_update',
                            'data': data
                        }
                    elif channel == 'traveller:positions':
                        ws_message = {
                            'type': 'traveller_update',
                            'data': data
                        }
                    else:
                        continue

                    # Add to buffer for batched sending
                    await add_message_to_buffer(ws_message)

            except Exception as e:
                print(f"Error processing message: {e}")
                continue

    except Exception as e:
        print(f"Valkey subscriber error: {e}")
    finally:
        try:
            await pubsub.unsubscribe()
            await client.close()
        except Exception:
            pass

async def buffer_flush_task():
    """Background task to flush message buffer periodically"""
    global last_batch_time
    while True:
        try:
            await asyncio.sleep(BATCH_TIMEOUT)
            current_time = time.time()

            async with buffer_lock:
                if (message_buffer and
                    (current_time - last_batch_time) >= BATCH_TIMEOUT):
                    await flush_message_buffer()
                    last_batch_time = current_time
        except Exception as e:
            print(f"Buffer flush error: {e}")
            await asyncio.sleep(1)

async def startup_tasks():
    """Start all background tasks"""
    print("🚀 Starting Valkey subscriber background task - high-performance mode!")
    task1 = asyncio.create_task(valkey_subscriber_task())
    task2 = asyncio.create_task(buffer_flush_task())
    await asyncio.gather(task1, task2, return_exceptions=True)

@app.on_event("startup")
async def startup_event():
    """Start background tasks when FastAPI starts"""
    asyncio.ensure_future(startup_tasks())

@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    try:
        client = get_valkey_client()
        client.ping()
        return {'status': 'healthy', 'valkey': 'connected', 'websockets': len(websocket_connections)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == '__main__':
    print("Starting FastAPI server...")
    print("Endpoints:")
    print("  GET /api/stations - Get all stations")
    print("  GET /api/routes - Get all routes")
    print("  GET /api/trains - Get all active trains")
    print("  GET /api/travellers - Get all active travellers")
    print("  WS /ws - WebSocket for real-time updates")
    print("  GET /api/health - Health check")
    print("  GET /docs - API documentation")

    uvicorn.run("api_server:app", host='0.0.0.0', port=5000, reload=True)