"""Conservative asset classification; explicit sheet choices override name hints."""
import re

def asset_kind(name,sheet,headers,override='auto'):
    if override in ('clients','servers','devices'):return override
    if any(str(h).strip().lower() in ('نام سرور','server name') for h in headers) or re.fullmatch(r'vms?|virtual machines',sheet,re.I):return 'servers'
    if re.search(r'(?:^|[-_\s])(?:sw|switch)(?:[-_\s]|$)',name,re.I):return 'devices'
    if re.search(r'(?:^|[-_\s])(?:pc|laptop|desktop)(?:[-_\s]|$)',name,re.I):return 'clients'
    if re.search(r'clients?|workstations?|کاربران|کلاینت',sheet,re.I):return 'clients'
    if re.fullmatch(r'Sheet\s*\d+',sheet,re.I) and any(str(h).lower().replace(' ','') in ('computername','hostname') for h in headers):return 'clients'
    return 'servers'
