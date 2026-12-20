"""Bounded workbook adapters. Cell content is data and never executed.

Known headers produce inventory records. Unmapped content is preserved only as
an encrypted-note candidate; no network relationship is inferred from free text.
"""
import io
import re
import zipfile
import ipaddress
import openpyxl


def text(value):
    if isinstance(value,float) and value.is_integer():return str(int(value))
    return str(value).strip() if value is not None else ''


def header_key(value):
    return re.sub(r'[^a-z0-9\u0600-\u06ff]', '', text(value).lower().replace('ي','ی').replace('ك','ک'))


def header_index(headers,*aliases):
    keys=[header_key(h) for h in headers]
    return next((keys.index(header_key(a)) for a in aliases if header_key(a) in keys),None)


ALIASES={
 'person':['نام و نام خانوادگی','نام و نام‌خانوادگی','Full Name','Employee Name'],
 'first':['First Name','Name','نام'], 'last':['Last name','Surname','نام خانوادگی'],
 'name':['ComputerName','Computer Name','Hostname','نام سرور','Server Name','Device Name','Name'],
 'username':['Username','User Name','Domain Username','نام کاربری'],
 'ip':['IP Address(PC)','IP Address','IPAddress','Client IP','IP'],
 'voip':['IP Address(VoIP)','VoIP IP','IP تلفن','IP-Phone Address','Phone IP'],
 'extension':['Extension','Extention','Ext','داخلی'],
 'email':['Email','E-mail','Corporate Email','ایمیل'],
 'notes':['Description','Descriptions','توضیحات','Notes'],
 'password':['Password','Pass','رمز عبور'],
 'ssid':['SSID'], 'vid':['Vlan','VLAN ID'], 'zone':['Zone','Zone Name'],
 'interface':['Interface'], 'os':['OS','Operating System'],
 'model':['Model','مدل'], 'floor':['Floor','Location'],
}


def mapping(headers):
    return {key:header_index(headers,*values) for key,values in ALIASES.items()}


def detect(headers):
    m=mapping(headers)
    if m['model'] is not None and m['name'] is not None: return 'switch',m
    if header_index(headers,'Access Port') is not None and m['name'] is not None:return 'access',m
    if m['person'] is not None or (m['first'] is not None and m['last'] is not None):return 'clients',m
    if m['vid'] is not None and m['zone'] is not None and m['interface'] is not None:return 'vlans',m
    if m['name'] is not None and m['ip'] is not None:return 'servers',m
    if m['ssid'] is not None and m['password'] is not None:return 'wifi',m
    if m['email'] is not None and m['password'] is not None:return 'credentials',m
    return None,m


