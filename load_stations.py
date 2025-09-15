#!/usr/bin/env python3
"""
Load Australian major city train station data into Valkey
"""

import valkey
import json
import sys

# Major Australian cities with their approximate GPS coordinates
AUSTRALIAN_STATIONS = {
    "sydney": {
        "name": "Sydney Central Station",
        "city": "Sydney",
        "state": "NSW",
        "lat": -33.8830,
        "lon": 151.2065,
        "id": "SYD"
    },
    "melbourne": {
        "name": "Melbourne Central Station",
        "city": "Melbourne",
        "state": "VIC",
        "lat": -37.8105,
        "lon": 144.9631,
        "id": "MEL"
    },
    "brisbane": {
        "name": "Brisbane Central Station",
        "city": "Brisbane",
        "state": "QLD",
        "lat": -27.4659,
        "lon": 153.0281,
        "id": "BNE"
    },
    "perth": {
        "name": "Perth Station",
        "city": "Perth",
        "state": "WA",
        "lat": -31.9505,
        "lon": 115.8605,
        "id": "PER"
    },
    "adelaide": {
        "name": "Adelaide Railway Station",
        "city": "Adelaide",
        "state": "SA",
        "lat": -34.9242,
        "lon": 138.5965,
        "id": "ADL"
    },
    "canberra": {
        "name": "Canberra Railway Station",
        "city": "Canberra",
        "state": "ACT",
        "lat": -35.3075,
        "lon": 149.1244,
        "id": "CBR"
    },
    "hobart": {
        "name": "Hobart Station",
        "city": "Hobart",
        "state": "TAS",
        "lat": -42.8826,
        "lon": 147.3257,
        "id": "HOB"
    },
    "darwin": {
        "name": "Darwin Station",
        "city": "Darwin",
        "state": "NT",
        "lat": -12.4634,
        "lon": 130.8456,
        "id": "DRW"
    },
    "gold_coast": {
        "name": "Gold Coast Station",
        "city": "Gold Coast",
        "state": "QLD",
        "lat": -28.0167,
        "lon": 153.4000,
        "id": "GLD"
    },
    "newcastle": {
        "name": "Newcastle Station",
        "city": "Newcastle",
        "state": "NSW",
        "lat": -32.9267,
        "lon": 151.7789,
        "id": "NEW"
    },
    "wollongong": {
        "name": "Wollongong Station",
        "city": "Wollongong",
        "state": "NSW",
        "lat": -34.4278,
        "lon": 150.8931,
        "id": "WOL"
    },
    "geelong": {
        "name": "Geelong Station",
        "city": "Geelong",
        "state": "VIC",
        "lat": -38.1499,
        "lon": 144.3617,
        "id": "GEE"
    }
}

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

def load_stations(client):
    """Load station data into Valkey"""
    print("Loading Australian station data...")

    # Store individual station data
    for station_key, station_data in AUSTRALIAN_STATIONS.items():
        # Store station data as hash
        station_hash_key = f"station:{station_data['id']}"
        client.hset(station_hash_key, mapping=station_data)

        # Add to stations index
        client.sadd("stations:all", station_data['id'])

        # Add to state index
        state_key = f"stations:state:{station_data['state']}"
        client.sadd(state_key, station_data['id'])

        print(f"Loaded {station_data['name']} ({station_data['id']})")

    # Store station list for easy retrieval
    client.set("stations:count", len(AUSTRALIAN_STATIONS))

    print(f"Successfully loaded {len(AUSTRALIAN_STATIONS)} stations into Valkey")

def verify_data(client):
    """Verify the loaded data"""
    print("\nVerifying loaded data...")

    # Check total count
    count = client.get("stations:count")
    print(f"Total stations: {count}")

    # List all station IDs
    all_stations = client.smembers("stations:all")
    print(f"Station IDs: {sorted(all_stations)}")

    # Show sample station data
    if all_stations:
        sample_id = list(all_stations)[0]
        sample_data = client.hgetall(f"station:{sample_id}")
        print(f"Sample station data for {sample_id}: {sample_data}")

def main():
    """Main function"""
    print("Australian Train Station Loader")
    print("=" * 40)

    # Connect to Valkey
    client = connect_to_valkey()

    # Load station data
    load_stations(client)

    # Verify data
    verify_data(client)

    print("\nStation loading complete!")

if __name__ == "__main__":
    main()