from flask import Flask, render_template, request, redirect, url_for, session, flash, send_file
from config import Config
from database.models import *
from services.timetable_generator import generate
from services.timetable_validator import validate_manual_change
from services.conflict_checker import check
from werkzeug.security import generate_password_hash
from functools import wraps
from io import BytesIO
from reportlab.lib.pagesizes import landscape, A4
from reportlab.pdfgen import canvas
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from datetime import datetime

app=Flask(__name__); app.config.from_object(Config); db.init_app(app)
DAYS=['Monday','Tuesday','Wednesday','Thursday','Friday']
def login_required(fn):
    @wraps(fn)
    def wrapper(*a,**kw):
        if not session.get('admin_id'): return redirect(url_for('login'))
        return fn(*a,**kw)
    return wrapper

def seed():
    if not Admin.query.first():
        a=Admin(username='admin'); a.set_password('admin123'); db.session.add(a)
    if not Department.query.first():
        d1=Department(name='Computer Science',code='CSE'); d2=Department(name='Information Science',code='ISE'); db.session.add_all([d1,d2]); db.session.flush()
        fac=[]
        for i in range(1,9):
            f=Faculty(name=f'Faculty {i}',email=f'faculty{i}@college.edu',department_id=d1.id if i<=4 else d2.id,specialization='Computing',max_weekly=24,max_daily=6); db.session.add(f); fac.append(f)
        db.session.flush()
        for i in range(1,5): db.session.add(Classroom(name=f'Room {i}',room_type='Classroom',capacity=80,building='Main Block'))
        for i in range(1,3): db.session.add(Classroom(name=f'Lab {i}',room_type='Laboratory',capacity=60,building='Lab Block'))
        classes=[]
        for d in [d1,d2]:
            for sec in ['A']: 
                c=AcademicClass(department_id=d.id,semester=4,section=sec,student_count=55); db.session.add(c); classes.append(c)
        db.session.flush()
        for di,d in enumerate([d1,d2]):
            for j in range(5):
                f=fac[di*4+j%4]
                typ='Laboratory' if j==4 else 'Theory'
                db.session.add(Subject(code=f'{d.code}{401+j}',name=['Mathematics','DBMS','Operating Systems','Computer Networks','DBMS Lab'][j],department_id=d.id,semester=4,subject_type=typ,weekly_hours=2 if j==4 else 4,faculty_id=f.id,room_type='Laboratory' if typ=='Laboratory' else 'Classroom'))
        db.session.flush()
        for day in DAYS:
            for p in range(1,7):
                start=8+p
                db.session.add(TimeSlot(day=day,period=p,start_time=f'{start:02d}:00',end_time=f'{start+1:02d}:00'))
        db.session.commit()

@app.route('/login',methods=['GET','POST'])
def login():
    if request.method=='POST':
        a=Admin.query.filter_by(username=request.form['username']).first()
        if a and a.check_password(request.form['password']):
            session['admin_id']=a.id; return redirect('/')
        flash('Invalid username or password.','danger')
    return render_template('login.html')
@app.route('/logout')
def logout(): session.clear(); return redirect('/login')

@app.route('/')
@login_required
def dashboard():
    stats={'Faculty':Faculty.query.count(),'Subjects':Subject.query.count(),'Classrooms':Classroom.query.count(),'Departments':Department.query.count(),'Sections':AcademicClass.query.count(),'Timetables':Timetable.query.count()}
    return render_template('dashboard.html',stats=stats,logs=GenerationLog.query.order_by(GenerationLog.id.desc()).limit(5).all())

