#!/usr/bin/env python3
"""
Train Simulator - Moves trains along routes and updates Valkey with positions
"""

import valkey
import json
import time
import sys
import math
import threading
import uuid
import signal
import atexit
from typing import List, Dict, Tuple

class Train:
    def __init__(self, train_id: str, route_id: str, speed_kmh: float = 100):
        self.train_id = train_id
        self.route_id = route_id
        self.speed_kmh = speed_kmh
        self.speed_deg_per_sec = speed_kmh / 111000  # Rough conversion: 1 degree ≈ 111km

        # Position tracking
        self.current_segment = 0
        self.segment_progress = 0.0  # 0.0 to 1.0 along current segment
        self.lat = 0.0
        self.lon = 0.0

        # Route data
        self.route_segments = []
        self.total_segments = 0

        # Status
        self.running = False
        self.at_station = False
        self.current_station = None

        # Station stop timing
        self.station_stop_time = 5.0  # seconds to stop at each station
        self.station_arrival_time = None
        self.is_stopped_at_station = False

    def load_route(self, client):
        """Load route segments from Valkey"""
        try:
            # Get route metadata
            route_data = client.hgetall(f"route:{self.route_id}")
            if not route_data:
                raise Exception(f"Route {self.route_id} not found")

            self.total_segments = int(route_data.get('segment_count', 0))

            # Load all segments
            for i in range(self.total_segments):
                segment_data = client.hgetall(f"route:{self.route_id}:segment:{i}")
                if segment_data:
                    segment_data['from_coords'] = json.loads(segment_data['from_coords'])
                    segment_data['to_coords'] = json.loads(segment_data['to_coords'])
                    segment_data['distance'] = float(segment_data['distance'])
                    self.route_segments.append(segment_data)

            # Set initial position to start of first segment
            if self.route_segments:
                first_segment = self.route_segments[0]
                self.lon, self.lat = first_segment['from_coords']
                self.current_station = first_segment['from_station']
                self.at_station = True
                self.station_arrival_time = time.time()
                self.is_stopped_at_station = True

            print(f"Train {self.train_id} loaded route with {len(self.route_segments)} segments")

        except Exception as e:
            print(f"Error loading route for train {self.train_id}: {e}")
            sys.exit(1)

    def calculate_position(self):
        """Calculate current position based on segment progress"""
        if not self.route_segments or self.current_segment >= len(self.route_segments):
            return

        segment = self.route_segments[self.current_segment]
        from_coords = segment['from_coords']
        to_coords = segment['to_coords']

        # Linear interpolation between from and to coordinates
        self.lon = from_coords[0] + (to_coords[0] - from_coords[0]) * self.segment_progress
        self.lat = from_coords[1] + (to_coords[1] - from_coords[1]) * self.segment_progress

        # Check if at station
        if self.segment_progress <= 0.01:  # Near start of segment
            if not self.at_station:
                # Just arrived at station
                self.at_station = True
                self.current_station = segment['from_station']
                self.station_arrival_time = time.time()
                self.is_stopped_at_station = True
            else:
                self.current_station = segment['from_station']
        elif self.segment_progress >= 0.99:  # Near end of segment
            if not self.at_station:
                # Just arrived at station
                self.at_station = True
                self.current_station = segment['to_station']
                self.station_arrival_time = time.time()
                self.is_stopped_at_station = True
            else:
                self.current_station = segment['to_station']
        else:
            self.at_station = False
            self.current_station = None
            self.is_stopped_at_station = False

    def move(self, time_delta: float):
        """Move train along route"""
        if not self.route_segments or not self.running:
            return

        if self.current_segment >= len(self.route_segments):
            # Loop back to start
            self.current_segment = 0
            self.segment_progress = 0.0

        # Check if we're stopped at a station
        if self.is_stopped_at_station and self.station_arrival_time:
            time_at_station = time.time() - self.station_arrival_time
            if time_at_station < self.station_stop_time:
                # Still waiting at station, don't move
                return
            else:
                # Time to leave station
                self.is_stopped_at_station = False
                self.station_arrival_time = None

        current_seg = self.route_segments[self.current_segment]
        segment_distance = current_seg['distance']

        # Calculate how much to move along this segment
        distance_to_move = self.speed_deg_per_sec * time_delta
        progress_to_move = distance_to_move / segment_distance if segment_distance > 0 else 0

        self.segment_progress += progress_to_move

        # Check if we've completed this segment
        if self.segment_progress >= 1.0:
            # Move to next segment
            self.segment_progress = 0.0
            self.current_segment = (self.current_segment + 1) % len(self.route_segments)

        self.calculate_position()

    def update_valkey(self, client):
        """Update train position in Valkey and publish to pub/sub"""
        train_data = {
            'train_id': self.train_id,
            'route_id': self.route_id,
            'lat': str(self.lat),
            'lon': str(self.lon),
            'speed_kmh': str(self.speed_kmh),
            'current_segment': str(self.current_segment),
            'segment_progress': str(self.segment_progress),
            'at_station': str(self.at_station).lower(),
            'current_station': self.current_station or '',
            'last_update': str(int(time.time()))
        }

        # Store train data in hash (for API fallback)
        client.hset(f"train:{self.train_id}", mapping=train_data)

        # Add to active trains set
        client.sadd("trains:active", self.train_id)

        # Set expiration (in case simulator crashes)
        client.expire(f"train:{self.train_id}", 30)

        # Publish position update to pub/sub channel (convert back to proper types for JSON)
        json_data = {
            'train_id': self.train_id,
            'route_id': self.route_id,
            'lat': self.lat,
            'lon': self.lon,
            'speed_kmh': self.speed_kmh,
            'current_segment': self.current_segment,
            'segment_progress': self.segment_progress,
            'at_station': self.at_station,
            'current_station': self.current_station or '',
            'last_update': int(time.time())
        }
        client.publish('train:positions', json.dumps(json_data))

