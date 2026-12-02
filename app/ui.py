"""Server-rendered HTML routes. All mutations retain global CSRF protection."""
from datetime import datetime
from flask import abort,flash,g,redirect,render_template,request,url_for
from app.repositories.records import DataIntegrityError,RecordNotFound
from app.repositories import ServiceRepository
from app.repositories.screens import ScreenRepository
from app.services.records import REPOSITORIES,FIELDS,RecordService,can_manage
from app.services.booking import BookingService,BookingValidationError,BookingPermissionError,utc_now


def register_ui(app,require_login):
    def screens():
        return ScreenRepository(app.config['DATABASE'])

    def entity_check(entity):
        if entity not in REPOSITORIES:
            abort(404)
        if g.user['role']=='clinician' and entity!='patients':
            abort(403)

    @app.get('/')
    @require_login()
    def home():
        rows=screens().appointment_rows(g.user)
        now=utc_now().strftime('%Y-%m-%d %H:%M:%S')
        upcoming=sorted((row for row in rows if row['status']=='booked' and row['starts_at']>=now),key=lambda row:row['starts_at'])
        counts={status:sum(row['status']==status for row in rows) for status in ('booked','completed','cancelled')}
        return render_template('home.html',rows=upcoming[:5],counts=counts,total=len(rows))

    @app.get('/records/<entity>')
    @require_login()
    def record_list(entity):
        entity_check(entity)
        try:
            page=min(100000,max(1,int(request.args.get('page','1'))))
        except ValueError:
            abort(400)
        search=request.args.get('q','').strip()[:100]
        rows,total=screens().records(entity,g.user,search,page)
        return render_template('records.html',entity=entity,rows=rows,total=total,page=page,search=search,manage=can_manage(entity,g.user))

    @app.route('/records/<entity>/new',methods=['GET','POST'])
    @app.route('/records/<entity>/<int:record_id>/edit',methods=['GET','POST'])
    @require_login()
    def record_form(entity,record_id=None):
        entity_check(entity)
        if not can_manage(entity,g.user):
            abort(403)
        record=REPOSITORIES[entity](app.config['DATABASE']).get(record_id) if record_id else {'is_active':1}
        if record is None:
            abort(404)
        error=None
        selected=screens().pairings(record_id) if entity=='professionals' and record_id else set()
        if request.method=='POST':
            try:
                RecordService(app.config['DATABASE']).save(entity,g.user,request.form,record_id)
                flash('Record saved.','success')
                return redirect(url_for('record_list',entity=entity))
            except (ValueError,DataIntegrityError) as exception:
                error='A record with those details already exists, or a selected relationship is invalid.' if isinstance(exception,DataIntegrityError) else str(exception)
                record=request.form.to_dict();record['is_active']=request.form.get('is_active')=='1'
                selected={int(value) for value in request.form.getlist('service_ids') if value.isdigit()}
        return render_template('record_form.html',entity=entity,record=record,record_id=record_id,fields=FIELDS[entity],error=error,services=ServiceRepository(app.config['DATABASE']).list_all(limit=1000) if entity=='professionals' else [],selected=selected),400 if error else 200

    @app.route('/records/<entity>/<int:record_id>/delete',methods=['GET','POST'])
    @require_login()
    def record_delete(entity,record_id):
        entity_check(entity)
        if not can_manage(entity,g.user):
            abort(403)
        record=REPOSITORIES[entity](app.config['DATABASE']).get(record_id)
        if record is None:
            abort(404)
        error=None
        if request.method=='POST':
            try:
                RecordService(app.config['DATABASE']).delete(entity,g.user,record_id)
                flash('Unreferenced record deleted.','success')
                return redirect(url_for('record_list',entity=entity))
            except DataIntegrityError:
                error='This record is linked to history. Edit it and switch off Active instead.'
        return render_template('confirm.html',title='Delete record',description='Delete this unreferenced record? Linked history is protected.',back=url_for('record_list',entity=entity),error=error),409 if error else 200

    @app.get('/appointments')
    @require_login()
    def appointment_list():
        status=request.args.get('status','')
        if status not in ('','booked','completed','cancelled'):
            abort(400)
        search=request.args.get('q','').strip()[:100]
        rows=screens().appointment_rows(g.user,status,search)
        return render_template('appointments.html',rows=rows,status=status,search=search)

    def selected_appointment(appointment_id):
        row=next((row for row in screens().appointment_rows(g.user) if row['id']==appointment_id),None)
        if row is None:
            abort(404)
        return row

    @app.route('/appointments/new',methods=['GET','POST'])
    @app.route('/appointments/<int:appointment_id>/edit',methods=['GET','POST'])
    @require_login('admin','receptionist')
    def appointment_form(appointment_id=None):
        record=selected_appointment(appointment_id) if appointment_id else {}
        if record and record['status']!='booked':
            abort(409)
        values=dict(record)
        if record:
            values['starts_at']=record['starts_at'][:16].replace(' ','T')
        error=None
        if request.method=='POST':
            values={**record,**request.form.to_dict()}
            try:
                raw=values.get('starts_at','')
                start=datetime.strptime(raw,'%Y-%m-%dT%H:%M').strftime('%Y-%m-%d %H:%M:%S')
                professional=int(values.get('professional_id',''))
                service=int(values.get('service_id',''))
                booking=BookingService(app.config['DATABASE'])
                if appointment_id:
                    booking.reschedule(appointment_id,actor_id=g.user['id'],starts_at=start,professional_id=professional,service_id=service)
                else:
                    booking.book(actor_id=g.user['id'],patient_id=int(values.get('patient_id','')),professional_id=professional,service_id=service,starts_at=start)
                flash('Appointment saved.','success')
                return redirect(url_for('appointment_list'))
            except ValueError as exception:
                error=str(exception) if isinstance(exception,BookingValidationError) else 'Choose valid records and enter a valid appointment time.'
        return render_template('appointment_form.html',record=values,appointment_id=appointment_id,choices=screens().choices(),error=error),400 if error else 200

    @app.route('/appointments/<int:appointment_id>/cancel',methods=['GET','POST'])
    @require_login('admin','receptionist')
    def appointment_cancel(appointment_id):
        row=selected_appointment(appointment_id)
        if row['status']!='booked':
            abort(409)
        if request.method=='POST':
            BookingService(app.config['DATABASE']).cancel(appointment_id,actor_id=g.user['id'])
            flash('Appointment cancelled; history retained.','success')
            return redirect(url_for('appointment_list'))
        return render_template('confirm.html',title='Cancel appointment',description=f"Cancel the appointment for {row['patient']} at {row['starts_at']} UTC?",back=url_for('appointment_list'),error=None)

    @app.route('/appointments/<int:appointment_id>/complete',methods=['GET','POST'])
    @require_login('clinician')
    def appointment_complete(appointment_id):
        row=selected_appointment(appointment_id)
        if row['status']!='booked':
            abort(409)
        error=None
        if request.method=='POST':
            try:
                BookingService(app.config['DATABASE']).complete(appointment_id,actor_id=g.user['id'],outcome=request.form.get('outcome'),administrative_notes=request.form.get('administrative_notes'),follow_up_date=request.form.get('follow_up_date') or None)
                flash('Appointment completed and outcome saved.','success')
                return redirect(url_for('appointment_list'))
            except BookingValidationError as exception:
                error=str(exception)
        return render_template('complete.html',record=row,error=error,values=request.form),400 if error else 200

    @app.get('/appointments/<int:appointment_id>/outcome')
    @require_login('clinician')
    def appointment_outcome(appointment_id):
        row=selected_appointment(appointment_id)
        return render_template('outcome.html',record=row,outcome=screens().outcome(appointment_id))

    @app.get('/reports')
    @require_login('admin','receptionist')
    def reports():
        from app.services.reports import ReportService
        from app.repositories.reports import ReportPermissionError
        filters={key:request.args.get(key,default) for key,default in [('start_date',''),('end_date',''),('min_count','0')]}
        try:
            report=ReportService(app.config['DATABASE']).run(g.user['id'],**filters)
        except ReportPermissionError:
            abort(403)
        except ValueError as exception:
            return render_template('reports.html',filters=filters,error=str(exception)),400
        return render_template('reports.html',filters=report['filters'],report=report,error=None)

    @app.context_processor
    def shared_context():
        return {'user':g.get('user')}
