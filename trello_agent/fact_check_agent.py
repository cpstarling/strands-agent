"""
Trello Fact Check Agent

Picks up cards from the Fact Check list, verifies claims using Gemini with
Google Search grounding (separate client call), annotates the card description,
adds a label, and moves the card to Done.

Note: Gemini does not allow GoogleSearch grounding and function calling in the
same request. We therefore use two separate model instances:
  - `search_model`: GeminiModel with GoogleSearch grounding, no Strands tools.
    Used to research and verify claims.
  - `writer_agent`: GeminiModel without grounding, with Strands/Trello tools.
    Used to write results back to Trello.
"""

import os
from dotenv import load_dotenv
from google.genai import types as genai_types
from strands import Agent
from strands.models import GeminiModel

from trello_tools import (
    get_cards_from_list,
    set_card_description,
    add_comment_to_card,
    add_label_to_card,
    move_card_to_list,
)

load_dotenv()

GOOGLE_API_KEY = os.environ["GOOGLE_API_KEY"]
BOARD = os.environ["TRELLO_BOARD_NAME"]
FACT_CHECK_LIST = os.environ["TRELLO_FACT_CHECK_LIST"]
DONE_LIST = os.environ["TRELLO_OUTPUT_LIST"]

# --- Model 1: Google Search grounding (no function calling) ---
search_model = GeminiModel(
    model_id="gemini-2.5-flash",
    client_args={"api_key": GOOGLE_API_KEY},
    gemini_tools=[genai_types.Tool(google_search=genai_types.GoogleSearch())],
)
search_agent = Agent(
    model=search_model,
    system_prompt=(
        "You are a fact-checking researcher. When given a piece of content, "
        "identify every distinct factual claim and use Google Search to verify each one. "
        "For each claim output one of:\n"
        "  ✅ VERIFIED — supported by a reliable source (include URL)\n"
        "  ❌ NOT TRUE — contradicted by a reliable source (include URL)\n"
        "  ⚠️ UNABLE TO VERIFY — insufficient evidence found\n"
        "Return the full original text with annotations added inline after each claim.\n\n"
        "At the end of your response include two clearly labelled sections:\n"
        "SUMMARY: e.g. '2 verified, 1 not true, 0 unable to verify'\n"
        "SOURCES:\n"
        "- [Title or description of source](URL)\n"
        "- [Title or description of source](URL)\n"
        "List every source URL you used. If a claim could not be verified, note that too."
    ),
    tools=[],  # no Strands tools — grounding only
)

# --- Model 2: Trello writer (function calling, no grounding) ---
writer_model = GeminiModel(
    model_id="gemini-2.5-flash",
    client_args={"api_key": GOOGLE_API_KEY},
)
writer_agent = Agent(
    model=writer_model,
    system_prompt=(
        "You are a Trello update agent. You will be given a card ID, annotated content, "
        "a summary, and a list of sources. Use the provided tools to:\n"
        "1) Update the card description with the annotated content (set_card_description).\n"
        "2) Add a comment with the summary line followed by the full sources list (add_comment_to_card).\n"
        "3) Add the 'Fact Checked' label with color green (add_label_to_card).\n"
        "4) Move the card to the Done list (move_card_to_list).\n"
        "The comment should look like:\n"
        "  Fact check complete: 2 verified, 0 not true, 1 unable to verify\n\n"
        "  Sources:\n"
        "  - [Source title](URL)\n"
        "  - [Source title](URL)"
    ),
    tools=[
        set_card_description,
        add_comment_to_card,
        add_label_to_card,
        move_card_to_list,
    ],
)


def run() -> None:
    load_dotenv(override=True)

    cards = get_cards_from_list(BOARD, FACT_CHECK_LIST)

    if not cards:
        print("No cards in Fact Check list.")
        return

    for card in cards:
        print(f"\nFact-checking: {card['name']}")

        # Step 1: Use search agent to verify claims in the description
        content = card["description"] or card["name"]
        search_result = search_agent(
            f"Fact-check the following content. Identify each claim and verify it using Google Search.\n\n{content}"
        )
        full_response = str(search_result)

        # Parse out SUMMARY and SOURCES sections if present
        annotated = full_response
        summary = "Fact check complete."
        sources = ""

        if "SUMMARY:" in full_response:
            parts = full_response.split("SUMMARY:", 1)
            annotated = parts[0].strip()
            remainder = parts[1].strip()
            if "SOURCES:" in remainder:
                sum_part, src_part = remainder.split("SOURCES:", 1)
                summary = f"Fact check complete: {sum_part.strip()}"
                sources = src_part.strip()
            else:
                summary = f"Fact check complete: {remainder.strip()}"

        comment = summary
        if sources:
            comment += f"\n\nSources:\n{sources}"

        # Step 2: Use writer agent to update Trello
        writer_agent(
            f"Card ID: {card['id']}\n"
            f"Board: {BOARD}\n"
            f"Done list: {DONE_LIST}\n\n"
            f"Annotated description to write:\n{annotated}\n\n"
            f"Comment to add (summary + sources):\n{comment}\n\n"
            f"Then add the 'Fact Checked' label and move the card to '{DONE_LIST}'."
        )

        print(f"Done: {card['name']}")


if __name__ == "__main__":
    run()