def connect_to_valkey(host='localhost', port=6379, db=0):
    """Connect to Valkey server"""
    try:
        client = valkey.Valkey(host=host, port=port, db=db, decode_responses=True)
        client.ping()
        print(f"Connected to Valkey at {host}:{port}")
        return client
    except Exception as e:
        print(f"Failed to connect to Valkey: {e}")
        sys.exit(1)

def simulate_train(train_id: str, route_id: str, speed_kmh: float = 100, update_interval: float = 0.01):
    """Simulate a single train"""
    client = connect_to_valkey()
    train = Train(train_id, route_id, speed_kmh)

    # Load route
    train.load_route(client)

    # Start simulation
    train.running = True
    print(f"Starting simulation for train {train_id} on route {route_id}")
    print(f"Speed: {speed_kmh} km/h, Update interval: {update_interval}s")
    print("Press Ctrl+C to stop...")

    try:
        last_time = time.time()

        while train.running:
            current_time = time.time()
            time_delta = current_time - last_time
            last_time = current_time

            # Move train
            train.move(time_delta)

            # Update Valkey
            train.update_valkey(client)

            # Debug output
            status = f"at {train.current_station}" if train.at_station else "traveling"
            print(f"\rTrain {train_id}: {train.lat:.4f}, {train.lon:.4f} ({status})", end="", flush=True)

            # Wait for next update
            time.sleep(update_interval)

    except KeyboardInterrupt:
        print(f"\nStopping train {train_id}")
        train.running = False

        # Remove from active trains
        client.srem("trains:active", train_id)
        client.delete(f"train:{train_id}")

        print(f"Train {train_id} simulation stopped")

def simulate_train_with_stop(train_id: str, route_id: str, speed_kmh: float, update_interval: float, stop_event: threading.Event):
    """Simulate a single train with stop event support"""
    client = connect_to_valkey()
    train = Train(train_id, route_id, speed_kmh)

    try:
        # Load route
        train.load_route(client)

        # Start simulation
        train.running = True
        last_time = time.time()

        while train.running and not stop_event.is_set():
            current_time = time.time()
            time_delta = current_time - last_time
            last_time = current_time

            # Move train
            train.move(time_delta)

            # Update Valkey
            train.update_valkey(client)

            # Debug output (less verbose for multi-train)
            if time.time() % 5 < update_interval:  # Print every ~5 seconds
                status = f"at {train.current_station}" if train.at_station else "traveling"
                print(f"Train {train_id[:8]}: {status}")

            # Wait for next update or stop event
            if stop_event.wait(timeout=update_interval):
                break

    except Exception as e:
        print(f"Error in train {train_id}: {e}")
    finally:
        # Clean up this specific train
        train.running = False
        try:
            client.srem("trains:active", train_id)
            client.delete(f"train:{train_id}")
        except Exception as e:
            print(f"Error cleaning up train {train_id}: {e}")

