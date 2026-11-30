
def classify_complaint(description: str):

    text = description.lower()

    rules = [
        ("Safety", "Critical", [
            "fire", "sparking", "electric shock",
            "exposed wire", "short circuit",
            "gas leak", "unsafe", "accident"
        ]),

        ("Infrastructure", "High", [
            "broken", "damaged", "leakage",
            "water leak", "fan not working",
            "light not working", "projector"
        ]),

        ("Cleanliness", "Medium", [
            "garbage", "dirty", "cleaning",
            "toilet", "washroom", "hygiene"
        ]),

        ("Academic", "Medium", [
            "exam", "marks", "attendance",
            "timetable", "class", "assignment",
            "result"
        ]),

        ("Hostel", "Medium", [
            "hostel", "room", "mess",
            "food", "warden", "water supply"
        ]),

        ("IT Support", "Medium", [
            "wifi", "internet", "computer",
            "network", "login", "portal", "printer"
        ])
    ]

    for category, priority, keywords in rules:

        if any(word in text for word in keywords):
            return category, priority

    return "General", "Low"
