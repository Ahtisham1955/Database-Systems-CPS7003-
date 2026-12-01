"""Local administrator provisioning; no passwords in command-line arguments."""
import argparse
from getpass import getpass
from pathlib import Path
import secrets
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.repositories.records import DatabaseOperationError
from app.services.auth import AuthService

if __name__=='__main__':
    parser=argparse.ArgumentParser(description='Create a staff account in the local security-v2 database.')
    parser.add_argument('username')
    parser.add_argument('--role',required=True,choices=['admin','receptionist','clinician'])
    parser.add_argument('--professional-id',type=int)
    args=parser.parse_args()
    password=getpass('Password (12-128 characters): ')
    if password!=getpass('Confirm password: '):
        parser.exit(1,'Passwords did not match.\n')
    try:
        user_id=AuthService(secret=secrets.token_hex(32)).create_user(args.username,password,args.role,args.professional_id)
    except (ValueError,DatabaseOperationError) as error:
        parser.exit(1,f'Account not created: {error}\n')
    print(f'Created staff account {user_id}; password not displayed or saved in plaintext.')
