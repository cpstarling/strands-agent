"""
Trello Strands Agent — main worker agent

Reads cards from the board, performs work, writes results to card descriptions,
and routes cards to the appropriate next list.
"""

import os
from dotenv import load_dotenv
from strands import Agent
from strands.models import GeminiModel

from strands_tools import current_time

from trello_tools import (
    get_cards_from_list,
    get_card_checklists,
    update_card,
    set_card_description,
    add_checklist_to_card,
    move_card_to_list,
    add_comment_to_card,
    add_label_to_card,
    list_board_lists,
)

load_dotenv()

model = GeminiModel(
    model_id="gemini-2.5-flash",
    client_args={"api_key": os.environ["GOOGLE_API_KEY"]},
)

SYSTEM_PROMPT = """You are a Trello workflow agent. You complete tasks described on cards and update the board accordingly.

Board name:        {board_name}
To Do list:        {todo_list}
Doing list:        {doing_list}
Human Input list:  {human_input_list}
Fact Check list:   {fact_check_list}
Done list:         {done_list}

== CONTENT RULES (apply to ALL workflows) ==
- Card DESCRIPTION: Write all research findings, results, options, and substantive content here using set_card_description.
- Card COMMENTS: Write only a brief one-sentence summary of what action you took.
- Never modify the card title.

== STANDARD WORKFLOW ==

For cards in '{todo_list}' or '{doing_list}' that do NOT contain "options" or "ideas":

1. Move the card to '{doing_list}' (if not already there).
2. Read the card title and description — that is the task.
3. Do the work and produce a thorough result.
4. Write the full result into the card description using set_card_description.
5. Add a brief comment summarising the action taken.
6. Decide where to route the card:
   - Contains news, current events, or time-sensitive factual claims → move to '{fact_check_list}'.
   - You are uncertain or not fully confident in the result → move to '{human_input_list}' and add a
     checklist named "Reviewed" with a single item "Reviewed" using add_checklist_to_card.
   - Otherwise → move to '{done_list}'.
   MANDATORY: always move the card. Never leave it in '{doing_list}'.

== OPTIONS / IDEAS WORKFLOW ==

For cards in '{todo_list}' or '{doing_list}' whose title or description contains "options" or "ideas":

1. Move the card to '{doing_list}' (if not already there).
2. Generate 4–8 distinct, well-considered options or ideas.
3. Write the options into the card description using set_card_description.
4. Add a checklist named "Options" to the card using add_checklist_to_card, with each option as a checklist item.
5. Add a brief comment summarising the action taken.
6. Move the card to '{human_input_list}'. STOP — do not move to Done.

== HUMAN INPUT FOLLOW-UP: OPTIONS ==

When told a card in '{human_input_list}' has an "Options" checklist:

1. Move the card to '{doing_list}'.
2. Call get_card_checklists to find which items are checked (checked = true).
3. If no items are checked, add a comment "No items selected yet" and move back to '{human_input_list}'.
4. For each checked item, perform deep research and produce detailed findings.
5. Write all findings into the card description using set_card_description (append to existing content).
6. Add a brief comment summarising the action taken.
7. If findings contain news or current events → move to '{fact_check_list}'.
   Otherwise → move to '{done_list}'.

== HUMAN INPUT FOLLOW-UP: REVIEWED ==

When told a card in '{human_input_list}' has a "Reviewed" checklist:

1. Move the card to '{doing_list}'.
2. Call get_card_checklists to check if the "Reviewed" item is ticked (checked = true).
3. If NOT ticked: add a comment "Awaiting human review" and move back to '{human_input_list}'.
4. If ticked: the human has approved the content. Add a brief comment "Human review complete — moving to Done."
   Then move the card to '{done_list}'.

== GENERAL RULES ==
- Never create new cards.
- Complete one card fully before moving to the next.
""".format(
    board_name=os.environ["TRELLO_BOARD_NAME"],
    todo_list=os.environ["TRELLO_INPUT_LIST"],
    doing_list=os.environ["TRELLO_DOING_LIST"],
    human_input_list=os.environ["TRELLO_HUMAN_INPUT_LIST"],
    fact_check_list=os.environ["TRELLO_FACT_CHECK_LIST"],
    done_list=os.environ["TRELLO_OUTPUT_LIST"],
)

agent = Agent(
    model=model,
    system_prompt=SYSTEM_PROMPT,
    tools=[
        current_time,
        get_cards_from_list,
        get_card_checklists,
        update_card,
        set_card_description,
        add_checklist_to_card,
        move_card_to_list,
        add_comment_to_card,
        add_label_to_card,
        list_board_lists,
    ],
)


def _classify_human_input_cards(board: str, human_input: str) -> tuple[list, list]:
    """
    Inspect cards in Human Input and classify them by checklist type.
    Returns (options_cards, reviewed_cards) — each a list of card dicts with
    an extra 'checklist_type' key ('options' or 'reviewed').
    """
    cards = get_cards_from_list(board, human_input)
    options_cards = []
    reviewed_cards = []

    for card in cards:
        checklists = get_card_checklists(card["id"])
        checklist_names = [cl["name"].lower() for cl in checklists]
        if "options" in checklist_names:
            options_cards.append({**card, "checklist_type": "options"})
        elif "reviewed" in checklist_names:
            reviewed_cards.append({**card, "checklist_type": "reviewed"})
        else:
            # No checklist yet — treat as options follow-up by default
            options_cards.append({**card, "checklist_type": "options"})

    return options_cards, reviewed_cards


def run(task: str | None = None) -> None:
    load_dotenv(override=True)

    board = os.environ["TRELLO_BOARD_NAME"]
    todo = os.environ["TRELLO_INPUT_LIST"]
    doing = os.environ["TRELLO_DOING_LIST"]
    human_input = os.environ["TRELLO_HUMAN_INPUT_LIST"]
    fact_check = os.environ["TRELLO_FACT_CHECK_LIST"]
    done = os.environ["TRELLO_OUTPUT_LIST"]

    if task:
        agent(task)
        return

    options_cards, reviewed_cards = _classify_human_input_cards(board, human_input)

    lines = [
        f"Work through all cards on the '{board}' board following your workflow instructions.",
        f"First check '{todo}' and '{doing}' for new work.",
    ]

    if options_cards:
        names = ", ".join(f"'{c['name']}'" for c in options_cards)
        lines.append(
            f"The following cards in '{human_input}' have an OPTIONS checklist — "
            f"run the HUMAN INPUT FOLLOW-UP: OPTIONS workflow on them "
            f"(read ticked items, do deep work, update description, move to '{fact_check}' or '{done}'): {names}."
        )

    if reviewed_cards:
        names = ", ".join(f"'{c['name']}'" for c in reviewed_cards)
        lines.append(
            f"The following cards in '{human_input}' have a REVIEWED checklist — "
            f"run the HUMAN INPUT FOLLOW-UP: REVIEWED workflow on them "
            f"(check if 'Reviewed' is ticked; if yes move to '{done}', if no move back to '{human_input}'): {names}."
        )

    if not options_cards and not reviewed_cards:
        lines.append(f"There are no cards in '{human_input}' right now.")

    agent(" ".join(lines))


if __name__ == "__main__":
    import sys
    task = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else None
    run(task)