def options_for(kind):
    if kind=='departments': return [('name','Department name',None),('code','Department code',None)]
    if kind=='classes': return [('department_id','Department',[(d.id,d.name) for d in Department.query.all()]),('academic_year','Academic year',None),('semester','Semester',None),('section','Section',None),('student_count','Student count',None)]
    if kind=='faculty': return [('name','Faculty name',None),('email','Email',None),('department_id','Department',[(d.id,d.name) for d in Department.query.all()]),('specialization','Specialization',None),('max_weekly','Max weekly periods',None),('max_daily','Max daily periods',None)]
    if kind=='subjects': return [('code','Subject code',None),('name','Subject name',None),('department_id','Department',[(d.id,d.name) for d in Department.query.all()]),('semester','Semester',None),('subject_type','Type',[(x,x) for x in ['Theory','Practical','Laboratory','Tutorial']]),('weekly_hours','Weekly hours',None),('faculty_id','Faculty',[(f.id,f.name) for f in Faculty.query.all()]),('room_type','Required room type',[(x,x) for x in ['Classroom','Laboratory']])]
    if kind=='classrooms': return [('name','Room name',None),('room_type','Room type',[(x,x) for x in ['Classroom','Laboratory','Seminar Hall']]),('building','Building',None),('capacity','Capacity',None),('equipment','Equipment',None)]
    if kind=='timeslots': return [('day','Day',[(d,d) for d in DAYS]),('period','Period number',None),('start_time','Start time (HH:MM)',None),('end_time','End time (HH:MM)',None)]
    if kind=='availability': return [('faculty_id','Faculty',[(f.id,f.name) for f in Faculty.query.all()]),('day','Day',[(d,d) for d in DAYS]),('period','Period',None)]
    return []

CONFIG={
'departments':(Department,'Departments',['ID','Name','Code'],['id','name','code']),
'classes':(AcademicClass,'Classes',['ID','Department','Year','Semester','Section','Students'],['id','department.name','academic_year','semester','section','student_count']),
'faculty':(Faculty,'Faculty',['ID','Name','Email','Department','Specialization','Max weekly'],['id','name','email','department.name','specialization','max_weekly']),
'subjects':(Subject,'Subjects',['ID','Code','Name','Department','Semester','Type','Hours','Faculty','Room type'],['id','code','name','department.name','semester','subject_type','weekly_hours','faculty.name','room_type']),
'classrooms':(Classroom,'Classrooms',['ID','Name','Type','Building','Capacity','Equipment'],['id','name','room_type','building','capacity','equipment']),
'timeslots':(TimeSlot,'Time Slots',['ID','Day','Period','Start','End'],['id','day','period','start_time','end_time']),
'availability':(FacultyAvailability,'Faculty Availability',['ID','Faculty','Day','Period','Available'],['id','faculty_id','day','period','available'])
}
@app.route('/manage/<kind>',methods=['GET','POST'])
@login_required
def manage(kind):
    if kind not in CONFIG: return redirect('/')
    model,heading,columns,attrs=CONFIG[kind]
    if request.method=='POST':
        data={}
        for f in options_for(kind):
            name,label,opts=f
            val=request.form.get(name)
            if val is not None and val!='':
                if name in ['department_id','semester','student_count','max_weekly','max_daily','weekly_hours','faculty_id','capacity','period']: val=int(val)
                data[name]=val
        if kind=='availability': data['available']=False
        try:
            db.session.add(model(**data)); db.session.commit(); flash('Record added successfully.','success')
        except Exception as e:
            db.session.rollback(); flash('Could not add record. Check required fields and unique values.','danger')
        return redirect(url_for('manage',kind=kind))
    rows=[]
    for obj in model.query.all():
        vals=[]
        for attr in attrs:
            val=obj
            for part in attr.split('.'): val=getattr(val,part)
            vals.append(val)
        rows.append({'id':obj.id,'values':vals})
    fields=[{'name':n,'label':l,'options':o,'required':True,'type':'number' if n in ['semester','student_count','max_weekly','max_daily','weekly_hours','capacity','period'] else 'text'} for n,l,o in options_for(kind)]
    return render_template('manage.html',heading=heading,columns=columns,rows=rows,fields=fields,kind=kind)

@app.route('/delete/<kind>/<int:rid>',methods=['POST'])
@login_required
def delete(kind,rid):
    if kind not in CONFIG: return redirect('/')
    model=CONFIG[kind][0]; obj=db.session.get(model,rid)
    if obj:
        try: db.session.delete(obj); db.session.commit(); flash('Record deleted.','success')
        except: db.session.rollback(); flash('Cannot delete: this record may be referenced by other records.','danger')
    return redirect(url_for('manage',kind=kind))

@app.route('/generate',methods=['GET','POST'])
@login_required
def generate_route():
    ok,msg=generate()
    db.session.add(GenerationLog(status='Success' if ok else 'Failed',message=msg)); db.session.commit()
    flash(msg,'success' if ok else 'danger')
    return redirect('/timetable')

