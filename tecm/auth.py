from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError

def login(config,username,password):
    record=config.users().get(username)
    if not record:return None
    if record.get('role') not in ('admin','engineer','technician','viewer'):return None
    try:PasswordHasher().verify(record['password_hash'],password)
    except (VerificationError,InvalidHashError,KeyError):return None
    return {'username':username,'name':record.get('name',username),'role':record['role'],'organisations':record.get('organisations',[])}
