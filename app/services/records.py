"""Form validation and role checks for record management."""
from datetime import date
import re
from app.repositories import PatientRepository,ProfessionalRepository,ServiceRepository
from app.repositories.screens import ScreenRepository
from app.services.booking import utc_now

REPOSITORIES={'patients':PatientRepository,'professionals':ProfessionalRepository,'services':ServiceRepository}
FIELDS={
'patients':[('first_name','First name','text',True),('last_name','Last name','text',True),('date_of_birth','Date of birth','date',True),('phone','Phone','tel',True),('email','Email','email',False)],
'professionals':[('first_name','First name','text',True),('last_name','Last name','text',True),('role','Professional role','text',True),('specialism','Primary specialism','text',False)],
'services':[('name','Service name','text',True),('description','Description','textarea',False),('duration_minutes','Duration (minutes)','number',True)]}


def can_manage(entity,user):
    return user['role']=='admin' or (entity=='patients' and user['role']=='receptionist')


def validated(entity,form):
    fields={}
    for name,label,kind,required in FIELDS[entity]:
        value=form.get(name,'').strip()
        if required and not value:
            raise ValueError(f'{label} is required')
        if len(value)>(2000 if kind=='textarea' else 100):
            raise ValueError(f'{label} is too long')
        fields[name]=value or None
    fields['is_active']=1 if form.get('is_active')=='1' else 0
    if entity=='patients':
        try:
            born=date.fromisoformat(fields['date_of_birth'])
        except ValueError as error:
            raise ValueError('Enter a valid date of birth') from error
        if born.isoformat()!=fields['date_of_birth'] or born>utc_now().date():
            raise ValueError('Date of birth must be a valid past or current date')
        if fields['email'] and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',fields['email']):
            raise ValueError('Enter a valid email address')
    if entity=='services':
        try:
            duration=int(fields['duration_minutes'])
        except (ValueError,TypeError) as error:
            raise ValueError('Duration must be a whole number') from error
        if not 1<=duration<=1440:
            raise ValueError('Duration must be between 1 and 1440 minutes')
        fields['duration_minutes']=duration
    return fields


class RecordService:
    def __init__(self,database):
        self.database=database

    def save(self,entity,user,form,record_id=None):
        if not can_manage(entity,user):
            raise PermissionError('Forbidden')
        fields=validated(entity,form)
        repo=REPOSITORIES[entity](self.database)
        if entity=='professionals':
            try:
                ids=sorted(set(int(value) for value in form.getlist('service_ids')))
            except ValueError as error:
                raise ValueError('Choose valid services') from error
            if any(value<=0 for value in ids):
                raise ValueError('Choose valid services')
            return ScreenRepository(self.database).save_professional(record_id,fields,ids)
        if record_id:
            return repo.update(record_id,**fields)['id']
        if entity=='patients':
            fields['registered_at']=utc_now().strftime('%Y-%m-%d %H:%M:%S')
        return repo.create(**fields)['id']

    def delete(self,entity,user,record_id):
        if not can_manage(entity,user):
            raise PermissionError('Forbidden')
        REPOSITORIES[entity](self.database).delete(record_id)
