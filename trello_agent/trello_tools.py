"""
Trello tools for the Strands agent.
Each function is decorated with @tool so the agent can call them directly.
"""

import os
from typing import Optional
from trello import TrelloClient
from strands import tool


def _get_client() -> TrelloClient:
    """Create and return an authenticated Trello client."""
    api_key = os.environ["TRELLO_API_KEY"]
    token = os.environ["TRELLO_TOKEN"]
    return TrelloClient(api_key=api_key, token=token)


def _get_board(client: TrelloClient, board_name: str):
    """Find a board by name (case-insensitive)."""
    boards = client.list_boards()
    for board in boards:
        if board.name.lower() == board_name.lower():
            return board
    available = [b.name for b in boards]
    raise ValueError(f"Board '{board_name}' not found. Available boards: {available}")


def _get_list(board, list_name: str):
    """Find a list on a board by name (case-insensitive)."""
    lists = board.list_lists()
    for lst in lists:
        if lst.name.lower() == list_name.lower():
            return lst
    available = [l.name for l in lists]
    raise ValueError(f"List '{list_name}' not found on board '{board.name}'. Available lists: {available}")


@tool
def get_cards_from_list(board_name: str, list_name: str) -> list[dict]:
    """
    Read all cards from a specific list on a Trello board.

    Args:
        board_name: The name of the Trello board.
        list_name: The name of the list to read cards from.

    Returns:
        A list of dicts, each with 'id', 'name', and 'description' keys.
    """
    client = _get_client()
    board = _get_board(client, board_name)
    lst = _get_list(board, list_name)
    cards = lst.list_cards()
    return [
        {
            "id": card.id,
            "name": card.name,
            "description": card.description or "",
        }
        for card in cards
    ]


@tool
def create_card(board_name: str, list_name: str, card_name: str, card_description: str = "") -> dict:
    """
    Create a new card on a specific list of a Trello board.

    Args:
        board_name: The name of the Trello board.
        list_name: The name of the list to add the card to.
        card_name: The title of the new card.
        card_description: Optional description / body text for the card.

    Returns:
        A dict with 'id', 'name', and 'description' of the created card.
    """
    client = _get_client()
    board = _get_board(client, board_name)
    lst = _get_list(board, list_name)
    card = lst.add_card(name=card_name, desc=card_description)
    return {
        "id": card.id,
        "name": card.name,
        "description": card.description or "",
    }


@tool
def update_card(card_id: str, new_name: Optional[str] = None, new_description: Optional[str] = None) -> dict:
    """
    Update the name and/or description of an existing Trello card.

    Args:
        card_id: The ID of the card to update.
        new_name: Optional new title for the card.
        new_description: Optional new description for the card.

    Returns:
        A dict with the updated 'id', 'name', and 'description'.
    """
    client = _get_client()
    card = client.get_card(card_id)
    if new_name:
        card.set_name(new_name)
    if new_description is not None:
        card.set_description(new_description)
    return {
        "id": card.id,
        "name": card.name,
        "description": card.description or "",
    }


@tool
def move_card_to_list(card_id: str, board_name: str, target_list_name: str) -> dict:
    """
    Move an existing card to a different list on the same board.

    Args:
        card_id: The ID of the card to move.
        board_name: The name of the board containing the target list.
        target_list_name: The name of the list to move the card to.

    Returns:
        A dict confirming the move with 'id', 'name', 'moved_to_list', and 'success'.
    """
    client = _get_client()
    board = _get_board(client, board_name)
    target_list = _get_list(board, target_list_name)
    card = client.get_card(card_id)
    card.change_list(target_list.id)
    # Re-fetch the card to confirm the list change took effect
    updated_card = client.get_card(card_id)
    success = updated_card.list_id == target_list.id
    return {
        "id": updated_card.id,
        "name": updated_card.name,
        "moved_to_list": target_list_name,
        "success": success,
    }


@tool
def set_card_description(card_id: str, description: str) -> dict:
    """
    Replace the description of an existing Trello card.
    Use this to write a list of options or ideas onto a card for human review.

    Args:
        card_id: The ID of the card to update.
        description: The new description text (supports Markdown).

    Returns:
        A dict with 'id', 'name', and 'description' of the updated card.
    """
    client = _get_client()
    card = client.get_card(card_id)
    card.set_description(description)
    return {
        "id": card.id,
        "name": card.name,
        "description": card.description or "",
    }


@tool
def get_card_checklists(card_id: str) -> list[dict]:
    """
    Get all checklists on a Trello card, including which items are checked.
    Use this to read which options the human has ticked for follow-up work.

    Args:
        card_id: The ID of the card.

    Returns:
        A list of checklists, each with 'name' and 'items'.
        Each item has 'name' and 'checked' (bool).
    """
    client = _get_client()
    card = client.get_card(card_id)
    result = []
    for checklist in card.checklists:
        result.append({
            "name": checklist.name,
            "items": [
                {"name": item["name"], "checked": item["state"] == "complete"}
                for item in checklist.items
            ],
        })
    return result


@tool
def add_checklist_to_card(card_id: str, checklist_name: str, items: list[str]) -> dict:
    """
    Add a checklist to a Trello card with a list of items.
    Use this to present options or ideas for the human to tick.

    Args:
        card_id: The ID of the card.
        checklist_name: The title of the checklist (e.g. "Options").
        items: A list of option strings to add as checklist items.

    Returns:
        A dict with 'card_id', 'checklist_name', and 'items' added.
    """
    client = _get_client()
    card = client.get_card(card_id)
    checklist = card.add_checklist(checklist_name, items)
    return {
        "card_id": card_id,
        "checklist_name": checklist.name,
        "items": items,
    }


@tool
def add_label_to_card(card_id: str, board_name: str, label_name: str, label_color: str = "green") -> dict:
    """
    Add a label to a Trello card, creating the label on the board if it doesn't exist.

    Args:
        card_id: The ID of the card.
        board_name: The name of the board (needed to look up or create the label).
        label_name: The name of the label to add (e.g. "Fact Checked").
        label_color: The colour of the label if it needs to be created
                     (e.g. "green", "yellow", "red", "blue", "orange", "purple").

    Returns:
        A dict with 'card_id' and 'label_name' confirming the label was added.
    """
    client = _get_client()
    board = _get_board(client, board_name)

    # Find existing label on the board by name (case-insensitive)
    existing_label = None
    for label in board.get_labels():
        if label.name and label.name.lower() == label_name.lower():
            existing_label = label
            break

    # Create the label if it doesn't exist
    if existing_label is None:
        existing_label = board.add_label(label_name, label_color)

    card = client.get_card(card_id)
    card.add_label(existing_label)
    return {"card_id": card_id, "label_name": label_name}


@tool
def add_comment_to_card(card_id: str, comment: str) -> dict:
    """
    Add a comment to an existing Trello card.

    Args:
        card_id: The ID of the card to comment on.
        comment: The text of the comment to add.

    Returns:
        A dict with 'card_id' and 'comment' confirming the comment was added.
    """
    client = _get_client()
    card = client.get_card(card_id)
    card.comment(comment)
    return {"card_id": card_id, "comment": comment}


@tool
def list_board_lists(board_name: str) -> list[str]:
    """
    List all list names on a Trello board. Useful for discovering available lists.

    Args:
        board_name: The name of the Trello board.

    Returns:
        A list of list names on the board.
    """
    client = _get_client()
    board = _get_board(client, board_name)
    return [lst.name for lst in board.list_lists()]