def get_all_routes(client):
    """Get all available routes from Valkey"""
    try:
        route_ids = client.smembers("routes:all")
        routes = []

        for route_id in route_ids:
            route_data = client.hgetall(f"route:{route_id}")
            if route_data:
                routes.append({
                    'id': route_id,
                    'name': route_data.get('name', route_id)
                })

        return routes
    except Exception as e:
        print(f"Error getting routes: {e}")
        return []

# Global variables for cleanup
active_train_ids = []
cleanup_client = None
stop_event = threading.Event()

def cleanup_all_trains():
    """Clean up all active trains"""
    global active_train_ids, cleanup_client
    if cleanup_client and active_train_ids:
        print(f"\n🧹 Cleaning up {len(active_train_ids)} trains...")
        for train_id in active_train_ids:
            try:
                cleanup_client.srem("trains:active", train_id)
                cleanup_client.delete(f"train:{train_id}")
            except Exception as e:
                print(f"Error cleaning up train {train_id}: {e}")
        active_train_ids.clear()
        print("All trains cleaned up.")

def signal_handler(signum, frame):
    """Handle interrupt signals"""
    print(f"\n🛑 Received signal {signum}, stopping all trains...")
    stop_event.set()
    cleanup_all_trains()
    sys.exit(0)

def simulate_multiple_trains():
    """Simulate one train per route automatically"""
    global active_train_ids, cleanup_client, stop_event

    client = connect_to_valkey()
    cleanup_client = client

    # Get all available routes
    routes = get_all_routes(client)

    if not routes:
        print("❌ No routes found. Please run generate_routes.py first.")
        sys.exit(1)

    print("🚂 Multi-Train Simulator")
    print("=" * 40)
    print(f"Found {len(routes)} routes:")

    # Set up signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    atexit.register(cleanup_all_trains)

    threads = []
    stop_event.clear()

    for i, route in enumerate(routes):
        train_id = str(uuid.uuid4())
        active_train_ids.append(train_id)
        speed_kmh = 50000

        print(f"  {train_id}: {route['name']} ({speed_kmh} km/h)")

        # Create thread for each train
        thread = threading.Thread(
            target=simulate_train_with_stop,
            args=(train_id, route['id'], speed_kmh, 0.01, stop_event),
            daemon=False  # Changed to False so cleanup works properly
        )
        threads.append(thread)
        thread.start()

    print("\n🚀 All trains started!")
    print("Press Ctrl+C to stop all trains...")

    try:
        # Keep main thread alive and monitor stop event
        while not stop_event.is_set():
            time.sleep(0.1)
    except KeyboardInterrupt:
        print("\n🛑 Stopping all trains...")
        stop_event.set()

    # Wait for all threads to finish
    for thread in threads:
        thread.join(timeout=2)

    cleanup_all_trains()

def main():
    """Main function"""
    if len(sys.argv) == 1:
        # No arguments - run multi-train mode
        simulate_multiple_trains()
    else:
        # Arguments provided - run single train mode
        if len(sys.argv) < 2:
            print("Usage:")
            print("  python train_simulator.py                    # Auto-spawn trains on all routes")
            print("  python train_simulator.py <train_id> [route_id] [speed_kmh]  # Single train")
            print("Example: python train_simulator.py train_001 main_australian_route 120")
            sys.exit(1)

        train_id = sys.argv[1]
        route_id = sys.argv[2] if len(sys.argv) > 2 else "main_australian_route"
        speed_kmh = float(sys.argv[3]) if len(sys.argv) > 3 else 100

        print("🚂 Single Train Simulator")
        print("=" * 40)

        simulate_train(train_id, route_id, speed_kmh)

if __name__ == "__main__":
    main()