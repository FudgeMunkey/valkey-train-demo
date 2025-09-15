#!/bin/bash

# Train Route Simulator - One-Click Startup Script
# This script starts all necessary services for the train simulation

echo "🚂 Starting Train Route Simulator..."

# Function to cleanup on exit
cleanup() {
    echo ""
    echo "🛑 Shutting down services..."
    # Kill all background processes started by this script
    jobs -p | xargs -r kill 2>/dev/null
    pkill -f "python.*api_server" 2>/dev/null
    pkill -f "python.*train_simulator" 2>/dev/null
    pkill -f "python.*async_traveller_simulator" 2>/dev/null
    pkill -f "npm start" 2>/dev/null
    # Stop Docker Compose services
    echo "🐳 Stopping Docker services..."
    docker-compose down
    echo "✅ All services stopped"
    exit 0
}

# Setup cleanup on script exit
trap cleanup EXIT INT TERM

# Check if virtual environment exists
if [ ! -d ".venv" ]; then
    echo "❌ Virtual environment not found. Please run setup first:"
    echo "   python -m venv .venv"
    echo "   source .venv/bin/activate"
    echo "   pip install -r requirements.txt"
    exit 1
fi

# Check if node_modules exists for frontend
if [ ! -d "frontend/node_modules" ]; then
    echo "❌ Frontend dependencies not installed. Please run:"
    echo "   cd frontend && npm install"
    exit 1
fi

# Start Docker Compose services
echo "🐳 Starting Docker services..."
docker-compose up -d

# Wait for services to be ready
sleep 5

# Activate virtual environment
source .venv/bin/activate
pip install -r requirements.txt

echo "📊 Loading initial data..."
# Load stations and routes
python load_stations.py
python generate_routes.py

echo "🌐 Starting API server..."
# Start API server in background
python api_server.py &
API_PID=$!

# Wait for API server to start
sleep 3

echo "🚂 Starting train simulator..."
# Start train simulator in background
python train_simulator.py &
TRAIN_PID=$!

echo "👥 Starting traveller simulator (100 travellers)..."
# Start traveller simulator with 100 travellers in background
python async_traveller_simulator.py 100 &
TRAVELLER_PID=$!

echo "🎨 Starting frontend..."
# Start frontend in background
cd frontend
npm start &
FRONTEND_PID=$!
cd ..

echo ""
echo "🎉 All services started successfully!"
echo ""
echo "📍 Open your browser to: http://localhost:3000"
echo ""
echo "🎛️  Services running:"
echo "   • API Server: http://localhost:5000"
echo "   • Frontend: http://localhost:3000"
echo "   • Train Simulator: Running"
echo "   • Traveller Simulator: 100 travellers"
echo ""
echo "Press Ctrl+C to stop all services"

# Wait for all background processes
wait