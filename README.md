# Trello Strands Agent

A [Strands Agents](https://strandsagents.com) agent that reads cards from a Trello board, performs work on them, and writes results back to the same board.

## How it works

1. The agent reads all cards from a configured **input list** on your Trello board.
2. It processes each card using Nova Lite via Amazon Bedrock.
3. It creates result cards in a configured **output list** on the same board.

## Setup

### 1. Install dependencies

```bash
cd trello_agent
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure Trello credentials

Go to [https://trello.com/app-key](https://trello.com/app-key) to get your API key, then generate a token on the same page.

```bash
cp .env.example .env
# Edit .env with your values
```

| Variable | Description |
|---|---|
| `TRELLO_API_KEY` | Your Trello API key |
| `TRELLO_TOKEN` | Your Trello token |
| `TRELLO_BOARD_NAME` | Name of the board to work with |
| `TRELLO_INPUT_LIST` | List name to read cards from |
| `TRELLO_OUTPUT_LIST` | List name to write results to |

### 3. Configure AWS credentials

The agent uses Amazon Bedrock (Nova Lite). You need AWS credentials with Bedrock access:

```bash
aws configure
# or set environment variables:
# AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_DEFAULT_REGION
```

Make sure **Amazon Nova Lite** is enabled in your Bedrock console under Model Access.

### 4. Run the agent

```bash
# From inside trello_agent/
python agent.py

# Or pass a custom task
python agent.py "Summarise each card and write a one-paragraph brief to the Done list"
```

## Project structure

```
trello_agent/
├── agent.py          # Agent definition and entry point
├── trello_tools.py   # Strands @tool functions wrapping the Trello API
├── requirements.txt
├── .env.example
└── __init__.py
```

## Available tools

| Tool | Description |
|---|---|
| `get_cards_from_list` | Read all cards from a list |
| `create_card` | Create a new card on a list |
| `update_card` | Update a card's name or description |
| `move_card_to_list` | Move a card to a different list |
| `list_board_lists` | Discover all lists on a board |

## Upgrading the model

To swap to a more capable model, change `model_id` in `agent.py`:

```python
model = BedrockModel(
    model_id="anthropic.claude-sonnet-4-20250514-v1:0",  # upgrade here
    ...
)
```
