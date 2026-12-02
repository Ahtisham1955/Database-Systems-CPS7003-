"""Report filter validation and reproducible UTC snapshot metadata."""
from datetime import date,timedelta
from app.repositories.records import positive_id
from app.repositories.reports import ReportRepository
from app.services.booking import utc_now


def date_filter(value,label):
    if value in ('',None):
        return None
    if not isinstance(value,str):
        raise ValueError(f'{label} must be YYYY-MM-DD')
    try:
        result=date.fromisoformat(value)
    except ValueError as error:
        raise ValueError(f'{label} must be a valid YYYY-MM-DD date') from error
    if result.isoformat()!=value:
        raise ValueError(f'{label} must be YYYY-MM-DD')
    return result


class ReportService:
    def __init__(self,database,*,clock=utc_now):
        self.database=database
        self.clock=clock

    def run(self,actor_id,*,start_date=None,end_date=None,min_count=0):
        positive_id(actor_id)
        start=date_filter(start_date,'Start date')
        end=date_filter(end_date,'End date')
        if start and end and start>end:
            raise ValueError('Start date must be on or before end date')
        if type(min_count) is str and min_count.isascii() and min_count.isdigit() and len(min_count)<=6:
            min_count=int(min_count)
        if type(min_count) is not int or not 0<=min_count<=100000:
            raise ValueError('Minimum service appointments must be between 0 and 100000')
        try:
            exclusive_end=(end+timedelta(days=1)).isoformat()+' 00:00:00' if end else None
        except OverflowError as error:
            raise ValueError('End date is out of range') from error
        parameters={'start':start.isoformat()+' 00:00:00' if start else None,'end':exclusive_end,'min_count':min_count,'as_of':self.clock().strftime('%Y-%m-%d %H:%M:%S')}
        tables=ReportRepository(self.database).run(actor_id,parameters)
        return {'filters':{'start_date':start.isoformat() if start else '', 'end_date':end.isoformat() if end else '', 'min_count':min_count},'as_of':parameters['as_of'],'tables':tables}
