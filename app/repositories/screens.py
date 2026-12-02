"""Read models and service-pair persistence for HTML screens."""
from app.repositories.records import database_session

ENTITIES={'patients':('first_name','last_name','phone'), 'professionals':('first_name','last_name','role'), 'services':('name','description')}


class ScreenRepository:
    def __init__(self,database):
        self.database=database

    def records(self,entity,user,search='',page=1):
        columns=ENTITIES[entity]
        clauses=[];params=[]
        if entity=='patients' and user['role']=='clinician':
            clauses.append('EXISTS (SELECT 1 FROM appointments a WHERE a.patient_id=t.id AND a.professional_id=?)')
            params.append(user['professional_id'])
        if search:
            clauses.append('('+' OR '.join(f't.{column} LIKE ?' for column in columns)+')')
            params.extend(['%'+search+'%']*len(columns))
        where=' WHERE '+' AND '.join(clauses) if clauses else ''
        with database_session(self.database) as db:
            count=db.execute(f'SELECT COUNT(*) FROM {entity} t'+where,params).fetchone()[0]
            rows=db.execute(f'SELECT t.* FROM {entity} t'+where+' ORDER BY t.id DESC LIMIT 25 OFFSET ?',(*params,(page-1)*25)).fetchall()
            return [dict(row) for row in rows],count

    def _appointment_where(self,user,status='',search=''):
        clauses=[];params=[]
        if user['role']=='clinician':
            clauses.append('a.professional_id=?');params.append(user['professional_id'])
        if status:
            clauses.append('a.status=?');params.append(status)
        if search:
            clauses.append("(p.first_name||' '||p.last_name LIKE ? OR hp.first_name||' '||hp.last_name LIKE ?)");params.extend(['%'+search+'%']*2)
        return clauses,params

    def appointment_rows(self,user,status='',search='',*,limit=None,offset=0,appointment_id=None,upcoming=None):
        clauses,params=self._appointment_where(user,status,search)
        if appointment_id is not None:
            clauses.append('a.id=?');params.append(appointment_id)
        if upcoming is not None:
            clauses.append('a.starts_at>=?');params.append(upcoming)
        where=' WHERE '+' AND '.join(clauses) if clauses else ''
        order=' ORDER BY a.starts_at,a.id' if upcoming is not None else ' ORDER BY a.starts_at DESC,a.id DESC'
        pagination=''
        if limit is not None:
            if type(limit) is not int or not 1<=limit<=1000 or type(offset) is not int or offset<0:
                raise ValueError('Invalid appointment pagination')
            pagination=' LIMIT ? OFFSET ?';params.extend([limit,offset])
        with database_session(self.database) as db:
            rows=db.execute("""SELECT a.*,p.first_name||' '||p.last_name AS patient,
                hp.first_name||' '||hp.last_name AS professional,s.name AS service
                FROM appointments a JOIN patients p ON p.id=a.patient_id
                JOIN professionals hp ON hp.id=a.professional_id JOIN services s ON s.id=a.service_id"""+where+order+pagination,params).fetchall()
            return [dict(row) for row in rows]

    def appointment_page(self,user,status='',search='',page=1):
        clauses,params=self._appointment_where(user,status,search)
        where=' WHERE '+' AND '.join(clauses) if clauses else ''
        with database_session(self.database) as db:
            total=db.execute("""SELECT COUNT(*) FROM appointments a
                JOIN patients p ON p.id=a.patient_id JOIN professionals hp ON hp.id=a.professional_id"""+where,params).fetchone()[0]
        return self.appointment_rows(user,status,search,limit=25,offset=(page-1)*25),total

    def appointment_for_user(self,user,appointment_id):
        rows=self.appointment_rows(user,appointment_id=appointment_id,limit=1)
        return rows[0] if rows else None

    def dashboard(self,user,now):
        where=' WHERE professional_id=?' if user['role']=='clinician' else ''
        params=(user['professional_id'],) if where else ()
        with database_session(self.database) as db:
            row=db.execute("""SELECT COUNT(*) AS total,
                COALESCE(SUM(status='booked'),0) AS booked,
                COALESCE(SUM(status='completed'),0) AS completed,
                COALESCE(SUM(status='cancelled'),0) AS cancelled
                FROM appointments"""+where,params).fetchone()
        return {'total':row['total'],'counts':{key:row[key] for key in ('booked','completed','cancelled')},
            'rows':self.appointment_rows(user,'booked',limit=5,upcoming=now)}

    def outcome(self,appointment_id):
        with database_session(self.database) as db:
            row=db.execute('SELECT outcome,administrative_notes,follow_up_date FROM appointment_records WHERE appointment_id=?',(appointment_id,)).fetchone()
            return dict(row) if row else None

    def choices(self):
        with database_session(self.database) as db:
            return {table:[dict(row) for row in db.execute(f'SELECT * FROM {table} WHERE is_active=1 ORDER BY id')] for table in ('patients','professionals','services')}

    def pairings(self,professional_id):
        with database_session(self.database) as db:
            return {row[0] for row in db.execute('SELECT service_id FROM professional_services WHERE professional_id=? AND is_active=1',(professional_id,))}

    def save_professional(self,record_id,fields,service_ids):
        # Keep professional and service pairings in one transaction.
        with database_session(self.database) as db:
            db.execute('BEGIN IMMEDIATE')
            if record_id:
                columns=','.join(f'{key}=?' for key in fields)
                if not db.execute(f'UPDATE professionals SET {columns} WHERE id=?',(*fields.values(),record_id)).rowcount:
                    raise ValueError('Professional not found')
            else:
                columns=','.join(fields);marks=','.join('?' for _ in fields)
                record_id=db.execute(f'INSERT INTO professionals ({columns}) VALUES ({marks})',tuple(fields.values())).lastrowid
            db.execute('UPDATE professional_services SET is_active=0 WHERE professional_id=?',(record_id,))
            for service_id in service_ids:
                db.execute('INSERT INTO professional_services VALUES (?,?,1) ON CONFLICT(professional_id,service_id) DO UPDATE SET is_active=1',(record_id,service_id))
            return record_id
