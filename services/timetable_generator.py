from database.models import db, Subject, AcademicClass, Classroom, TimeSlot, Timetable, TimetableEntry, FacultyAvailability
from collections import Counter

def generate(class_id=None):
    classes = AcademicClass.query.filter_by(id=class_id).all() if class_id else AcademicClass.query.all()
    slots = TimeSlot.query.filter_by(is_break=False).order_by(TimeSlot.day, TimeSlot.period).all()
    rooms = Classroom.query.all()
    if not classes or not slots or not rooms:
        return False, "Add at least one class, teaching time slot and classroom before generating."
    slot_keys=[(s.day,s.period) for s in slots]
    if len(slot_keys) != len(set(slot_keys)):
        return False, "Duplicate day/period time slots exist."
    entries=[]
    faculty_busy=set(); room_busy=set(); class_busy=set(); faculty_day=Counter(); faculty_week=Counter()
    for cls in classes:
        subjects=Subject.query.filter_by(department_id=cls.department_id, semester=cls.semester).all()
        tasks=[]
        for sub in subjects:
            tasks += [sub] * max(0, sub.weekly_hours)
        if len(tasks)>len(slots):
            return False, f"{cls.department.name} semester {cls.semester} section {cls.section} needs {len(tasks)} periods but only {len(slots)} are available."
        # Schedule the most constrained subjects first; labs consume adjacent slots.
        tasks.sort(key=lambda x: (x.subject_type != 'Laboratory', -x.weekly_hours))
        for sub in tasks:
            placed=False
            for day,period in slot_keys:
                ck=(cls.id,day,period); fk=(sub.faculty_id,day,period)
                if ck in class_busy or fk in faculty_busy: continue
                av=FacultyAvailability.query.filter_by(faculty_id=sub.faculty_id,day=day,period=period,available=False).first()
                fac=sub.faculty
                if av or faculty_week[sub.faculty_id] >= fac.max_weekly or faculty_day[(sub.faculty_id,day)] >= fac.max_daily: continue
                room=next((r for r in rooms if r.capacity >= cls.student_count and r.room_type.lower()==sub.room_type.lower() and (r.id,day,period) not in room_busy),None)
                if not room and sub.room_type.lower()=='classroom':
                    room=next((r for r in rooms if r.capacity >= cls.student_count and r.room_type.lower() in ('classroom','lecture') and (r.id,day,period) not in room_busy),None)
                if not room: continue
                class_busy.add(ck); faculty_busy.add(fk); room_busy.add((room.id,day,period))
                faculty_week[sub.faculty_id]+=1; faculty_day[(sub.faculty_id,day)]+=1
                entries.append((cls,sub,room,day,period)); placed=True; break
            if not placed:
                return False, f"Could not place {sub.code} for {cls.department.code}-{cls.semester}{cls.section}. Check faculty workload, availability, room type/capacity and time slots."
    timetable=Timetable(title="Generated timetable")
    db.session.add(timetable); db.session.flush()
    for cls,sub,room,day,period in entries:
        db.session.add(TimetableEntry(timetable_id=timetable.id,class_id=cls.id,subject_id=sub.id,faculty_id=sub.faculty_id,classroom_id=room.id,day=day,period=period))
    db.session.commit()
    return True, f"Successfully generated timetable with {len(entries)} scheduled sessions."