@app.route('/timetable')
@login_required
def timetable():
    tt=Timetable.query.order_by(Timetable.id.desc()).first()
    classes=AcademicClass.query.all(); grid={}; days=DAYS; periods=range(1,7)
    if tt:
        for e in tt.entries: grid[(e.class_id,e.day,e.period)]=e
    return render_template('timetable.html',timetable=tt,classes=classes,grid=grid,days=days,periods=periods)

@app.route('/conflicts/<int:tid>')
@login_required
def conflicts(tid):
    issues=check(tid)
    return '<h2>Conflict check</h2>'+('<p>No hard conflicts detected.</p>' if not issues else ''.join('<p>'+x+'</p>' for x in issues))+'<p><a href="/timetable">Back</a></p>'

@app.route('/export/pdf/<int:tid>')
@login_required
def export_pdf(tid):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import landscape, A4
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.units import mm

    tt = db.session.get(Timetable, tid)
    if not tt:
        return redirect('/timetable')
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), rightMargin=12*mm,
                            leftMargin=12*mm, topMargin=12*mm, bottomMargin=12*mm)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('ScheduleTitle', parent=styles['Title'], fontName='Helvetica-Bold',
                                 fontSize=17, textColor=colors.HexColor('#183958'), alignment=0, spaceAfter=3)
    sub_style = ParagraphStyle('ScheduleSub', parent=styles['Normal'], fontSize=9,
                               textColor=colors.HexColor('#68798d'), spaceAfter=9)
    cell_style = ParagraphStyle('ScheduleCell', parent=styles['Normal'], fontSize=7.2,
                                leading=9, textColor=colors.HexColor('#263d57'), alignment=TA_CENTER)
    head_style = ParagraphStyle('ScheduleHead', parent=styles['Normal'], fontName='Helvetica-Bold',
                                fontSize=8, textColor=colors.white, alignment=TA_CENTER)
    story = []
    days = DAYS
    periods = range(1, 7)
    for class_index, cls in enumerate(AcademicClass.query.order_by(AcademicClass.id).all()):
        story.append(Paragraph('SCHEDULIFY  |  WEEKLY CLASS TIMETABLE', title_style))
        story.append(Paragraph(
            f'{cls.department.name} ({cls.department.code}) &nbsp; • &nbsp; Semester {cls.semester} '
            f'&nbsp; • &nbsp; Section {cls.section} &nbsp; • &nbsp; Academic week: Monday to Friday',
            sub_style))
        data = [[Paragraph('PERIOD / TIME', head_style)] +
                [Paragraph(day.upper(), head_style) for day in days]]
        time_labels = {1:'09:00–10:00', 2:'10:00–11:00', 3:'11:15–12:15',
                       4:'12:15–13:15', 5:'14:00–15:00', 6:'15:00–16:00'}
        for period in periods:
            row = [Paragraph(f'<b>Period {period}</b><br/><font size="6">{time_labels[period]}</font>', cell_style)]
            for day in days:
                entry = next((e for e in tt.entries if e.class_id == cls.id and e.day == day and e.period == period), None)
                if entry:
                    content = (f'<b>{entry.subject.code}</b><br/>{entry.subject.name}<br/>'
                               f'<font size="6">{entry.faculty.name}<br/>{entry.classroom.name}</font>')
                else:
                    content = '<font color="#9aa7b6">—<br/>Free period</font>'
                row.append(Paragraph(content, cell_style))
            data.append(row)
        widths = [29*mm] + [45*mm]*5
        table = Table(data, colWidths=widths, rowHeights=[12*mm]+[21*mm]*6, repeatRows=1)
        table.setStyle(TableStyle([
            ('BACKGROUND',(0,0),(-1,0),colors.HexColor('#183958')),
            ('BACKGROUND',(0,1),(0,-1),colors.HexColor('#edf2f7')),
            ('BACKGROUND',(1,1),(-1,-1),colors.HexColor('#f8fafc')),
            ('GRID',(0,0),(-1,-1),0.5,colors.HexColor('#dce5ef')),
            ('VALIGN',(0,0),(-1,-1),'MIDDLE'),
            ('ALIGN',(0,0),(-1,-1),'CENTER'),
            ('LEFTPADDING',(0,0),(-1,-1),4),('RIGHTPADDING',(0,0),(-1,-1),4),
        ]))
        story.append(table)
        story.append(Spacer(1, 7*mm))
        story.append(Paragraph('Generated by Schedulify • Verify room and faculty allocation before publishing.',
                               ParagraphStyle('FooterNote', parent=styles['Normal'], fontSize=7,
                                              textColor=colors.HexColor('#8795a6'))))
        if class_index < AcademicClass.query.count()-1:
            story.append(PageBreak())
    doc.build(story)
    buf.seek(0)
    return send_file(buf, as_attachment=True, download_name='schedulify_professional_timetable.pdf',
                     mimetype='application/pdf')

