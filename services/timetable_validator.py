from database.models import TimetableEntry
def validate_manual_change(entry, day, period, room_id):
    clashes=TimetableEntry.query.filter(TimetableEntry.timetable_id==entry.timetable_id,
        TimetableEntry.id!=entry.id, TimetableEntry.day==day, TimetableEntry.period==period).all()
    for other in clashes:
        if other.faculty_id==entry.faculty_id: return False, "Faculty is already booked."
        if other.class_id==entry.class_id: return False, "This section already has a class."
        if other.classroom_id==room_id: return False, "Room is already booked."
    return True, "No hard-constraint conflict found."
