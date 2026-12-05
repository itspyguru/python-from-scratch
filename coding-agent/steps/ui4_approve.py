"""Beat: the approval menu. Arrow keys or 1/2/3, Enter to choose. Nothing reaches your files without this."""
from prompt_toolkit.shortcuts import choice
from prompt_toolkit.styles import Style

pick = choice("Apply this edit to kirana/coupons.py?", options=[
    ("yes", "Yes"), ("always", "Yes, and don't ask again for edits this session"),
    ("no", "No, and tell Kaarigar what to do instead")],
    style=Style.from_dict({"selected-option": "bold #ff9f43", "frame.border": "#ff9f43"}), show_frame=True)
print("you chose:", pick)
