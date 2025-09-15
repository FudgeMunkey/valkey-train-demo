# Australian Train Route Simulator

Real-time train and traveller simulation with 3D visualization of Australian train routes.

## Quick Start Guide

Ideally you can install and run everything needed for the project by running the following script.

```bash
./start.sh
```

If the demo doesn't work, you can watch the video below.

<video width="600" controls>
  <source src="demo.mp4" type="video/mp4">
  Your browser does not support the video tag.
</video>


## Setup

1. **Clone and setup:**
   ```bash
   git clone <your-repo-url>
   cd valkey-demo
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Install frontend:**
   ```bash
   cd frontend
   npm install
   cd ..
   ```

3. **Start Valkey/Redis:**
   ```bash
   # Option 1: Docker Compose (recommended)
   docker-compose up -d

   # Option 2: Local Redis
   redis-server
   # OR
   brew services start redis
   ```

## Run

**Manual way (4 terminals):**
```bash
# Terminal 1: API Server
source .venv/bin/activate
python api_server.py

# Terminal 2: Train Simulator
source .venv/bin/activate
python train_simulator.py

# Terminal 3: Traveller Simulator
source .venv/bin/activate
python async_traveller_simulator.py 100

# Terminal 4: Frontend
cd frontend
npm start
```

Open http://localhost:3000

## Stop

Press Ctrl+C to stop all services.

Stop Docker services: `docker-compose down`