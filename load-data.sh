#!/bin/bash

# Load Data Script
# Runs all Python data loading scripts in the correct order

set -e  # Exit on any error

echo "🚂 Australian Train Station Data Loader"
echo "======================================"

# Check if Valkey is running
echo "📡 Checking Valkey connection..."
if ! docker-compose ps | grep -q "valkey-server.*Up"; then
    echo "❌ Valkey is not running. Please start it first with: docker-compose up -d"
    exit 1
fi

echo "✅ Valkey is running"

# Install Python dependencies if needed
echo "📦 Installing Python dependencies..."
pip install -r requirements.txt

# Load station data
echo "🏪 Loading station data..."
python load_stations.py

# Generate routes
echo "🛤️  Generating routes..."
python generate_routes.py

echo ""
echo "✅ Data loading complete!"
echo ""
echo "Available data:"
echo "  - 12 Australian train stations"
echo "  - 1 circular route connecting all stations"
echo ""
echo "Next steps:"
echo "  1. Start API server: python api_server.py"
echo "  2. Start frontend: cd frontend && npm start"
echo "  3. View at: http://localhost:4000"