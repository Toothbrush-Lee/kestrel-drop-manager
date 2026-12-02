"""Read-only participant inventory. Metadata audit dates are not wearing boundaries."""
import json
from .ui_sort import natural,management_key


def review(store):
    with store.connect() as c:
        c.execute('BEGIN')
        devices={r['serial']:dict(r) for r in c.execute('SELECT * FROM devices')}
        counts={r['serial']:r['records'] for r in c.execute('SELECT h.serial,count(*) records FROM observations o JOIN histories h ON h.id=o.history_id GROUP BY h.serial')}
        memberships={serial:set([d['participant_code']])-{''} for serial,d in devices.items()}
        changes=[]
        for row in c.execute("SELECT id,serial,started_utc,requested_json,before_json,after_json FROM device_actions WHERE status='verified' ORDER BY id"):
            requested=json.loads(row['requested_json'])
            if 'participant_code' not in requested.get('local_metadata',{}):continue
            before=json.loads(row['before_json']);after=json.loads(row['after_json'])
            old,new=before.get('participant_code',''),after.get('participant_code','')
            memberships[row['serial']].update({old,new}-{''})
            changes.append({'event_id':row['id'],'serial':row['serial'],'recorded_utc':row['started_utc'],'old_participant':old,'new_participant':new,'meaning':'资料登记时间，非实际交接时间'})
        details=[]
        for serial,d in devices.items():
            for participant in memberships[serial]:
                details.append({'participant_code':participant,'management_code':d['management_code'],'serial':serial,'model':d['model'],
                                'relation':'当前登记' if participant==d['participant_code'] else '历史登记',
                                'device_records':counts.get(serial,0),'shared_device':len(memberships[serial])>1,
                                'assignment_status':'领用时段未确认','note':'设备库存条数，不等于已确认属于此人的条数'})
    details.sort(key=lambda d:(natural(d['participant_code']),management_key(d['management_code']),natural(d['serial'])))
    participants=[]
    for participant in sorted({r['participant_code'] for r in details},key=natural):
        rows=[r for r in details if r['participant_code']==participant]
        participants.append({'participant_code':participant,'current_devices':sum(r['relation']=='当前登记' for r in rows),
                             'historical_devices':sum(r['relation']=='历史登记' for r in rows),'devices':[r['management_code'] or r['serial'] for r in rows],
                             'review_required':len(rows)>1 or any(r['shared_device'] for r in rows),'assignment_status':'领用时段未确认'})
    return {'participants':participants,'device_links':details,'metadata_changes':changes,'read_only':True,
            'note':'按登记关系生成核对表；未按当前代号追溯分配历史观测，换机边界需确认。'}


def export_review(result,path):
    """Export the evidence-backed links; never fabricate observation ownership."""
    import csv
    import os
    from pathlib import Path
    import tempfile
    path=Path(path).expanduser().resolve();path.parent.mkdir(parents=True,exist_ok=True)
    fields=['participant_code','management_code','serial','model','relation','device_records','shared_device','assignment_status']
    headers=['被试代号','管理编号','设备序列号','型号','登记关系','设备库存条数（非被试归属条数）','曾登记多个被试','领用时段状态']
    fd,name=tempfile.mkstemp(prefix='.participant-review-',suffix='.csv',dir=path.parent)
    temporary=Path(name)
    try:
        with os.fdopen(fd,'w',encoding='utf-8-sig',newline='') as stream:
            writer=csv.writer(stream);writer.writerow(headers)
            for row in result['device_links']:writer.writerow([row[field] for field in fields])
            stream.flush();os.fsync(stream.fileno())
        os.link(temporary,path)
        from .protocol import _fsync_directory
        _fsync_directory(path.parent)
    finally:temporary.unlink(missing_ok=True)
    return str(path)
