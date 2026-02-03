# Gyde Voice AI Agent - POC

A Voice AI agent for cross-selling dental/vision insurance to existing ACA health insurance clients. This is the AI Conversation Layer from the full architecture, with PostgreSQL for data persistence.

## Demo Samples

- **Example Script**: [`examples/sample_conversation.txt`](examples/sample_conversation.txt) - Full conversation transcript
- **Audio Sample**: [`examples/agent_audio_sample.m4a`](examples/agent_audio_sample.m4a) - Agent voice demo

## Quick Start

### 1. Configure environment

Copy `.env.example` to `.env` and add your Anthropic API key:

```bash
cp .env.example .env
# Edit .env and set ANTHROPIC_API_KEY=your-api-key-here
```

### 2a. Text Mode (Docker)

Docker runs in text mode only - you type responses instead of speaking.

```bash
# Build and start (creates tables, seeds data, starts agent)
docker compose up --build

# Type your responses when prompted
```

### 2b. Speech Mode (Local)

Speech mode requires local execution to access your microphone and speakers.

```bash
# Start just the database in Docker
docker compose up postgres -d

# Install Python dependencies
pip install -r requirements.txt

# Create tables and seed data
python -c "from src.db import init_db; init_db()"
python scripts/seed.py

# Run in speech mode (uses your mic and speakers)
python demo.py --client C001
```

## Docker Commands

### Run with a specific client

Each client has different coverage, useful for testing different conversations:

```bash
CLIENT_ID=C002 docker compose up conversation-worker
```

### View the database

```bash
docker exec -it gyde-postgres psql -U gyde -d gyde

# Example queries:
SELECT * FROM clients;
SELECT * FROM appointments;
SELECT * FROM call_outcomes;
```

### Reseed the database

```bash
# Clear and reseed
docker exec -it gyde-conversation-worker python scripts/seed.py --force

# Just clear data (appointments, opt-outs, call outcomes)
docker exec -it gyde-conversation-worker python scripts/seed.py --clear
```

### Stop services

```bash
docker compose down
```

## Database Schema

| Table | Description |
|-------|-------------|
| `clients` | Name, phone, DOB, address, current health plan, household, assigned broker |
| `brokers` | Name, phone, email, calendar ID, agency info |
| `products` | Dental/vision plans - benefits, price ranges |
| `appointments` | Booked meetings - client, broker, datetime, status |
| `opt_outs` | Clients who requested no further contact |
| `call_outcomes` | Outcome, duration, notes per call |
| `broker_availability` | Available appointment slots |

## Tool Operations

The Conversation Worker executes tool calls on behalf of the LLM. All database operations go through the worker's connection pool to PostgreSQL - the LLM never accesses the database directly.

### Read Operations

| Tool | Description |
|------|-------------|
| `get_client_profile` | Fetched once at call start and cached for session |
| `get_product_info` | Plan details and benefits |
| `get_price_estimate` | Ballpark costs (ranges, not exact quotes) |
| `check_broker_availability` | Open appointment slots from database |

### Write Operations

| Tool | Description |
|------|-------------|
| `book_appointment` | Insert to appointments table, return confirmation |
| `record_opt_out` | Update client consent status and log reason |
| `update_call_outcome` | Written at call end with disposition and notes |

## Test Clients

| ID | Name | Dental | Vision | Broker |
|----|------|--------|--------|--------|
| C001 | Maria Garcia | No | No | Sarah Mitchell |
| C002 | James Wilson | Yes | No | Sarah Mitchell |
| C003 | Sarah Chen | No | No | Michael Torres |
| C004 | Robert Johnson | No | Yes | Michael Torres |

## LLM Prompt Architecture

The prompt is structured in 5 layers:

1. **System Prompt** - Persona, compliance rules, response format
2. **Tool Definitions** - Product info, scheduling, opt-out
3. **Client Context** - Name, plan, household, broker, missing products
4. **Conversation History** - Previous messages
5. **Current Message** - User's latest input

## Compliance Rules

The system prompt enforces:
- **Pricing**: Never guarantee specific prices, use ranges
- **Coverage**: Never guarantee coverage, use qualifiers
- **Enrollment**: Never claim enrollment, only schedule consultations
- **Opt-Out**: Immediate compliance with "stop", "remove me" requests
- **Medical**: Never provide medical advice
- **Privacy**: Never share other client information

## Project Structure

```
gyde-takehome/
├── demo.py                # CLI runner
├── docker-compose.yml     # PostgreSQL + Conversation Worker
├── Dockerfile             # Worker container
├── src/
│   ├── agent.py           # Conversation Worker orchestrator
│   ├── llm.py             # Claude integration with 5-layer prompts
│   ├── conversation.py    # Context tracking
│   ├── db/
│   │   ├── connection.py  # Connection pool management
│   │   └── schema.py      # Table creation
│   ├── tools/
│   │   ├── client_data.py # Client profile operations
│   │   ├── products.py    # Product info and pricing
│   │   └── scheduling.py  # Appointments and opt-outs
│   └── voice/
│       ├── tts.py         # Text-to-speech (macOS say command)
│       └── stt.py         # Speech-to-text (Google API)
├── scripts/
│   └── seed.py            # Database seed script
├── examples/
│   ├── sample_conversation.txt  # Example transcript
│   └── agent_audio_sample.m4a   # Voice demo
└── requirements.txt
```

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `ANTHROPIC_API_KEY` | - | Required for LLM |
| `POSTGRES_HOST` | localhost | Database host |
| `POSTGRES_PORT` | 5432 | Database port |
| `POSTGRES_DB` | gyde | Database name |
| `POSTGRES_USER` | gyde | Database user |
| `POSTGRES_PASSWORD` | gyde | Database password |
| `CLIENT_ID` | C001 | Client to call (Docker) |