@app.route('/export/excel/<int:tid>')
@login_required
def export_excel(tid):
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

    tt = db.session.get(Timetable, tid)
    if not tt:
        return redirect('/timetable')
    wb = Workbook()
    wb.remove(wb.active)
    days = DAYS
    periods = range(1, 7)
    times = {1:'09:00 - 10:00', 2:'10:00 - 11:00', 3:'11:15 - 12:15',
             4:'12:15 - 13:15', 5:'14:00 - 15:00', 6:'15:00 - 16:00'}
    navy = '183958'
    for cls in AcademicClass.query.order_by(AcademicClass.id).all():
        title = f'{cls.department.code}_S{cls.semester}_{cls.section}'[:31]
        ws = wb.create_sheet(title=title)
        ws.merge_cells('A1:F1')
        ws['A1'] = 'SCHEDULIFY | WEEKLY CLASS TIMETABLE'
        ws['A1'].font = Font(name='Calibri', size=16, bold=True, color='FFFFFF')
        ws['A1'].fill = PatternFill('solid', fgColor=navy)
        ws['A1'].alignment = Alignment(horizontal='left', vertical='center')
        ws.row_dimensions[1].height = 32
        ws.merge_cells('A2:F2')
        ws['A2'] = f'{cls.department.name} ({cls.department.code}) | Semester {cls.semester} | Section {cls.section}'
        ws['A2'].font = Font(size=11, bold=True, color=navy)
        ws['A2'].alignment = Alignment(vertical='center')
        ws.row_dimensions[2].height = 25
        headers = ['PERIOD / TIME'] + [d.upper() for d in days]
        for col, value in enumerate(headers, 1):
            cell = ws.cell(row=4, column=col, value=value)
            cell.font = Font(bold=True, color='FFFFFF', size=10)
            cell.fill = PatternFill('solid', fgColor=navy)
            cell.alignment = Alignment(horizontal='center', vertical='center')
        ws.row_dimensions[4].height = 25
        for period in periods:
            row_num = period + 4
            first = ws.cell(row=row_num, column=1, value=f'Period {period}\\n{times[period]}')
            first.font = Font(bold=True, color='344B65', size=9)
            first.fill = PatternFill('solid', fgColor='EDF2F7')
            first.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
            for col, day in enumerate(days, 2):
                entry = next((e for e in tt.entries if e.class_id == cls.id and e.day == day and e.period == period), None)
                if entry:
                    value = f'{entry.subject.code} - {entry.subject.name}\\n{entry.faculty.name}\\n{entry.classroom.name}'
                    fill = 'EDF4FC' if entry.subject.subject_type not in ['Practical','Laboratory'] else 'F2EFFD'
                else:
                    value, fill = '—\\nFree period', 'F8FAFC'
                cell = ws.cell(row=row_num, column=col, value=value)
                cell.font = Font(size=9, color='263D57')
                cell.fill = PatternFill('solid', fgColor=fill)
                cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
            ws.row_dimensions[row_num].height = 58
        thin = Side(style='thin', color='DCE5EF')
        for row in ws.iter_rows(min_row=4, max_row=10, min_col=1, max_col=6):
            for cell in row:
                cell.border = Border(left=thin, right=thin, top=thin, bottom=thin)
        ws.column_dimensions['A'].width = 19
        for col in range(2, 7):
            ws.column_dimensions[get_column_letter(col)].width = 27
        ws.freeze_panes = 'B5'
        ws.sheet_view.showGridLines = False
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.orientation = 'landscape'
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 1
    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return send_file(buf, as_attachment=True, download_name='schedulify_professional_timetable.xlsx',
                     mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

with app.app_context():
    db.create_all(); seed()

if __name__=='__main__': app.run(debug=True)
