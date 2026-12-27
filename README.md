# GenRutas

GenRutas is a planning software, powered by different types of artificial intelligence working together, used to design and electrify feeder public transport. A demand forecast (Huawei MindSpore and gradient boosting) estimates how many people will ride each stop, and a multi-objective genetic algorithm (NSGA-II) redesigns routes, timetables and charging for that demand. The pilot case uses real data from the Pumabús at Ciudad Universitaria (UNAM).

## What is in this repository

```text
Genrutas/
├── backend/                  FastAPI API, demand forecast and NSGA-II
│   ├── main.py               API entry point
│   ├── demanda_cu.py         Demand forecast for Ciudad Universitaria
│   ├── demanda_mindspore.py  MindSpore neural network
│   ├── entrenar_mindspore.py Training script (saves a MindSpore checkpoint, ready for ModelArts)
│   ├── alg_nsga2.py          NSGA-II genetic algorithm
│   ├── optimizacion_cu.py    Route design for Ciudad Universitaria
│   ├── operacion_cu.py       Daily plan, energy, solar charging and CO2
│   ├── datos/cu/             Public data already downloaded (Metro, OpenStreetMap, weather)
│   └── prueba_una_semana/    One-week forecast test on 162 Metro stations (has its own README)
├── frontend/                 Web app in React, Leaflet and Vite
├── deploy/huawei/            Step-by-step guide to run GenRutas on Huawei Cloud
└── docker-compose.huawei.yml
```

## Run it on your computer

You need **Python 3.11** and **Node.js 20 or newer**. Python 3.11 works for everything, including MindSpore.

### 1. Backend (terminal 1)

```bash
cd backend
python3.11 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload
```

The API runs at http://localhost:8000. Check it at http://localhost:8000/health.

If you do not have Python 3.11, [uv](https://docs.astral.sh/uv/) installs it for you:

```bash
cd backend
uv venv -p 3.11 .venv
source .venv/bin/activate
uv pip install -r requirements.txt
uvicorn main:app --reload
```

### 2. Frontend (terminal 2)

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

Open http://localhost:3000. The first load takes a few seconds while the forecast model trains.

`.env.local` is never uploaded to GitHub. The `GEMINI_API_KEY` line is only for the AI assistant tab; the rest of the app works without it.

### 3. Optional: use the MindSpore model

By default the backend uses gradient boosting (scikit-learn). To use the Huawei MindSpore network, or the average of both models:

```bash
cd backend
source .venv/bin/activate
pip install -r requirements-huawei.txt
GENRUTAS_MOTOR=ensamble uvicorn main:app --reload    # average of both (default on Huawei Cloud)
GENRUTAS_MOTOR=mindspore uvicorn main:app --reload   # MindSpore only
```

MindSpore 2.11 has wheels for Python 3.10–3.12 on Mac (Apple Silicon) and for Python 3.9–3.11 on Linux. If MindSpore is not installed, the backend falls back to gradient boosting by itself. In the app, the tab **Model and sources** shows which model is running.

## Run it on Huawei Cloud

Follow [deploy/huawei/README.md](deploy/huawei/README.md). In short, on an ECS server with Docker:

```bash
git clone -b dev https://github.com/mi-brito/Genrutas.git
cd Genrutas
docker compose -f docker-compose.huawei.yml up -d --build
```

The app is served on port 80 with the MindSpore + gradient boosting model.

## The one-week test

`backend/prueba_una_semana/` tests whether one week of counts at a stop the model never saw is enough to forecast the rest of the year. With one week of data, the model's daily error is 12.0% against 14.8% for a weekday average, and it wins at 98% of 162 Metro stations. Its README explains how to download the public data and run it.