def normalize_address(value):
    value=text(value).translate(str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩','01234567890123456789'))
    value=value.replace('\u200e','').replace('\u200f','').strip()
    return '' if value.lower() in ['*','-','--','---','n/a'] else value


def cell_notes(row,headers,indices=None):
    indices=range(len(row)) if indices is None else indices
    return '\n'.join(f'{openpyxl.utils.get_column_letter(i+1)} [{text(headers[i]) if i<len(headers) and headers[i] else "unlabelled"}]: {text(row[i])}' for i in indices if i<len(row) and text(row[i]))


def archive_item(sheet,start,end,notes,filename='',reason='unmapped'):
    return dict(kind='vault',data={'name':f'{filename or "Workbook"} / {sheet} / rows {start}-{end}','username':'','category':'Import review'},secret={'password':'','notes':notes},source={'sheet':sheet,'row':start,'endRow':end,'columns':{}},archived=True,archive_reason=reason)


def parse_detailed(content,filename='',sheet_types=None):
    sheet_types=sheet_types or {}
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        if sum(i.file_size for i in archive.infolist())>40_000_000:raise ValueError('Workbook is too large')
    workbook=openpyxl.load_workbook(io.BytesIO(content),data_only=False,read_only=True)
    items=[];events=[];warnings=[];sheet_stats=[];total_cells=0
    try:
        for sheet in workbook:
            headers=[];mode=None;m={};known_devices=set();unknown=[];blank=0;rows_seen=0
            def event(row,status,reason):
                events.append({'sheet':sheet.title,'row':row,'kind':'row','status':status,'reason':reason})
            def add(kind,data,secret=None,row_number=1,row=(),extra=None):
                columns={k:openpyxl.utils.get_column_letter(v+1) for k,v in m.items() if v is not None}
                if kind=='vlans':columns['gateway']=columns.get('ip','')
                if kind=='clients':columns['name']=columns.get('person',columns.get('first',''))
                item=dict(kind=kind,data=data,secret=secret,source={'sheet':sheet.title,'row':row_number,'columns':columns},raw_notes=cell_notes(row,headers))
                if extra:item.update(extra)
                items.append(item)
            for row_number,row in enumerate(sheet.iter_rows(values_only=True),1):
                rows_seen=row_number;total_cells+=len(row)
                if row_number>50000 or total_cells>1_000_000:raise ValueError('Workbook cell limit exceeded')
                if not any(text(v) for v in row):blank+=1;continue
                new_mode,new_map=detect(row)
                if new_mode:
                    mode,m,headers=new_mode,new_map,list(row)
                    event(row_number,'ignored','header')
                    continue
                if mode is None:
                    unknown.append((row_number,cell_notes(row,[])));continue
                def val(key):
                    index=m.get(key)
                    return text(row[index]) if index is not None and index<len(row) else ''
                def extras(used):
                    indices={m[k] for k in used if m.get(k) is not None}
                    number=header_index(headers,'ردیف','Num','No','Number')
                    if number is not None:indices.add(number)
                    return cell_notes(row,headers,[i for i in range(len(row)) if i not in indices])
                if mode in ['switch','access']:
                    name=val('name')
                    if not name:unknown.append((row_number,cell_notes(row,headers)));continue
                    if name not in known_devices:
                        model=val('model') if mode=='switch' else ''
                        match=re.search(r'(?:^|[- ])(8|16|24|48)(?:[A-Za-z-]|$)',model)
                        ports=int(match[1]) if match else 0
                        add('devices',dict(name=name,model=model,location=val('floor') if mode=='switch' else '',type='switch',ports=ports,ip='',status='documented' if ports else 'needs_review'),row_number=row_number,row=row)
                        known_devices.add(name)
                        if not ports:warnings.append(f'{sheet.title}:{row_number}: Port count needs review / تعداد پورت نیاز به بررسی دارد')
                    port_header='Access Port' if mode=='access' else 'Uplink Port'
                    for j,h in enumerate(headers):
                        if header_key(h)!=header_key(port_header) or j+1>=len(row):continue
                        port,target=text(row[j]),text(row[j+1])
                        if port and target:
                            allowed=text(row[j+2]) if mode=='switch' and j+2<len(row) else ''
                            add('links',dict(name=name+' → '+target,source=name,sourcePort=port,target=target,targetPort='',vlans=allowed),row_number=row_number,row=row)
                            if ',' in port:warnings.append(f'{sheet.title}:{row_number}: Grouped ports need review / پورت‌های گروهی نیاز به بررسی دارند')
                    used={m[k] for k in ['name','model','floor'] if m.get(k) is not None}
                    number=header_index(headers,'ردیف','Num','No','Number')
                    if number is not None:used.add(number)
                    for j,h in enumerate(headers):
                        if header_key(h)==header_key(port_header):used.update(range(j,min(j+(3 if mode=='switch' else 2),len(row))))
                    note=cell_notes(row,headers,[i for i in range(len(row)) if i not in used])
                    if note:unknown.append((row_number,note))
                    continue
                if mode=='vlans':
                    vid=normalize_address(val('vid'));ip=normalize_address(val('ip'));subnet=''
                    if not vid:unknown.append((row_number,cell_notes(row,headers)));continue
                    try:subnet=str(ipaddress.ip_interface(ip).network)
                    except ValueError:pass
                    # Explicit missing markers are not addresses; preserve all other invalid values for reporting.
                    gateway='' if ip in ['','-','--','---','N/A','n/a'] else ip
                    numeric=int(vid) if vid.isdigit() else vid
                    add('vlans',dict(name=val('zone'),vid=numeric,subnet=subnet,gateway=gateway,zone=val('zone'),interface=val('interface'),description=''),row_number=row_number,row=row)
                    note=extras(['vid','ip','zone','interface'])
                    if note:unknown.append((row_number,note))
                    continue
                if mode=='clients':
                    name=val('person') or ' '.join(v for v in [val('first'),val('last')] if v)
                    hostname=val('name') if m.get('name')!=m.get('first') else ''
                    used=['person','first','last','name','username','ip','voip','email','extension','password','notes']
                    note=val('notes');additional=extras(used)
                    if additional:note+='\n'+additional
                    if not name:
                        if val('username') or val('password') or note.strip():unknown.append((row_number,cell_notes(row,headers)))
                        else:event(row_number,'ignored','unassigned_address')
                        continue
                    data=dict(name=name,username=val('username'),hostname=hostname,ip=normalize_address(val('ip')),voip=normalize_address(val('voip')),network=sheet.title.split('(')[0])
                    for field in ['email','extension']:
                        if val(field):data[field]=val(field)
                    add('clients',data,row_number=row_number,row=row)
                    if val('password') or note.strip():
                        add('vault',dict(name=name+' — notes',username=val('username'),category='Client notes'),dict(password=val('password'),notes=note.strip()),row_number,row)
                        warnings.append(f'{sheet.title}:{row_number}: Client credentials/notes preserved in encrypted vault / اطلاعات محرمانه کلاینت در خزانه نگه‌داری می‌شود')
                    continue
                if mode=='servers':
                    name=val('name');extra=extras(['name','ip','username','password','notes','vid','zone','os'])
                    notes=val('notes')+('\n'+extra if extra else '')
                    if not name:
                        if val('username') or val('password') or notes.strip():unknown.append((row_number,cell_notes(row,headers)))
                        else:event(row_number,'ignored','unassigned_address')
                        continue
                    data=dict(name=name,ip=normalize_address(val('ip')),network=val('zone') or sheet.title.split('(')[0],type='VM' if header_index(headers,'نام سرور','Server Name') is not None else 'server',description='')
                    if val('os'):data['os']=val('os')
                    from backend.classification import asset_kind
                    kind=asset_kind(name,sheet.title,headers,sheet_types.get(sheet.title,'auto'))
                    legacy=dict(data)
                    if kind=='clients':data=dict(name=name,hostname=name,username=val('username'),ip=normalize_address(val('ip')),voip=normalize_address(val('voip')),network=sheet.title.split('(')[0])
                    if kind=='devices':data=dict(name=name,ip=normalize_address(val('ip')),model='',type='switch',ports=0,status='needs_review',location='')
                    add(kind,data,row_number=row_number,row=row,extra={'vlan_hint':val('vid'),'legacy_server_data':legacy} if kind!='servers' else {'vlan_hint':val('vid')})
                    if val('username') or val('password') or notes.strip():
                        add('vault',dict(name=name,username=val('username'),category=sheet.title.split('(')[0]),dict(password=val('password'),notes=notes.strip()),row_number,row)
                    continue
                if mode in ['wifi','credentials']:
                    name=val('ssid') if mode=='wifi' else val('email')
                    if not name:unknown.append((row_number,cell_notes(row,headers)));continue
                    note=val('notes');additional=extras(['ssid','email','username','password','notes'])
                    if additional:note+='\n'+additional
                    add('vault',dict(name=name,username=val('username') or (val('email') if mode=='credentials' else ''),category='Wi-Fi' if mode=='wifi' else 'Email'),dict(password=val('password'),notes=note.strip()),row_number,row)
            # Unstructured content is retained verbatim in bounded encrypted notes, not guessed assets.
            chunk=[];start=None;end=None;length=0;archive_part=0
            for number,note in unknown:
                for part in [note[i:i+14000] for i in range(0,len(note),14000)]:
                    entry=f'Row {number}\n{part}\n'
                    if chunk and length+len(entry)>16000:
                        item=archive_item(sheet.title,start,end,'\n'.join(chunk),filename)
                        archive_part+=1;item['data']['name']+=f' / part {archive_part}';items.append(item);chunk=[];length=0;start=None
                    start=number if start is None else start;end=number;chunk.append(entry);length+=len(entry)
            if chunk:
                item=archive_item(sheet.title,start,end,'\n'.join(chunk),filename);archive_part+=1;item['data']['name']+=f' / part {archive_part}';items.append(item)
            if unknown:warnings.append(f'{sheet.title}: {len(unknown)} row(s) preserved as encrypted review notes / ردیف در یادداشت رمزنگاری‌شده نیازمند بررسی نگه‌داری می‌شود')
            sheet_stats.append({'sheet':sheet.title,'rows':rows_seen,'blankRows':blank,'unmappedRows':len(unknown)})
    finally:workbook.close()
    return {'items':items,'warnings':warnings,'events':events,'sheets':sheet_stats}


def parse(content):
    parsed=parse_detailed(content)
    return parsed['items'],parsed['warnings']
