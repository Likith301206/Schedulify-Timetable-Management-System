from collections import defaultdict
from database.models import TimetableEntry

def check(timetable_id):
    entries = TimetableEntry.query.filter_by(timetable_id=timetable_id).all()
    seen = defaultdict(list)
    conflicts = []
    for entry in entries:
        key = (entry.day, entry.period)
        resources = [
            ("Faculty", entry.faculty_id),
            ("Section", entry.class_id),
            ("Room", entry.classroom_id),
        ]
        for label, resource_id in resources:
            resource_key = (label, resource_id, key)
            if seen[resource_key]:
                conflicts.append(
                    f"{label} double-booking on {entry.day}, period {entry.period}."
                )
            seen[resource_key].append(entry.id)
    return conflicts
